"""Build a new Fusion V1 artifact with year-aware walk-forward calibration.

The model heads, scalers and prediction files are copied from the tuned
artifact. Only temporal calibration metadata and reports change. The original
artifact is never modified.

Run from the repository root:
    .\\.venv\\Scripts\\python.exe -m scripts.analysis.build_walkforward_artifact
"""

from __future__ import annotations

import argparse
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

from src import config

DEFAULT_SOURCE = config.ROOT / "models" / "fusion_v1_full_tuned_20261208T223122Z"
DEFAULT_REPORT = (
    config.REPORTS / "analysis" / "temporal_walkforward_calibration.json"
)
DEFAULT_MODELS_DIR = config.ROOT / "models"


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _schedule(report: dict) -> dict:
    years = {}
    for year in sorted(report["by_year"], key=int):
        row = report["by_year"][year]
        prior = [str(y) for y in sorted(report["by_year"], key=int) if int(y) < int(year)]
        window = " + ".join(["2019"] + prior) if prior else "2019"
        metrics = row["wf_aps_mondrian_refitT"]
        years[year] = {
            "temperature": float(row["temperature_refit"]),
            "marginal_quantile": float(row["aps_marginal_quantile"]),
            "mondrian_quantiles": [float(v) for v in row["aps_quantiles"]],
            "pool_rows": int(row["pool_rows"]),
            "calibration_window": window,
            "evaluation_rows": int(row["n_samples"]),
            "coverage_percent": float(metrics["empirical_coverage_percent"]),
            "mean_prediction_set_size": float(
                metrics["mean_prediction_set_size"]
            ),
            "empty_set_count": int(metrics["empty_set_count"]),
            "two_label_set_count": int(metrics["two_label_set_count"]),
        }
    latest_year = max((int(y) for y in years), default=None)
    return {
        "policy": "walkforward_aps_mondrian",
        "score": "aps",
        "aps_u": 0.5,
        "alpha": float(report["alpha"]),
        "first_test_year": min((int(y) for y in years), default=None),
        "latest_year": latest_year,
        "years": years,
        "latest": years[str(latest_year)] if latest_year is not None else None,
        "notes": [
            "Year Y is calibrated on 2019 plus earlier test years only.",
            "This is a deployment simulation, not a single static held-out estimate.",
            "Years after the latest saved year use the latest calibration snapshot.",
        ],
    }


def _write_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--models-dir", type=Path, default=DEFAULT_MODELS_DIR)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if not args.source.is_dir():
        raise FileNotFoundError(f"Source artifact not found: {args.source}")
    if not args.report.is_file():
        raise FileNotFoundError(f"Walk-forward report not found: {args.report}")

    stamp = _stamp()
    dest = args.models_dir / f"fusion_v1_full_walkforward_{stamp}"
    if dest.exists():
        raise FileExistsError(f"Destination already exists: {dest}")
    shutil.copytree(args.source, dest)

    report = json.loads(args.report.read_text(encoding="utf-8"))
    schedule = _schedule(report)
    model_id = f"fusion-v1-walkforward-{stamp}"
    created = _utc_now()

    calibration_path = dest / "calibration_temporal.json"
    calibration = json.loads(calibration_path.read_text(encoding="utf-8"))
    fallback_policy = calibration.get("calibration_policy", "recent_1y")
    _write_json(
        dest / "calibration_temporal_fixed_recent_1y.json",
        dict(calibration),
    )
    calibration["calibration_policy"] = schedule["policy"]
    calibration["fallback_calibration_policy"] = fallback_policy
    calibration["walkforward"] = schedule
    _write_json(calibration_path, calibration)

    manifest_path = dest / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["model_id"] = model_id
    manifest["created_utc"] = created
    manifest["description"] = (
        "Tuned Fusion V1 with year-aware walk-forward APS-Mondrian temporal "
        "calibration. Heads, scalers and fixed-test metrics are unchanged from "
        "the tuned artifact; temporal coverage uses prior-year labels only."
    )
    overall = report["overall"]["wf_aps_mondrian_refitT"]
    manifest["temporal_walkforward"] = {
        "policy": schedule["policy"],
        "score": schedule["score"],
        "alpha": schedule["alpha"],
        "first_test_year": schedule["first_test_year"],
        "latest_year": schedule["latest_year"],
        "overall_coverage_percent": overall["empirical_coverage_percent"],
        "overall_mean_prediction_set_size": overall["mean_prediction_set_size"],
        "overall_empty_set_count": overall["empty_set_count"],
        "overall_two_label_set_count": overall["two_label_set_count"],
        "by_year": {
            year: {
                "coverage_percent": row["coverage_percent"],
                "mean_prediction_set_size": row["mean_prediction_set_size"],
                "empty_set_count": row["empty_set_count"],
                "two_label_set_count": row["two_label_set_count"],
            }
            for year, row in schedule["years"].items()
        },
        "caveat": (
            "Walk-forward calibration uses labels from earlier test years; it is "
            "not a single-shot held-out estimate for 2020-2024."
        ),
    }
    temporal = manifest.setdefault("splits", {}).setdefault("temporal", {})
    temporal["calibration_policy"] = schedule["policy"]
    temporal["walkforward_overall_coverage_percent"] = overall[
        "empirical_coverage_percent"
    ]
    temporal["walkforward_mean_prediction_set_size"] = overall[
        "mean_prediction_set_size"
    ]
    _write_json(manifest_path, manifest)

    metrics_path = dest / "metrics_temporal.json"
    metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
    metrics["model_id"] = model_id
    metrics["fixed_calibration_policy"] = metrics.get("calibration_policy")
    metrics["calibration_policy"] = schedule["policy"]
    metrics["walkforward_conformal"] = {
        "overall": overall,
        "by_year": report["by_year"],
        "schedule": schedule,
    }
    _write_json(metrics_path, metrics)

    print(f"Artifact: {dest}")
    print(f"Model ID: {model_id}")
    print(f"Temporal coverage: {overall['empirical_coverage_percent']:.2f}%")


if __name__ == "__main__":
    main()
