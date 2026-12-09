"""Read-only data services for the local TrustDTI API.

All logic reuses the shared read-only data helpers. The API does not regenerate
artifacts, open sealed cases or read blinded annotation sheets.
"""

from __future__ import annotations

import ast
import json
from datetime import datetime
from functools import lru_cache
from typing import Iterable

import pandas as pd
from fastapi import HTTPException

from api import API_VERSION
from api.schemas import (
    ArtifactStatus,
    AssociationItem,
    CandidateItem,
    CandidateListData,
    CompoundItem,
    DiseaseDetailData,
    DiseaseSearchData,
    DiseaseSummary,
    HealthData,
    Network2Coverage,
    OverviewData,
    OverviewMetric,
    ProteinCompounds,
    RetrievalPilotSummary,
    SplitMetric,
)
from src.network.router import (
    INTENTS,
    STRATEGIES,
    allocate_intent_budget,
    parse_conformal_state,
    route_prediction_set,
)
from src import data_access

CORE_ARTIFACTS = {
    "Network 1 measured edges": data_access.NETWORK1,
    "Network 2 overall direct": data_access.NETWORK2,
    "Week 10 candidates": data_access.CANDIDATES,
    "Week 12 execution evidence": data_access.WEEK12_EVIDENCE,
}
OPTIONAL_ARTIFACTS = {
    "Open Targets disease metadata": data_access.DISEASE_METADATA,
    "Fusion V1 reproduction manifest": data_access.FUSION_MANIFEST,
    "Fusion V1 full-dataset manifest": data_access.config.ROOT / "models" / "fusion_v1_full" / "manifest.json",
    "ChEMBL 37 SQLite": data_access.config.CHEMBL_DB,
}
SPLITS = ("random", "drugcold", "targetcold", "temporal")
VALID_FUSION_VARIANTS = ("reproduction", "full", "walkforward")
VALID_STATES = ("ACTIVE_ONLY", "UNCERTAIN", "INACTIVE_ONLY")
VALID_TIERS = ("STRONG", "MODERATE", "WEAK", "NONE")


def _text(value: object) -> str:
    if value is None or (not isinstance(value, (list, dict)) and pd.isna(value)):
        return ""
    return str(value).strip()


def _float(value: object) -> float | None:
    if value is None or pd.isna(value):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _int(value: object) -> int | None:
    number = _float(value)
    return None if number is None else int(number)


def _int_or_zero(value: object) -> int:
    number = _int(value)
    return 0 if number is None else number


def _list(value: object) -> list[str]:
    if isinstance(value, list):
        return [_text(item) for item in value if _text(item)]
    text = _text(value)
    if not text:
        return []
    try:
        parsed = json.loads(text)
    except (TypeError, ValueError):
        try:
            parsed = ast.literal_eval(text)
        except (SyntaxError, ValueError):
            return [text]
    if isinstance(parsed, (list, tuple, set)):
        return [_text(item) for item in parsed if _text(item)]
    return [text]


def _release(evidence: dict | None = None) -> str:
    evidence = evidence if evidence is not None else week12_evidence()
    week = _text(evidence.get("reporting_week"))
    date = _text(evidence.get("reporting_date"))
    if week and date:
        return f"{week} / {date}"
    return week or "local"


def _notices() -> list[str]:
    return [
        "Model metrics are single-run local results; no external validation is claimed.",
        "Disease links are curated Open Targets associations, not causal probabilities.",
        "Compound links are measured Network 1 assay labels, not literature evidence.",
        "Human annotation remains in progress; no adaptive-retrieval benefit is claimed.",
        "Live Fusion V1 scoring uses the locally trained model, not the missing original research checkpoint.",
    ]


@lru_cache(maxsize=1)
def disease_index() -> pd.DataFrame:
    return data_access.load_disease_index()


@lru_cache(maxsize=1)
def network2_coverage() -> Network2Coverage | None:
    coverage = data_access.load_network2_coverage()
    return Network2Coverage(**coverage) if coverage else None


@lru_cache(maxsize=1)
def candidates_frame() -> pd.DataFrame:
    return data_access.load_candidates()


@lru_cache(maxsize=1)
def week12_evidence() -> dict:
    return data_access.load_week12_evidence()


def release_label() -> str:
    return _release()


