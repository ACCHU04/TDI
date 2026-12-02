from __future__ import annotations

"""Adjudicate disagreements and build the canonical annotated gold sheet."""

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd

from scripts.week11.compute_annotation_agreement import (
    CATEGORY_LABELS,
    DIRECTION_LABELS,
    FULL_TEXT_LABELS,
    load_sheet,
    validate_complete,
)


FINAL_COLUMNS = [
    "pair_id",
    "candidate_id",
    "drug_name",
    "gene_symbol",
    "disease_name",
    "record_id",
    "title",
    "abstract",
    "publication_year",
    "journal",
    "source_url",
    "full_text_accessible",
    "full_text_access_note",
    "evidence_category",
    "direction_label",
    "annotation_rationale",
    "label_provenance",
    "annotator",
    "annotation_status",
]
ADJUDICATION_REQUIRED = {
    "pair_id",
    "final_direction_label",
    "final_evidence_category",
    "final_annotation_rationale",
}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def latest_run_dir() -> Path:
    base = PROJECT_ROOT / "outputs/week11/retrieval_runs"
    candidates = sorted(
        path
        for path in base.glob("*")
        if (path / "retrieval_annotation_owner.csv").exists()
    )
    if not candidates:
        raise SystemExit(f"No owner annotation sheet found under {base}")
    return candidates[-1]


def load_adjudication(path: Path | None) -> pd.DataFrame:
    if path is None or not path.exists():
        return pd.DataFrame(columns=sorted(ADJUDICATION_REQUIRED))
    frame = pd.read_csv(path, dtype=str).fillna("")
    if frame.empty:
        return frame
    missing = sorted(ADJUDICATION_REQUIRED - set(frame.columns))
    if missing:
        raise ValueError(f"Adjudication file is missing columns: {missing}")
    if frame["pair_id"].duplicated().any():
        raise ValueError("Adjudication file contains duplicate pair_id values.")
    frame["final_direction_label"] = (
        frame["final_direction_label"].str.strip().str.upper()
    )
    frame["final_evidence_category"] = (
        frame["final_evidence_category"].str.strip().str.upper()
    )
    frame["final_annotation_rationale"] = frame["final_annotation_rationale"].str.strip()
    if "adjudication_note" not in frame.columns:
        frame["adjudication_note"] = ""
    frame["adjudication_note"] = frame["adjudication_note"].fillna("").str.strip()
    invalid_direction = sorted(
        set(frame["final_direction_label"]) - set(DIRECTION_LABELS) - {""}
    )
    invalid_category = sorted(
        set(frame["final_evidence_category"]) - set(CATEGORY_LABELS) - {""}
    )
    if invalid_direction:
        raise ValueError(f"Invalid final direction labels: {invalid_direction}")
    if invalid_category:
        raise ValueError(f"Invalid final evidence categories: {invalid_category}")
    incomplete = frame[
        ~frame["final_direction_label"].isin(DIRECTION_LABELS)
        | ~frame["final_evidence_category"].isin(CATEGORY_LABELS)
        | frame["final_annotation_rationale"].eq("")
    ]
    if not incomplete.empty:
        raise ValueError(
            "Adjudication rows are incomplete for: "
            f"{incomplete['pair_id'].tolist()[:10]}"
        )
    return frame


def combine_full_text(owner_row: pd.Series, other_row: pd.Series | None) -> tuple[str, str]:
    owner_access = owner_row["full_text_accessible"]
    owner_note = owner_row.get("full_text_access_note", "")
    if other_row is None:
        return owner_access, owner_note
    other_access = other_row["full_text_accessible"]
    other_note = other_row.get("full_text_access_note", "")
    if "NO" in {owner_access, other_access}:
        access = "NO"
    elif "YES" in {owner_access, other_access}:
        access = "YES"
    else:
        access = owner_access
    notes = []
    if owner_note:
        notes.append(f"owner: {owner_note}")
    if other_note and other_note != owner_note:
        notes.append(f"other: {other_note}")
    return access, " | ".join(notes)


