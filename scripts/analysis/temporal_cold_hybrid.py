"""Trained no-transformer temporal-cold hybrid with target-conditioned Tanimoto.

Protocol:
- Train on temporal-split training pairs with year < 2019.
- Validate on the clean 2019 temporal validation pairs saved by the confirm run.
- The rule feature for a training row is generated out-of-fold, never from that
  row's own fold, so the hybrid cannot memorise its own label through the rule.
- The validation rule feature uses all pre-2019 training labels.
- Report both all-2019 and compound-cold-2019 subsets; compound-cold is the
  deployment-shaped result.
- Never read or score 2020+ test pairs.
- No transformer embeddings are used.

The script intentionally does not modify any primary artifact.

Run from the repository root:
    .\\.venv\\Scripts\\python.exe -m scripts.analysis.temporal_cold_hybrid
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold
from sklearn.preprocessing import StandardScaler

from scripts.analysis import temporal_cold_baseline as base
from src import config
from src.model import train_fusion_v1_reproduction as tfv

DEFAULT_NETWORK = config.PROCESSED / "network1_v1.parquet"
DEFAULT_COMPOUNDS = config.INTERIM / "compounds_standardized.parquet"
DEFAULT_CONFIRM_PREDICTIONS = base.DEFAULT_CONFIRM_PREDICTIONS
DEFAULT_REPORT_JSON = config.REPORTS / "analysis" / "temporal_cold_hybrid.json"
DEFAULT_REPORT_MD = config.REPORTS / "analysis" / "temporal_cold_hybrid.md"


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _oof_rule_features(
    fp_matrix: sparse.csr_matrix,
    train_codes: np.ndarray,
    train_labels: np.ndarray,
    train_accessions: np.ndarray,
    train_piks: np.ndarray,
    n_splits: int,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    max_active = np.zeros(len(train_codes), dtype=np.float32)
    max_inactive = np.zeros(len(train_codes), dtype=np.float32)
    rule = np.zeros(len(train_codes), dtype=np.float32)
    splitter = GroupKFold(n_splits=n_splits)
    for fold, (ref_idx, fit_idx) in enumerate(
        splitter.split(train_codes, groups=train_piks), start=1
    ):
        print(
            f"OOF fold {fold}/{n_splits}: reference={len(ref_idx):,} fit={len(fit_idx):,}",
            flush=True,
        )
        ma, mi, r = base._target_tanimoto_rule(
            fp_matrix,
            train_codes[ref_idx],
            train_labels[ref_idx],
            train_accessions[ref_idx],
            train_codes[fit_idx],
            train_accessions[fit_idx],
        )
        max_active[fit_idx] = ma
        max_inactive[fit_idx] = mi
        rule[fit_idx] = r
    return max_active, max_inactive, rule


def _fit_logreg(
    name: str,
    x_train: sparse.csr_matrix,
    y_train: np.ndarray,
    x_val: sparse.csr_matrix,
) -> np.ndarray:
    print(f"Fitting {name} ({x_train.shape[0]:,} x {x_train.shape[1]:,})", flush=True)
    model = LogisticRegression(
        solver="liblinear",
        max_iter=200,
        random_state=42,
        class_weight=None,
    )
    model.fit(x_train, y_train)
    return model.predict_proba(x_val)[:, 1]


def build_report(
    network_path: Path,
    compounds_path: Path,
    confirm_predictions_path: Path,
    fp_size: int,
    n_splits: int,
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
    fp_matrix, valid = base._fingerprints(smiles_by_pik, all_piks, fp_size)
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
    y_train = train["label_int"].to_numpy(dtype=int)

    x_train_ecfp = fp_matrix[train_codes]
    x_val_ecfp = fp_matrix[val_codes]

    counts = base._target_counts(train)
    train_context = base._target_context(train, counts, training=True)
    val_context = base._target_context(validation, counts, training=False)
    context_scaler = StandardScaler().fit(train_context)
    x_train_context = sparse.csr_matrix(
        context_scaler.transform(train_context).astype(np.float32)
    )
    x_val_context = sparse.csr_matrix(
        context_scaler.transform(val_context).astype(np.float32)
    )

    print("Generating out-of-fold rule features", flush=True)
    ma_train, mi_train, rule_train = _oof_rule_features(
        fp_matrix,
        train_codes,
        y_train,
        train["accession"].astype(str).to_numpy(),
        train["pik"].astype(str).to_numpy(),
        n_splits,
    )
    rule_train_raw = np.column_stack([ma_train, mi_train, rule_train])
    rule_scaler = StandardScaler().fit(rule_train_raw)
    x_train_rule = sparse.csr_matrix(
        rule_scaler.transform(rule_train_raw).astype(np.float32)
    )

    print("Generating validation rule features", flush=True)
    ma_val, mi_val, rule_val = base._target_tanimoto_rule(
        fp_matrix,
        train_codes,
        y_train,
        train["accession"].astype(str).to_numpy(),
        val_codes,
        validation["accession"].astype(str).to_numpy(),
    )
    rule_val_raw = np.column_stack([ma_val, mi_val, rule_val])
    x_val_rule = sparse.csr_matrix(
        rule_scaler.transform(rule_val_raw).astype(np.float32)
    )

    train_piks = set(train["pik"].astype(str))
    cold = ~validation["pik"].isin(train_piks).to_numpy()
    y_val = validation["label_int"].to_numpy(dtype=int)

    matrices = {
        "ecfp_logreg": (x_train_ecfp, x_val_ecfp),
        "ecfp_context_logreg": (
            sparse.hstack([x_train_ecfp, x_train_context], format="csr"),
            sparse.hstack([x_val_ecfp, x_val_context], format="csr"),
        ),
        "ecfp_rule_logreg": (
            sparse.hstack([x_train_ecfp, x_train_rule], format="csr"),
            sparse.hstack([x_val_ecfp, x_val_rule], format="csr"),
        ),
        "hybrid_logreg": (
            sparse.hstack(
                [x_train_ecfp, x_train_context, x_train_rule], format="csr"
            ),
            sparse.hstack([x_val_ecfp, x_val_context, x_val_rule], format="csr"),
        ),
    }
    scores = {
        name: _fit_logreg(name, x_train, y_train, x_val)
        for name, (x_train, x_val) in matrices.items()
    }
    scores["target_tanimoto_rule"] = rule_val
    scores["target_tanimoto_rule_prob"] = (np.clip(rule_val, -1.0, 1.0) + 1.0) / 2.0
    scores["frozen_transformer"] = validation["frozen_score"].to_numpy()

    results = {
        name: {
            "all_2019": base._metrics(y_val, score),
            "compound_cold_2019": base._metrics(y_val[cold], score[cold]),
        }
        for name, score in scores.items()
    }

    return {
        "generated_utc": _utc_now(),
        "protocol": {
            "train": "temporal split_temporal=train and year<2019",
            "validation": "clean 2019 confirm-run predictions",
            "test_2020_plus_used": False,
            "compound_cold_definition": "validation pik not present in pre-2019 train",
            "target_conditioned_similarity": "max ECFP4 Tanimoto to same-target train actives/inactives",
            "rule_training_features": f"{n_splits}-fold GroupKFold by pik; reference is other folds only",
            "rule_validation_features": "all pre-2019 training labels",
            "same_compound_excluded_from_rule_reference": True,
            "fingerprint_bits": fp_size,
            "train_rows": int(len(train)),
            "validation_rows": int(len(validation)),
            "dropped_train_rows_invalid_smiles": dropped_train,
            "dropped_validation_rows_invalid_smiles": dropped_validation,
            "compound_cold_rows": int(cold.sum()),
            "validation_prevalence": float(y_val.mean()),
            "compound_cold_prevalence": float(y_val[cold].mean()),
            "confirm_predictions": str(confirm_predictions_path),
        },
        "models": results,
        "ranking_only_models": ["target_tanimoto_rule"],
        "rule_feature_summary": {
            "train_oof_mean_max_active": float(ma_train.mean()),
            "train_oof_mean_max_inactive": float(mi_train.mean()),
            "train_oof_mean_rule": float(rule_train.mean()),
            "validation_mean_max_active": float(ma_val.mean()),
            "validation_mean_max_inactive": float(mi_val.mean()),
            "validation_mean_rule": float(rule_val.mean()),
        },
        "notes": [
            "No transformer embeddings are used by the hybrid.",
            "The target Tanimoto rule uses pre-2019 training labels only.",
            "Training rule features are out-of-fold by compound; validation uses all pre-2019 labels.",
            "No 2020+ test rows are loaded or scored.",
            "The compound-cold split is the deployment-shaped subset.",
            "target_tanimoto_rule is a ranking score; ignore its 0.5-threshold accuracy.",
        ],
    }


def _markdown(report: dict) -> str:
    protocol = report["protocol"]
    ranking_only = set(report.get("ranking_only_models", []))
    lines = [
        "# Temporal-Cold Trained Hybrid",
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
        f"- Rule training features: `{protocol['rule_training_features']}`.",
        f"- Rule validation features: `{protocol['rule_validation_features']}`.",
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
            f"- OOF train mean max active Tanimoto: `{report['rule_feature_summary']['train_oof_mean_max_active']:.4f}`.",
            f"- OOF train mean max inactive Tanimoto: `{report['rule_feature_summary']['train_oof_mean_max_inactive']:.4f}`.",
            f"- OOF train mean rule score: `{report['rule_feature_summary']['train_oof_mean_rule']:.4f}`.",
            f"- Validation mean max active Tanimoto: `{report['rule_feature_summary']['validation_mean_max_active']:.4f}`.",
            f"- Validation mean max inactive Tanimoto: `{report['rule_feature_summary']['validation_mean_max_inactive']:.4f}`.",
            f"- Validation mean rule score: `{report['rule_feature_summary']['validation_mean_rule']:.4f}`.",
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
    parser.add_argument("--rule-folds", type=int, default=5)
    parser.add_argument("--report-json", type=Path, default=DEFAULT_REPORT_JSON)
    parser.add_argument("--report-md", type=Path, default=DEFAULT_REPORT_MD)
    args = parser.parse_args()

    report = build_report(
        args.network,
        args.compounds,
        args.confirm_predictions,
        args.fingerprint_bits,
        args.rule_folds,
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