def health() -> HealthData:
    artifacts: list[ArtifactStatus] = []
    for name, path in {**CORE_ARTIFACTS, **OPTIONAL_ARTIFACTS}.items():
        rows = data_access.parquet_rows(path) if path.suffix == ".parquet" else None
        artifacts.append(ArtifactStatus(name=name, present=path.exists(), rows=rows))
    core_ok = all(path.exists() for path in CORE_ARTIFACTS.values())
    return HealthData(
        status="ok" if core_ok else "degraded",
        service="trustdti-api",
        version=API_VERSION,
        release=release_label(),
        artifacts=artifacts,
    )


def overview() -> OverviewData:
    evidence = week12_evidence()
    if not evidence:
        raise HTTPException(
            status_code=503,
            detail={
                "code": "artifact_missing",
                "message": "Week 12 execution evidence is missing; overview metrics are unavailable.",
                "details": {"artifact": "week12_execution_evidence"},
            },
        )

    network1 = evidence.get("network1") or {}
    network2 = evidence.get("network2") or {}
    fusion = evidence.get("fusion_v1") or {}
    retrieval = evidence.get("retrieval_pilot") or {}
    annotations = retrieval.get("human_annotations") or {}
    split_data = fusion.get("splits") or {}
    coverage = fusion.get("empirical_coverage_percent") or {}

    metrics = [
        OverviewMetric(
            key="measured_edges",
            label="Measured DTI edges",
            value=_int(network1.get("rows")),
            note="Network 1",
            provenance="measured",
        ),
        OverviewMetric(
            key="compounds",
            label="Compounds",
            value=_int(network1.get("compounds")),
            note="Network 1",
            provenance="measured",
        ),
        OverviewMetric(
            key="proteins",
            label="Proteins",
            value=_int(network1.get("proteins")),
            note="Network 1",
            provenance="measured",
        ),
        OverviewMetric(
            key="curated_associations",
            label="Curated associations",
            value=_int(network2.get("overall_direct_rows")),
            note="Open Targets 26.09",
            provenance="curated",
        ),
        OverviewMetric(
            key="diseases",
            label="Diseases",
            value=_int(network2.get("disease_ids")),
            note="Open Targets 26.09",
            provenance="curated",
        ),
    ]

    splits = [
        SplitMetric(
            split=split,
            baseline_roc_auc=_float((split_data.get(split) or {}).get("baseline_roc_auc")),
            fusion_roc_auc=_float((split_data.get(split) or {}).get("fusion_roc_auc")),
            empirical_coverage_percent=_float(coverage.get(split)),
        )
        for split in SPLITS
    ]

    pilot = None
    if retrieval:
        pilot = RetrievalPilotSummary(
            candidate_count=_int_or_zero(retrieval.get("candidate_count")),
            budget_cap_per_candidate=_int_or_zero(
                retrieval.get("budget_cap_per_candidate")
            ),
            strategy_exposures=_int_or_zero(retrieval.get("strategy_exposures")),
            unique_candidate_publication_pairs=_int_or_zero(
                retrieval.get("unique_candidate_publication_pairs")
            ),
            support=_int_or_zero(annotations.get("SUPPORT")),
            contradict=_int_or_zero(annotations.get("CONTRADICT")),
            unknown=_int_or_zero(annotations.get("UNKNOWN")),
            adaptive_benefit_claim_supported=bool(
                retrieval.get("adaptive_benefit_claim_supported")
            ),
        )

    return OverviewData(
        reporting_week=_text(evidence.get("reporting_week")) or "Week 12",
        reporting_date=_text(evidence.get("reporting_date")) or None,
        metrics=metrics,
        splits=splits,
        retrieval=pilot,
        notices=_notices(),
    )


def search_diseases(query: str = "", limit: int = 20) -> DiseaseSearchData:
    index = disease_index()
    if index.empty:
        raise HTTPException(
            status_code=503,
            detail={
                "code": "artifact_missing",
                "message": "The disease index is unavailable; Network 2 is missing.",
                "details": {"artifact": "network2_overall_direct"},
            },
        )

    text = _text(query)
    if text:
        matches = data_access.search_diseases(index, text, limit=len(index))
    else:
        matches = index
    total = len(matches)
    rows = matches.head(limit)
    items = [
        DiseaseSummary(
            disease_id=_text(row.diseaseId),
            name=_text(row.disease_name) or _text(row.diseaseId),
            code=_text(row.disease_code),
            description=_text(row.disease_description)[:280],
        )
        for row in rows.itertuples(index=False)
    ]
    return DiseaseSearchData(query=text, total=total, count=len(items), items=items)


