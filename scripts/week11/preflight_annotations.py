from __future__ import annotations

"""Read-only preflight checks for the Week 11 annotation package.

The validator never regenerates, rewrites or freezes an annotation sheet. It
fails closed before handoff, before adjudication is finalized, and before the
matched-budget evaluator consumes the final gold sheet.
"""

import argparse
import hashlib
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd

from scripts.week10.evaluate_retrieval import (
    PUBLICATION_WORK_GROUPS,
    assign_work_ids,
)
from scripts.week11.compute_annotation_agreement import (
    CATEGORY_LABELS,
    DIRECTION_LABELS,
    FULL_TEXT_LABELS,
    build_disagreements,
    select_analysis_pairs,
    validate_complete as validate_annotation_completeness,
)
from scripts.week11.finalize_annotations import (
    ADJUDICATION_REQUIRED,
    FINAL_COLUMNS,
)
from scripts.week11.prepare_independent_annotations import (
    ANNOTATION_COLUMNS,
    LABEL_COLUMNS,
)


STAGES = ("handoff", "final", "adjudication")
FORBIDDEN_COLUMNS = {
    "strategy",
    "strategy_code",
    "retrieval_intent",
    "intent",
    "policy",
    "anchor_tier",
    "prediction_confidence",
    "confidence",
    "work_group_id",
    "work_id",
}
EXPECTED_PAIR_COUNT = 48
EXPECTED_SUBSET_SIZE = 20
EXPECTED_WORK_COUNT = 47
DUPLICATE_RECORD_IDS = tuple(PUBLICATION_WORK_GROUPS)
PROVENANCE_VALUES = {"ADJUDICATED", "SINGLE_ANNOTATOR"}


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


def load_csv(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, dtype=str).fillna("")


def resolve_manifest_path(run_dir: Path, value: str) -> Path:
    path = Path(value)
    if path.is_absolute():
        return path
    project_path = PROJECT_ROOT / path
    if project_path.exists():
        return project_path
    run_path = run_dir / path
    if run_path.exists():
        return run_path
    if path.parts and path.parts[0] in {
        "outputs",
        "data",
        "reports",
        "docs",
        "scripts",
        "src",
        "tests",
    }:
        return project_path
    return run_path


def manifest_shape_errors(
    manifest: dict,
    expected_pair_count: int = EXPECTED_PAIR_COUNT,
    expected_subset_size: int = EXPECTED_SUBSET_SIZE,
) -> list[str]:
    errors: list[str] = []
    for key in ("pair_count", "subset_size", "source_sheet", "source_sheet_sha256"):
        if key not in manifest:
            errors.append(f"Manifest is missing required key: {key}")
    if manifest.get("pair_count") != expected_pair_count:
        errors.append(
            f"Manifest pair_count is {manifest.get('pair_count')}; "
            f"expected {expected_pair_count}."
        )
    if manifest.get("subset_size") != expected_subset_size:
        errors.append(
            f"Manifest subset_size is {manifest.get('subset_size')}; "
            f"expected {expected_subset_size}."
        )
    annotators = manifest.get("annotators")
    if not isinstance(annotators, list) or len(annotators) != 2:
        errors.append("Manifest must record exactly two annotators.")
    return errors


def manifest_hash_errors(
    run_dir: Path,
    manifest: dict,
    include_mutable_annotation_files: bool,
) -> list[str]:
    errors: list[str] = []
    mutable = {"annotator_a", "annotator_b", "subset_sheet"}

    source_path = resolve_manifest_path(run_dir, manifest.get("source_sheet", ""))
    if not source_path.exists():
        errors.append(f"Source sheet not found: {source_path}")
    elif sha256_file(source_path) != manifest.get("source_sheet_sha256"):
        errors.append(f"Source sheet hash mismatch: {source_path}")

    for key, info in manifest.get("files", {}).items():
        if not include_mutable_annotation_files and key in mutable:
            continue
        path = resolve_manifest_path(run_dir, info.get("path", ""))
        if not path.exists():
            errors.append(f"Manifest file not found ({key}): {path}")
        elif sha256_file(path) != info.get("sha256"):
            errors.append(f"Manifest hash mismatch ({key}): {path}")

    for name, info in manifest.get("sealed_strategy_files", {}).items():
        path = resolve_manifest_path(run_dir, info.get("path", ""))
        if not path.exists():
            errors.append(f"Sealed strategy file not found ({name}): {path}")
        elif sha256_file(path) != info.get("sha256"):
            errors.append(f"Sealed strategy file hash mismatch ({name}): {path}")
    return errors


