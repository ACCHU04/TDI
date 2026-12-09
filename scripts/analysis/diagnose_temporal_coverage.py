"""Diagnose temporal Fusion V1 test performance by year and confidence.

This is read-only: it loads the tuned and baseline temporal artifacts, computes
calibrated probabilities for the same test pairs, and reports where the model
and conformal sets fail. It does not retrain or use test data for selection.

Run from the repository root:
    .\\.venv\\Scripts\\python.exe -m scripts.analysis.diagnose_temporal_coverage
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    balanced_accuracy_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    log_loss,
    precision_score,
    recall_score,
    roc_auc_score,
)

from src import config
from src.model import fusion_v1 as fv
from src.model import train_fusion_v1_reproduction as tfv
from src.model.class_conditional_conformal import coverage_by_class

DEFAULT_EMBEDDING_DIR = config.ROOT / "outputs" / "fusion_v1_full"
DEFAULT_ARTIFACT_DIR = (
    config.ROOT / "models" / "fusion_v1_full_tuned_20261208T223122Z"
)
DEFAULT_REPORT_JSON = config.REPORTS / "analysis" / "temporal_coverage_by_year.json"
DEFAULT_REPORT_MD = config.REPORTS / "analysis" / "temporal_coverage_by_year.md"


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _jsonable(value):
    return tfv._jsonable(value)


def _classification(labels: np.ndarray, probabilities: np.ndarray) -> dict:
    predicted = np.argmax(probabilities, axis=1)
    active = probabilities[:, 1]
    metrics = {
        "n_test": int(len(labels)),
        "active_count": int(np.sum(labels == 1)),
        "inactive_count": int(np.sum(labels == 0)),
        "active_rate": float(np.mean(labels == 1)),
        "accuracy": float(accuracy_score(labels, predicted)),
        "balanced_accuracy": float(balanced_accuracy_score(labels, predicted)),
        "f1": float(f1_score(labels, predicted, zero_division=0)),
        "precision": float(precision_score(labels, predicted, zero_division=0)),
        "recall": float(recall_score(labels, predicted, zero_division=0)),
        "brier_score": float(brier_score_loss(labels, active)),
        "log_loss": float(log_loss(labels, active, labels=[0, 1])),
        "confusion_matrix_labels_inactive_active": confusion_matrix(
            labels, predicted, labels=[0, 1]
        ).tolist(),
        "mean_p_active": float(np.mean(active)),
    }
    if len(np.unique(labels)) == 2:
        metrics["roc_auc"] = float(roc_auc_score(labels, active))
        metrics["average_precision"] = float(average_precision_score(labels, active))
    else:
        metrics["roc_auc"] = None
        metrics["average_precision"] = None
    return metrics


def _conformal(
    labels: np.ndarray, probabilities: np.ndarray, calibration: dict
) -> dict:
    quantiles = calibration["mondrian"]["quantiles"]
    if isinstance(quantiles, dict):
        quantiles = [
            quantiles.get("0", quantiles.get(0)),
            quantiles.get("1", quantiles.get(1)),
        ]
    q = np.asarray(quantiles, dtype=np.float64).reshape(-1)
    if q.shape != (2,) or not np.isfinite(q).all():
        raise ValueError("Invalid Mondrian quantiles.")
    included = (1.0 - probabilities) <= q[None, :] + 1e-12
    set_sizes = included.sum(axis=1)
    correct = included[np.arange(len(labels)), labels]
    out = coverage_by_class(included, labels)
    out.update(
        {
            "mean_prediction_set_size": float(np.mean(set_sizes)),
            "empty_set_count": int(np.sum(set_sizes == 0)),
            "singleton_set_count": int(np.sum(set_sizes == 1)),
            "two_label_set_count": int(np.sum(set_sizes == 2)),
            "label_included_rate": float(np.mean(correct)),
        }
    )
    return out


def _confidence_bins(
    labels: np.ndarray, probabilities: np.ndarray, calibration: dict
) -> list[dict]:
    confidence = np.max(probabilities, axis=1)
    edges = [0.0, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 0.99, 1.0000001]
    rows = []
    for low, high in zip(edges[:-1], edges[1:]):
        if high >= 1.0:
            mask = (confidence >= low) & (confidence <= 1.0)
            label = f">={low:.2f}"
        else:
            mask = (confidence >= low) & (confidence < high)
            label = f"{low:.2f}-{high:.2f}"
        if not mask.any():
            continue
        conf = _conformal(labels[mask], probabilities[mask], calibration)
        rows.append(
            {
                "bin": label,
                "n": int(mask.sum()),
                "accuracy": float(
                    np.mean(np.argmax(probabilities[mask], axis=1) == labels[mask])
                ),
                "active_rate": float(np.mean(labels[mask] == 1)),
                "coverage_percent": conf["empirical_coverage_percent"],
                "mean_set_size": conf["mean_prediction_set_size"],
                "empty_set_count": conf["empty_set_count"],
            }
        )
    return rows


def _summarize(
    years: np.ndarray,
    labels: np.ndarray,
    probabilities: np.ndarray,
    calibration: dict,
) -> dict:
    rows = {}
    for year in sorted(int(y) for y in np.unique(years) if np.isfinite(y)):
        mask = years == year
        rows[str(year)] = {
            "classification": _classification(labels[mask], probabilities[mask]),
            "conformal": _conformal(labels[mask], probabilities[mask], calibration),
        }
    rows["all"] = {
        "classification": _classification(labels, probabilities),
        "conformal": _conformal(labels, probabilities, calibration),
    }
    rows["confidence_bins"] = _confidence_bins(labels, probabilities, calibration)
    return rows


def _load_baseline_probabilities(
    *, embedding_dir: Path, test_c: np.ndarray, test_p: np.ndarray
) -> tuple[np.ndarray, dict]:
    torch = fv._require_torch()
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    compound_index, compound_vectors = tfv._load_npz_arrays(
        embedding_dir / "compound_embeddings.npz"
    )
    protein_index, protein_vectors = tfv._load_npz_arrays(
        embedding_dir / "protein_embeddings.npz"
    )
    compound_tensor = torch.from_numpy(compound_vectors).to(device)
    protein_tensor = torch.from_numpy(protein_vectors).to(device)
    scaler = joblib.load(
        fv.artifact_paths("temporal", fv.FULL_ARTIFACT_DIR)["scaler"]
    )
    head, _ = fv.load_head("temporal", fv.FULL_ARTIFACT_DIR, device=device)
    mean_t, scale_t = tfv._scaler_tensors(scaler, device)
    logits = tfv._predict_logits_indexed(
        head,
        test_c,
        test_p,
        compound_tensor,
        protein_tensor,
        mean_t,
        scale_t,
        device,
    )
    calibration = fv.load_calibration("temporal", fv.FULL_ARTIFACT_DIR)
    probabilities = tfv._probabilities(logits, float(calibration["temperature"]))
    return probabilities, calibration


def _markdown(report: dict) -> str:
    tuned = report["tuned"]
    baseline = report["baseline"]
    lines = [
        "# Temporal Fusion V1 Coverage Diagnostics",
        "",
        f"Generated UTC: `{report['generated_utc']}`",
        "",
        "> [!NOTE]",
        "> Read-only diagnostics on the fixed temporal test partition. No model",
        "> selection or refitting uses these results.",
        "",
        "## Test performance by year",
        "",
        "| Year | N | Active | Tuned ROC-AUC | Baseline ROC-AUC | Tuned acc. | Baseline acc. | Tuned Mondrian | Baseline Mondrian | Tuned empty | Baseline empty |",
        "|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for year in sorted(k for k in tuned["by_year"] if k != "all"):
        t = tuned["by_year"][year]
        if not isinstance(t, dict) or "classification" not in t:
            continue
        b = baseline["by_year"].get(year)
        if not isinstance(b, dict) or "classification" not in b:
            continue
        tm = t["classification"]
        tc = t["conformal"]
        if b is None:
            continue
        bm = b["classification"]
        bc = b["conformal"]
        lines.append(
            f"| {year} | {tm['n_test']:,} | {100.0 * tm['active_rate']:.1f}% | "
            f"{tm['roc_auc']:.4f} | {bm['roc_auc']:.4f} | "
            f"{100.0 * tm['accuracy']:.2f}% | {100.0 * bm['accuracy']:.2f}% | "
            f"{tc['empirical_coverage_percent']:.2f}% | "
            f"{bc['empirical_coverage_percent']:.2f}% | "
            f"{tc['empty_set_count']:,} | {bc['empty_set_count']:,} |"
        )
    lines.extend(
        [
            "",
            "## Tuned confidence bins",
            "",
            "| Confidence | N | Accuracy | Active rate | Mondrian coverage | Mean set size | Empty |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for row in tuned["by_year"].get("confidence_bins", []):
        lines.append(
            f"| {row['bin']} | {row['n']:,} | {100.0 * row['accuracy']:.2f}% | "
            f"{100.0 * row['active_rate']:.1f}% | "
            f"{row['coverage_percent']:.2f}% | {row['mean_set_size']:.3f} | "
            f"{row['empty_set_count']:,} |"
        )
    all_t = tuned["by_year"]["all"]
    all_b = baseline["by_year"]["all"]
    lines.extend(
        [
            "",
            "## Headline",
            "",
            f"- Tuned overall: ROC-AUC `{all_t['classification']['roc_auc']:.4f}`, "
            f"accuracy `{100.0 * all_t['classification']['accuracy']:.2f}%`, "
            f"Mondrian coverage `{all_t['conformal']['empirical_coverage_percent']:.2f}%`.",
            f"- Baseline overall: ROC-AUC `{all_b['classification']['roc_auc']:.4f}`, "
            f"accuracy `{100.0 * all_b['classification']['accuracy']:.2f}%`, "
            f"Mondrian coverage `{all_b['conformal']['empirical_coverage_percent']:.2f}%`.",
            "- Coverage is below nominal `90%`; the by-year table shows whether the",
            "  failure is concentrated after a particular year or spread across all years.",
            "",
            "## Files",
            "",
            f"- Tuned artifact: `{report['tuned_artifact_dir']}`",
            f"- Baseline artifact: `{fv.FULL_ARTIFACT_DIR}`",
            "",
        ]
    )
    return "\n".join(lines)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--embedding-dir", type=Path, default=DEFAULT_EMBEDDING_DIR)
    parser.add_argument("--tuned-artifact-dir", type=Path, default=DEFAULT_ARTIFACT_DIR)
    parser.add_argument("--report-json", type=Path, default=DEFAULT_REPORT_JSON)
    parser.add_argument("--report-md", type=Path, default=DEFAULT_REPORT_MD)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    predictions_path = args.tuned_artifact_dir / "predictions_temporal.npz"
    with np.load(predictions_path, allow_pickle=True) as data:
        test_labels = np.asarray(data["test_labels"], dtype=np.int64)
        test_years = np.asarray(data["test_year"], dtype=np.float64)
        test_c = np.asarray(data["test_c"], dtype=np.int64)
        test_p = np.asarray(data["test_p"], dtype=np.int64)
        tuned_probs = np.asarray(data["test_probs"], dtype=np.float64)
    tuned_cal = fv.load_calibration("temporal", args.tuned_artifact_dir)
    baseline_probs, baseline_cal = _load_baseline_probabilities(
        embedding_dir=args.embedding_dir, test_c=test_c, test_p=test_p
    )
    report = {
        "generated_utc": _utc_now(),
        "tuned_artifact_dir": str(args.tuned_artifact_dir),
        "baseline_artifact_dir": str(fv.FULL_ARTIFACT_DIR),
        "test_rows": int(len(test_labels)),
        "years": sorted(int(y) for y in np.unique(test_years) if np.isfinite(y)),
        "tuned": {
            "calibration": tuned_cal,
            "by_year": _summarize(test_years, test_labels, tuned_probs, tuned_cal),
        },
        "baseline": {
            "calibration": baseline_cal,
            "by_year": _summarize(
                test_years, test_labels, baseline_probs, baseline_cal
            ),
        },
        "confidence_bins": {
            "tuned": _summarize(
                test_years, test_labels, tuned_probs, tuned_cal
            )["confidence_bins"],
            "baseline": _summarize(
                test_years, test_labels, baseline_probs, baseline_cal
            )["confidence_bins"],
        },
    }
    args.report_json.parent.mkdir(parents=True, exist_ok=True)
    args.report_json.write_text(
        json.dumps(_jsonable(report), indent=2), encoding="utf-8"
    )
    args.report_md.write_text(_markdown(report), encoding="utf-8")
    print(f"Report: {args.report_json}")
    print(f"Report: {args.report_md}")


if __name__ == "__main__":
    main()