def disease_detail(
    disease_id: str,
    proteins: int = 6,
    compounds: int = 3,
    association_limit: int = 100,
) -> DiseaseDetailData:
    index = disease_index()
    if index.empty:
        raise HTTPException(
            status_code=503,
            detail={
                "code": "artifact_missing",
                "message": "The disease index is unavailable; Network 2 is missing.",
                "details": {"artifact": "network2_overall_direct"},
            },
        )

    matches = index.loc[index["diseaseId"].astype(str) == disease_id]
    if matches.empty:
        raise HTTPException(
            status_code=404,
            detail={
                "code": "disease_not_found",
                "message": f"No disease with identifier {disease_id!r} was found.",
                "details": {"disease_id": disease_id},
            },
        )
    row = matches.iloc[0]

    associations = data_access.load_disease_associations(disease_id)
    if associations.empty:
        return DiseaseDetailData(
            disease=DiseaseSummary(
                disease_id=_text(row["diseaseId"]),
                name=_text(row["disease_name"]) or _text(row["diseaseId"]),
                code=_text(row["disease_code"]),
                description=_text(row["disease_description"]),
            ),
            curated_proteins=0,
            association_rows=0,
            total_evidence_count=0,
            associations=[],
            association_total=0,
            proteins=[],
            coverage=network2_coverage(),
            notes=[
                "This disease has no rows in the overall-direct association table.",
                *_notices(),
            ],
        )

    scores = pd.to_numeric(associations["associationScore"], errors="coerce")
    evidence_counts = pd.to_numeric(associations["evidenceCount"], errors="coerce")
    max_score = scores.max()
    total_evidence = int(evidence_counts.fillna(0).sum())

    association_items = [
        AssociationItem(
            gene_symbol=_text(item.approved_gene_symbol),
            uniprot_accession=_text(item.uniprot_accession),
            target_id=_text(item.targetId),
            target_biotype=_text(item.target_biotype),
            association_score=_float(item.associationScore),
            evidence_count=_int(item.evidenceCount),
            current_novelty=_float(item.currentNovelty),
        )
        for item in associations.head(association_limit).itertuples(index=False)
    ]

    top = associations.head(proteins)
    accessions = [str(value) for value in top["uniprot_accession"].dropna().tolist()]
    edges = data_access.load_measured_edges(accessions)
    table = data_access.aggregate_compounds(edges)
    table = data_access.attach_compound_names(table)
    counts = (
        table.groupby("accession", dropna=False).size().to_dict() if not table.empty else {}
    )

    protein_items: list[ProteinCompounds] = []
    for protein in top.itertuples(index=False):
        accession = _text(protein.uniprot_accession)
        subset = table.loc[table["accession"].astype(str) == accession].head(compounds)
        protein_items.append(
            ProteinCompounds(
                gene_symbol=_text(protein.approved_gene_symbol),
                uniprot_accession=accession,
                association_score=_float(protein.associationScore),
                evidence_count=_int(protein.evidenceCount),
                compound_count=int(counts.get(accession, 0)),
                compounds=[
                    CompoundItem(
                        pik=_text(item.pik),
                        name=_text(item.compound_name),
                        display_name=_text(item.display_name) or _text(item.pik),
                        n_measurements=_int_or_zero(item.n_measurements),
                        n_active=_int_or_zero(item.n_active),
                        active_fraction=_float(item.active_fraction) or 0.0,
                        median_p=_float(item.median_p),
                        n_exact=_int_or_zero(item.n_exact),
                    )
                    for item in subset.itertuples(index=False)
                ],
            )
        )

    return DiseaseDetailData(
        disease=DiseaseSummary(
            disease_id=_text(row["diseaseId"]),
            name=_text(row["disease_name"]) or _text(row["diseaseId"]),
            code=_text(row["disease_code"]),
            description=_text(row["disease_description"]),
        ),
        curated_proteins=int(associations["uniprot_accession"].nunique()),
        association_rows=len(associations),
        max_association_score=_float(max_score),
        total_evidence_count=total_evidence,
        associations=association_items,
        association_total=len(associations),
        proteins=protein_items,
        coverage=network2_coverage(),
        notes=[
            "Association score is an Open Targets prioritisation signal, not a causal probability.",
            "A measured ACTIVE/INACTIVE label is an observed assay result, not a literature claim.",
            "The graph and tables are a bounded slice, not the complete disease network.",
            *_notices(),
        ],
    )


