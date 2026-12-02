from __future__ import annotations

"""Compute inter-annotator agreement on frozen blinded annotation sheets."""

import argparse
import json
import math
import sys
import warnings
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd
from sklearn.exceptions import UndefinedMetricWarning
from sklearn.metrics import cohen_kappa_score, confusion_matrix


DIRECTION_LABELS = ["SUPPORT", "CONTRADICT", "UNKNOWN"]
CATEGORY_LABELS = ["MECHANISTIC", "DISEASE_CONTEXT", "COUNTER", "SAFETY", "OTHER"]
FULL_TEXT_LABELS = {"YES", "NO"}
REQUIRED_COLUMNS = {
    "pair_id",
    "candidate_id",
    "record_id",
    "evidence_category",
    "direction_label",
    "annotation_rationale",
    "full_text_accessible",
}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def latest_run_dir() -> Path:
    base = PROJECT_ROOT / "outputs/week11/retrieval_runs"
    candidates = sorted(
        path
        for path in base.glob("*")
        if (path / "retrieval_annotation_owner.csv").exists()
        or (path / "retrieval_annotation_sheet.csv").exists()
    )
    if not candidates:
        raise SystemExit(f"No annotation run found under {base}")
    return candidates[-1]


def load_sheet(path: Path) -> pd.DataFrame:
    frame = pd.read_csv(path, dtype=str).fillna("")
    missing = sorted(REQUIRED_COLUMNS - set(frame.columns))
    if missing:
        raise ValueError(f"{path} is missing required columns: {missing}")
    if frame["pair_id"].duplicated().any():
        raise ValueError(f"{path} contains duplicate pair_id values.")
    for column in ("evidence_category", "direction_label", "full_text_accessible"):
        frame[column] = frame[column].str.strip().str.upper()
    frame["annotation_rationale"] = frame["annotation_rationale"].str.strip()
    if "full_text_access_note" not in frame.columns:
        frame["full_text_access_note"] = ""
    frame["full_text_access_note"] = frame["full_text_access_note"].str.strip()
    return frame


def validate_complete(frame: pd.DataFrame, name: str) -> None:
    invalid_direction = sorted(
        set(frame["direction_label"]) - set(DIRECTION_LABELS) - {""}
    )
    if invalid_direction:
        raise ValueError(f"{name} has invalid direction labels: {invalid_direction}")
    invalid_category = sorted(
        set(frame["evidence_category"]) - set(CATEGORY_LABELS) - {""}
    )
    if invalid_category:
        raise ValueError(f"{name} has invalid evidence categories: {invalid_category}")
    invalid_full_text = sorted(
        set(frame["full_text_accessible"]) - FULL_TEXT_LABELS - {""}
    )
    if invalid_full_text:
        raise ValueError(f"{name} has invalid full_text_accessible values: {invalid_full_text}")

    incomplete = frame[
        ~frame["direction_label"].isin(DIRECTION_LABELS)
        | ~frame["evidence_category"].isin(CATEGORY_LABELS)
        | frame["annotation_rationale"].eq("")
        | ~frame["full_text_accessible"].isin(FULL_TEXT_LABELS)
    ]
    if not incomplete.empty:
        raise ValueError(
            f"{name} has incomplete rows; fill label, category, full_text_accessible "
            f"and rationale for: {incomplete['pair_id'].tolist()[:10]}"
        )


def complete_pair_ids(frame: pd.DataFrame) -> set[str]:
    complete = frame[
        frame["direction_label"].isin(DIRECTION_LABELS)
        & frame["evidence_category"].isin(CATEGORY_LABELS)
        & frame["annotation_rationale"].ne("")
        & frame["full_text_accessible"].isin(FULL_TEXT_LABELS)
    ]
    return set(complete["pair_id"])


def select_analysis_pairs(
    frame_a: pd.DataFrame,
    frame_b: pd.DataFrame,
    subset_ids: list[str] | None,
) -> tuple[list[str], bool]:
    common = complete_pair_ids(frame_a) & complete_pair_ids(frame_b)
    owner_pairs = set(frame_b["pair_id"])
    if common == owner_pairs:
        return sorted(common), False
    if subset_ids and set(subset_ids).issubset(common):
        return sorted(subset_ids), True
    raise ValueError(
        "Annotators must both complete all owner pairs, or both complete the "
        "pre-drawn fallback subset. "
        f"Common complete: {len(common)}; owner pairs: {len(owner_pairs)}; "
        f"subset: {len(subset_ids or [])}."
    )


