from __future__ import annotations

"""Run a controlled Europe PMC query diagnostic across the fixed candidate set.

The diagnostic tests every candidate against every retrieval intent, records the
exact query, total hit count and a few returned identifiers, and writes a
versioned JSON file. It never turns a query hit into an evidence label.
"""

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd

from scripts.week10.run_retrieval_demo import parse_search_terms
from src.retrieval.europe_pmc import (
    SEARCH_FIELD_PREFIXES,
    EuropePMCClient,
    build_europe_pmc_query,
)


CANDIDATES = PROJECT_ROOT / "data/processed/week10_candidates.csv"
OUTPUT_DIR = PROJECT_ROOT / "outputs/week11/retrieval_diagnostics"
INTENTS = ("MECHANISTIC", "COUNTER", "GENERAL", "DISEASE_CONTEXT")

BASELINE_REFERENCE = {
    "source": "reports/week11/WEEK11_RETRIEVAL_DIAGNOSTICS.md#5",
    "queries": 12,
    "zero_hit_queries": 12,
    "note": (
        "The initial 12-query probe used the earlier research-compound candidate "
        "pool, so it is a before/after pipeline comparison, not a same-compound "
        "comparison."
    ),
}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def empty_intent_summary() -> dict[str, int | float]:
    return {
        "queries": 0,
        "ok_queries": 0,
        "error_queries": 0,
        "queries_with_hits": 0,
        "total_hits": 0,
        "max_hits": 0,
        "candidates_with_hits": 0,
        "hit_rate": 0.0,
    }


def summarise_intent(rows: list[dict]) -> dict[str, int | float]:
    summary = empty_intent_summary()
    summary["queries"] = len(rows)
    candidates_with_hits: set[str] = set()
    for row in rows:
        if row["status"] != "OK":
            summary["error_queries"] += 1
            continue
        summary["ok_queries"] += 1
        summary["total_hits"] += row["hit_count"]
        summary["max_hits"] = max(summary["max_hits"], row["hit_count"])
        if row["hit_count"] > 0:
            summary["queries_with_hits"] += 1
            candidates_with_hits.add(row["candidate_id"])
    summary["candidates_with_hits"] = len(candidates_with_hits)
    if summary["ok_queries"]:
        summary["hit_rate"] = summary["queries_with_hits"] / summary["ok_queries"]
    return summary


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidates", type=Path, default=CANDIDATES)
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    parser.add_argument("--max-ids", type=int, default=3)
    parser.add_argument("--sleep", type=float, default=0.2)
    parser.add_argument("--limit-candidates", type=int, default=0)
    parser.add_argument(
        "--search-field",
        default="FULLTEXT",
        choices=sorted(SEARCH_FIELD_PREFIXES),
    )
    parser.add_argument(
        "--disease-field",
        default="TITLE_ABS",
        choices=sorted(SEARCH_FIELD_PREFIXES),
    )
    args = parser.parse_args()
    if args.max_ids < 1:
        parser.error("--max-ids must be positive.")
    if args.sleep < 0:
        parser.error("--sleep must be non-negative.")
    if args.limit_candidates < 0:
        parser.error("--limit-candidates must be non-negative.")
    return args


def main() -> None:
    args = parse_args()
    if not args.candidates.exists():
        raise SystemExit(f"Candidate file not found: {args.candidates}")

    frame = pd.read_csv(args.candidates).fillna("")
    if "search_terms" in frame.columns:
        frame["search_terms"] = frame["search_terms"].apply(parse_search_terms)
    if args.limit_candidates:
        frame = frame.head(args.limit_candidates)
    candidates = frame.to_dict(orient="records")
    if not candidates:
        raise SystemExit("No candidates to diagnose.")

    args.output_dir.mkdir(parents=True, exist_ok=True)
    checkpoint = args.output_dir / "diagnostics_in_progress.json"
    client = EuropePMCClient()
    rows: list[dict] = []
    try:
        for candidate in candidates:
            for intent in INTENTS:
                field = (
                    args.disease_field
                    if intent == "DISEASE_CONTEXT"
                    else args.search_field
                )
                row = {
                    "candidate_id": str(candidate.get("candidate_id") or ""),
                    "drug_name": str(candidate.get("drug_name") or ""),
                    "search_terms": list(candidate.get("search_terms") or []),
                    "gene_symbol": str(candidate.get("gene_symbol") or ""),
                    "disease_name": str(candidate.get("disease_name") or ""),
                    "conformal_state": str(candidate.get("conformal_state") or ""),
                    "intent": intent,
                    "field": field,
                    "query": None,
                    "hit_count": 0,
                    "retrieved_ids": [],
                    "status": "OK",
                }
                try:
                    query = build_europe_pmc_query(intent, candidate, field=field)
                    row["query"] = query
                    hit_count = client.count(query)
                    row["hit_count"] = hit_count
                    if hit_count > 0:
                        articles = client.search(query, max_results=args.max_ids)
                        row["retrieved_ids"] = [
                            str(article.get("record_id")) for article in articles
                        ]
                except Exception as exc:
                    row["status"] = f"ERROR:{type(exc).__name__}"
                    row["error"] = str(exc)
                rows.append(row)
                print(
                    f"{row['candidate_id']} {row['intent']:<15} "
                    f"hits={row['hit_count']} status={row['status']}",
                    flush=True,
                )
                checkpoint.write_text(
                    json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8"
                )
                if args.sleep:
                    time.sleep(args.sleep)
    finally:
        client.close()

    per_intent = {
        intent: summarise_intent([row for row in rows if row["intent"] == intent])
        for intent in INTENTS
    }
    gate = {
        "mechanistic_has_hits": per_intent["MECHANISTIC"]["total_hits"] > 0,
        "counter_has_hits": per_intent["COUNTER"]["total_hits"] > 0,
    }
    gate["passed"] = gate["mechanistic_has_hits"] and gate["counter_has_hits"]

    payload = {
        "project": "TrustDTI",
        "diagnostic": "candidate x intent Europe PMC query probe",
        "generated_at_utc": utc_now(),
        "candidate_source": str(args.candidates),
        "candidate_count": len(candidates),
        "intents": list(INTENTS),
        "search_field": args.search_field,
        "disease_field": args.disease_field,
        "query_count": len(rows),
        "baseline_reference": BASELINE_REFERENCE,
        "per_intent": per_intent,
        "gate": gate,
        "queries": rows,
        "interpretation": (
            "Query hits are not evidence labels. A hit only shows that the query "
            "formulation can retrieve publications; human review still assigns "
            "SUPPORT / CONTRADICT / UNKNOWN."
        ),
    }

    args.output_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    versioned = args.output_dir / f"diagnostics_{stamp}.json"
    latest = args.output_dir / "diagnostics_latest.json"
    text = json.dumps(payload, indent=2, ensure_ascii=False)
    versioned.write_text(text, encoding="utf-8")
    latest.write_text(text, encoding="utf-8")

    print("\nPer-intent summary:")
    print(json.dumps(per_intent, indent=2))
    print("\nGate:")
    print(json.dumps(gate, indent=2))
    print(f"\nSaved diagnostics to {versioned}")


if __name__ == "__main__":
    main()
