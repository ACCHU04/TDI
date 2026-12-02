from __future__ import annotations

"""Create a fixed, label-blind literature retrieval candidate set."""

import argparse
import hashlib
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd

from src import config
from src.network.router import derive_anchor_thresholds, classify_anchor
from src.retrieval.chembl_drug_names import (
    attach_drug_identity,
    filter_literature_searchable,
    load_drug_identity,
    summarise,
)


PREDICTIONS = PROJECT_ROOT / "reports/model_baseline/baseline_predictions_random_morgan_family.csv"
BRIDGE = PROJECT_ROOT / "outputs/week09_network2/uniprot_opentargets_primary_bridge.csv"
NETWORK2 = PROJECT_ROOT / "data/processed/network2_overall_direct.parquet"
OUTPUT_DIR = PROJECT_ROOT / "data/processed"
AUDIT_DIR = PROJECT_ROOT / "outputs/week10"
VALIDATION_AUDIT = AUDIT_DIR / "network2_validation_audit.json"
OUTPUT_CSV = OUTPUT_DIR / "week10_candidates.csv"
CONFORMAL_STATES = ("ACTIVE_ONLY", "UNCERTAIN", "INACTIVE_ONLY")


def cap_search_terms(frame: pd.DataFrame, max_terms: int) -> pd.DataFrame:
    """Keep the preferred name plus high-priority synonyms; never emit InChIKeys."""
    if max_terms < 1:
        raise ValueError("max_terms must be at least 1.")
    frame = frame.copy()
    frame["search_terms"] = frame["search_terms"].apply(
        lambda terms: list(terms)[:max_terms] if isinstance(terms, (list, tuple)) else []
    )
    frame["drug_name"] = frame["search_terms"].apply(
        lambda terms: terms[0] if terms else ""
    )
    return frame


def per_state_capacity(frame: pd.DataFrame) -> dict[str, int]:
    """Count surviving candidates in each conformal state."""
    if "conformal_state" not in frame.columns:
        raise ValueError("Candidate frame must contain 'conformal_state'.")
    return {
        state: int(frame["conformal_state"].eq(state).sum())
        for state in CONFORMAL_STATES
    }


def assert_per_state_capacity(frame: pd.DataFrame, required: int) -> dict[str, int]:
    """Stop rather than silently draw a short candidate set from any state."""
    counts = per_state_capacity(frame)
    short = {state: count for state, count in counts.items() if count < required}
    if short:
        raise SystemExit(
            "Insufficient literature-searchable candidates after ChEMBL/phase "
            f"filtering: {counts}. Required at least {required} per conformal state; "
            f"short states: {short}. Lower --min-max-phase or --per-state."
        )
    return counts



def select_primary_named_disease_association(network: pd.DataFrame) -> pd.DataFrame:
    """Select the highest overall-direct disease score with a usable disease label.

    Rows with absent disease names remain in the Network 2 table and audit, but
    are not used as named disease anchors for literature-query generation.
    """
    required = {
        "uniprot_accession", "targetId", "diseaseId", "disease_name",
        "associationScore", "evidenceCount", "currentNovelty",
    }
    missing = sorted(required - set(network.columns))
    if missing:
        raise ValueError(f"Network 2 rows missing primary-association fields: {missing}")

    named = network.loc[
        network["disease_name"].notna()
        & network["disease_name"].astype(str).str.strip().ne("")
    ].copy()
    if named.empty:
        return named

    named["associationScore"] = pd.to_numeric(
        named["associationScore"], errors="coerce"
    )
    named["evidenceCount"] = pd.to_numeric(
        named["evidenceCount"], errors="coerce"
    ).fillna(0)
    named = named.loc[named["associationScore"].notna()].copy()
    named = named.sort_values(
        ["uniprot_accession", "associationScore", "evidenceCount"],
        ascending=[True, False, False],
        kind="mergesort",
    )
    return named.drop_duplicates("uniprot_accession", keep="first")


def select_label_blind_predictions(predictions: pd.DataFrame) -> pd.DataFrame:
    """Keep model outputs only and rename the Network 1 UniProt join key."""
    required = {"pik", "accession", "p_active", "conformal_set"}
    missing = sorted(required - set(predictions.columns))
    if missing:
        raise ValueError(f"Baseline predictions missing {missing}")
    return predictions[
        ["pik", "accession", "p_active", "conformal_set"]
    ].rename(columns={"accession": "uniprot_accession"}).copy()