def safe_float(value: float) -> float | None:
    if value is None or math.isnan(float(value)):
        return None
    return float(value)


def label_counts(series: pd.Series, labels: list[str]) -> dict[str, int]:
    counts = series.value_counts().to_dict()
    return {label: int(counts.get(label, 0)) for label in labels}


def agreement_block(
    frame: pd.DataFrame,
    label_a: str,
    label_b: str,
    labels: list[str],
) -> dict:
    values_a = frame[label_a]
    values_b = frame[label_b]
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", category=UndefinedMetricWarning)
        kappa = safe_float(cohen_kappa_score(values_a, values_b, labels=labels))
    return {
        "labels": labels,
        "kappa": kappa,
        "kappa_defined": kappa is not None,
        "kappa_note": (
            None
            if kappa is not None
            else "Kappa is undefined because fewer than two labels occur in common."
        ),
        "observed_agreement": float((values_a == values_b).mean()),
        "confusion_matrix": confusion_matrix(values_a, values_b, labels=labels).tolist(),
        "confusion_matrix_orientation": "rows=annotator_a, columns=annotator_b",
        "annotator_a_label_counts": label_counts(values_a, labels),
        "annotator_b_label_counts": label_counts(values_b, labels),
    }


def build_disagreements(frame: pd.DataFrame) -> pd.DataFrame:
    mask = (
        frame["direction_label_a"].ne(frame["direction_label_b"])
        | frame["evidence_category_a"].ne(frame["evidence_category_b"])
    )
    rows = frame.loc[mask].copy()
    columns = [
        "pair_id",
        "candidate_id",
        "record_id",
        "drug_name",
        "gene_symbol",
        "disease_name",
        "title",
        "source_url",
        "direction_label_a",
        "direction_label_b",
        "evidence_category_a",
        "evidence_category_b",
        "annotation_rationale_a",
        "annotation_rationale_b",
        "full_text_accessible_a",
        "full_text_accessible_b",
        "final_direction_label",
        "final_evidence_category",
        "final_annotation_rationale",
        "adjudication_note",
        "adjudicator",
        "annotation_status",
    ]
    work = pd.DataFrame(columns=columns)
    metadata_sources = {
        "drug_name": "drug_name_a",
        "gene_symbol": "gene_symbol_a",
        "disease_name": "disease_name_a",
        "title": "title_a",
        "source_url": "source_url_a",
    }
    for column in columns:
        source = metadata_sources.get(column, column)
        if source in rows.columns:
            work[column] = rows[source].values
    for column in (
        "final_direction_label",
        "final_evidence_category",
        "final_annotation_rationale",
        "adjudication_note",
        "adjudicator",
    ):
        work[column] = ""
    work["annotation_status"] = "PENDING"
    return work[columns]


