import pytest

from src.retrieval.europe_pmc import (
    build_europe_pmc_query,
    normalise_article,
    normalise_search_terms,
)


def candidate():
    return {"drug_name": "imatinib", "gene_symbol": "ABL1", "disease_name": "leukaemia"}


def test_queries_encode_search_intent_but_not_evidence_truth():
    assert "inhibit" in build_europe_pmc_query("MECHANISTIC", candidate())
    counter = build_europe_pmc_query("COUNTER", candidate())
    assert "resistan" in counter
    assert "SUPPORT" not in counter.upper()
    assert "CONTRADICT" not in counter.upper()


def test_fulltext_field_omits_field_prefix():
    query = build_europe_pmc_query("MECHANISTIC", candidate(), field="FULLTEXT")
    assert not query.startswith("TITLE_ABS:")
    assert '"imatinib"' in query and '"ABL1"' in query


def test_unknown_search_field_is_rejected():
    with pytest.raises(ValueError, match="field must be"):
        build_europe_pmc_query("MECHANISTIC", candidate(), field="BOGUS")


def test_disease_context_query_uses_gene_and_disease():
    query = build_europe_pmc_query("DISEASE_CONTEXT", candidate())
    assert "ABL1" in query and "leukaemia" in query


def test_multiple_search_terms_are_joined_with_or():
    query = build_europe_pmc_query(
        "MECHANISTIC",
        {
            "drug_name": "Imatinib",
            "search_terms": ["Imatinib", "Gleevec", "STI-571"],
            "gene_symbol": "ABL1",
            "disease_name": "leukaemia",
        },
    )
    assert '"Imatinib" OR "Gleevec" OR "STI-571"' in query


def test_search_terms_accept_json_strings_from_candidate_csv():
    terms = normalise_search_terms(
        {"drug_name": "", "search_terms": '["Imatinib", "Gleevec", "Imatinib"]'}
    )
    assert terms == ["Imatinib", "Gleevec"]


def test_drug_clause_falls_back_to_drug_name():
    query = build_europe_pmc_query("GENERAL", candidate())
    assert '("imatinib")' in query


def test_empty_drug_terms_raise_clear_error():
    with pytest.raises(ValueError, match="search term"):
        build_europe_pmc_query(
            "MECHANISTIC",
            {"drug_name": "", "gene_symbol": "ABL1", "disease_name": "leukaemia"},
        )


def test_article_normalisation_preserves_provenance_and_starts_unannotated():
    article = normalise_article(
        {
            "source": "MED",
            "id": "12345",
            "title": "Example",
            "abstractText": "Example abstract",
            "pubYear": "2024",
            "doi": "10.1/example",
        },
        query="TITLE_ABS:(example)",
    )
    assert article["record_id"] == "PMID:12345"
    assert article["pmid"] == "12345"
    assert article["annotation_status"] == "UNANNOTATED"
    assert article["direction_label"] is None
    assert article["source_url"].endswith("/12345")
