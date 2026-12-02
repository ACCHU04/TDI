from __future__ import annotations

"""Run fixed, uncertainty-only, disease-only and combined Europe PMC retrieval."""

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd

from src.retrieval.europe_pmc import SEARCH_FIELD_PREFIXES, EuropePMCClient
from src.retrieval.pipeline import retrieve_candidate_set


CANDIDATES = PROJECT_ROOT / "data/processed/week10_candidates.csv"
OUTPUT_DIR = PROJECT_ROOT / "outputs/week10"


def parse_search_terms(value):
    if isinstance(value, (list, tuple)):
        return list(value)
    if value is None:
        return []
    text = str(value).strip()
    if not text:
        return []
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        parsed = None
    if isinstance(parsed, list):
        return [str(item) for item in parsed]
    return [part.strip() for part in text.split("|") if part.strip()]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--budget-per-candidate", type=int, default=10)
    parser.add_argument("--limit-candidates", type=int, default=0)
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    parser.add_argument(
        "--search-field",
        default="TITLE_ABS",
        choices=sorted(SEARCH_FIELD_PREFIXES),
    )
    parser.add_argument(
        "--disease-field",
        default="TITLE_ABS",
        choices=sorted(SEARCH_FIELD_PREFIXES),
    )
    args = parser.parse_args()

    if args.budget_per_candidate < 0 or args.limit_candidates < 0:
        parser.error("Budget and candidate limit must be non-negative.")
    if not CANDIDATES.exists():
        raise SystemExit(f"Candidate file not found: {CANDIDATES}")

    frame = pd.read_csv(CANDIDATES).fillna("")
    if "search_terms" in frame.columns:
        frame["search_terms"] = frame["search_terms"].apply(parse_search_terms)
    if args.limit_candidates:
        frame = frame.head(args.limit_candidates)
    candidates = frame.to_dict(orient="records")
    output_dir = args.output_dir
    output_dir.mkdir(parents=True, exist_ok=True)

    client = EuropePMCClient()
    try:
        records, failures = retrieve_candidate_set(
            candidates,
            client,
            budget_per_candidate=args.budget_per_candidate,
            search_field=args.search_field,
            disease_field=args.disease_field,
        )
    finally:
        client.close()

    records_path = output_dir / "retrieval_records.jsonl"
    failures_path = output_dir / "retrieval_failures.json"
    metadata_path = output_dir / "retrieval_run_metadata.json"

    with records_path.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    failures_path.write_text(json.dumps(failures, indent=2), encoding="utf-8")

    summary = {
        "candidate_count": len(candidates),
        "strategies": ["fixed", "uncertainty_only", "disease_only", "combined"],
        "search_field": args.search_field,
        "disease_field": args.disease_field,
        "budget_per_candidate": args.budget_per_candidate,
        "retrieved_unique_candidate_strategy_records": len(records),
        "retrieval_failures": len(failures),
        "records_path": str(records_path),
        "failures_path": str(failures_path),
        "annotation_status": "All records are UNANNOTATED; queries do not determine SUPPORT/CONTRADICT.",
    }
    metadata_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
