import pandas as pd
import pytest

from scripts.week10.build_candidate_set import (
    assert_per_state_capacity,
    cap_search_terms,
    deduplicate_candidate_pairs,
    per_state_capacity,
    select_label_blind_predictions,
    select_primary_named_disease_association,
)


def test_candidate_prediction_input_renames_accession_and_drops_observed_label():
    predictions = pd.DataFrame([
        {
            "pik": "CMPD1",
            "accession": "P12345",
            "p_active": 0.72,
            "conformal_set": "ACTIVE|INACTIVE",
            "label": "INACTIVE",
        }
    ])
    selected = select_label_blind_predictions(predictions)
    assert selected.loc[0, "uniprot_accession"] == "P12345"
    assert "accession" not in selected.columns
    assert "label" not in selected.columns
    assert set(selected.columns) == {
        "pik", "uniprot_accession", "p_active", "conformal_set"
    }


def test_candidate_prediction_input_rejects_missing_fields():
    with pytest.raises(ValueError, match="Baseline predictions missing"):
        select_label_blind_predictions(pd.DataFrame([{"pik": "CMPD1"}]))



def test_candidate_deduplication_uses_renamed_uniprot_accession_key():
    candidates = pd.DataFrame([
        {"pik": "CMPD1", "uniprot_accession": "P12345", "disease_id": "EFO1"},
        {"pik": "CMPD1", "uniprot_accession": "P12345", "disease_id": "EFO2"},
        {"pik": "CMPD1", "uniprot_accession": "P54321", "disease_id": "EFO3"},
    ])
    result = deduplicate_candidate_pairs(candidates)
    assert len(result) == 2
    assert set(result["uniprot_accession"]) == {"P12345", "P54321"}


def test_candidate_deduplication_rejects_old_or_missing_key():
    with pytest.raises(ValueError, match="deduplication keys"):
        deduplicate_candidate_pairs(pd.DataFrame([{"pik": "CMPD1", "accession": "P12345"}]))



def test_primary_named_disease_anchor_skips_rows_without_joined_disease_name():
    network = pd.DataFrame([
        {
            "uniprot_accession": "P1", "targetId": "ENSG1",
            "diseaseId": "EFO_MISSING", "disease_name": None,
            "associationScore": 0.99, "evidenceCount": 100,
            "currentNovelty": 0.1,
        },
        {
            "uniprot_accession": "P1", "targetId": "ENSG1",
            "diseaseId": "EFO_NAMED", "disease_name": "Example disease",
            "associationScore": 0.55, "evidenceCount": 10,
            "currentNovelty": 0.2,
        },
    ])
    result = select_primary_named_disease_association(network)
    assert len(result) == 1
    assert result.iloc[0]["diseaseId"] == "EFO_NAMED"


def test_primary_named_disease_anchor_returns_empty_when_no_named_associations():
    network = pd.DataFrame([
        {
            "uniprot_accession": "P1", "targetId": "ENSG1",
            "diseaseId": "EFO_MISSING", "disease_name": None,
            "associationScore": 0.99, "evidenceCount": 100,
            "currentNovelty": 0.1,
        }
    ])
    result = select_primary_named_disease_association(network)
    assert result.empty


def test_cap_search_terms_keeps_preferred_name_and_caps_alternatives():
    frame = pd.DataFrame([{
        "pik": "KEY",
        "drug_name": "Imatinib",
        "search_terms": ["Imatinib", "Gleevec", "STI-571"],
    }])
    result = cap_search_terms(frame, 2)
    assert result.loc[0, "search_terms"] == ["Imatinib", "Gleevec"]
    assert result.loc[0, "drug_name"] == "Imatinib"


def test_cap_search_terms_never_emits_a_fallback_inchikey_name():
    frame = pd.DataFrame([{"pik": "KEY", "drug_name": "x", "search_terms": []}])
    assert cap_search_terms(frame, 4).loc[0, "drug_name"] == ""


def test_cap_search_terms_rejects_invalid_limit():
    with pytest.raises(ValueError, match="at least 1"):
        cap_search_terms(pd.DataFrame([{"search_terms": []}]), 0)


def test_per_state_capacity_counts_each_conformal_state():
    frame = pd.DataFrame({
        "conformal_state": ["ACTIVE_ONLY", "UNCERTAIN", "UNCERTAIN", "INACTIVE_ONLY"]
    })
    assert per_state_capacity(frame) == {
        "ACTIVE_ONLY": 1, "UNCERTAIN": 2, "INACTIVE_ONLY": 1,
    }


def test_per_state_capacity_requires_conformal_state_column():
    with pytest.raises(ValueError, match="conformal_state"):
        per_state_capacity(pd.DataFrame([{"pik": "KEY"}]))


def test_assert_per_state_capacity_stops_when_a_state_is_short():
    frame = pd.DataFrame({
        "conformal_state": ["ACTIVE_ONLY", "ACTIVE_ONLY", "UNCERTAIN"]
    })
    with pytest.raises(SystemExit, match="short states"):
        assert_per_state_capacity(frame, 2)


def test_assert_per_state_capacity_passes_when_all_states_meet_quota():
    frame = pd.DataFrame({
        "conformal_state": [
            "ACTIVE_ONLY", "ACTIVE_ONLY",
            "UNCERTAIN", "UNCERTAIN",
            "INACTIVE_ONLY", "INACTIVE_ONLY",
        ]
    })
    assert assert_per_state_capacity(frame, 2) == {
        "ACTIVE_ONLY": 2, "UNCERTAIN": 2, "INACTIVE_ONLY": 2,
    }