def basic_frame_errors(
    name: str,
    frame: pd.DataFrame,
    required_columns: set[str],
) -> list[str]:
    errors: list[str] = []
    missing = sorted(required_columns - set(frame.columns))
    if missing:
        errors.append(f"{name} is missing required columns: {missing}")
        return errors

    forbidden = sorted(FORBIDDEN_COLUMNS & set(frame.columns))
    if forbidden:
        errors.append(f"{name} leaks forbidden columns: {forbidden}")

    if frame["pair_id"].astype(str).str.strip().eq("").any():
        errors.append(f"{name} contains blank pair_id values.")
    if frame["pair_id"].duplicated().any():
        errors.append(f"{name} contains duplicate pair_id values.")
    for column in ("candidate_id", "record_id"):
        if column in frame.columns and frame[column].astype(str).str.strip().eq("").any():
            errors.append(f"{name} contains blank {column} values.")
    return errors


def duplicate_record_errors(
    owner: pd.DataFrame,
    expected_record_ids: tuple[str, ...],
) -> list[str]:
    errors: list[str] = []
    for record_id in expected_record_ids:
        count = int(owner["record_id"].eq(record_id).sum())
        if count != 1:
            errors.append(
                f"Owner sheet has {count} rows for duplicate-work record "
                f"{record_id}; expected exactly 1."
            )
    return errors


def validate_handoff_frames(
    frame_a: pd.DataFrame,
    frame_b: pd.DataFrame,
    subset_sheet: pd.DataFrame,
    subset_ids: pd.DataFrame,
    manifest: dict,
    expected_pair_count: int = EXPECTED_PAIR_COUNT,
    expected_subset_size: int = EXPECTED_SUBSET_SIZE,
    expected_work_count: int = EXPECTED_WORK_COUNT,
    duplicate_record_ids: tuple[str, ...] = DUPLICATE_RECORD_IDS,
) -> list[str]:
    errors: list[str] = []
    errors.extend(manifest_shape_errors(manifest, expected_pair_count, expected_subset_size))
    errors.extend(
        basic_frame_errors("annotator A sheet", frame_a, set(ANNOTATION_COLUMNS))
    )
    errors.extend(
        basic_frame_errors("owner sheet", frame_b, set(ANNOTATION_COLUMNS))
    )
    errors.extend(
        basic_frame_errors("subset sheet", subset_sheet, set(ANNOTATION_COLUMNS))
    )
    errors.extend(basic_frame_errors("subset IDs", subset_ids, {"pair_id"}))
    if any("is missing required columns" in error for error in errors):
        return errors

    if len(frame_a) != expected_pair_count:
        errors.append(f"Annotator A sheet has {len(frame_a)} rows; expected {expected_pair_count}.")
    if len(frame_b) != expected_pair_count:
        errors.append(f"Owner sheet has {len(frame_b)} rows; expected {expected_pair_count}.")
    if len(subset_sheet) != expected_subset_size:
        errors.append(
            f"Subset sheet has {len(subset_sheet)} rows; expected {expected_subset_size}."
        )
    if len(subset_ids) != expected_subset_size:
        errors.append(
            f"Subset ID file has {len(subset_ids)} rows; expected {expected_subset_size}."
        )

    pair_ids_a = set(frame_a["pair_id"])
    pair_ids_b = set(frame_b["pair_id"])
    pair_ids_subset = set(subset_sheet["pair_id"])
    pair_ids_file = set(subset_ids["pair_id"])
    if pair_ids_a != pair_ids_b:
        errors.append("Annotator A and owner sheets do not contain the same pair IDs.")
    if pair_ids_subset != pair_ids_file:
        errors.append("Subset sheet and subset ID file do not contain the same pair IDs.")
    if not pair_ids_subset.issubset(pair_ids_a):
        errors.append("Subset pair IDs are not a subset of the annotator A sheet.")

    annotators = manifest.get("annotators", ["", ""])
    expected_annotators = {
        "annotator A sheet": annotators[0],
        "owner sheet": annotators[1],
        "subset sheet": annotators[0],
    }
    for name, frame in (
        ("annotator A sheet", frame_a),
        ("owner sheet", frame_b),
        ("subset sheet", subset_sheet),
    ):
        if "annotator" not in frame.columns:
            continue
        expected = expected_annotators[name]
        if not frame["annotator"].eq(expected).all():
            errors.append(f"{name} annotator field must be {expected!r} on every row.")

    for name, frame in (
        ("annotator A sheet", frame_a),
        ("owner sheet", frame_b),
        ("subset sheet", subset_sheet),
    ):
        if "annotation_status" in frame.columns and not frame["annotation_status"].eq("PENDING").all():
            errors.append(f"{name} contains rows that are not PENDING.")
        nonblank = [
            column
            for column in LABEL_COLUMNS
            if column in frame.columns and frame[column].astype(str).str.strip().ne("").any()
        ]
        if nonblank:
            errors.append(f"{name} already contains labels in columns: {nonblank}")

    if "candidate_id" in frame_b.columns and "record_id" in frame_b.columns:
        works = assign_work_ids(frame_b)
        unique_works = int(works["work_id"].nunique())
        if unique_works != expected_work_count:
            errors.append(
                f"Owner sheet covers {unique_works} distinct works; "
                f"expected {expected_work_count}."
            )
        errors.extend(duplicate_record_errors(frame_b, duplicate_record_ids))
    return errors