def _normalise_values(values: Iterable[str] | None, allowed: tuple[str, ...]) -> list[str]:
    output: list[str] = []
    for value in values or []:
        for part in str(value).split(","):
            item = part.strip().upper()
            if item:
                output.append(item)
    invalid = sorted(set(output) - set(allowed))
    if invalid:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "invalid_filter",
                "message": "One or more filter values are not recognised.",
                "details": {"invalid": invalid, "allowed": list(allowed)},
            },
        )
    return sorted(set(output))


def candidate_list(
    states: Iterable[str] | None = None,
    tiers: Iterable[str] | None = None,
) -> CandidateListData:
    frame = candidates_frame()
    if frame.empty:
        raise HTTPException(
            status_code=503,
            detail={
                "code": "artifact_missing",
                "message": "The Week 10 candidate file is missing.",
                "details": {"artifact": "week10_candidates"},
            },
        )

    selected_states = _normalise_values(states, VALID_STATES)
    selected_tiers = _normalise_values(tiers, VALID_TIERS)
    filtered = frame
    if selected_states:
        filtered = filtered.loc[filtered["conformal_state"].isin(selected_states)]
    if selected_tiers:
        filtered = filtered.loc[filtered["anchor_tier"].isin(selected_tiers)]

    items = [
        CandidateItem(
            candidate_id=_text(row.candidate_id),
            pik=_text(row.pik),
            drug_name=_text(row.drug_name),
            drug_name_source=_text(row.drug_name_source),
            search_terms=_list(row.search_terms),
            chembl_id=_text(row.chembl_id),
            max_phase=_float(row.max_phase),
            name_match=_text(row.name_match),
            uniprot_accession=_text(row.uniprot_accession),
            target_id=_text(row.target_id),
            gene_symbol=_text(row.gene_symbol),
            target_biotype=_text(row.target_biotype),
            disease_id=_text(row.disease_id),
            disease_name=_text(row.disease_name),
            anchor_score=_float(row.anchor_score),
            evidence_count=_int(row.evidenceCount),
            current_novelty=_float(row.currentNovelty),
            anchor_tier=_text(row.anchor_tier),
            p_active=_float(row.p_active),
            conformal_set=_text(row.conformal_set),
            conformal_state=_text(row.conformal_state),
        )
        for row in filtered.itertuples(index=False)
    ]

    return CandidateListData(
        total=len(filtered),
        state_counts={
            str(key): int(value)
            for key, value in frame["conformal_state"].value_counts().items()
        },
        tier_counts={
            str(key): int(value)
            for key, value in frame["anchor_tier"].value_counts().items()
        },
        selected_states=selected_states,
        selected_tiers=selected_tiers,
        items=items,
        notes=[
            "The candidate table is label-blind; observed DTI labels and retrieval evidence labels are excluded.",
            "The probability and conformal state are artifact-backed classical-baseline outputs, not Fusion V1 predictions.",
            "A candidate is not evidence that a paper supports the pair.",
            *_notices(),
        ],
    )
