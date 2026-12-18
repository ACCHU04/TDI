from __future__ import annotations

from api import schemas


def test_api_envelope_field_names_are_stable():
    assert list(schemas.ApiMeta.model_fields) == [
        "release",
        "generated_at",
        "source",
        "request_id",
    ]
    assert list(schemas.Envelope.model_fields) == ["data", "meta", "warnings"]


def test_candidate_contract_field_names_are_stable():
    assert list(schemas.CandidateItem.model_fields) == [
        "candidate_id",
        "pik",
        "drug_name",
        "drug_name_source",
        "search_terms",
        "chembl_id",
        "max_phase",
        "name_match",
        "uniprot_accession",
        "target_id",
        "gene_symbol",
        "target_biotype",
        "disease_id",
        "disease_name",
        "anchor_score",
        "evidence_count",
        "current_novelty",
        "anchor_tier",
        "p_active",
        "conformal_set",
        "conformal_state",
    ]


def test_fusion_contract_field_names_are_stable():
    assert list(schemas.FusionStatusData.model_fields) == [
        "available",
        "variant",
        "missing",
        "model_id",
        "artifact_version",
        "created_utc",
        "description",
        "not_the_original_week12_checkpoint",
        "alpha",
        "sample_caps",
        "encoders",
        "splits",
        "splits_summary",
        "notes",
    ]
    assert list(schemas.FusionScoreData.model_fields) == [
        "split",
        "variant",
        "model_id",
        "smiles",
        "sequence_length",
        "p_inactive",
        "p_active",
        "predicted_label",
        "temperature",
        "calibration_policy",
        "calibration_year",
        "conformal_score",
        "marginal",
        "class_conditional",
        "marginal_included",
        "class_conditional_included",
        "marginal_quantile",
        "class_conditional_quantiles",
        "candidate_id",
        "pair_label",
        "notes",
    ]