def validate_final_frame(
    final: pd.DataFrame,
    manifest: dict,
    owner: pd.DataFrame | None = None,
    expected_pair_count: int = EXPECTED_PAIR_COUNT,
    expected_work_count: int = EXPECTED_WORK_COUNT,
    duplicate_record_ids: tuple[str, ...] = DUPLICATE_RECORD_IDS,
) -> tuple[list[str], list[str]]:
    errors = basic_frame_errors("final gold sheet", final, set(FINAL_COLUMNS))
    warnings: list[str] = []
    if errors:
        return errors, warnings

    if len(final) != expected_pair_count:
        errors.append(f"Final sheet has {len(final)} rows; expected {expected_pair_count}.")
    if owner is not None and set(final["pair_id"]) != set(owner["pair_id"]):
        errors.append("Final sheet pair IDs do not match the owner sheet.")

    final["direction_label"] = final["direction_label"].astype(str).str.strip().str.upper()
    final["evidence_category"] = final["evidence_category"].astype(str).str.strip().str.upper()
    final["full_text_accessible"] = (
        final["full_text_accessible"].astype(str).str.strip().str.upper()
    )
    final["annotation_status"] = final["annotation_status"].astype(str).str.strip().str.upper()
    final["label_provenance"] = (
        final["label_provenance"].astype(str).str.strip().str.upper()
    )
    final["annotation_rationale"] = final["annotation_rationale"].astype(str).str.strip()

    invalid_direction = sorted(set(final["direction_label"]) - set(DIRECTION_LABELS))
    if invalid_direction:
        errors.append(f"Final sheet has invalid direction labels: {invalid_direction}")
    invalid_category = sorted(set(final["evidence_category"]) - set(CATEGORY_LABELS))
    if invalid_category:
        errors.append(f"Final sheet has invalid evidence categories: {invalid_category}")
    invalid_access = sorted(set(final["full_text_accessible"]) - set(FULL_TEXT_LABELS))
    if invalid_access:
        errors.append(f"Final sheet has invalid full_text_accessible values: {invalid_access}")
    invalid_provenance = sorted(set(final["label_provenance"]) - PROVENANCE_VALUES)
    if invalid_provenance:
        errors.append(f"Final sheet has invalid label_provenance values: {invalid_provenance}")

    if final["annotation_rationale"].eq("").any():
        errors.append("Final sheet has blank annotation_rationale values.")
    if not final["annotation_status"].eq("COMPLETE").all():
        errors.append("Final sheet contains rows that are not COMPLETE.")

    if "full_text_access_note" in final.columns:
        missing_notes = final[
            final["full_text_accessible"].eq("NO")
            & final["full_text_access_note"].astype(str).str.strip().eq("")
        ]
        if not missing_notes.empty:
            warnings.append(
                "Final sheet has inaccessible full texts without an access note for: "
                f"{missing_notes['pair_id'].tolist()[:10]}"
            )

    if "candidate_id" in final.columns and "record_id" in final.columns:
        works = assign_work_ids(final)
        unique_works = int(works["work_id"].nunique())
        if unique_works != expected_work_count:
            errors.append(
                f"Final sheet covers {unique_works} distinct works; "
                f"expected {expected_work_count}."
            )
        errors.extend(duplicate_record_errors(final, duplicate_record_ids))
    return errors, warnings


