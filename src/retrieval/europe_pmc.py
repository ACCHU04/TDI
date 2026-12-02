"""Small, provenance-preserving client for the Europe PMC REST search API.

Search intent is stored separately from biological evidence direction. Every
retrieved publication starts UNANNOTATED; query wording never labels it SUPPORT
or CONTRADICT.
"""
from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from typing import Any, Mapping
from urllib.parse import quote

import requests


EUROPE_PMC_SEARCH_URL = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"
RETRYABLE_STATUS = {429, 500, 502, 503, 504}
MAX_OR_TERMS = 8
SEARCH_FIELD_PREFIXES = {
    "TITLE_ABS": "TITLE_ABS:",
    "ABSTRACT": "ABSTRACT:",
    "TITLE": "TITLE:",
    "FULLTEXT": "",
}


def _quoted_term(value: Any) -> str:
    text = str(value or "").strip()
    text = text.replace("\\", " ").replace('"', " ").replace("(", " ").replace(")", " ")
    text = " ".join(text.split())
    if not text:
        raise ValueError("A required literature search term is empty.")
    return f'"{text}"'


def normalise_search_terms(candidate: Mapping[str, Any]) -> list[str]:
    """Return ordered, de-duplicated drug-name alternatives for a candidate."""
    raw = candidate.get("search_terms")
    terms: list[str] = []
    if isinstance(raw, (list, tuple)):
        terms = [str(item) for item in raw]
    elif isinstance(raw, str) and raw.strip():
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            parsed = None
        if isinstance(parsed, list):
            terms = [str(item) for item in parsed]
        else:
            terms = raw.replace(";", "|").split("|")
    if not terms and candidate.get("drug_name"):
        terms = [str(candidate["drug_name"])]

    cleaned: list[str] = []
    seen: set[str] = set()
    for term in terms:
        text = " ".join(str(term).strip().split())
        if not text or text.lower() in seen:
            continue
        seen.add(text.lower())
        cleaned.append(text)
        if len(cleaned) >= MAX_OR_TERMS:
            break
    return cleaned


def _drug_clause(candidate: Mapping[str, Any]) -> str:
    terms = normalise_search_terms(candidate)
    if not terms:
        raise ValueError("A required literature search term is empty.")
    return "(" + " OR ".join(_quoted_term(term) for term in terms) + ")"


def build_europe_pmc_query(
    intent: str,
    candidate: Mapping[str, Any],
    field: str = "TITLE_ABS",
) -> str:
    """Build a Europe PMC query; query intent is not an evidence label."""
    intent = str(intent).strip().upper()
    field_key = str(field).strip().upper()
    if field_key not in SEARCH_FIELD_PREFIXES:
        allowed = ", ".join(SEARCH_FIELD_PREFIXES)
        raise ValueError(f"field must be one of {allowed}.")
    gene = _quoted_term(candidate.get("gene_symbol"))

    if intent == "MECHANISTIC":
        expression = (
            f"{_drug_clause(candidate)} AND {gene} AND "
            '(bind* OR inhibit* OR agonist OR antagonist OR interact* OR target*)'
        )
    elif intent == "COUNTER":
        expression = (
            f"{_drug_clause(candidate)} AND {gene} AND "
            '(resistan* OR ineffective OR "no effect" OR '
            '"failed to inhibit" OR "does not bind" OR "lack of activity")'
        )
    elif intent == "DISEASE_CONTEXT":
        disease = _quoted_term(candidate.get("disease_name"))
        expression = f"{gene} AND {disease}"
    elif intent == "GENERAL":
        expression = f"{_drug_clause(candidate)} AND {gene}"
    else:
        raise ValueError(
            "intent must be MECHANISTIC, COUNTER, DISEASE_CONTEXT or GENERAL."
        )

    return f"{SEARCH_FIELD_PREFIXES[field_key]}({expression})"


def _publication_url(record: Mapping[str, Any]) -> str:
    pmid = record.get("pmid")
    pmcid = record.get("pmcid")
    doi = record.get("doi")

    if pmid:
        return f"https://europepmc.org/article/MED/{pmid}"
    if pmcid:
        return f"https://europepmc.org/articles/{pmcid}"
    if doi:
        return f"https://doi.org/{doi}"
    return "https://europepmc.org/"


