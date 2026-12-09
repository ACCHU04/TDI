"""Cheap pre-2020 temporal-cold baseline with ECFP4 and target Tanimoto.

Protocol:
- Train on temporal-split training pairs with year < 2019.
- Validate on the clean 2019 temporal validation pairs saved by the confirm run.
- Report both all-2019 and compound-cold-2019 subsets.
- Never read or score 2020+ test pairs.
- Target-conditioned similarity uses only pre-2019 training labels.

The script intentionally does not modify any primary artifact.

Run from the repository root:
    .\\.venv\\Scripts\\python.exe -m scripts.analysis.temporal_cold_baseline
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from rdkit import Chem, RDLogger
from rdkit.Chem import rdFingerprintGenerator
from scipy import sparse
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    brier_score_loss,
    roc_auc_score,
)
from sklearn.preprocessing import StandardScaler

from src import config
from src.model import train_fusion_v1_reproduction as tfv

DEFAULT_NETWORK = config.PROCESSED / "network1_v1.parquet"
DEFAULT_COMPOUNDS = config.INTERIM / "compounds_standardized.parquet"
DEFAULT_CONFIRM_PREDICTIONS = (
    config.ROOT
    / "outputs"
    / "fusion_v1_tuning"
    / "runs"
    / "confirm"
    / "temporal"
    / "confirm_h512_d0.2_lr0.001_wd0.0001_seed1"
    / "predictions.npz"
)
DEFAULT_REPORT_JSON = config.REPORTS / "analysis" / "temporal_cold_baseline.json"
DEFAULT_REPORT_MD = config.REPORTS / "analysis" / "temporal_cold_baseline.md"


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _metrics(labels: np.ndarray, scores: np.ndarray) -> dict:
    labels = labels.astype(int)
    scores = scores.astype(float)
    predicted = (scores >= 0.5).astype(int)
    prevalence = float(labels.mean())
    accuracy = float((predicted == labels).mean())
    floor = max(prevalence, 1.0 - prevalence)
    return {
        "n": int(len(labels)),
        "prevalence": prevalence,
        "accuracy": accuracy,
        "majority_floor": floor,
        "accuracy_lift_over_floor": accuracy - floor,
        "balanced_accuracy": float(balanced_accuracy_score(labels, predicted)),
        "roc_auc": float(roc_auc_score(labels, scores)),
        "brier_score": float(brier_score_loss(labels, np.clip(scores, 0.0, 1.0))),
        "mean_score": float(scores.mean()),
    }


def _rank01(values: np.ndarray) -> np.ndarray:
    order = np.argsort(np.argsort(values))
    return order / max(len(values) - 1, 1)


def _fingerprints(
    smiles_by_pik: dict[str, str], piks: list[str], fp_size: int
) -> tuple[sparse.csr_matrix, np.ndarray]:
    RDLogger.DisableLog("rdApp.*")
    generator = rdFingerprintGenerator.GetMorganGenerator(radius=2, fpSize=fp_size)
    indptr = [0]
    indices: list[np.ndarray] = []
    data: list[np.ndarray] = []
    valid = np.zeros(len(piks), dtype=bool)
    for i, pik in enumerate(piks):
        smiles = smiles_by_pik.get(pik)
        mol = Chem.MolFromSmiles(smiles) if isinstance(smiles, str) else None
        if mol is None:
            indptr.append(indptr[-1])
            continue
        fp = generator.GetFingerprint(mol)
        bits = np.fromiter(fp.GetOnBits(), dtype=np.int32)
        if bits.size == 0:
            indptr.append(indptr[-1])
            continue
        indices.append(bits)
        data.append(np.ones(bits.size, dtype=np.int8))
        indptr.append(indptr[-1] + bits.size)
        valid[i] = True
    if indices:
        index_array = np.concatenate(indices)
        data_array = np.concatenate(data)
    else:
        index_array = np.empty(0, dtype=np.int32)
        data_array = np.empty(0, dtype=np.int8)
    matrix = sparse.csr_matrix(
        (data_array, index_array, np.asarray(indptr, dtype=np.int64)),
        shape=(len(piks), fp_size),
    )
    return matrix, valid


def _target_counts(train: pd.DataFrame) -> dict[str, dict]:
    counts: dict[str, dict] = {}
    for accession, group in train.groupby("accession", sort=False):
        active = int((group["label_int"] == 1).sum())
        total = int(len(group))
        counts[str(accession)] = {
            "active": active,
            "inactive": total - active,
            "total": total,
        }
    return counts


def _target_context(
    frame: pd.DataFrame,
    counts: dict[str, dict],
    training: bool,
) -> np.ndarray:
    rows = []
    for accession, label in zip(frame["accession"], frame["label_int"]):
        stat = counts.get(str(accession), {"active": 0, "inactive": 0, "total": 0})
        active = stat["active"]
        inactive = stat["inactive"]
        total = stat["total"]
        if training:
            active -= int(label == 1)
            inactive -= int(label == 0)
            total -= 1
        prior = (active + 1.0) / (total + 2.0)
        rows.append(
            [
                prior,
                np.log1p(max(active, 0)),
                np.log1p(max(inactive, 0)),
                np.log1p(max(total, 0)),
            ]
        )
    return np.asarray(rows, dtype=np.float32)


def _target_tanimoto_rule(
    fp_matrix: sparse.csr_matrix,
    train_codes: np.ndarray,
    train_labels: np.ndarray,
    train_accessions: np.ndarray,
    val_codes: np.ndarray,
    val_accessions: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    max_active = np.zeros(len(val_codes), dtype=np.float32)
    max_inactive = np.zeros(len(val_codes), dtype=np.float32)
    train_by_target: dict[str, dict[int, list[int]]] = {}
    for code, label, accession in zip(train_codes, train_labels, train_accessions):
        entry = train_by_target.setdefault(str(accession), {0: [], 1: []})
        entry[int(label)].append(int(code))
    for target, groups in train_by_target.items():
        for label, codes in groups.items():
            groups[label] = list(dict.fromkeys(codes))

    val_frame = pd.DataFrame(
        {"code": val_codes, "accession": val_accessions, "row": np.arange(len(val_codes))}
    )
    for accession, group in val_frame.groupby("accession", sort=False):
        entry = train_by_target.get(str(accession))
        if not entry:
            continue
        val_codes_t = group["code"].to_numpy(dtype=np.int64)
        val_rows = group["row"].to_numpy(dtype=np.int64)
        val_unique, inverse = np.unique(val_codes_t, return_inverse=True)
        fingerprints = fp_matrix[val_unique]
        val_pop = np.asarray(fingerprints.sum(axis=1)).ravel()
        for label, max_out in ((1, max_active), (0, max_inactive)):
            ref_codes = np.asarray(entry[label], dtype=np.int64)
            if ref_codes.size == 0:
                continue
            ref_codes = np.setdiff1d(ref_codes, val_unique, assume_unique=False)
            if ref_codes.size == 0:
                continue
            ref = fp_matrix[ref_codes]
            ref_pop = np.asarray(ref.sum(axis=1)).ravel()
            intersection = (ref @ fingerprints.T).toarray()
            denominator = ref_pop[:, None] + val_pop[None, :] - intersection
            similarity = np.divide(
                intersection,
                denominator,
                out=np.zeros_like(intersection, dtype=np.float32),
                where=denominator > 0,
            )
            max_unique = similarity.max(axis=0)
            max_out[val_rows] = max_unique[inverse]
    return max_active, max_inactive, max_active - max_inactive


def build_report(
    network_path: Path,
    compounds_path: Path,
    confirm_predictions_path: Path,
    fp_size: int,
) -> dict:
    network = pd.read_parquet(
        network_path,
        columns=["pik", "accession", "label", "year", "split_temporal"],
    )
    temporal = network[network["split_temporal"].notna() & network["year"].notna()].copy()
    temporal["year"] = temporal["year"].astype(int)
    temporal["label_int"] = (temporal["label"] == "ACTIVE").astype(int)
    train = temporal[
        (temporal["split_temporal"] == "train") & (temporal["year"] < 2019)
    ].reset_index(drop=True)

    predictions = np.load(confirm_predictions_path, allow_pickle=True)
    validation = pd.DataFrame(
        {
            "pik": predictions["pik"].astype(str),
            "accession": predictions["accession"].astype(str),
            "label_int": predictions["labels"].astype(int),
            "frozen_score": predictions["probabilities"][:, 1].astype(float),
        }
    )

    compounds = pd.read_parquet(
        compounds_path, columns=["parent_inchikey", "parent_smiles"]
    )
    smiles_by_pik = dict(zip(compounds["parent_inchikey"], compounds["parent_smiles"]))
    all_piks = list(dict.fromkeys([*train["pik"].astype(str), *validation["pik"]]))
    pik_to_code = {pik: i for i, pik in enumerate(all_piks)}
    fp_matrix, valid = _fingerprints(smiles_by_pik, all_piks, fp_size)
    valid_piks = {all_piks[i] for i in np.flatnonzero(valid)}
    dropped_train = int((~train["pik"].isin(valid_piks)).sum())
    dropped_validation = int((~validation["pik"].isin(valid_piks)).sum())
    if dropped_train:
        train = train[train["pik"].isin(valid_piks)].reset_index(drop=True)
    if dropped_validation:
        validation = validation[validation["pik"].isin(valid_piks)].reset_index(
            drop=True
        )

    train_codes = train["pik"].map(pik_to_code).to_numpy(dtype=np.int64)
    val_codes = validation["pik"].map(pik_to_code).to_numpy(dtype=np.int64)
    x_train_ecfp = fp_matrix[train_codes]
    x_val_ecfp = fp_matrix[val_codes]

    counts = _target_counts(train)
    train_context = _target_context(train, counts, training=True)
    val_context = _target_context(validation, counts, training=False)
    scaler = StandardScaler().fit(train_context)
    train_context_scaled = scaler.transform(train_context).astype(np.float32)
    val_context_scaled = scaler.transform(val_context).astype(np.float32)

    x_train_context = sparse.hstack(
        [x_train_ecfp, sparse.csr_matrix(train_context_scaled)], format="csr"
    )
    x_val_context = sparse.hstack(
        [x_val_ecfp, sparse.csr_matrix(val_context_scaled)], format="csr"
    )

    max_active, max_inactive, rule = _target_tanimoto_rule(
        fp_matrix,
        train_codes,
        train["label_int"].to_numpy(),
        train["accession"].astype(str).to_numpy(),
        val_codes,
        validation["accession"].to_numpy(),
    )

    train_piks = set(train["pik"].astype(str))
    cold = ~validation["pik"].isin(train_piks).to_numpy()

    model_specs = {
        "ecfp_logreg": (x_train_ecfp, x_val_ecfp),
        "ecfp_target_context_logreg": (x_train_context, x_val_context),
    }
    scores: dict[str, np.ndarray] = {}
    for name, (x_train, x_val) in model_specs.items():
        model = LogisticRegression(
            solver="liblinear",
            max_iter=200,
            random_state=42,
            class_weight=None,
        )
        model.fit(x_train, train["label_int"].to_numpy())
        scores[name] = model.predict_proba(x_val)[:, 1]

    scores["target_tanimoto_rule"] = rule
    scores["target_tanimoto_rule_prob"] = (np.clip(rule, -1.0, 1.0) + 1.0) / 2.0
    scores["ecfp_plus_rule_rank"] = 0.5 * _rank01(scores["ecfp_logreg"]) + 0.5 * _rank01(
        rule
    )
    scores["target_context_plus_rule_rank"] = 0.5 * _rank01(
        scores["ecfp_target_context_logreg"]
    ) + 0.5 * _rank01(rule)
    scores["frozen_transformer"] = validation["frozen_score"].to_numpy()

    results = {}
    for name, score in scores.items():
        results[name] = {
            "all_2019": _metrics(validation["label_int"].to_numpy(), score),
            "compound_cold_2019": _metrics(
                validation.loc[cold, "label_int"].to_numpy(), score[cold]
            ),
        }

    return {
        "generated_utc": _utc_now(),
        "protocol": {
            "train": "temporal split_temporal=train and year<2019",
            "validation": "clean 2019 confirm-run predictions",
            "test_2020_plus_used": False,
            "compound_cold_definition": "validation pik not present in pre-2019 train",
            "target_conditioned_similarity": "max ECFP4 Tanimoto to same-target train actives/inactives",
            "fingerprint_bits": fp_size,
            "train_rows": int(len(train)),
            "validation_rows": int(len(validation)),
            "dropped_train_rows_invalid_smiles": dropped_train,
            "dropped_validation_rows_invalid_smiles": dropped_validation,
            "compound_cold_rows": int(cold.sum()),
            "validation_prevalence": float(validation["label_int"].mean()),
            "compound_cold_prevalence": float(validation.loc[cold, "label_int"].mean()),
            "confirm_predictions": str(confirm_predictions_path),
        },
        "models": {
            name: {
                "all_2019": result["all_2019"],
                "compound_cold_2019": result["compound_cold_2019"],
            }
            for name, result in results.items()
        },
        "rule_feature_summary": {
            "mean_max_active": float(max_active.mean()),
            "mean_max_inactive": float(max_inactive.mean()),
            "mean_rule": float(rule.mean()),
            "n_with_active_support": int((max_active > 0).sum()),
            "n_with_inactive_support": int((max_inactive > 0).sum()),
        },
        "ranking_only_models": [
            "target_tanimoto_rule",
            "ecfp_plus_rule_rank",
            "target_context_plus_rule_rank",
        ],
        "notes": [
            "No transformer embeddings are used by the ECFP or rule baselines.",
            "The target Tanimoto rule uses pre-2019 training labels only.",
            "No 2020+ test rows are loaded or scored.",
            "The compound-cold split is the deployment-shaped subset.",
            "Ranking-only rows are not calibrated probabilities; ignore their 0.5-threshold accuracy.",
        ],
    }


def _markdown(report: dict) -> str:
    protocol = report["protocol"]
    ranking_only = set(report.get("ranking_only_models", []))
    lines = [
        "# Temporal-Cold Cheap Baseline",
        "",
        f"Generated: `{report['generated_utc']}`",
        "",
        "> Pre-2019 train, 2019 validation. No 2020+ test rows. No primary artifact changed.",
        "",
        "## Protocol",
        "",
        f"- Train rows: `{protocol['train_rows']:,}` (temporal train, year < 2019).",
        f"- Validation rows: `{protocol['validation_rows']:,}` (2019).",
        f"- Compound-cold rows: `{protocol['compound_cold_rows']:,}`.",
        f"- Validation prevalence: `{protocol['validation_prevalence']:.4f}`; compound-cold prevalence: `{protocol['compound_cold_prevalence']:.4f}`.",
        f"- ECFP bits: `{protocol['fingerprint_bits']:,}`.",
        f"- Invalid-SMILES rows dropped: train `{protocol['dropped_train_rows_invalid_smiles']:,}`, validation `{protocol['dropped_validation_rows_invalid_smiles']:,}`.",
        "",
        "## Probability/classification results",
        "",
        "| Model | All AUC | All acc | All floor | All lift | Cold AUC | Cold acc | Cold floor | Cold lift |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for name, result in report["models"].items():
        if name in ranking_only:
            continue
        all_r = result["all_2019"]
        cold_r = result["compound_cold_2019"]
        lines.append(
            f"| {name} | {all_r['roc_auc']:.4f} | {all_r['accuracy']:.4f} | "
            f"{all_r['majority_floor']:.4f} | {all_r['accuracy_lift_over_floor']:+.4f} | "
            f"{cold_r['roc_auc']:.4f} | {cold_r['accuracy']:.4f} | "
            f"{cold_r['majority_floor']:.4f} | {cold_r['accuracy_lift_over_floor']:+.4f} |"
        )
    lines.extend(
        [
            "",
            "## Ranking-only results",
            "",
            "| Model | All AUC | Cold AUC |",
            "|---|---:|---:|",
        ]
    )
    for name in report.get("ranking_only_models", []):
        result = report["models"][name]
        lines.append(
            f"| {name} | {result['all_2019']['roc_auc']:.4f} | "
            f"{result['compound_cold_2019']['roc_auc']:.4f} |"
        )
    lines.extend(
        [
            "",
            "## Rule feature summary",
            "",
            f"- Mean max active Tanimoto: `{report['rule_feature_summary']['mean_max_active']:.4f}`.",
            f"- Mean max inactive Tanimoto: `{report['rule_feature_summary']['mean_max_inactive']:.4f}`.",
            f"- Mean rule score: `{report['rule_feature_summary']['mean_rule']:.4f}`.",
            "",
            "## Notes",
            "",
        ]
    )
    lines.extend(f"- {note}" for note in report["notes"])
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--network", type=Path, default=DEFAULT_NETWORK)
    parser.add_argument("--compounds", type=Path, default=DEFAULT_COMPOUNDS)
    parser.add_argument(
        "--confirm-predictions", type=Path, default=DEFAULT_CONFIRM_PREDICTIONS
    )
    parser.add_argument("--fingerprint-bits", type=int, default=2048)
    parser.add_argument("--report-json", type=Path, default=DEFAULT_REPORT_JSON)
    parser.add_argument("--report-md", type=Path, default=DEFAULT_REPORT_MD)
    args = parser.parse_args()

    report = build_report(
        args.network,
        args.compounds,
        args.confirm_predictions,
        args.fingerprint_bits,
    )
    args.report_json.parent.mkdir(parents=True, exist_ok=True)
    args.report_json.write_text(
        json.dumps(tfv._jsonable(report), indent=2), encoding="utf-8"
    )
    args.report_md.write_text(_markdown(report), encoding="utf-8")
    print(f"Wrote {args.report_json}")
    print(f"Wrote {args.report_md}")


if __name__ == "__main__":
    main()