def validate_adjudication_frames(
    adjudication: pd.DataFrame,
    frame_a: pd.DataFrame,
    frame_b: pd.DataFrame,
    subset_ids: list[str] | None = None,
) -> list[str]:
    errors = basic_frame_errors(
        "adjudication file",
        adjudication,
        set(ADJUDICATION_REQUIRED),
    )
    if errors:
        return errors

    try:
        validate_annotation_completeness(frame_b, "annotator B")
        analysis_pairs, _ = select_analysis_pairs(frame_a, frame_b, subset_ids)
        analysis_a = frame_a[frame_a["pair_id"].isin(analysis_pairs)].copy()
        validate_annotation_completeness(analysis_a, "annotator A analysis pairs")
        merged = frame_a.merge(
            frame_b,
            on="pair_id",
            how="inner",
            suffixes=("_a", "_b"),
            validate="one_to_one",
        )
        merged = merged[merged["pair_id"].isin(analysis_pairs)].copy()
        if merged.empty:
            raise ValueError("No common complete annotation pairs to adjudicate.")
        expected = build_disagreements(merged)
    except ValueError as exc:
        return [str(exc)]

    adjudication["final_direction_label"] = (
        adjudication["final_direction_label"].astype(str).str.strip().str.upper()
    )
    adjudication["final_evidence_category"] = (
        adjudication["final_evidence_category"].astype(str).str.strip().str.upper()
    )
    adjudication["final_annotation_rationale"] = (
        adjudication["final_annotation_rationale"].astype(str).str.strip()
    )

    invalid_direction = sorted(
        set(adjudication["final_direction_label"]) - set(DIRECTION_LABELS)
    )
    if invalid_direction:
        errors.append(f"Adjudication has invalid final direction labels: {invalid_direction}")
    invalid_category = sorted(
        set(adjudication["final_evidence_category"]) - set(CATEGORY_LABELS)
    )
    if invalid_category:
        errors.append(f"Adjudication has invalid final evidence categories: {invalid_category}")
    if adjudication["final_annotation_rationale"].eq("").any():
        errors.append("Adjudication has blank final_annotation_rationale values.")

    expected_ids = set(expected["pair_id"])
    actual_ids = set(adjudication["pair_id"])
    missing = sorted(expected_ids - actual_ids)
    extra = sorted(actual_ids - expected_ids)
    if missing:
        errors.append(f"Adjudication is missing disagreement rows: {missing[:10]}")
    if extra:
        errors.append(f"Adjudication contains non-disagreement rows: {extra[:10]}")
    return errors


