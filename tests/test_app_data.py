from __future__ import annotations

import pandas as pd

from src.data_access import (
    aggregate_compounds,
    attach_compound_names,
    derive_network2_coverage,
    search_diseases,
)


def _disease_index() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "diseaseId": ["EFO_0022984", "MONDO_0007273", "EFO_0004875"],
            "disease_name": [
                "bilateral breast cancer",
                "pheochromocytoma/paraganglioma syndrome 4",
                "mathematical ability",
            ],
            "disease_code": ["", "", "EFO:0004875"],
            "disease_description": ["", "", ""],
        }
    )


def test_search_diseases_matches_name_id_and_code():
    index = _disease_index()

    assert search_diseases(index, "breast")["diseaseId"].tolist() == ["EFO_0022984"]
    assert search_diseases(index, "MONDO_0007273")["diseaseId"].tolist() == [
        "MONDO_0007273"
    ]
    assert search_diseases(index, "EFO:0004875")["diseaseId"].tolist() == [
        "EFO_0004875"
    ]


def test_search_diseases_limits_blank_query_and_respects_limit():
    index = _disease_index()

    assert len(search_diseases(index, "", limit=2)) == 2
    assert len(search_diseases(index, "cancer", limit=0)) == 0


def test_aggregate_compounds_counts_activity_and_sorts_by_fraction():
    edges = pd.DataFrame(
        {
            "pik": ["PIK_A", "PIK_A", "PIK_B", "PIK_C"],
            "accession": ["P1", "P1", "P1", "P2"],
            "label": ["ACTIVE", "INACTIVE", "ACTIVE", "INACTIVE"],
            "median_p": [6.0, 4.0, 7.0, 5.0],
            "n_exact": [1.0, 1.0, 2.0, 1.0],
        }
    )

    result = aggregate_compounds(edges)
    row_a = result[result["pik"] == "PIK_A"].iloc[0]

    assert row_a["n_measurements"] == 2
    assert row_a["n_active"] == 1
    assert row_a["active_fraction"] == 0.5
    assert result[result["accession"] == "P1"]["pik"].tolist() == [
        "PIK_B",
        "PIK_A",
    ]


def test_aggregate_compounds_empty_frame_keeps_schema():
    result = aggregate_compounds(pd.DataFrame())

    assert result.empty
    assert "active_fraction" in result.columns
    assert "display_name" not in result.columns


def test_attach_compound_names_prefers_name_synonym_and_chembl_id(monkeypatch):
    def fake_identity(chembl_db, inchikeys, synonym_types=()):
        return pd.DataFrame(
            {
                "pik": [
                    "PIK_PREF-AAAA-BBBB-CCCC",
                    "PIK_SYNONYM-AAAA-BBBB-CCCC",
                    "PIK_CHEMBL-AAAA-BBBB-CCCC",
                ],
                "chembl_id": ["CHEMBL1", "CHEMBL2", "CHEMBL3"],
                "pref_name": ["PFI-3", "", ""],
                "search_terms": [["PFI-3"], ["SYNONYM-1"], []],
            }
        )

    monkeypatch.setattr("src.data_access.load_drug_identity", fake_identity)
    frame = pd.DataFrame(
        {
            "pik": [
                "PIK_PREF-AAAA-BBBB-CCCC",
                "PIK_SYNONYM-AAAA-BBBB-CCCC",
                "PIK_CHEMBL-AAAA-BBBB-CCCC",
                "PIK_UNKNOWN-AAAA-BBBB-CCCC",
            ]
        }
    )

    result = attach_compound_names(frame)
    display = result.set_index("pik")["display_name"].to_dict()

    assert display["PIK_PREF-AAAA-BBBB-CCCC"] == "PFI-3"
    assert display["PIK_SYNONYM-AAAA-BBBB-CCCC"] == "SYNONYM-1"
    assert display["PIK_CHEMBL-AAAA-BBBB-CCCC"] == "CHEMBL3"
    assert display["PIK_UNKNOWN-AAAA-BBBB-CCCC"] == "Compound PIK_UNKNOWN"
    assert "..." not in "".join(display.values())


def test_attach_compound_names_falls_back_when_chembl_is_unavailable(monkeypatch):
    def missing_identity(*args, **kwargs):
        raise FileNotFoundError("no ChEMBL database")

    monkeypatch.setattr("src.data_access.load_drug_identity", missing_identity)
    frame = pd.DataFrame({"pik": ["INAICWLVUAKEPB-QSTFCLMHSA-N"]})

    result = attach_compound_names(frame)

    assert result.loc[0, "compound_name"] == ""
    assert result.loc[0, "display_name"] == "Compound INAICWLVUAKEPB"


def _coverage_audits() -> tuple[dict, dict]:
    validation = {
        "release": "26.09",
        "all_critical_checks_passed": True,
        "warnings": [],
        "checks": {"bridge_unique": True, "scores_in_range": True},
        "bridge": {"rows": 3, "unique_uniprot_accessions": 3},
        "overall_direct": {
            "unique_disease_ids": 10,
            "unique_target_disease_pairs": 20,
        },
    }
    target = {
        "input_uniprot_accessions": 5,
        "target_validation_status_distribution": {
            "ONE_TO_ONE_TARGET_XREF_CONFIRMED": 2,
            "ONE_TO_MANY_REVIEW_REQUIRED_XREF_AVAILABLE": 2,
            "NO_ENSEMBL_MAPPING": 1,
            "NO_OPENTARGETS_TARGET": 0,
        },
    }
    return validation, target


def test_derive_network2_coverage_reconciles_mapping_counts():
    validation, target = _coverage_audits()

    assert derive_network2_coverage(validation, target) == {
        "release": "26.09",
        "input_proteins": 5,
        "mapped_proteins": 3,
        "review_proteins": 2,
        "one_to_one_proteins": 2,
        "one_to_many_total": 2,
        "one_to_many_resolved": 1,
        "one_to_many_unresolved": 1,
        "no_ensembl_mapping": 1,
        "no_open_targets_target": 0,
        "diseases": 10,
        "target_disease_pairs": 20,
    }


def test_derive_network2_coverage_fails_closed_on_inconsistent_audits():
    validation, target = _coverage_audits()
    validation["warnings"] = ["unexpected warning"]
    assert derive_network2_coverage(validation, target) is None

    validation, target = _coverage_audits()
    target["target_validation_status_distribution"]["NO_OPENTARGETS_TARGET"] = 2
    assert derive_network2_coverage(validation, target) is None

    validation, target = _coverage_audits()
    validation["checks"]["scores_in_range"] = False
    assert derive_network2_coverage(validation, target) is None
