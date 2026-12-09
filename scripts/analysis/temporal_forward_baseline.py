"""Forward 2020-2025 test of the cheap no-transformer baseline.

Protocol:
- Train on temporal-split training pairs with year < 2019, matching the frozen
  tuned temporal artifact's refit partition.
- Evaluate on the saved 2020-2025 test predictions from that artifact.
- Target-conditioned rule features use pre-2019 training labels only.
- No 2020+ labels are used for training or feature construction; they are used
  only for the final metrics.
- Report overall, compound-cold, and per-year AUC, plus a target-cluster
  bootstrap for the AUC gaps versus the frozen transformer.

The script intentionally does not modify any primary artifact.

Run from the repository root:
    .\\.venv\\Scripts\\python.exe -m scripts.analysis.temporal_forward_baseline
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.metrics import roc_auc_score
from sklearn.preprocessing import StandardScaler

from scripts.analysis import temporal_cold_baseline as base
from scripts.analysis.temporal_cold_hybrid import _fit_logreg, _oof_rule_features
from src import config
from src.model import train_fusion_v1_reproduction as tfv

DEFAULT_NETWORK = config.PROCESSED / "network1_v1.parquet"
DEFAULT_COMPOUNDS = config.INTERIM / "compounds_standardized.parquet"
DEFAULT_TUNED_PREDICTIONS = (
    config.ROOT / "models" / "fusion_v1_full_tuned_20261208T223122Z" / "predictions_temporal.npz"
)
DEFAULT_REPORT_JSON = config.REPORTS / "analysis" / "temporal_forward_baseline.json"
DEFAULT_REPORT_MD = config.REPORTS / "analysis" / "temporal_forward_baseline.md"


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _bootstrap_auc(
    labels: np.ndarray,
    groups: np.ndarray,
    scores: dict[str, np.ndarray],
    n_boot: int,
    seed: int,
) -> dict[str, dict[str, dict[str, float]]]:
    unique_groups = np.unique(groups)
    indices_by_group = [
        np.flatnonzero(groups == group) for group in unique_groups
    ]
    rng = np.random.default_rng(seed)
    draws = {name: [] for name in scores}
    for _ in range(n_boot):
        sampled = rng.integers(0, len(unique_groups), size=len(unique_groups))
        idx = np.concatenate([indices_by_group[i] for i in sampled])
        y = labels[idx]
        if y.min() == y.max():
            continue
        for name, score in scores.items():
            draws[name].append(float(roc_auc_score(y, score[idx])))

    def _summary(values: np.ndarray) -> dict[str, float]:
        return {
            "mean": float(values.mean()),
            "lower_95": float(np.quantile(values, 0.025)),
            "upper_95": float(np.quantile(values, 0.975)),
            "n_boot_valid": int(values.size),
        }

    model_result = {
        name: _summary(np.asarray(values, dtype=float))
        for name, values in draws.items()
    }
    gap_pairs = (
        ("hybrid_minus_frozen", "hybrid_logreg", "frozen_transformer"),
        ("rule_minus_frozen", "target_tanimoto_rule", "frozen_transformer"),
        ("hybrid_minus_rule", "hybrid_logreg", "target_tanimoto_rule"),
    )
    gap_result = {}
    for label, lhs, rhs in gap_pairs:
        lhs_arr = np.asarray(draws[lhs], dtype=float)
        rhs_arr = np.asarray(draws[rhs], dtype=float)
        gap_result[label] = _summary(lhs_arr - rhs_arr)
    return {"models": model_result, "gaps": gap_result}


def _by_year_auc(
    years: np.ndarray, labels: np.ndarray, scores: dict[str, np.ndarray]
) -> dict[str, dict[str, float]]:
    result: dict[str, dict[str, float]] = {}
    for year in sorted(np.unique(years).tolist()):
        mask = years == year
        y = labels[mask]
        entry: dict[str, float] = {
            "n": int(mask.sum()),
            "prevalence": float(y.mean()),
        }
        for name, score in scores.items():
            if len(np.unique(y)) < 2:
                entry[name] = float("nan")
            else:
                entry[name] = float(roc_auc_score(y, score[mask]))
        result[str(int(year))] = entry
    return result


def build_report(
    network_path: Path,
    compounds_path: Path,
    tuned_predictions_path: Path,
    fp_size: int,
    n_splits: int,
    n_boot: int,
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

    predictions = np.load(tuned_predictions_path, allow_pickle=True)
    validation = pd.DataFrame(
        {
            "pik": predictions["test_pik"].astype(str),
            "accession": predictions["test_accession"].astype(str),
            "year": predictions["test_year"].astype(int),
            "label_int": predictions["test_labels"].astype(int),
            "frozen_score": predictions["test_probs"][:, 1].astype(float),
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
    y_val = validation["label_int"].to_numpy(dtype=int)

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

    print("Generating forward test rule features", flush=True)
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

    train_piks = set(train["pik"].astype(str))
    cold = ~validation["pik"].isin(train_piks).to_numpy()
    results = {
        name: {
            "all_test_2020_2025": base._metrics(y_val, score),
            "compound_cold_test_2020_2025": base._metrics(y_val[cold], score[cold]),
        }
        for name, score in scores.items()
    }

    print(f"Bootstrap: {n_boot} target-cluster draws", flush=True)
    bootstrap_scores = {
        name: scores[name]
        for name in ("hybrid_logreg", "target_tanimoto_rule", "frozen_transformer")
    }
    bootstrap_all = _bootstrap_auc(
        y_val,
        validation["accession"].astype(str).to_numpy(),
        bootstrap_scores,
        n_boot,
        42,
    )
    bootstrap_cold = _bootstrap_auc(
        y_val[cold],
        validation.loc[cold, "accession"].astype(str).to_numpy(),
        {name: score[cold] for name, score in bootstrap_scores.items()},
        n_boot,
        43,
    )

    return {
        "generated_utc": _utc_now(),
        "protocol": {
            "train": "temporal split_temporal=train and year<2019",
            "test": "saved 2020-2025 test split from the tuned artifact",
            "test_labels_used_for_training": False,
            "test_labels_used_for_rule_features": False,
            "compound_cold_definition": "test pik not present in pre-2019 train",
            "target_conditioned_similarity": "max ECFP4 Tanimoto to same-target pre-2019 train actives/inactives",
            "rule_training_features": f"{n_splits}-fold GroupKFold by pik; reference is other folds only",
            "rule_test_features": "all pre-2019 training labels",
            "same_compound_excluded_from_rule_reference": True,
            "fingerprint_bits": fp_size,
            "train_rows": int(len(train)),
            "test_rows": int(len(validation)),
            "dropped_train_rows_invalid_smiles": dropped_train,
            "dropped_test_rows_invalid_smiles": dropped_validation,
            "compound_cold_rows": int(cold.sum()),
            "test_prevalence": float(y_val.mean()),
            "compound_cold_prevalence": float(y_val[cold].mean()),
            "frozen_predictions": str(tuned_predictions_path),
            "bootstrap_draws": int(n_boot),
        },
        "models": results,
        "by_year_auc": _by_year_auc(
            validation["year"].to_numpy(dtype=int),
            y_val,
            {
                name: scores[name]
                for name in (
                    "target_tanimoto_rule",
                    "ecfp_context_logreg",
                    "hybrid_logreg",
                    "frozen_transformer",
                )
            },
        ),
        "bootstrap_auc": {
            "all_test_2020_2025": bootstrap_all["models"],
            "compound_cold_test_2020_2025": bootstrap_cold["models"],
            "gaps_all_test_2020_2025": bootstrap_all["gaps"],
            "gaps_compound_cold_test_2020_2025": bootstrap_cold["gaps"],
        },
        "ranking_only_models": ["target_tanimoto_rule"],
        "notes": [
            "No transformer embeddings are used by the cheap baselines.",
            "The rule uses pre-2019 training labels only; 2020+ labels are evaluation-only.",
            "Training rule features are out-of-fold by compound; test uses all pre-2019 labels.",
            "Bootstrap resamples targets, not pairs, to respect target clustering.",
            "The compound-cold subset is the deployment-shaped result.",
            "target_tanimoto_rule is a ranking score; ignore its 0.5-threshold accuracy.",
        ],
    }


def _markdown(report: dict) -> str:
    protocol = report["protocol"]
    ranking_only = set(report.get("ranking_only_models", []))
    lines = [
        "# Temporal Forward Cheap Baseline",
        "",
        f"Generated: `{report['generated_utc']}`",
        "",
        "> Pre-2019 train, 2020-2025 test. No primary artifact changed.",
        "",
        "## Protocol",
        "",
        f"- Train rows: `{protocol['train_rows']:,}` (temporal train, year < 2019).",
        f"- Test rows: `{protocol['test_rows']:,}` (2020-2025).",
        f"- Compound-cold rows: `{protocol['compound_cold_rows']:,}`.",
        f"- Test prevalence: `{protocol['test_prevalence']:.4f}`; compound-cold prevalence: `{protocol['compound_cold_prevalence']:.4f}`.",
        f"- ECFP bits: `{protocol['fingerprint_bits']:,}`.",
        f"- Rule training features: `{protocol['rule_training_features']}`.",
        f"- Rule test features: `{protocol['rule_test_features']}`.",
        f"- Invalid-SMILES rows dropped: train `{protocol['dropped_train_rows_invalid_smiles']:,}`, test `{protocol['dropped_test_rows_invalid_smiles']:,}`.",
        "",
        "## Probability/classification results",
        "",
        "| Model | All AUC | All acc | All floor | All lift | Cold AUC | Cold acc | Cold floor | Cold lift |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for name, result in report["models"].items():
        if name in ranking_only:
            continue
        all_r = result["all_test_2020_2025"]
        cold_r = result["compound_cold_test_2020_2025"]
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
            f"| {name} | {result['all_test_2020_2025']['roc_auc']:.4f} | "
            f"{result['compound_cold_test_2020_2025']['roc_auc']:.4f} |"
        )
    lines.extend(
        [
            "",
            "## AUC by year",
            "",
            "| Year | n | prevalence | rule | ECFP+context | hybrid | frozen |",
            "|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for year, entry in report["by_year_auc"].items():
        lines.append(
            f"| {year} | {entry['n']:,} | {entry['prevalence']:.4f} | "
            f"{entry['target_tanimoto_rule']:.4f} | "
            f"{entry['ecfp_context_logreg']:.4f} | "
            f"{entry['hybrid_logreg']:.4f} | "
            f"{entry['frozen_transformer']:.4f} |"
        )
    lines.extend(
        [
            "",
            "## Target-cluster bootstrap AUC",
            "",
            "| Subset | Model | Mean | 95% lower | 95% upper | Valid draws |",
            "|---|---|---:|---:|---:|---:|",
        ]
    )
    for subset_key, subset_label in (
        ("all_test_2020_2025", "all test"),
        ("compound_cold_test_2020_2025", "compound-cold"),
    ):
        for name, entry in report["bootstrap_auc"][subset_key].items():
            lines.append(
                f"| {subset_label} | {name} | {entry['mean']:.4f} | "
                f"{entry['lower_95']:.4f} | {entry['upper_95']:.4f} | "
                f"{entry['n_boot_valid']} |"
            )
    lines.extend(
        [
            "",
            "## Paired target-cluster AUC gaps",
            "",
            "| Subset | Gap | Mean | 95% lower | 95% upper | Valid draws |",
            "|---|---|---:|---:|---:|---:|",
        ]
    )
    for subset_key, subset_label in (
        ("gaps_all_test_2020_2025", "all test"),
        ("gaps_compound_cold_test_2020_2025", "compound-cold"),
    ):
        for name, entry in report["bootstrap_auc"][subset_key].items():
            lines.append(
                f"| {subset_label} | {name} | {entry['mean']:+.4f} | "
                f"{entry['lower_95']:+.4f} | {entry['upper_95']:+.4f} | "
                f"{entry['n_boot_valid']} |"
            )
    lines.extend(
        [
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
        "--tuned-predictions", type=Path, default=DEFAULT_TUNED_PREDICTIONS
    )
    parser.add_argument("--fingerprint-bits", type=int, default=2048)
    parser.add_argument("--rule-folds", type=int, default=5)
    parser.add_argument("--bootstrap", type=int, default=300)
    parser.add_argument("--report-json", type=Path, default=DEFAULT_REPORT_JSON)
    parser.add_argument("--report-md", type=Path, default=DEFAULT_REPORT_MD)
    args = parser.parse_args()

    report = build_report(
        args.network,
        args.compounds,
        args.tuned_predictions,
        args.fingerprint_bits,
        args.rule_folds,
        args.bootstrap,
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
