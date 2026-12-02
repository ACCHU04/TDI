"""Run the four retrieval strategies against one fixed candidate set."""
from __future__ import annotations

from typing import Any, Iterable, Mapping

from src.network.router import STRATEGIES, allocate_intent_budget
from src.retrieval.europe_pmc import (
    SEARCH_FIELD_PREFIXES,
    build_europe_pmc_query,
    normalise_search_terms,
)


def retrieve_candidate_set(
    candidates: Iterable[Mapping[str, Any]],
    client,
    budget_per_candidate: int = 10,
    strategies: tuple[str, ...] = STRATEGIES,
    search_field: str = "TITLE_ABS",
    disease_field: str = "TITLE_ABS",
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Retrieve policy-specific records for one fixed candidate set.

    The per-candidate document budget is a maximum cap. STOP intentionally uses
    zero retrieval slots. A publication found by multiple intents is deduplicated
    within candidate × strategy while all matched intents are retained.
    """
    if not isinstance(budget_per_candidate, int) or budget_per_candidate < 0:
        raise ValueError("budget_per_candidate must be a non-negative integer.")
    strategies = tuple(str(value).lower() for value in strategies)
    if not strategies or any(value not in STRATEGIES for value in strategies):
        raise ValueError(f"strategies must be a non-empty subset of {STRATEGIES}.")
    search_field = str(search_field).strip().upper()
    disease_field = str(disease_field).strip().upper()
    for name, value in (("search_field", search_field), ("disease_field", disease_field)):
        if value not in SEARCH_FIELD_PREFIXES:
            raise ValueError(
                f"{name} must be one of {', '.join(SEARCH_FIELD_PREFIXES)}."
            )

    output: list[dict[str, Any]] = []
    failures: list[dict[str, Any]] = []
    candidate_list = list(candidates)

    for candidate in candidate_list:
        candidate_id = str(candidate.get("candidate_id") or "").strip()
        if not candidate_id:
            raise ValueError("Every candidate requires candidate_id.")
        search_terms = normalise_search_terms(candidate)
        if not search_terms:
            raise ValueError(
                f"Candidate {candidate_id} is missing drug_name or search_terms."
            )
        if not str(candidate.get("gene_symbol") or "").strip():
            raise ValueError(f"Candidate {candidate_id} is missing gene_symbol.")

        conformal_set = str(candidate.get("conformal_set") or "")
        anchor_tier = str(candidate.get("anchor_tier") or "NONE").upper()

        for strategy in strategies:
            allocations = allocate_intent_budget(
                strategy,
                conformal_set,
                anchor_tier,
                budget_per_candidate,
            )
            candidate_results: dict[str, dict[str, Any]] = {}

            for intent, slots in allocations.items():
                if slots <= 0:
                    continue

                field = disease_field if intent == "DISEASE_CONTEXT" else search_field
                query = None
                try:
                    # Missing disease names and malformed terms become an
                    # explicit query failure, not a crash of the entire run.
                    query = build_europe_pmc_query(intent, candidate, field=field)
                    articles = client.search(query, max_results=slots)
                    for article in articles:
                        record_id = str(article.get("record_id") or "").strip()
                        if not record_id:
                            raise ValueError("Retrieved article is missing record_id.")
                        if record_id not in candidate_results:
                            candidate_results[record_id] = {
                                **article,
                                "candidate_id": candidate_id,
                                "drug_name": str(
                                    candidate.get("drug_name")
                                    or (search_terms[0] if search_terms else "")
                                ),
                                "search_terms": list(search_terms),
                                "gene_symbol": str(candidate.get("gene_symbol") or ""),
                                "disease_name": str(candidate.get("disease_name") or ""),
                                "strategy": strategy,
                                "retrieval_intents": [intent],
                                "search_field": field,
                                "budget_cap": budget_per_candidate,
                                "conformal_set": conformal_set,
                                "anchor_tier": anchor_tier,
                                "p_active": candidate.get("p_active"),
                                "direction_label": None,
                                "annotation_status": "UNANNOTATED",
                            }
                        elif intent not in candidate_results[record_id]["retrieval_intents"]:
                            candidate_results[record_id]["retrieval_intents"].append(intent)
                except Exception as exc:
                    failures.append(
                        {
                            "candidate_id": candidate_id,
                            "strategy": strategy,
                            "intent": intent,
                            "query": query,
                            "error_type": type(exc).__name__,
                            "error": str(exc),
                        }
                    )
                    continue

            output.extend(candidate_results.values())

    return output, failures