def finalize_annotations(
    frame_a: pd.DataFrame,
    frame_b: pd.DataFrame,
    adjudication: pd.DataFrame | None = None,
) -> tuple[pd.DataFrame, dict]:
    validate_complete(frame_a, "annotator A")
    validate_complete(frame_b, "annotator B")
    pair_ids_a = set(frame_a["pair_id"])
    pair_ids_b = set(frame_b["pair_id"])
    extra = sorted(pair_ids_a - pair_ids_b)
    if extra:
        raise ValueError(f"Annotator A contains pairs absent from owner sheet: {extra[:10]}")

    adjudication = adjudication if adjudication is not None else pd.DataFrame()
    adjudication_by_pair = {
        row["pair_id"]: row for _, row in adjudication.iterrows()
    }
    extra_adjudication = sorted(set(adjudication_by_pair) - pair_ids_b)
    if extra_adjudication:
        raise ValueError(
            "Adjudication contains pairs absent from owner sheet: "
            f"{extra_adjudication[:10]}"
        )

    other_by_pair = {row["pair_id"]: row for _, row in frame_a.iterrows()}
    rows = []
    agreed = 0
    resolved = 0
    provenance_counts = {"ADJUDICATED": 0, "SINGLE_ANNOTATOR": 0}
    missing_adjudication = []
    for _, owner_row in frame_b.iterrows():
        pair_id = owner_row["pair_id"]
        other_row = other_by_pair.get(pair_id)
        final_row = owner_row.to_dict()
        if other_row is None:
            final_row["evidence_category"] = owner_row["evidence_category"]
            final_row["direction_label"] = owner_row["direction_label"]
            final_row["annotation_rationale"] = owner_row["annotation_rationale"]
            final_row["label_provenance"] = "SINGLE_ANNOTATOR"
            final_row["annotator"] = "OWNER"
        else:
            same_direction = (
                owner_row["direction_label"] == other_row["direction_label"]
            )
            same_category = (
                owner_row["evidence_category"] == other_row["evidence_category"]
            )
            adjudicated_row = adjudication_by_pair.get(pair_id)
            if same_direction and same_category:
                final_row["evidence_category"] = owner_row["evidence_category"]
                final_row["direction_label"] = owner_row["direction_label"]
                final_row["annotation_rationale"] = owner_row["annotation_rationale"]
                if adjudicated_row is not None:
                    final_row["evidence_category"] = adjudicated_row[
                        "final_evidence_category"
                    ]
                    final_row["direction_label"] = adjudicated_row[
                        "final_direction_label"
                    ]
                    final_row["annotation_rationale"] = adjudicated_row[
                        "final_annotation_rationale"
                    ]
                agreed += 1
            else:
                if adjudicated_row is None:
                    missing_adjudication.append(pair_id)
                    continue
                final_row["evidence_category"] = adjudicated_row[
                    "final_evidence_category"
                ]
                final_row["direction_label"] = adjudicated_row["final_direction_label"]
                final_row["annotation_rationale"] = adjudicated_row[
                    "final_annotation_rationale"
                ]
                resolved += 1
            final_row["label_provenance"] = "ADJUDICATED"
            final_row["annotator"] = "ADJUDICATED"

        access, note = combine_full_text(owner_row, other_row)
        final_row["full_text_accessible"] = access
        final_row["full_text_access_note"] = note
        final_row["annotation_status"] = "COMPLETE"
        provenance_counts[final_row["label_provenance"]] += 1
        rows.append(final_row)

    if missing_adjudication:
        raise ValueError(
            "Disagreements need final adjudication before finalization: "
            f"{missing_adjudication[:10]}"
        )

    result = pd.DataFrame(rows)
    for column in FINAL_COLUMNS:
        if column not in result.columns:
            result[column] = ""
    result = result[FINAL_COLUMNS]
    if result["pair_id"].duplicated().any():
        raise ValueError("Final sheet contains duplicate pair_id values.")
    if result["direction_label"].eq("").any() or result["evidence_category"].eq("").any():
        raise ValueError("Final sheet contains blank labels.")

    summary = {
        "generated_at_utc": utc_now(),
        "pair_count": int(len(result)),
        "annotated_by_both": int(len(pair_ids_a & pair_ids_b)),
        "single_annotator": int(len(pair_ids_b - pair_ids_a)),
        "provenance_counts": provenance_counts,
        "agreed_pairs": int(agreed),
        "resolved_disagreements": int(resolved),
        "adjudication_rows_used": int(resolved),
        "full_text_inaccessible": int(result["full_text_accessible"].eq("NO").sum()),
        "direction_counts": {
            label: int(result["direction_label"].eq(label).sum())
            for label in DIRECTION_LABELS
        },
        "evidence_category_counts": {
            label: int(result["evidence_category"].eq(label).sum())
            for label in CATEGORY_LABELS
        },
        "provenance_rule": {
            "ADJUDICATED": "Both annotators labelled the pair; final label agreed or resolved.",
            "SINGLE_ANNOTATOR": "Only the owner labelled the pair.",
        },
    }
    return result, summary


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
    parser.add_argument("--adjudication", type=Path, default=None)
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--summary", type=Path, default=None)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    if args.run_dir is None:
        args.run_dir = latest_run_dir()
    if args.annotator_a is None:
        args.annotator_a = args.run_dir / "retrieval_annotation_abhishek.csv"
    if args.annotator_b is None:
        args.annotator_b = args.run_dir / "retrieval_annotation_owner.csv"
    if args.adjudication is None:
        candidate = args.run_dir / "annotation_disagreements.csv"
        args.adjudication = candidate if candidate.exists() else None
    if args.output is None:
        args.output = args.run_dir / "retrieval_annotation_final.csv"
    if args.summary is None:
        args.summary = args.run_dir / "annotation_finalization.json"
    return args


def main() -> None:
    args = parse_args()
    for path in (args.annotator_a, args.annotator_b):
        if not path.exists():
            raise SystemExit(f"Annotation sheet not found: {path}")
    if args.output.exists() and not args.force:
        raise SystemExit(f"Final sheet already exists; pass --force: {args.output}")
    if args.summary.exists() and not args.force:
        raise SystemExit(f"Summary already exists; pass --force: {args.summary}")

    frame_a = load_sheet(args.annotator_a)
    frame_b = load_sheet(args.annotator_b)
    expected = expected_pair_count(args.run_dir)
    if expected is not None and len(frame_b) != expected:
        raise SystemExit(
            f"Owner sheet has {len(frame_b)} pairs; setup manifest expects {expected}. "
            "The owner must annotate every pair."
        )
    adjudication = load_adjudication(args.adjudication)
    result, summary = finalize_annotations(frame_a, frame_b, adjudication)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.summary.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(args.output, index=False, encoding="utf-8")
    summary.update(
        {
            "annotator_a": str(args.annotator_a),
            "annotator_b": str(args.annotator_b),
            "adjudication": str(args.adjudication) if args.adjudication else None,
            "output": str(args.output),
            "output_sha256": sha256_file(args.output),
            "annotator_a_sha256": sha256_file(args.annotator_a),
            "annotator_b_sha256": sha256_file(args.annotator_b),
        }
    )
    args.summary.write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    print(json.dumps(summary, indent=2, ensure_ascii=False))
    print(f"Saved final gold sheet to {args.output}")
    print(f"Saved finalization summary to {args.summary}")


if __name__ == "__main__":
    main()
