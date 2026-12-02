from __future__ import annotations

"""Create two blinded annotation copies, a pre-drawn 20-pair subset and hashes."""

import argparse
import hashlib
import json
import random
import sys
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd


ANNOTATION_COLUMNS = [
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
    "annotator",
    "annotation_status",
]
LABEL_COLUMNS = [
    "full_text_accessible",
    "full_text_access_note",
    "evidence_category",
    "direction_label",
    "annotation_rationale",
]
PRIVATE_FILES = ("retrieval_strategy_key.csv", "retrieval_strategy_manifest.csv")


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
        if (path / "retrieval_annotation_sheet.csv").exists()
    )
    if not candidates:
        raise SystemExit(f"No annotation sheet found under {base}")
    return candidates[-1]


def load_source_sheet(path: Path) -> pd.DataFrame:
    frame = pd.read_csv(path, dtype=str).fillna("")
    required = {"candidate_id", "record_id"}
    missing = sorted(required - set(frame.columns))
    if missing:
        raise ValueError(f"Source sheet missing required columns: {missing}")
    if frame.duplicated(["candidate_id", "record_id"]).any():
        raise ValueError("Source sheet has duplicate candidate-publication pairs.")
    if "pair_id" not in frame.columns:
        frame["pair_id"] = frame["candidate_id"] + "::" + frame["record_id"]
    if frame["pair_id"].duplicated().any():
        raise ValueError("Source sheet has duplicate pair_id values.")
    for column in ANNOTATION_COLUMNS:
        if column not in frame.columns:
            frame[column] = ""
    if frame["direction_label"].str.strip().ne("").any():
        raise ValueError("Source sheet already contains direction labels.")
    if frame["evidence_category"].str.strip().ne("").any():
        raise ValueError("Source sheet already contains evidence categories.")
    return frame


def blinded_copy(frame: pd.DataFrame, annotator: str) -> pd.DataFrame:
    copy = frame[ANNOTATION_COLUMNS].copy()
    for column in LABEL_COLUMNS:
        copy[column] = ""
    copy["annotator"] = annotator
    copy["annotation_status"] = "PENDING"
    return copy


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, default=None)
    parser.add_argument("--input", type=Path, default=None)
    parser.add_argument("--output-dir", type=Path, default=None)
    parser.add_argument("--subset-size", type=int, default=20)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--annotator-a", default="ABHISHEK")
    parser.add_argument("--annotator-b", default="OWNER")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    if args.subset_size < 1:
        parser.error("--subset-size must be positive.")
    if args.run_dir is None:
        args.run_dir = latest_run_dir()
    if args.input is None:
        args.input = args.run_dir / "retrieval_annotation_sheet.csv"
    if args.output_dir is None:
        args.output_dir = args.run_dir
    return args


def main() -> None:
    args = parse_args()
    if not args.input.exists():
        raise SystemExit(f"Annotation sheet not found: {args.input}")

    frame = load_source_sheet(args.input)
    if args.subset_size > len(frame):
        raise SystemExit("Subset size exceeds the number of annotation pairs.")

    args.output_dir.mkdir(parents=True, exist_ok=True)
    outputs = {
        "annotator_a": args.output_dir / f"retrieval_annotation_{args.annotator_a.lower()}.csv",
        "annotator_b": args.output_dir / f"retrieval_annotation_{args.annotator_b.lower()}.csv",
        "subset_sheet": args.output_dir / f"retrieval_annotation_{args.annotator_a.lower()}_{args.subset_size}.csv",
        "subset_ids": args.output_dir / f"annotation_kappa_subset_{args.subset_size}_ids.csv",
        "subset_hash": args.output_dir / f"annotation_kappa_subset_{args.subset_size}_sha256.txt",
        "manifest": args.output_dir / "annotation_setup_manifest.json",
    }
    existing = [str(path) for path in outputs.values() if path.exists()]
    if existing and not args.force:
        raise SystemExit(
            "Annotation setup files already exist; pass --force to regenerate:\n- "
            + "\n- ".join(existing)
        )

    pair_ids = sorted(frame["pair_id"].tolist())
    subset_ids = sorted(random.Random(args.seed).sample(pair_ids, args.subset_size))

    annotator_a_sheet = blinded_copy(frame, args.annotator_a)
    annotator_b_sheet = blinded_copy(frame, args.annotator_b)
    subset_sheet = annotator_a_sheet[annotator_a_sheet["pair_id"].isin(subset_ids)].copy()
    subset_frame = pd.DataFrame({"pair_id": subset_ids})

    annotator_a_sheet.to_csv(outputs["annotator_a"], index=False, encoding="utf-8")
    annotator_b_sheet.to_csv(outputs["annotator_b"], index=False, encoding="utf-8")
    subset_sheet.to_csv(outputs["subset_sheet"], index=False, encoding="utf-8")
    subset_frame.to_csv(outputs["subset_ids"], index=False, encoding="utf-8")

    subset_hash = sha256_file(outputs["subset_ids"])
    outputs["subset_hash"].write_text(subset_hash + "\n", encoding="utf-8")

    file_hashes = {
        key: {
            "path": str(path),
            "sha256": sha256_file(path),
        }
        for key, path in outputs.items()
        if key not in {"manifest"}
    }
    private_hashes = {}
    for name in PRIVATE_FILES:
        path = args.run_dir / name
        if path.exists():
            private_hashes[name] = {"path": str(path), "sha256": sha256_file(path)}

    manifest = {
        "generated_at_utc": utc_now(),
        "codebook_version": "2026-12-02",
        "source_sheet": str(args.input),
        "source_sheet_sha256": sha256_file(args.input),
        "pair_count": len(frame),
        "subset_size": args.subset_size,
        "subset_seed": args.seed,
        "subset_pair_ids": subset_ids,
        "subset_sha256": subset_hash,
        "annotators": [args.annotator_a, args.annotator_b],
        "files": file_hashes,
        "sealed_strategy_files": private_hashes,
        "communication_rule": (
            "No pair, label or general impression may be discussed until both "
            "annotation sheets are frozen."
        ),
        "fallback_rule": (
            f"If {args.annotator_a} cannot annotate all pairs, use the pre-drawn "
            f"{args.subset_size}-pair subset; compute kappa on that subset only."
        ),
        "label_provenance_rule": {
            "ADJUDICATED": "Both annotators labelled the pair and the final label was agreed or resolved.",
            "SINGLE_ANNOTATOR": "Only the owner annotated the pair.",
        },
        "full_text_access_rule": (
            "Record YES or NO plus a short note. Report inaccessible full texts; "
            "do not fold them silently into UNKNOWN."
        ),
    }
    outputs["manifest"].write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    print(f"Pairs: {len(frame)}")
    print(f"Annotator A sheet: {outputs['annotator_a']}")
    print(f"Annotator B sheet: {outputs['annotator_b']}")
    print(f"Fallback subset sheet: {outputs['subset_sheet']}")
    print(f"Subset hash: {subset_hash}")
    print(f"Setup manifest: {outputs['manifest']}")


if __name__ == "__main__":
    main()
