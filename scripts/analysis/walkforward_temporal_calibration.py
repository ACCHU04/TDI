"""Walk-forward temporal calibration experiment.

At each test year Y, calibration uses 2019 plus test years < Y only. This
simulates a deployed system where labels for earlier years are available but
the current year's labels are not. The tuned temporal model is not retrained.

Run from the repository root:
    .\\.venv\\Scripts\\python.exe -m scripts.analysis.walkforward_temporal_calibration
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
    config.REPORTS / "analysis" / "temporal_walkforward_calibration.json"
)
DEFAULT_REPORT_MD = (
    config.REPORTS / "analysis" / "temporal_walkforward_calibration.md"
)


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _quantile(scores: np.ndarray, alpha: float) -> float:
    scores = np.asarray(scores, dtype=np.float64)
    n = len(scores)
    level = min(1.0, np.ceil((n + 1) * (1.0 - alpha)) / n)
    return float(np.quantile(scores, level, method="higher"))


def _aps_scores(probs: np.ndarray, u: float = 0.5) -> np.ndarray:
    other = 1.0 - probs
    return np.where(probs >= other, u * probs, other + u * probs)


def _metrics(included: np.ndarray, labels: np.ndarray) -> dict:
    sizes = included.sum(axis=1)
    out = coverage_by_class(included, labels)
    out.update(
        {
            "n_samples": int(len(labels)),
            "mean_prediction_set_size": float(np.mean(sizes)),
            "empty_set_count": int(np.sum(sizes == 0)),
            "singleton_set_count": int(np.sum(sizes == 1)),
            "two_label_set_count": int(np.sum(sizes == 2)),
        }
    )
    return out


def _calibrate_mondrian_1p(
    probs: np.ndarray, labels: np.ndarray, alpha: float
) -> dict:
    true_p = probs[np.arange(len(labels)), labels]
    scores = 1.0 - true_p
    return {
        "quantiles": [
            _quantile(scores[labels == k], alpha) for k in (0, 1)
        ],
    }


def _calibrate_aps_mondrian(
    probs: np.ndarray, labels: np.ndarray, alpha: float
) -> dict:
    scores = _aps_scores(probs)[np.arange(len(labels)), labels]
    return {
        "marginal_quantile": _quantile(scores, alpha),
        "quantiles": [
            _quantile(scores[labels == k], alpha) for k in (0, 1)
        ],
    }


def _sets(method: str, probs: np.ndarray, calibration: dict) -> np.ndarray:
    if method == "mondrian_1p":
        q = np.asarray(calibration["quantiles"], dtype=np.float64)
        return (1.0 - probs) <= q.reshape(1, -1)
    q = np.asarray(calibration["quantiles"], dtype=np.float64)
    return _aps_scores(probs) <= q.reshape(1, -1)


def _markdown(report: dict) -> str:
    lines = [
        "# Walk-Forward Temporal Calibration",
        "",
        f"Generated UTC: `{report['generated_utc']}`",
        "",
        "> [!NOTE]",
        "> Each year is calibrated on 2019 plus earlier test years only. The",
        "> tuned model is fixed; only calibration is updated. These results are",
        "> a deployment simulation, not a clean single-shot held-out estimate.",
        "",
        "## Coverage by year",
        "",
        "| Year | N | Current Mondrian | WF APS-Mondrian (fixed T) | WF APS-Mondrian (refit T) | WF 1p-Mondrian (refit T) |",
        "|---:|---:|---:|---:|---:|---:|",
    ]
    for year, row in report["by_year"].items():
        lines.append(
            f"| {year} | {row['n_samples']:,} | "
            f"{row['current_mondrian_1p']['empirical_coverage_percent']:.2f}% | "
            f"{row['wf_aps_mondrian_fixedT']['empirical_coverage_percent']:.2f}% | "
            f"{row['wf_aps_mondrian_refitT']['empirical_coverage_percent']:.2f}% | "
            f"{row['wf_mondrian_1p_refitT']['empirical_coverage_percent']:.2f}% |"
        )
    lines.extend(
        [
            "",
            "## Overall",
            "",
            "| Method | Coverage | Mean set size | Empty | Two-label |",
            "|---|---:|---:|---:|---:|",
        ]
    )
    for method, row in report["overall"].items():
        lines.append(
            f"| `{method}` | {row['empirical_coverage_percent']:.2f}% | "
            f"{row['mean_prediction_set_size']:.3f} | "
            f"{row['empty_set_count']:,} | {row['two_label_set_count']:,} |"
        )
    lines.extend(
        [
            "",
            "## Set size by year",
            "",
            "| Year | Current set size | WF APS-Mondrian (fixed T) | WF APS-Mondrian (refit T) | WF empty (refit T) | WF two-label (refit T) |",
            "|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for year, row in report["by_year"].items():
        lines.append(
            f"| {year} | {row['current_mondrian_1p']['mean_prediction_set_size']:.3f} | "
            f"{row['wf_aps_mondrian_fixedT']['mean_prediction_set_size']:.3f} | "
            f"{row['wf_aps_mondrian_refitT']['mean_prediction_set_size']:.3f} | "
            f"{row['wf_aps_mondrian_refitT']['empty_set_count']:,} | "
            f"{row['wf_aps_mondrian_refitT']['two_label_set_count']:,} |"
        )
    lines.extend(
        [
            "",
            "## Calibration pools",
            "",
            "| Year | Pool rows | Refit temperature | APS quantiles | 1p quantiles |",
            "|---:|---:|---:|---|---|",
        ]
    )
    for year, row in report["by_year"].items():
        lines.append(
            f"| {year} | {row['pool_rows']:,} | {row['temperature_refit']:.4f} | "
            f"`{row['aps_quantiles']}` | `{row['one_minus_p_quantiles']}` |"
        )
    lines.extend(
        [
            "",
            "## Files",
            "",
            f"- Artifact: `{report['artifact_dir']}`",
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
        test_logits = np.asarray(data["test_logits"], dtype=np.float64)

    artifact_calibration = fv.load_calibration("temporal", args.artifact_dir)
    fixed_temperature = float(artifact_calibration["temperature"])
    calib_mask = calib_years == 2019.0
    calib_labels = calib_labels[calib_mask]
    calib_logits = calib_logits[calib_mask]
    current_q = np.asarray(
        artifact_calibration["mondrian"]["quantiles"], dtype=np.float64
    )

    report = {
        "generated_utc": _utc_now(),
        "artifact_dir": str(args.artifact_dir),
        "fixed_temperature": fixed_temperature,
        "alpha": 0.1,
        "by_year": {},
    }
    years = sorted(int(y) for y in np.unique(test_years) if np.isfinite(y))
    prior_logits = [calib_logits]
    prior_labels = [calib_labels]
    for year in years:
        current_mask = test_years == year
        current_labels = test_labels[current_mask]
        current_logits = test_logits[current_mask]

        pool_logits = np.concatenate(prior_logits, axis=0)
        pool_labels = np.concatenate(prior_labels, axis=0)
        pool_probs_fixed = tfv._probabilities(pool_logits, fixed_temperature)
        current_probs_fixed = tfv._probabilities(current_logits, fixed_temperature)
        current_probs_current = tfv._probabilities(
            current_logits, fixed_temperature
        )
        current_sets = (1.0 - current_probs_current) <= current_q.reshape(1, -1)

        refit_temperature = tfv.fit_temperature(pool_logits, pool_labels)
        pool_probs_refit = tfv._probabilities(pool_logits, refit_temperature)
        current_probs_refit = tfv._probabilities(current_logits, refit_temperature)
        aps_cal = _calibrate_aps_mondrian(pool_probs_refit, pool_labels, 0.1)
        one_p_cal = _calibrate_mondrian_1p(pool_probs_refit, pool_labels, 0.1)
        aps_fixed_cal = _calibrate_aps_mondrian(
            pool_probs_fixed, pool_labels, 0.1
        )

        report["by_year"][str(year)] = {
            "n_samples": int(current_mask.sum()),
            "pool_rows": int(len(pool_labels)),
            "temperature_refit": float(refit_temperature),
            "aps_marginal_quantile": aps_cal["marginal_quantile"],
            "aps_quantiles": aps_cal["quantiles"],
            "one_minus_p_quantiles": one_p_cal["quantiles"],
            "current_mondrian_1p": _metrics(current_sets, current_labels),
            "wf_aps_mondrian_fixedT": _metrics(
                _sets("aps_mondrian", current_probs_fixed, aps_fixed_cal),
                current_labels,
            ),
            "wf_aps_mondrian_refitT": _metrics(
                _sets("aps_mondrian", current_probs_refit, aps_cal),
                current_labels,
            ),
            "wf_mondrian_1p_refitT": _metrics(
                _sets("mondrian_1p", current_probs_refit, one_p_cal),
                current_labels,
            ),
        }

        prior_logits.append(current_logits)
        prior_labels.append(current_labels)

    total_rows = sum(row["n_samples"] for row in report["by_year"].values())
    method_names = [
        "current_mondrian_1p",
        "wf_aps_mondrian_fixedT",
        "wf_aps_mondrian_refitT",
        "wf_mondrian_1p_refitT",
    ]
    report["overall"] = {}
    for method in method_names:
        report["overall"][method] = {
            "n_samples": total_rows,
            "empirical_coverage_percent": sum(
                row[method]["empirical_coverage_percent"] * row["n_samples"]
                for row in report["by_year"].values()
            )
            / total_rows,
            "mean_prediction_set_size": sum(
                row[method]["mean_prediction_set_size"] * row["n_samples"]
                for row in report["by_year"].values()
            )
            / total_rows,
            "empty_set_count": sum(
                row[method]["empty_set_count"] for row in report["by_year"].values()
            ),
            "two_label_set_count": sum(
                row[method]["two_label_set_count"]
                for row in report["by_year"].values()
            ),
        }

    args.report_json.parent.mkdir(parents=True, exist_ok=True)
    args.report_json.write_text(
        json.dumps(tfv._jsonable(report), indent=2), encoding="utf-8"
    )
    args.report_md.write_text(_markdown(report), encoding="utf-8")
    print(f"Report: {args.report_json}")
    print(f"Report: {args.report_md}")


if __name__ == "__main__":
    main()
