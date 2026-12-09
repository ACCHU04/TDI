"""Compare temporal conformal set methods on the existing tuned predictions.

This is an exploratory, read-only analysis. Candidate methods are calibrated on
the 2019 calibration rows only; 2020-2025 test rows are reported for
transparency and are not used to choose a method.

Run from the repository root:
    .\\.venv\\Scripts\\python.exe -m scripts.analysis.compare_temporal_conformal
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from src import config
from src.model import fusion_v1 as fv
from src.model import train_fusion_v1_reproduction as tfv
from src.model.class_conditional_conformal import coverage_by_class

DEFAULT_ARTIFACT_DIR = (
    config.ROOT / "models" / "fusion_v1_full_tuned_20261208T223122Z"
)
DEFAULT_REPORT_JSON = (
    config.REPORTS / "analysis" / "temporal_conformal_comparison.json"
)
DEFAULT_REPORT_MD = config.REPORTS / "analysis" / "temporal_conformal_comparison.md"


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _jsonable(value):
    return tfv._jsonable(value)


def _quantile(scores: np.ndarray, alpha: float) -> float:
    scores = np.asarray(scores, dtype=np.float64)
    n = len(scores)
    level = min(1.0, np.ceil((n + 1) * (1.0 - alpha)) / n)
    return float(np.quantile(scores, level, method="higher"))


def _score_sets(probs: np.ndarray, quantiles: np.ndarray) -> np.ndarray:
    q = np.asarray(quantiles, dtype=np.float64).reshape(1, -1)
    return (1.0 - probs) <= q


def _aps_scores(probs: np.ndarray, u: float = 0.5) -> np.ndarray:
    other = 1.0 - probs
    return np.where(probs >= other, u * probs, other + u * probs)


def _set_metrics(
    included: np.ndarray, labels: np.ndarray, years: np.ndarray | None = None
) -> dict:
    sizes = included.sum(axis=1)
    base = coverage_by_class(included, labels)
    base.update(
        {
            "n_samples": int(len(labels)),
            "mean_prediction_set_size": float(np.mean(sizes)),
            "empty_set_count": int(np.sum(sizes == 0)),
            "singleton_set_count": int(np.sum(sizes == 1)),
            "two_label_set_count": int(np.sum(sizes == 2)),
            "label_included_rate": float(
                np.mean(included[np.arange(len(labels)), labels])
            ),
        }
    )
    if years is None:
        return base
    by_year = {}
    for year in sorted(int(y) for y in np.unique(years) if np.isfinite(y)):
        mask = years == year
        by_year[str(year)] = _set_metrics(included[mask], labels[mask])
    return {"overall": base, "by_year": by_year}


def _calibrate(
    calib_probs: np.ndarray, calib_labels: np.ndarray, alpha: float
) -> dict:
    calib_idx = np.arange(len(calib_labels))
    true_p = calib_probs[calib_idx, calib_labels]
    score_1p = 1.0 - true_p
    aps_scores = _aps_scores(calib_probs)
    aps_true = aps_scores[calib_idx, calib_labels]
    methods = {}
    methods["mondrian_1p"] = {
        "quantiles": [
            _quantile(score_1p[calib_labels == k], alpha)
            for k in (0, 1)
        ]
    }
    methods["marginal_1p"] = {"quantile": _quantile(score_1p, alpha)}
    methods["aps_marginal"] = {"quantile": _quantile(aps_true, alpha)}
    methods["aps_mondrian"] = {
        "quantiles": [
            _quantile(aps_true[calib_labels == k], alpha)
            for k in (0, 1)
        ]
    }
    return methods


def _sets_for_method(
    method: str, probs: np.ndarray, calibration: dict
) -> np.ndarray:
    if method.endswith("_1p"):
        return _score_sets(probs, calibration.get("quantile", calibration.get("quantiles")))
    aps = _aps_scores(probs)
    return aps <= np.asarray(
        calibration.get("quantile", calibration.get("quantiles")), dtype=np.float64
    ).reshape(1, -1)


def _evaluate(
    probs: np.ndarray,
    labels: np.ndarray,
    years: np.ndarray,
    calibration: dict,
    methods: dict[str, dict],
) -> dict:
    out = {}
    for method, params in methods.items():
        included = _sets_for_method(method, probs, params)
        out[method] = _set_metrics(included, labels, years)
    return out


def _markdown(report: dict) -> str:
    lines = [
        "# Temporal Conformal Method Comparison",
        "",
        f"Generated UTC: `{report['generated_utc']}`",
        "",
        "> [!NOTE]",
        "> Calibration uses 2019 only. Test results are exploratory and were not",
        "> used to choose a method.",
        "",
        "## 2019 calibration",
        "",
        "| Method | Coverage | Mean set size | Empty | Two-label |",
        "|---|---:|---:|---:|---:|",
    ]
    for method, metrics in report["calibration_2019"].items():
        lines.append(
            f"| `{method}` | {metrics['empirical_coverage_percent']:.2f}% | "
            f"{metrics['mean_prediction_set_size']:.3f} | "
            f"{metrics['empty_set_count']:,} | {metrics['two_label_set_count']:,} |"
        )
    lines.extend(
        [
            "",
            "## Test by year",
            "",
        ]
    )
    for method in report["test_by_method"]:
        lines.extend(
            [
                f"### `{method}`",
                "",
                "| Year | N | Coverage | Mean set size | Empty | Two-label |",
                "|---:|---:|---:|---:|---:|---:|",
            ]
        )
        for year, metrics in report["test_by_method"][method]["by_year"].items():
            lines.append(
                f"| {year} | {metrics['n_samples']:,} | "
                f"{metrics['empirical_coverage_percent']:.2f}% | "
                f"{metrics['mean_prediction_set_size']:.3f} | "
                f"{metrics['empty_set_count']:,} | "
                f"{metrics['two_label_set_count']:,} |"
            )
        lines.append("")
    lines.extend(
        [
            "## Files",
            "",
            f"- Artifact: `{report['artifact_dir']}`",
            f"- Calibration subset: `{report['calibration_subset']}`",
            "",
        ]
    )
    return "\n".join(lines)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifact-dir", type=Path, default=DEFAULT_ARTIFACT_DIR)
    parser.add_argument("--report-json", type=Path, default=DEFAULT_REPORT_JSON)
    parser.add_argument("--report-md", type=Path, default=DEFAULT_REPORT_MD)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    with np.load(
        args.artifact_dir / "predictions_temporal.npz", allow_pickle=True
    ) as data:
        calib_labels = np.asarray(data["calib_labels"], dtype=np.int64)
        calib_years = np.asarray(data["calib_year"], dtype=np.float64)
        calib_logits = np.asarray(data["calib_logits"], dtype=np.float64)
        test_labels = np.asarray(data["test_labels"], dtype=np.int64)
        test_years = np.asarray(data["test_year"], dtype=np.float64)
        test_probs = np.asarray(data["test_probs"], dtype=np.float64)

    calibration = fv.load_calibration("temporal", args.artifact_dir)
    calib_probs = tfv._probabilities(
        calib_logits, float(calibration["temperature"])
    )
    calib_mask = calib_years == 2019.0
    if not calib_mask.any():
        raise ValueError("No 2019 calibration rows found.")
    calib_labels = calib_labels[calib_mask]
    calib_probs = calib_probs[calib_mask]
    methods = _calibrate(calib_probs, calib_labels, alpha=0.1)
    calibration_2019 = _evaluate(
        calib_probs,
        calib_labels,
        np.full(len(calib_labels), 2019.0),
        {},
        methods,
    )
    test = _evaluate(test_probs, test_labels, test_years, {}, methods)
    report = {
        "generated_utc": _utc_now(),
        "artifact_dir": str(args.artifact_dir),
        "calibration_subset": "calib_year == 2019 (recent_1y policy)",
        "alpha": 0.1,
        "methods": methods,
        "calibration_2019": {
            m: calibration_2019[m]["overall"] for m in methods
        },
        "test_by_method": test,
        "test_rows": int(len(test_labels)),
        "test_years": sorted(int(y) for y in np.unique(test_years)),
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