def _safe_json(value: object) -> object:
    if isinstance(value, dict):
        return {str(k): _safe_json(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_safe_json(v) for v in value]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    if isinstance(value, (pd.Timestamp, datetime)):
        return value.isoformat()
    if pd.isna(value):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return str(value)


_POLICY_META = {
    "CONFIRM": ("teal", "Confident ACTIVE prediction with a strong disease anchor. Look for supporting mechanism."),
    "CONTEXTUALISE": ("teal", "Confident ACTIVE prediction with a moderate anchor. Establish disease context."),
    "INVESTIGATE": ("blue", "Confident ACTIVE prediction but weak or absent disease anchor. Investigate the mechanism."),
    "CHALLENGE": ("amber", "Uncertain prediction with a strong disease anchor. Seek counter-evidence first."),
    "CHALLENGE_CONTEXT": ("amber", "Uncertain prediction with a moderate anchor. Challenge it while retaining disease context."),
    "LOW_PRIORITY": ("neutral", "Uncertain prediction with weak or absent disease context. Spend little retrieval effort."),
    "STOP": ("red", "Confidently INACTIVE prediction set. Skip evidence retrieval for this pair."),
}


def _normalise_set(value: str) -> str:
    text = str(value).strip().upper().replace(" ", "")
    if text in {"ACTIVE|INACTIVE", "INACTIVE|ACTIVE", "UNCERTAIN"}:
        return "UNCERTAIN"
    if text not in {"ACTIVE", "INACTIVE", "EMPTY"}:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "validation_error",
                "message": f"Unsupported conformal_set: {value}",
            },
        )
    return text


def _route_payload(conformal_set: str, anchor_tier: str) -> dict:
    set_norm = _normalise_set(conformal_set)
    if set_norm == "EMPTY":
        state = "UNCERTAIN"
        route = route_prediction_set("ACTIVE|INACTIVE", anchor_tier)
        policy = "LOW_PRIORITY"
        rationale = "Prediction set is empty at this alpha; abstain and keep retrieval low-priority."
    else:
        route = route_prediction_set(
            "ACTIVE|INACTIVE" if set_norm == "UNCERTAIN" else set_norm,
            anchor_tier,
        )
        state = route.conformal_state
        policy = route.policy
        rationale = route.rationale
    tone, summary = _POLICY_META[policy]
    return {
        "conformal_set": set_norm,
        "state": state,
        "anchor_tier": route.anchor_tier,
        "policy": policy,
        "rationale": rationale,
        "summary": summary,
        "tone": tone,
    }


def _router_matrix() -> list[dict]:
    rows = []
    for conformal_set in ("ACTIVE", "UNCERTAIN", "INACTIVE", "EMPTY"):
        for tier in VALID_TIERS:
            rows.append(_route_payload(conformal_set, tier))
    return rows


def router_policy() -> dict:
    return {
        "conformal_sets": [
            {
                "label": "ACTIVE",
                "meaning": "Only ACTIVE survives the class-conditional check; use as a prioritisation signal, not proof.",
            },
            {
                "label": "UNCERTAIN",
                "meaning": "Both classes remain possible; the pair is uncertain at the selected alpha.",
            },
            {
                "label": "INACTIVE",
                "meaning": "Only INACTIVE survives the class-conditional check; keep as a negative control candidate.",
            },
            {
                "label": "EMPTY",
                "meaning": "Neither class survives the check; abstain rather than forcing a label.",
            },
        ],
        "anchor_tiers": list(VALID_TIERS),
        "strategies": list(STRATEGIES),
        "intents": list(INTENTS),
        "matrix": _router_matrix(),
        "notes": [
            "Deterministic preview only. It is not a retriever, ranker, scheduler, or claim of benefit.",
            "Routing uses conformal state and anchor tier only; it never uses labels.",
        ],
    }


def router_simulate(conformal_set: str, anchor_tier: str, budget: int) -> dict:
    set_norm = _normalise_set(conformal_set)
    tier_norm = str(anchor_tier).strip().upper()
    if tier_norm not in VALID_TIERS:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "validation_error",
                "message": f"Unsupported anchor_tier: {anchor_tier}",
            },
        )
    if budget < 0 or budget > 20:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "validation_error",
                "message": "budget must be between 0 and 20.",
            },
        )
    payload = _route_payload(set_norm, tier_norm)
    strategy_set = "ACTIVE|INACTIVE" if set_norm in {"UNCERTAIN", "EMPTY"} else set_norm
    allocations = []
    for strategy in STRATEGIES:
        counts = allocate_intent_budget(strategy, strategy_set, tier_norm, budget)
        allocations.append(
            {
                "strategy": strategy,
                "label": strategy.replace("_", " ").title(),
                "total": int(sum(counts.values())),
                "counts": {k: int(v) for k, v in counts.items()},
            }
        )
    return {
        **payload,
        "budget": int(budget),
        "allocations": allocations,
        "notes": [
            "Deterministic local preview. No documents are fetched and no ranking is learned.",
            "Budget is capped to the pilot maximum of 5 per candidate in the recorded retrieval workflow.",
        ],
    }


