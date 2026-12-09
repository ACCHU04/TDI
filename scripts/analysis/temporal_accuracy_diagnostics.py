"""Prevalence-aware temporal diagnostics for the frozen Fusion V1 model.

This script is read-only with respect to model artifacts. It reports calibration
and test ROC-AUC, per-year sample counts, prevalence, accuracy, majority-class
floor, lift over that floor, and compound novelty. No model is trained, tuned,
or selected here.

Run from the repository root:
    .\\.venv\\Scripts\\python.exe -m scripts.analysis.temporal_accuracy_diagnostics
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import balanced_accuracy_score, brier_score_loss, roc_auc_score

from src import config
from src.model import train_fusion_v1_reproduction as tfv

DEFAULT_ARTIFACT_DIR = config.ROOT / "models" / "fusion_v1_full_tuned_20261208T223122Z"
DEFAULT_PREDICTIONS = DEFAULT_ARTIFACT_DIR / "predictions_temporal.npz"
DEFAULT_SAMPLED_PAIRS = config.ROOT / "outputs" / "fusion_v1_full" / "sampled_pairs.parquet"
DEFAULT_REPORT_JSON = config.REPORTS / "analysis" / "temporal_accuracy_diagnostics.json"
DEFAULT_REPORT_MD = config.REPORTS / "analysis" / "temporal_accuracy_diagnostics.md"


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _softmax(logits: np.ndarray) -> np.ndarray:
    shifted = logits - logits.max(axis=1, keepdims=True)
    exp = np.exp(shifted)
    return exp / exp.sum(axis=1, keepdims=True)


def _metrics(labels: np.ndarray, probabilities: np.ndarray) -> dict:
    labels = labels.astype(int)
    predicted = (probabilities >= 0.5).astype(int)
    prevalence = float(labels.mean())
    accuracy = float((predicted == labels).mean())
    floor = max(prevalence, 1.0 - prevalence)
    return {
        "n": int(len(labels)),
        "active_count": int(labels.sum()),
        "prevalence": prevalence,
        "accuracy": accuracy,
        "majority_floor": floor,
        "accuracy_lift_over_floor": accuracy - floor,
        "balanced_accuracy": float(balanced_accuracy_score(labels, predicted)),
        "roc_auc": float(roc_auc_score(labels, probabilities)),
        "brier_score": float(brier_score_loss(labels, probabilities)),
        "mean_p_active": float(probabilities.mean()),
        "predicted_active_rate": float(predicted.mean()),
    }


def _novelty(validation_piks: pd.Series, train_piks: set[str]) -> np.ndarray:
    return ~validation_piks.isin(train_piks).to_numpy()


def build_report(predictions_path: Path, sampled_pairs_path: Path) -> dict:
    data = np.load(predictions_path, allow_pickle=True)
    calib_prob = _softmax(data["calib_logits"])[:, 1]
    calib_labels = data["calib_labels"].astype(int)
    calib_years = data["calib_year"].astype(int)
    test_prob = data["test_probs"][:, 1]
    test_labels = data["test_labels"].astype(int)
    test_years = data["test_year"].astype(int)

    pairs = pd.read_parquet(
        sampled_pairs_path,
        columns=["pik", "split", "partition"],
    )
    temporal_train = pairs[
        (pairs["split"] == "temporal") & (pairs["partition"] == "train")
    ]
    train_piks = set(temporal_train["pik"])
    test_piks = pd.Series(data["test_pik"])

    calib = _metrics(calib_labels, calib_prob)
    calib["auc_2015_plus"] = float(
        roc_auc_score(calib_labels[calib_years >= 2015], calib_prob[calib_years >= 2015])
    )
    calib["n_2015_plus"] = int((calib_years >= 2015).sum())
    for year in (2018, 2019):
        mask = calib_years == year
        calib[f"auc_{year}"] = float(
            roc_auc_score(calib_labels[mask], calib_prob[mask])
        )
        calib[f"n_{year}"] = int(mask.sum())

    test = _metrics(test_labels, test_prob)
    test["majority_floor_gap"] = test["accuracy"] - test["majority_floor"]

    by_year = []
    for year in sorted(np.unique(test_years)):
        mask = test_years == year
        row = _metrics(test_labels[mask], test_prob[mask])
        row["year"] = int(year)
        row["new_compound_fraction"] = float(_novelty(test_piks[mask], train_piks).mean())
        by_year.append(row)

    boundary = {
        "temporal_cutoff": 2020,
        "min_test_year": int(test_years.min()),
        "cutoff_2020_is_in_test": bool((test_years == 2020).any()),
        "n_2020": int((test_years == 2020).sum()),
        "new_compound_fraction_2020": float(
            _novelty(test_piks[test_years == 2020], train_piks).mean()
        ),
        "prevalence_2020": float(test_labels[test_years == 2020].mean()),
    }

    return {
        "generated_utc": _utc_now(),
        "predictions_path": str(predictions_path),
        "sampled_pairs_path": str(sampled_pairs_path),
        "calibration": calib,
        "test": test,
        "test_by_year": by_year,
        "boundary": boundary,
        "notes": [
            "Accuracy is not comparable across sets with different prevalence; use the majority floor and AUC.",
            "Calibration AUC is in-distribution and prevalence-free; test AUC is temporal and prevalence-free.",
            "No model was trained, selected, or changed by this script.",
        ],
    }


def _markdown(report: dict) -> str:
    calib = report["calibration"]
    test = report["test"]
    lines = [
        "# Temporal Accuracy Diagnostics",
        "",
        f"Generated: `{report['generated_utc']}`",
        "",
        "> Read-only diagnostics on the frozen tuned temporal model. No training or selection.",
        "",
        "## Overall",
        "",
        "| Set | n | Prevalence | Accuracy | Majority floor | Lift | ROC-AUC |",
        "|---|---:|---:|---:|---:|---:|---:|",
        (
            f"| Calibration | {calib['n']:,} | {calib['prevalence']:.4f} | "
            f"{calib['accuracy']:.4f} | {calib['majority_floor']:.4f} | "
            f"{calib['accuracy_lift_over_floor']:+.4f} | {calib['roc_auc']:.4f} |"
        ),
        (
            f"| Test | {test['n']:,} | {test['prevalence']:.4f} | "
            f"{test['accuracy']:.4f} | {test['majority_floor']:.4f} | "
            f"{test['accuracy_lift_over_floor']:+.4f} | {test['roc_auc']:.4f} |"
        ),
        "",
        (
            f"Calibration AUC: overall `{calib['roc_auc']:.4f}`, "
            f"2018 `{calib['auc_2018']:.4f}` (n={calib['n_2018']:,}), "
            f"2019 `{calib['auc_2019']:.4f}` (n={calib['n_2019']:,}), "
            f"2015+ `{calib['auc_2015_plus']:.4f}` (n={calib['n_2015_plus']:,})."
        ),
        "",
        f"Test AUC: `{test['roc_auc']:.4f}`. AUC drop: `{calib['roc_auc'] - test['roc_auc']:.4f}`.",
        "",
        "## Per-year test",
        "",
        "| Year | n | Prevalence | Accuracy | Floor | Lift | AUC | New compounds |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in report["test_by_year"]:
        lines.append(
            f"| {row['year']} | {row['n']:,} | {row['prevalence']:.4f} | "
            f"{row['accuracy']:.4f} | {row['majority_floor']:.4f} | "
            f"{row['accuracy_lift_over_floor']:+.4f} | {row['roc_auc']:.4f} | "
            f"{row['new_compound_fraction']:.4f} |"
        )
    boundary = report["boundary"]
    lines.extend(
        [
            "",
            "## 2020 boundary",
            "",
            f"- Temporal cutoff: `{boundary['temporal_cutoff']}`.",
            f"- Minimum test year: `{boundary['min_test_year']}`.",
            f"- 2020 is in test: `{boundary['cutoff_2020_is_in_test']}`.",
            f"- 2020 rows: `{boundary['n_2020']:,}`; prevalence `{boundary['prevalence_2020']:.4f}`; new-compound fraction `{boundary['new_compound_fraction_2020']:.4f}`.",
            "- The 2020 accuracy is a prevalence/boundary effect, not evidence of smooth temporal decay.",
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
    parser.add_argument("--predictions", type=Path, default=DEFAULT_PREDICTIONS)
    parser.add_argument("--sampled-pairs", type=Path, default=DEFAULT_SAMPLED_PAIRS)
    parser.add_argument("--report-json", type=Path, default=DEFAULT_REPORT_JSON)
    parser.add_argument("--report-md", type=Path, default=DEFAULT_REPORT_MD)
    args = parser.parse_args()

    report = build_report(args.predictions, args.sampled_pairs)
    args.report_json.parent.mkdir(parents=True, exist_ok=True)
    args.report_json.write_text(
        json.dumps(tfv._jsonable(report), indent=2), encoding="utf-8"
    )
    args.report_md.write_text(_markdown(report), encoding="utf-8")
    print(f"Wrote {args.report_json}")
    print(f"Wrote {args.report_md}")


if __name__ == "__main__":
    main()