def normalise_article(
    record: Mapping[str, Any],
    query: str,
    retrieved_at_utc: str | None = None,
) -> dict[str, Any]:
    """Extract a stable, compact article record from a Europe PMC core result."""
    source = str(record.get("source") or "UNKNOWN")
    source_id = str(record.get("id") or record.get("pmid") or record.get("doi") or "")
    pmid = record.get("pmid")
    if pmid is None and source.upper() == "MED":
        pmid = record.get("id")

    journal_info = record.get("journalInfo") or {}
    journal = record.get("journalTitle")
    if not journal:
        journal = (journal_info.get("journal") or {}).get("title")

    # Canonicalise across MED/PMC source records so one publication is
    # deduplicated consistently even if Europe PMC exposes multiple records.
    if pmid:
        record_id = f"PMID:{pmid}"
    elif record.get("doi"):
        record_id = f"DOI:{str(record['doi']).strip().lower()}"
    elif record.get("pmcid"):
        record_id = f"PMCID:{str(record['pmcid']).strip().upper()}"
    elif source_id:
        record_id = f"{source}:{source_id}"
    else:
        raise ValueError("Europe PMC record has no stable source identifier.")

    return {
        "record_id": record_id,
        "source": source,
        "source_id": source_id,
        "pmid": str(pmid) if pmid else None,
        "pmcid": record.get("pmcid"),
        "doi": record.get("doi"),
        "title": record.get("title"),
        "author_string": record.get("authorString"),
        "journal": journal,
        "publication_year": record.get("pubYear"),
        "first_publication_date": record.get("firstPublicationDate"),
        "abstract": record.get("abstractText"),
        "is_open_access": record.get("isOpenAccess"),
        "source_url": _publication_url({**record, "pmid": pmid}),
        "query": query,
        "retrieved_at_utc": retrieved_at_utc or datetime.now(timezone.utc).isoformat(),
        "annotation_status": "UNANNOTATED",
        "direction_label": None,
    }


class EuropePMCClient:
    """Europe PMC REST client. A shared requests.Session is reused across searches."""

    def __init__(
        self,
        session: requests.Session | None = None,
        timeout: tuple[float, float] = (15.0, 45.0),
        max_retries: int = 3,
    ):
        self.session = session or requests.Session()
        self.timeout = timeout
        self.max_retries = max_retries
        self.session.headers.update(
            {"User-Agent": "TrustDTI/0.1 (research prototype; Europe PMC REST client)"}
        )

    def _get_payload(self, query: str, max_results: int) -> dict[str, Any]:
        if not query or not query.strip():
            raise ValueError("query must be non-empty.")
        if not isinstance(max_results, int) or max_results < 0:
            raise ValueError("max_results must be a non-negative integer.")
        if max_results == 0:
            return {}
        if max_results > 1000:
            raise ValueError("Europe PMC pageSize is capped at 1000 per request.")

        params = {
            "query": query,
            "format": "json",
            "resultType": "core",
            "pageSize": max_results,
        }

        response = None
        for attempt in range(self.max_retries + 1):
            try:
                response = self.session.get(
                    EUROPE_PMC_SEARCH_URL,
                    params=params,
                    timeout=self.timeout,
                )
            except requests.RequestException:
                if attempt >= self.max_retries:
                    raise
                time.sleep(0.5 * (2 ** attempt))
                continue

            if response.status_code not in RETRYABLE_STATUS:
                response.raise_for_status()
                break
            if attempt >= self.max_retries:
                response.raise_for_status()

            retry_after = response.headers.get("Retry-After")
            try:
                delay = min(10.0, max(0.5, float(retry_after))) if retry_after else 0.5 * (2 ** attempt)
            except ValueError:
                delay = 0.5 * (2 ** attempt)
            time.sleep(delay)

        return response.json()

    def search(self, query: str, max_results: int = 10) -> list[dict[str, Any]]:
        payload = self._get_payload(query, max_results)
        if not payload:
            return []
        results = (payload.get("resultList") or {}).get("result") or []
        timestamp = datetime.now(timezone.utc).isoformat()
        return [
            normalise_article(item, query, timestamp)
            for item in results[:max_results]
        ]

    def count(self, query: str) -> int:
        """Return Europe PMC's total hit count for a query."""
        payload = self._get_payload(query, 1)
        return int(payload.get("hitCount") or 0)

    def close(self) -> None:
        self.session.close()