def _strip_paths(obj: object) -> object:
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if k in {"output_paths", "model_artifact_gitignored", "path", "source_path"}:
                continue
            if isinstance(v, str) and (":\\" in v or v.startswith("/") or ":/" in v):
                continue
            out[str(k)] = _strip_paths(v)
        return out
    if isinstance(obj, list):
        return [_strip_paths(v) for v in obj]
    return _safe_json(obj)


def baseline_metrics(split: str) -> dict:
    split_norm = str(split).strip().lower()
    if split_norm not in SPLITS:
        raise HTTPException(status_code=422, detail={"code": "validation_error", "message": f"Unsupported split: {split}"})
    try:
        metrics = data_access.load_baseline_metrics(split_norm)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail={"code": "artifact_missing", "message": f"Baseline metrics for split {split_norm!r} are unavailable.", "details": {"split": split_norm}}) from exc
    return {"split": split_norm, "metrics": _strip_paths(metrics)}


def model_evidence() -> dict:
    evidence = week12_evidence()
    if not evidence:
        raise HTTPException(status_code=503, detail={"code": "artifact_missing", "message": "Week 12 execution evidence is missing.", "details": {"artifact": "week12_execution_evidence"}})
    fusion = evidence.get("fusion_v1") or {}
    retrieval = evidence.get("retrieval_pilot") or {}
    split_data = fusion.get("splits") or {}
    coverage = fusion.get("empirical_coverage_percent") or {}
    splits = [
        SplitMetric(
            split=split,
            baseline_roc_auc=_float((split_data.get(split) or {}).get("baseline_roc_auc")),
            fusion_roc_auc=_float((split_data.get(split) or {}).get("fusion_roc_auc")),
            empirical_coverage_percent=_float(coverage.get(split)),
        )
        for split in SPLITS
    ]
    pilot = None
    if retrieval:
        annotations = retrieval.get("human_annotations") or {}
        pilot = RetrievalPilotSummary(
            candidate_count=_int_or_zero(retrieval.get("candidate_count")),
            budget_cap_per_candidate=_int_or_zero(retrieval.get("budget_cap_per_candidate")),
            strategy_exposures=_int_or_zero(retrieval.get("strategy_exposures")),
            unique_candidate_publication_pairs=_int_or_zero(retrieval.get("unique_candidate_publication_pairs")),
            support=_int_or_zero(annotations.get("SUPPORT")),
            contradict=_int_or_zero(annotations.get("CONTRADICT")),
            unknown=_int_or_zero(annotations.get("UNKNOWN")),
            adaptive_benefit_claim_supported=bool(retrieval.get("adaptive_benefit_claim_supported")),
        )
    return {
        "reporting_week": _text(evidence.get("reporting_week")) or "Week 12",
        "reporting_date": _text(evidence.get("reporting_date")) or None,
        "splits": splits,
        "fusion": _strip_paths(fusion),
        "retrieval": pilot,
        "baseline_splits": list(SPLITS),
        "notes": [
            "Locally retrained metrics do not claim parity with the original research checkpoint.",
            "Temporal ROC-AUC differs from the recorded original checkpoint: 5k pilot 0.6465 vs recorded 0.7084; the full-dataset temporal run reached 0.8030.",
            "No external validation or clinical claim is made.",
        ],
    }


def _fusion_module():
    try:
        from src.model import fusion_v1 as fv
    except Exception as exc:
        raise HTTPException(status_code=503, detail={"code": "dependency_missing", "message": "Fusion scoring dependencies are unavailable in this environment.", "details": {"error": str(exc)}}) from exc
    return fv


def _fusion_variant(variant: str) -> str:
    variant_norm = str(variant or "reproduction").strip().lower()
    if variant_norm not in VALID_FUSION_VARIANTS:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "validation_error",
                "message": f"Unsupported fusion variant: {variant}",
            },
        )
    return variant_norm


def _fusion_artifact_dir(fv, variant: str):
    variant_norm = _fusion_variant(variant)
    if variant_norm == "full":
        return fv.FULL_ARTIFACT_DIR
    if variant_norm == "walkforward":
        return fv.WALKFORWARD_ARTIFACT_DIR
    return fv.ARTIFACT_DIR