def compute_agreement(
    frame_a: pd.DataFrame,
    frame_b: pd.DataFrame,
    subset_ids: list[str] | None = None,
) -> tuple[dict, pd.DataFrame]:
    validate_complete(frame_a, "annotator A")
    validate_complete(frame_b, "annotator B")
    analysis_pairs, subset_used = select_analysis_pairs(frame_a, frame_b, subset_ids)
    merged = frame_a.merge(
        frame_b,
        on="pair_id",
        how="inner",
        suffixes=("_a", "_b"),
        validate="one_to_one",
    )
    merged = merged[merged["pair_id"].isin(analysis_pairs)].copy()
    if merged.empty:
        raise ValueError("No common complete annotation pairs to compare.")

    owner_no = int(frame_b["full_text_accessible"].eq("NO").sum())
    both_no = int(
        (
            merged["full_text_accessible_a"].eq("NO")
            & merged["full_text_accessible_b"].eq("NO")
        ).sum()
    )
    either_no = int(
        (
            merged["full_text_accessible_a"].eq("NO")
            | merged["full_text_accessible_b"].eq("NO")
        ).sum()
    )
    both_yes = int(
        (
            merged["full_text_accessible_a"].eq("YES")
            & merged["full_text_accessible_b"].eq("YES")
        ).sum()
    )

    disagreements = build_disagreements(merged)
    report = {
        "generated_at_utc": utc_now(),
        "n_pairs": int(len(merged)),
        "subset_used": bool(subset_used),
        "subset_size": int(len(subset_ids or [])),
        "subset_pair_ids": sorted(subset_ids or []),
        "direction": agreement_block(
            merged,
            "direction_label_a",
            "direction_label_b",
            DIRECTION_LABELS,
        ),
        "evidence_category": agreement_block(
            merged,
            "evidence_category_a",
            "evidence_category_b",
            CATEGORY_LABELS,
        ),
        "full_text_access": {
            "annotator_a_no": int(merged["full_text_accessible_a"].eq("NO").sum()),
            "annotator_b_no": int(merged["full_text_accessible_b"].eq("NO").sum()),
            "either_annotator_no": either_no,
            "both_annotators_no": both_no,
            "both_annotators_yes": both_yes,
            "owner_all_pairs_no": owner_no,
            "owner_all_pairs": int(len(frame_b)),
        },
        "disagreement_count": int(len(disagreements)),
        "disagreement_rule": (
            "A pair is a disagreement when direction_label or evidence_category differs."
        ),
    }
    return report, disagreements


def expected_pair_count(run_dir: Path) -> int | None:
    manifest_path = run_dir / "annotation_setup_manifest.json"
    if not manifest_path.exists():
        return None
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    return int(manifest["pair_count"])


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, default=None)
    parser.add_argument("--annotator-a", type=Path, default=None)
    parser.add_argument("--annotator-b", type=Path, default=None)
    parser.add_argument("--subset-ids", type=Path, default=None)
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--disagreements", type=Path, default=None)
    args = parser.parse_args()
    if args.run_dir is None:
        args.run_dir = latest_run_dir()
    if args.annotator_a is None:
        args.annotator_a = args.run_dir / "retrieval_annotation_abhishek.csv"
    if args.annotator_b is None:
        args.annotator_b = args.run_dir / "retrieval_annotation_owner.csv"
    if args.subset_ids is None:
        candidate = args.run_dir / "annotation_kappa_subset_20_ids.csv"
        args.subset_ids = candidate if candidate.exists() else None
    if args.output is None:
        args.output = args.run_dir / "annotation_agreement.json"
    if args.disagreements is None:
        args.disagreements = args.run_dir / "annotation_disagreements.csv"
    return args


def main() -> None:
    args = parse_args()
    for path in (args.annotator_a, args.annotator_b):
        if not path.exists():
            raise SystemExit(f"Annotation sheet not found: {path}")
    subset_ids = None
    if args.subset_ids is not None:
        if not args.subset_ids.exists():
            raise SystemExit(f"Subset ID file not found: {args.subset_ids}")
        subset_ids = pd.read_csv(args.subset_ids, dtype=str).fillna("")["pair_id"].tolist()

    frame_a = load_sheet(args.annotator_a)
    frame_b = load_sheet(args.annotator_b)
    expected = expected_pair_count(args.run_dir)
    if expected is not None and len(frame_b) != expected:
        raise SystemExit(
            f"Owner sheet has {len(frame_b)} pairs; setup manifest expects {expected}. "
            "The owner must annotate every pair."
        )
    report, disagreements = compute_agreement(frame_a, frame_b, subset_ids)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.disagreements.parent.mkdir(parents=True, exist_ok=True)
    report["annotator_a"] = str(args.annotator_a)
    report["annotator_b"] = str(args.annotator_b)
    report["disagreements_path"] = str(args.disagreements)
    args.output.write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    disagreements.to_csv(args.disagreements, index=False, encoding="utf-8")

    print(json.dumps(report, indent=2, ensure_ascii=False))
    print(f"Saved agreement report to {args.output}")
    print(f"Saved disagreements to {args.disagreements}")


if __name__ == "__main__":
    main()