def deduplicate_candidate_pairs(frame: pd.DataFrame) -> pd.DataFrame:
    """Keep one candidate row per compound InChIKey and UniProt accession."""
    required = {"pik", "uniprot_accession"}
    missing = sorted(required - set(frame.columns))
    if missing:
        raise ValueError(f"Candidate rows missing deduplication keys: {missing}")
    return frame.drop_duplicates(["pik", "uniprot_accession"]).copy()


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--per-state", type=int, default=12)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--max-candidates", type=int, default=48)
    parser.add_argument("--chembl-db", type=Path, default=config.CHEMBL_DB)
    parser.add_argument("--min-max-phase", type=int, default=4)
    parser.add_argument("--max-search-terms", type=int, default=4)
    args = parser.parse_args()
    if args.per_state < 1 or args.max_candidates < 1:
        parser.error("per-state and max-candidates must be positive.")
    if args.min_max_phase < 0 or args.min_max_phase > 4:
        parser.error("--min-max-phase must be between 0 and 4.")
    if args.max_search_terms < 1:
        parser.error("--max-search-terms must be positive.")
    return args


def main():
    args = parse_args()
    for path in (PREDICTIONS, BRIDGE, NETWORK2):
        if not path.exists():
            raise SystemExit(f"Required file is missing: {path}")

    if not VALIDATION_AUDIT.exists():
        raise SystemExit(
            "Network 2 validation audit is missing. Run "
            "scripts/week10/validate_network2.py before building candidates."
        )
    validation = json.loads(VALIDATION_AUDIT.read_text(encoding="utf-8"))
    if not validation.get("all_critical_checks_passed", False):
        raise SystemExit(
            "Network 2 validation has not passed. Do not build retrieval candidates."
        )

    predictions = pd.read_csv(PREDICTIONS, dtype={"pik": str, "accession": str})
    # Exclude observed labels and align the key to Network 2.
    predictions = select_label_blind_predictions(predictions)
    predictions["p_active"] = pd.to_numeric(predictions["p_active"], errors="raise")

    bridge = pd.read_csv(BRIDGE, dtype=str)
    bridge = bridge[[
        "uniprot_accession", "ensembl_gene_id", "approved_gene_symbol", "target_biotype"
    ]].drop_duplicates("uniprot_accession")

    network_columns = [
        "uniprot_accession", "targetId", "diseaseId",
        "associationScore", "evidenceCount", "currentNovelty",
        "disease_name", "edge_provenance",
    ]
    network = pd.read_parquet(NETWORK2, columns=network_columns)
    must = {
        "uniprot_accession", "targetId", "diseaseId", "associationScore",
        "disease_name", "edge_provenance",
    }
    if not must.issubset(network.columns):
        raise ValueError(f"Network 2 parquet missing {sorted(must-set(network.columns))}")

    bridge_target_by_accession = bridge.set_index(
        "uniprot_accession"
    )["ensembl_gene_id"].to_dict()
    expected_targets = network["uniprot_accession"].astype(str).map(
        bridge_target_by_accession
    )
    target_mismatches = (
        expected_targets.isna()
        | network["targetId"].astype(str).ne(expected_targets)
    )
    if target_mismatches.any():
        examples = network.loc[
            target_mismatches,
            ["uniprot_accession", "targetId"],
        ].head(5).to_dict(orient="records")
        raise SystemExit(
            "Network 2 target mapping conflicts with the validated bridge. "
            f"Examples: {examples}"
        )

    scores = pd.to_numeric(network["associationScore"], errors="coerce").dropna()
    thresholds = derive_anchor_thresholds(scores)
    top = select_primary_named_disease_association(network)[[
        "uniprot_accession", "targetId", "diseaseId", "disease_name",
        "associationScore", "evidenceCount", "currentNovelty",
    ]]

    merged = predictions.merge(bridge, on="uniprot_accession", how="inner", validate="many_to_one")
    merged = merged.merge(top, on="uniprot_accession", how="left", validate="many_to_one")
    merged["anchor_tier"] = [
        classify_anchor(score, pd.notna(score), thresholds)
        for score in merged["associationScore"]
    ]
    merged["conformal_state"] = merged["conformal_set"].map(
        lambda value: (
            "ACTIVE_ONLY" if str(value).upper() == "ACTIVE"
            else "INACTIVE_ONLY" if str(value).upper() == "INACTIVE"
            else "UNCERTAIN" if set(str(value).upper().split("|")) == {"ACTIVE", "INACTIVE"}
            else "INVALID"
        )
    )
    merged = merged[merged["conformal_state"] != "INVALID"].copy()
    pre_filter_state_counts = per_state_capacity(merged)

    if not args.chembl_db.exists():
        raise SystemExit(
            f"ChEMBL SQLite database not found: {args.chembl_db}. "
            "Set --chembl-db to the extracted ChEMBL 37 database."
        )
    print(f"Resolving ChEMBL identity for {merged['pik'].nunique():,} compounds...")
    identity = load_drug_identity(args.chembl_db, merged["pik"].unique())
    merged = attach_drug_identity(merged, identity)
    merged = cap_search_terms(merged, args.max_search_terms)
    merged = filter_literature_searchable(merged, min_max_phase=args.min_max_phase)
    post_filter_state_counts = assert_per_state_capacity(merged, args.per_state)
    print(f"Literature-searchable candidates by state: {post_filter_state_counts}")

    selected_parts = []
    for state, group in merged.groupby("conformal_state", sort=True):
        sample = group.sample(
            n=min(args.per_state, len(group)),
            random_state=args.seed + len(selected_parts),
        )
        selected_parts.append(sample)

    selected = pd.concat(selected_parts, ignore_index=True) if selected_parts else merged.head(0)
    selected = deduplicate_candidate_pairs(selected)
    assert_per_state_capacity(selected, args.per_state)
    if len(selected) > args.max_candidates:
        selected = selected.sample(n=args.max_candidates, random_state=args.seed)

    literature_summary = summarise(selected)
    selected["candidate_id"] = [
        hashlib.sha256(
            (
                f"{row.pik}|{row.uniprot_accession}|"
                f"{'NO_DISEASE' if pd.isna(row.diseaseId) else row.diseaseId}"
            ).encode()
        ).hexdigest()[:16]
        for row in selected.itertuples(index=False)
    ]

    output_cols = [
        "candidate_id", "pik", "drug_name", "drug_name_source", "search_terms",
        "chembl_id", "max_phase", "name_match",
        "uniprot_accession", "ensembl_gene_id", "approved_gene_symbol", "target_biotype",
        "diseaseId", "disease_name", "associationScore", "evidenceCount",
        "currentNovelty", "anchor_tier", "p_active", "conformal_set",
        "conformal_state",
    ]
    selected = selected[output_cols].rename(columns={
        "ensembl_gene_id": "target_id",
        "approved_gene_symbol": "gene_symbol",
        "diseaseId": "disease_id",
        "disease_name": "disease_name",
        "associationScore": "anchor_score",
    })
    selected["search_terms"] = selected["search_terms"].apply(
        lambda terms: json.dumps(list(terms), ensure_ascii=False)
    )
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    AUDIT_DIR.mkdir(parents=True, exist_ok=True)
    selected.to_csv(OUTPUT_CSV, index=False)

    audit = {
        "candidate_count": len(selected),
        "candidate_state_counts": selected["conformal_state"].value_counts().to_dict(),
        "pre_filter_state_counts": pre_filter_state_counts,
        "post_filter_state_counts": post_filter_state_counts,
        "anchor_tier_counts": selected["anchor_tier"].value_counts().to_dict(),
        "anchor_thresholds": thresholds,
        "candidate_selection_seed": args.seed,
        "per_state_requested": args.per_state,
        "max_candidates": args.max_candidates,
        "baseline_source": str(PREDICTIONS),
        "network2_source": str(NETWORK2),
        "chembl_db": str(args.chembl_db),
        "min_max_phase_filter": args.min_max_phase,
        "max_search_terms": args.max_search_terms,
        "label_blind_selection": True,
        "true_label_column_used": False,
        "drug_name_source_counts": selected["drug_name_source"].value_counts().to_dict(),
        "literature_searchable_summary": literature_summary,
        "output": str(OUTPUT_CSV),
        "interpretation": (
            "A fixed, seed-controlled candidate set drawn from the random-split test predictions. "
            "The observed DTI label is excluded before candidate selection. Compound identity and "
            "literature-searchable names come from ChEMBL; compounds below the phase threshold are "
            "removed before sampling. One top overall-direct disease association is selected per "
            "protein for this prototype."
        ),
    }
    (AUDIT_DIR / "candidate_build_audit.json").write_text(json.dumps(audit, indent=2), encoding="utf-8")
    print(json.dumps(audit, indent=2))


if __name__ == "__main__":
    main()