def fusion_status(variant: str = "reproduction") -> dict:
    fv = _fusion_module()
    variant_norm = _fusion_variant(variant)
    artifact_dir = _fusion_artifact_dir(fv, variant_norm)
    status = fv.artifact_status(artifact_dir)
    manifest = status.manifest or {}
    if variant_norm == "full":
        notes = [
            "Full-dataset Fusion V1 model trained on all valid Network 1 pairs (not the original research checkpoint).",
            "Temporal conformal coverage reflects pre-2020 vs. post-2020 distribution shift.",
        ]
    elif variant_norm == "walkforward":
        notes = [
            "Walk-forward Fusion V1 keeps the tuned heads fixed and updates temporal calibration from prior-year labels.",
            "Scoring without an explicit year uses the latest saved temporal calibration year.",
        ]
    else:
        notes = [
            "Fusion V1 is a local reproduction trained on a row-capped pilot sample.",
            "Unavailable status is expected when reproduction artifacts are missing.",
        ]
    return {
        "available": status.available,
        "variant": variant_norm,
        "missing": list(status.missing),
        "model_id": manifest.get("model_id"),
        "artifact_version": manifest.get("artifact_version"),
        "created_utc": manifest.get("created_utc"),
        "description": manifest.get("description"),
        "not_the_original_week12_checkpoint": manifest.get("not_the_original_week12_checkpoint"),
        "alpha": manifest.get("alpha"),
        "sample_caps": manifest.get("sample_caps") or {},
        "encoders": _strip_paths(manifest.get("encoders") or {}),
        "splits": list(manifest.get("splits", {}).keys()) if manifest.get("splits") else list(SPLITS),
        "splits_summary": _strip_paths(manifest.get("splits") or {}),
        "notes": notes,
    }


def fusion_metrics(split: str, variant: str = "reproduction") -> dict:
    fv = _fusion_module()
    variant_norm = _fusion_variant(variant)
    split_norm = str(split).strip().lower()
    if split_norm not in SPLITS:
        raise HTTPException(status_code=422, detail={"code": "validation_error", "message": f"Unsupported split: {split}"})
    artifact_dir = _fusion_artifact_dir(fv, variant_norm)
    status = fv.artifact_status(artifact_dir)
    if not status.available:
        raise HTTPException(status_code=503, detail={"code": "artifact_missing", "message": f"Fusion V1 ({variant_norm}) artifacts are unavailable.", "details": {"missing": list(status.missing)}})
    try:
        metrics = fv.load_metrics(split_norm, artifact_dir=artifact_dir)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail={"code": "artifact_missing", "message": f"Fusion metrics for split {split_norm!r} ({variant_norm}) are unavailable.", "details": {"split": split_norm, "variant": variant_norm}}) from exc
    return {"split": split_norm, "metrics": _strip_paths(metrics)}


@lru_cache(maxsize=4)
def _cached_scorer(split: str):
    fv = _fusion_module()
    status = fv.artifact_status()
    if not status.available:
        raise HTTPException(status_code=503, detail={"code": "artifact_missing", "message": "Fusion V1 reproduction artifacts are unavailable.", "details": {"missing": list(status.missing)}})
    try:
        return fv.FusionV1Scorer(split)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail={"code": "artifact_missing", "message": "Fusion V1 scorer artifacts are unavailable.", "details": {"split": split}}) from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail={"code": "model_unavailable", "message": "Fusion V1 scorer could not be loaded.", "details": {"split": split, "error": str(exc)}}) from exc


@lru_cache(maxsize=4)
def _cached_walkforward_scorer(split: str):
    fv = _fusion_module()
    status = fv.artifact_status(fv.WALKFORWARD_ARTIFACT_DIR)
    if not status.available:
        raise FileNotFoundError(
            "Fusion V1 walk-forward artifacts are incomplete: "
            + ", ".join(status.missing)
        )
    try:
        return fv.FusionV1Scorer(split, artifact_dir=fv.WALKFORWARD_ARTIFACT_DIR)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail={"code": "artifact_missing", "message": "Fusion V1 walk-forward scorer artifacts are unavailable.", "details": {"split": split}}) from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail={"code": "model_unavailable", "message": "Fusion V1 walk-forward scorer could not be loaded.", "details": {"split": split, "error": str(exc)}}) from exc


