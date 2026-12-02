import pandas as pd
import pytest

from scripts.week11.compute_annotation_agreement import (
    CATEGORY_LABELS,
    DIRECTION_LABELS,
    compute_agreement,
)
from scripts.week11.finalize_annotations import finalize_annotations


def make_sheet(pair_ids, directions=None, categories=None, access=None):
    count = len(pair_ids)
    return pd.DataFrame(
        {
            "pair_id": pair_ids,
            "candidate_id": [pair_id.split("::")[0] for pair_id in pair_ids],
            "record_id": [pair_id.split("::")[1] for pair_id in pair_ids],
            "drug_name": ["imatinib"] * count,
            "gene_symbol": ["ABL1"] * count,
            "disease_name": ["CML"] * count,
            "title": [f"Paper {pair_id}" for pair_id in pair_ids],
            "source_url": [f"https://example.org/{pair_id}" for pair_id in pair_ids],
            "direction_label": directions or ["SUPPORT"] * count,
            "evidence_category": categories or ["MECHANISTIC"] * count,
            "annotation_rationale": ["one-line rationale"] * count,
            "full_text_accessible": access or ["YES"] * count,
            "full_text_access_note": ["full text checked"] * count,
        }
    )


def test_agreement_uses_explicit_label_sets_for_kappa_and_confusion():
    pair_ids = ["c1::a", "c1::b", "c1::c", "c1::d"]
    frame_a = make_sheet(pair_ids, ["SUPPORT", "CONTRADICT", "UNKNOWN", "SUPPORT"])
    frame_b = make_sheet(pair_ids, ["SUPPORT", "CONTRADICT", "UNKNOWN", "CONTRADICT"])
    report, _ = compute_agreement(frame_a, frame_b)

    assert report["n_pairs"] == 4
    assert report["direction"]["labels"] == DIRECTION_LABELS
    assert len(report["direction"]["confusion_matrix"]) == 3
    assert len(report["direction"]["confusion_matrix"][0]) == 3
    assert report["evidence_category"]["labels"] == CATEGORY_LABELS
    assert len(report["evidence_category"]["confusion_matrix"]) == 5


def test_undefined_kappa_is_reported_as_none_not_zero():
    pair_ids = ["c1::a", "c1::b"]
    frame_a = make_sheet(pair_ids)
    frame_b = make_sheet(pair_ids)

    report, _ = compute_agreement(frame_a, frame_b)

    assert report["direction"]["kappa"] is None
    assert report["direction"]["kappa_defined"] is False
    assert report["direction"]["observed_agreement"] == 1.0


def test_agreement_uses_pre_drawn_subset_when_other_annotator_is_partial():
    pair_ids = ["c1::a", "c1::b", "c1::c", "c1::d"]
    frame_a = make_sheet(pair_ids[:2])
    frame_b = make_sheet(pair_ids)
    subset_ids = pair_ids[:2]

    report, _ = compute_agreement(frame_a, frame_b, subset_ids)

    assert report["subset_used"] is True
    assert report["n_pairs"] == 2


def test_disagreements_keep_metadata_and_blank_adjudication_fields():
    pair_ids = ["c1::a", "c1::b"]
    frame_a = make_sheet(pair_ids, ["SUPPORT", "SUPPORT"])
    frame_b = make_sheet(pair_ids, ["SUPPORT", "CONTRADICT"])

    report, disagreements = compute_agreement(frame_a, frame_b)

    assert report["disagreement_count"] == 1
    row = disagreements.iloc[0]
    assert row["pair_id"] == "c1::b"
    assert row["drug_name"] == "imatinib"
    assert row["title"] == "Paper c1::b"
    assert row["final_direction_label"] == ""
    assert row["annotation_status"] == "PENDING"


def test_finalize_marks_single_annotator_and_resolved_pairs():
    pair_ids = ["c1::a", "c1::b", "c1::c"]
    frame_a = make_sheet(
        pair_ids[:2],
        ["SUPPORT", "SUPPORT"],
        ["MECHANISTIC", "MECHANISTIC"],
        ["YES", "NO"],
    )
    frame_b = make_sheet(
        pair_ids,
        ["SUPPORT", "CONTRADICT", "UNKNOWN"],
        ["MECHANISTIC", "COUNTER", "OTHER"],
        ["YES", "NO", "YES"],
    )
    adjudication = pd.DataFrame(
        [
            {
                "pair_id": "c1::b",
                "final_direction_label": "CONTRADICT",
                "final_evidence_category": "COUNTER",
                "final_annotation_rationale": "Full text reports a failed assay.",
                "adjudication_note": "Both annotations checked.",
            }
        ]
    )

    final, summary = finalize_annotations(frame_a, frame_b, adjudication)

    assert len(final) == 3
    assert summary["provenance_counts"] == {
        "ADJUDICATED": 2,
        "SINGLE_ANNOTATOR": 1,
    }
    assert summary["resolved_disagreements"] == 1
    resolved = final[final["pair_id"] == "c1::b"].iloc[0]
    assert resolved["direction_label"] == "CONTRADICT"
    assert resolved["label_provenance"] == "ADJUDICATED"
    single = final[final["pair_id"] == "c1::c"].iloc[0]
    assert single["label_provenance"] == "SINGLE_ANNOTATOR"
    assert single["annotation_status"] == "COMPLETE"
    assert summary["full_text_inaccessible"] == 1


def test_finalize_requires_adjudication_for_disagreement():
    pair_ids = ["c1::a"]
    frame_a = make_sheet(pair_ids, ["SUPPORT"])
    frame_b = make_sheet(pair_ids, ["CONTRADICT"])

    with pytest.raises(ValueError, match="adjudication"):
        finalize_annotations(frame_a, frame_b)
