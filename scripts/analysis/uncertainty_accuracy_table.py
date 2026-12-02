from __future__ import annotations

"""Does the conformal state actually predict accuracy?

Provenance: D-024. Initial implementation by Acchutha KS; used to generate
`reports/analysis/uncertainty_vs_accuracy.md` and `.json` in this repository.

Why this exists
---------------
TrustDTI routes retrieval on the conformal state: confident pairs get mechanism
queries, uncertain pairs get counter-evidence queries. That design only makes sense
if "uncertain" really does mean "less likely to be right".

Nothing in the repo currently tests that. This script does, using data that is
already committed - no model run, no GPU, no new data required.

For each split it groups the test pairs by their conformal set and reports how often
the point prediction was correct. If the premise holds, singleton sets are
noticeably more accurate than two-label sets.

Run
---
    python -m scripts.analysis.uncertainty_accuracy_table

Reads  reports/model_baseline/baseline_predictions_*.csv
Writes reports/analysis/uncertainty_vs_accuracy.{md,json}

Rerun it after the Fusion V1 predictions are saved in the same format to get the
same table for the fusion model.

Interpreting it
---------------
A large gap means the uncertainty signal carries information and the router has
something real to act on. A small gap means the conformal state is close to noise
for that split, and CONFIRM/CHALLENGE would be firing close to at random there -
which is a limitation to report, not to hide.
"""

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd

PREDICTION_DIR = PROJECT_ROOT / "reports/model_baseline"
OUTPUT_DIR = PROJECT_ROOT / "reports/analysis"
SPLITS = ("random", "drugcold", "targetcold", "temporal")
SET_ORDER = ("INACTIVE", "ACTIVE", "INACTIVE|ACTIVE")
SET_LABEL = {
    "INACTIVE": "{INACTIVE}",
    "ACTIVE": "{ACTIVE}",
    "INACTIVE|ACTIVE": "{both} - uncertain",
}


def prediction_path(split: str, model: str = "morgan_family") -> Path:
    return PREDICTION_DIR / f"baseline_predictions_{split}_{model}.csv"


def summarise_split(frame: pd.DataFrame) -> list[dict]:
    """Per conformal set: count, point accuracy, and whether the set covered truth."""
    required = {"label", "predicted_label", "conformal_set"}
    missing = required - set(frame.columns)
    if missing:
        raise ValueError(f"Prediction file missing columns: {sorted(missing)}")

    rows = []
    for conformal_set in SET_ORDER:
        subset = frame[frame["conformal_set"] == conformal_set]
        if subset.empty:
            continue
        point_correct = subset["label"].eq(subset["predicted_label"])
        in_set = subset.apply(
            lambda row: row["label"] in str(row["conformal_set"]).split("|"), axis=1
        )
        rows.append(
            {
                "conformal_set": conformal_set,
                "display": SET_LABEL[conformal_set],
                "n": int(len(subset)),
                "share_of_test_percent": round(100 * len(subset) / len(frame), 1),
                "point_accuracy_percent": round(100 * float(point_correct.mean()), 1),
                "set_coverage_percent": round(100 * float(in_set.mean()), 1),
            }
        )
    return rows


def signal_gap(rows: list[dict]) -> float | None:
    """Accuracy of the best singleton set minus accuracy of the uncertain set."""
    singles = [r for r in rows if r["conformal_set"] in ("ACTIVE", "INACTIVE")]
    uncertain = next(
        (r for r in rows if r["conformal_set"] == "INACTIVE|ACTIVE"), None
    )
    if not singles or uncertain is None:
        return None
    best = max(r["point_accuracy_percent"] for r in singles)
    return round(best - uncertain["point_accuracy_percent"], 1)


def main() -> None:
    results: dict[str, dict] = {}
    missing: list[str] = []

    for split in SPLITS:
        path = prediction_path(split)
        if not path.exists():
            missing.append(str(path.relative_to(PROJECT_ROOT)))
            continue
        frame = pd.read_csv(path)
        rows = summarise_split(frame)
        results[split] = {
            "n_test": int(len(frame)),
            "rows": rows,
            "signal_gap_percentage_points": signal_gap(rows),
        }

    if not results:
        raise SystemExit(
            "No prediction files found. Expected files like "
            f"{prediction_path('random').relative_to(PROJECT_ROOT)}"
        )

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    lines = [
        "# Does the conformal state predict accuracy?",
        "",
        "Computed from the committed baseline prediction files. "
        "`point_accuracy` is how often the point prediction matched the true label; "
        "`set_coverage` is how often the true label was inside the prediction set "
        "(trivially 100% for two-label sets).",
        "",
    ]
    for split, payload in results.items():
        gap = payload["signal_gap_percentage_points"]
        lines += [
            f"## {split} split  (n = {payload['n_test']:,})",
            "",
            "| Conformal set | n | Share of test | Point accuracy | Set coverage |",
            "|---|---:|---:|---:|---:|",
        ]
        for row in payload["rows"]:
            lines.append(
                f"| {row['display']} | {row['n']:,} | {row['share_of_test_percent']}% "
                f"| {row['point_accuracy_percent']}% | {row['set_coverage_percent']}% |"
            )
        lines += [
            "",
            f"Signal gap (best singleton minus uncertain): "
            f"**{gap if gap is not None else 'n/a'} percentage points**",
            "",
        ]

    if missing:
        lines += ["## Not found", ""] + [f"- `{p}`" for p in missing] + [""]

    (OUTPUT_DIR / "uncertainty_vs_accuracy.md").write_text(
        "\n".join(lines), encoding="utf-8"
    )
    (OUTPUT_DIR / "uncertainty_vs_accuracy.json").write_text(
        json.dumps(
            {"splits": results, "missing_inputs": missing}, indent=2
        ),
        encoding="utf-8",
    )

    print("\n".join(lines))
    print(f"\nWrote {OUTPUT_DIR.relative_to(PROJECT_ROOT)}/uncertainty_vs_accuracy.md")


if __name__ == "__main__":
    main()