@lru_cache(maxsize=4)
def _cached_full_scorer(split: str):
    fv = _fusion_module()
    status = fv.artifact_status(fv.FULL_ARTIFACT_DIR)
    if not status.available:
        raise HTTPException(status_code=503, detail={"code": "artifact_missing", "message": "Fusion V1 full-dataset artifacts are unavailable.", "details": {"missing": list(status.missing)}})
    try:
        return fv.FusionV1Scorer(split, artifact_dir=fv.FULL_ARTIFACT_DIR)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail={"code": "artifact_missing", "message": "Fusion V1 full-dataset scorer artifacts are unavailable.", "details": {"split": split}}) from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail={"code": "model_unavailable", "message": "Fusion V1 full-dataset scorer could not be loaded.", "details": {"split": split, "error": str(exc)}}) from exc


def fusion_score(
    split: str,
    smiles: str,
    sequence: str,
    candidate_id: str | None = None,
    pair_label: str | None = None,
    variant: str = "reproduction",
    year: int | None = None,
) -> dict:
    variant_norm = _fusion_variant(variant)
    split_norm = str(split).strip().lower()
    if split_norm not in SPLITS:
        raise HTTPException(status_code=422, detail={"code": "validation_error", "message": f"Unsupported split: {split}"})
    if variant_norm == "full":
        scorer = _cached_full_scorer(split_norm)
    elif variant_norm == "walkforward":
        scorer = _cached_walkforward_scorer(split_norm)
    else:
        scorer = _cached_scorer(split_norm)
    try:
        result = scorer.score(smiles, sequence, year=year)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail={"code": "validation_error", "message": str(exc)}) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail={"code": "scoring_failed", "message": "Fusion scoring failed.", "details": {"error": str(exc)}}) from exc
    result["variant"] = variant_norm
    result["candidate_id"] = candidate_id
    result["pair_label"] = pair_label
    notes = [
        (
            "Full-dataset local Fusion V1 score; not the missing original research checkpoint."
            if variant_norm == "full"
            else "Walk-forward calibrated local Fusion V1 score; not the missing original research checkpoint."
            if variant_norm == "walkforward"
            else "Local reproduction score; not the missing original research checkpoint."
        ),
        "This is a prioritisation signal, not evidence of activity, efficacy, safety, or causality.",
    ]
    if variant_norm == "walkforward":
        notes.append(f"Temporal calibration year: {result.get('calibration_year')}.")
    result["notes"] = notes
    return _strip_paths(result)


def _candidate_lookup() -> dict[str, dict]:
    frame = candidates_frame()
    if frame.empty:
        return {}
    out = {}
    for row in frame.itertuples(index=False):
        out[_text(row.candidate_id)] = {k: getattr(row, k) for k in frame.columns}
    return out


def fusion_score_candidate(
    split: str,
    candidate_id: str,
    variant: str = "reproduction",
    year: int | None = None,
) -> dict:
    lookup = _candidate_lookup()
    item = lookup.get(candidate_id)
    if not item:
        raise HTTPException(status_code=404, detail={"code": "candidate_not_found", "message": f"No candidate with id {candidate_id!r} was found.", "details": {"candidate_id": candidate_id}})
    pik = _text(item.get("pik"))
    accession = _text(item.get("uniprot_accession"))
    smiles = data_access.load_compound_smiles(pik) if pik else None
    sequence = data_access.load_protein_sequence(accession) if accession else None
    if not smiles or not sequence:
        raise HTTPException(
            status_code=503,
            detail={
                "code": "candidate_inputs_missing",
                "message": "SMILES/protein sequence for this candidate are not available in local artifacts; scoring is unavailable.",
                "details": {"candidate_id": candidate_id, "has_smiles": bool(smiles), "has_sequence": bool(sequence)},
            },
        )
    label = f"{_text(item.get('drug_name')) or pik} / {_text(item.get('gene_symbol')) or accession}"
    return fusion_score(
        split,
        smiles,
        sequence,
        candidate_id=candidate_id,
        pair_label=label,
        variant=variant,
        year=year,
    )