def validate_package(
    run_dir: Path,
    stage: str,
    manifest: dict | None = None,
    expected_pair_count: int = EXPECTED_PAIR_COUNT,
    expected_subset_size: int = EXPECTED_SUBSET_SIZE,
    expected_work_count: int = EXPECTED_WORK_COUNT,
    duplicate_record_ids: tuple[str, ...] = DUPLICATE_RECORD_IDS,
) -> dict:
    if stage not in STAGES:
        raise ValueError(f"Unknown stage: {stage}")

    manifest_path = run_dir / "annotation_setup_manifest.json"
    if manifest is None:
        if not manifest_path.exists():
            return {
                "ok": False,
                "stage": stage,
                "run_dir": str(run_dir),
                "errors": [f"Setup manifest not found: {manifest_path}"],
                "warnings": [],
                "summary": {},
            }
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    errors = manifest_shape_errors(manifest, expected_pair_count, expected_subset_size)
    errors.extend(
        manifest_hash_errors(
            run_dir,
            manifest,
            include_mutable_annotation_files=stage == "handoff",
        )
    )

    paths = {
        "annotator_a": run_dir / "retrieval_annotation_abhishek.csv",
        "annotator_b": run_dir / "retrieval_annotation_owner.csv",
        "subset_sheet": run_dir / "retrieval_annotation_abhishek_20.csv",
        "subset_ids": run_dir / "annotation_kappa_subset_20_ids.csv",
        "final": run_dir / "retrieval_annotation_final.csv",
        "adjudication": run_dir / "annotation_disagreements.csv",
        "summary": run_dir / "annotation_finalization.json",
    }
    required = ["annotator_a", "annotator_b"]
    if stage == "handoff":
        required.extend(["subset_sheet", "subset_ids"])
    elif stage == "final":
        required.append("final")
    elif stage == "adjudication":
        required.extend(["subset_ids", "adjudication"])

    missing_files = [name for name in required if not paths[name].exists()]
    for name in missing_files:
        errors.append(f"Required file not found ({name}): {paths[name]}")
    if errors:
        return {
            "ok": False,
            "stage": stage,
            "run_dir": str(run_dir),
            "errors": errors,
            "warnings": [],
            "summary": {},
        }

    warnings: list[str] = []
    if stage == "handoff":
        frame_a = load_csv(paths["annotator_a"])
        frame_b = load_csv(paths["annotator_b"])
        subset_sheet = load_csv(paths["subset_sheet"])
        subset_ids = load_csv(paths["subset_ids"])
        errors.extend(
            validate_handoff_frames(
                frame_a,
                frame_b,
                subset_sheet,
                subset_ids,
                manifest,
                expected_pair_count,
                expected_subset_size,
                expected_work_count,
                duplicate_record_ids,
            )
        )
        summary = {
            "annotator_rows": int(len(frame_a)),
            "owner_rows": int(len(frame_b)),
            "subset_rows": int(len(subset_sheet)),
            "subset_ids": int(len(subset_ids)),
            "distinct_works": (
                int(assign_work_ids(frame_b)["work_id"].nunique())
                if "record_id" in frame_b.columns
                else None
            ),
        }
    elif stage == "final":
        final = load_csv(paths["final"])
        owner = load_csv(paths["annotator_b"]) if paths["annotator_b"].exists() else None
        final_errors, warnings = validate_final_frame(
            final,
            manifest,
            owner,
            expected_pair_count,
            expected_work_count,
            duplicate_record_ids,
        )
        errors.extend(final_errors)
        summary = {
            "final_rows": int(len(final)),
            "provenance_counts": (
                final["label_provenance"].value_counts().to_dict()
                if "label_provenance" in final.columns
                else {}
            ),
        }
        if paths["summary"].exists():
            final_summary = json.loads(paths["summary"].read_text(encoding="utf-8"))
            if final_summary.get("output_sha256") != sha256_file(paths["final"]):
                errors.append("annotation_finalization.json hash does not match final sheet.")
    else:
        frame_a = load_csv(paths["annotator_a"])
        frame_b = load_csv(paths["annotator_b"])
        adjudication = load_csv(paths["adjudication"])
        subset_ids = load_csv(paths["subset_ids"])["pair_id"].tolist()
        errors.extend(
            validate_adjudication_frames(adjudication, frame_a, frame_b, subset_ids)
        )
        summary = {
            "adjudication_rows": int(len(adjudication)),
            "owner_rows": int(len(frame_b)),
        }

    return {
        "ok": not errors,
        "stage": stage,
        "run_dir": str(run_dir),
        "errors": errors,
        "warnings": warnings,
        "summary": summary,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, default=None)
    parser.add_argument("--stage", choices=STAGES, default="handoff")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    run_dir = args.run_dir if args.run_dir is not None else latest_run_dir()
    result = validate_package(run_dir, args.stage)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    raise SystemExit(0 if result["ok"] else 1)


if __name__ == "__main__":
    main()
