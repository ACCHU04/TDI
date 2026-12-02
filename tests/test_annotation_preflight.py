from __future__ import annotations

import json

import pandas as pd

from scripts.week11.finalize_annotations import FINAL_COLUMNS
from scripts.week11.preflight_annotations import (
    manifest_hash_errors,
    sha256_file,
    validate_adjudication_frames,
    validate_final_frame,
    validate_handoff_frames,
    validate_package,
)
from scripts.week11.prepare_independent_annotations import ANNOTATION_COLUMNS


def annotation_rows(pair_ids: list[str], annotator: str) -> pd.DataFrame:
    rows = []
    for index, pair_id in enumerate(pair_ids):
        row = {column: "" for column in ANNOTATION_COLUMNS}
        row.update(
            {
                "pair_id": pair_id,
                "candidate_id": f"candidate-{index}",
                "drug_name": f"drug-{index}",
                "gene_symbol": f"gene-{index}",
                "disease_name": f"disease-{index}",
                "record_id": f"PMID:{index}",
                "title": f"title-{index}",
                "abstract": f"abstract-{index}",
                "publication_year": "2024",
                "journal": "journal",
                "source_url": f"https://example.org/{index}",
                "annotator": annotator,
                "annotation_status": "PENDING",
            }
        )
        rows.append(row)
    return pd.DataFrame(rows, columns=ANNOTATION_COLUMNS)


def completed_rows(pair_ids: list[str], annotator: str) -> pd.DataFrame:
    frame = annotation_rows(pair_ids, annotator)
    frame["full_text_accessible"] = "YES"
    frame["evidence_category"] = "MECHANISTIC"
    frame["direction_label"] = "SUPPORT"
    frame["annotation_rationale"] = "Evidence in the abstract supports the direction."
    frame["annotation_status"] = "COMPLETE"
    return frame


def final_rows(pair_ids: list[str]) -> pd.DataFrame:
    frame = completed_rows(pair_ids, "OWNER")
    frame["label_provenance"] = "ADJUDICATED"
    for column in FINAL_COLUMNS:
        if column not in frame.columns:
            frame[column] = ""
    return frame[FINAL_COLUMNS]


def handoff_manifest() -> dict:
    return {
        "pair_count": 2,
        "subset_size": 1,
        "annotators": ["ABHISHEK", "OWNER"],
        "source_sheet": "source.csv",
        "source_sheet_sha256": "not-checked-here",
        "files": {},
    }


def test_handoff_accepts_clean_package() -> None:
    frame_a = annotation_rows(["p1", "p2"], "ABHISHEK")
    frame_b = annotation_rows(["p1", "p2"], "OWNER")
    subset = frame_a.iloc[[0]].copy()
    subset_ids = pd.DataFrame({"pair_id": ["p1"]})

    errors = validate_handoff_frames(
        frame_a,
        frame_b,
        subset,
        subset_ids,
        handoff_manifest(),
        expected_pair_count=2,
        expected_subset_size=1,
        expected_work_count=2,
        duplicate_record_ids=(),
    )

    assert errors == []


def test_handoff_rejects_forbidden_column_and_partial_labels() -> None:
    frame_a = annotation_rows(["p1", "p2"], "ABHISHEK")
    frame_b = annotation_rows(["p1", "p2"], "OWNER")
    frame_a["strategy"] = "fixed"
    frame_a.loc[0, "direction_label"] = "SUPPORT"
    subset = frame_a.iloc[[0]].copy()
    subset_ids = pd.DataFrame({"pair_id": ["p1"]})

    errors = validate_handoff_frames(
        frame_a,
        frame_b,
        subset,
        subset_ids,
        handoff_manifest(),
        expected_pair_count=2,
        expected_subset_size=1,
        expected_work_count=2,
        duplicate_record_ids=(),
    )

    assert any("forbidden columns" in error for error in errors)
    assert any("already contains labels" in error for error in errors)


def test_handoff_rejects_wrong_work_count() -> None:
    frame_a = annotation_rows(["p1", "p2"], "ABHISHEK")
    frame_b = annotation_rows(["p1", "p2"], "OWNER")
    subset = frame_a.iloc[[0]].copy()
    subset_ids = pd.DataFrame({"pair_id": ["p1"]})

    errors = validate_handoff_frames(
        frame_a,
        frame_b,
        subset,
        subset_ids,
        handoff_manifest(),
        expected_pair_count=2,
        expected_subset_size=1,
        expected_work_count=3,
        duplicate_record_ids=(),
    )

    assert any("distinct works" in error for error in errors)


def test_final_accepts_complete_gold_sheet() -> None:
    final = final_rows(["p1", "p2"])
    owner = annotation_rows(["p1", "p2"], "OWNER")
    owner["annotation_status"] = "COMPLETE"

    errors, warnings = validate_final_frame(
        final,
        handoff_manifest(),
        owner=owner,
        expected_pair_count=2,
        expected_work_count=2,
        duplicate_record_ids=(),
    )

    assert errors == []
    assert warnings == []


def test_final_rejects_missing_provenance_and_incomplete_status() -> None:
    final = final_rows(["p1", "p2"])
    final.loc[0, "label_provenance"] = ""
    final.loc[1, "annotation_status"] = "PENDING"

    errors, _ = validate_final_frame(
        final,
        handoff_manifest(),
        expected_pair_count=2,
        expected_work_count=2,
        duplicate_record_ids=(),
    )

    assert any("label_provenance" in error for error in errors)
    assert any("COMPLETE" in error for error in errors)


def test_final_warns_when_inaccessible_text_has_no_note() -> None:
    final = final_rows(["p1", "p2"])
    final.loc[0, "full_text_accessible"] = "NO"
    final.loc[0, "full_text_access_note"] = ""

    errors, warnings = validate_final_frame(
        final,
        handoff_manifest(),
        expected_pair_count=2,
        expected_work_count=2,
        duplicate_record_ids=(),
    )

    assert errors == []
    assert any("without an access note" in warning for warning in warnings)


def test_adjudication_accepts_every_disagreement() -> None:
    frame_a = completed_rows(["p1", "p2"], "ABHISHEK")
    frame_b = completed_rows(["p1", "p2"], "OWNER")
    frame_a.loc[0, "direction_label"] = "CONTRADICT"
    adjudication = pd.DataFrame(
        [
            {
                "pair_id": "p1",
                "final_direction_label": "SUPPORT",
                "final_evidence_category": "MECHANISTIC",
                "final_annotation_rationale": "The abstract supports SUPPORT.",
            }
        ]
    )

    errors = validate_adjudication_frames(adjudication, frame_a, frame_b)

    assert errors == []


def test_adjudication_rejects_missing_disagreement() -> None:
    frame_a = completed_rows(["p1", "p2"], "ABHISHEK")
    frame_b = completed_rows(["p1", "p2"], "OWNER")
    frame_a.loc[0, "direction_label"] = "CONTRADICT"
    adjudication = pd.DataFrame(
        columns=[
            "pair_id",
            "final_direction_label",
            "final_evidence_category",
            "final_annotation_rationale",
        ]
    )

    errors = validate_adjudication_frames(adjudication, frame_a, frame_b)

    assert any("missing disagreement" in error for error in errors)


def test_manifest_hash_detects_mismatch(tmp_path) -> None:
    source = tmp_path / "source.csv"
    source.write_text("pair_id\np1\n", encoding="utf-8")
    manifest = {
        "source_sheet": str(source),
        "source_sheet_sha256": sha256_file(source),
        "files": {},
    }

    assert manifest_hash_errors(tmp_path, manifest, include_mutable_annotation_files=True) == []

    manifest["source_sheet_sha256"] = "0" * 64
    errors = manifest_hash_errors(
        tmp_path,
        manifest,
        include_mutable_annotation_files=True,
    )
    assert any("Source sheet hash mismatch" in error for error in errors)


def write_package_run(run_dir, stage: str) -> dict:
    source = run_dir / "source.csv"
    source.write_text("pair_id\np1\np2\n", encoding="utf-8")
    frame_a = annotation_rows(["p1", "p2"], "ABHISHEK")
    frame_b = annotation_rows(["p1", "p2"], "OWNER")
    subset = frame_a.iloc[[0]].copy()
    subset_ids = pd.DataFrame({"pair_id": ["p1"]})

    frame_a.to_csv(run_dir / "retrieval_annotation_abhishek.csv", index=False)
    frame_b.to_csv(run_dir / "retrieval_annotation_owner.csv", index=False)
    subset.to_csv(run_dir / "retrieval_annotation_abhishek_20.csv", index=False)
    subset_ids.to_csv(run_dir / "annotation_kappa_subset_20_ids.csv", index=False)
    (run_dir / "annotation_kappa_subset_20_sha256.txt").write_text(
        "placeholder-subset-hash\n", encoding="utf-8"
    )
    (run_dir / "retrieval_strategy_key.csv").write_text(
        "strategy_code,strategy\n", encoding="utf-8"
    )
    (run_dir / "retrieval_strategy_manifest.csv").write_text(
        "pair_id,strategy_code\n", encoding="utf-8"
    )

    file_names = {
        "annotator_a": "retrieval_annotation_abhishek.csv",
        "annotator_b": "retrieval_annotation_owner.csv",
        "subset_sheet": "retrieval_annotation_abhishek_20.csv",
        "subset_ids": "annotation_kappa_subset_20_ids.csv",
        "subset_hash": "annotation_kappa_subset_20_sha256.txt",
    }
    files = {
        key: {"path": name, "sha256": sha256_file(run_dir / name)}
        for key, name in file_names.items()
    }
    sealed_names = {
        "retrieval_strategy_key.csv": "retrieval_strategy_key.csv",
        "retrieval_strategy_manifest.csv": "retrieval_strategy_manifest.csv",
    }
    sealed = {
        key: {"path": name, "sha256": sha256_file(run_dir / name)}
        for key, name in sealed_names.items()
    }
    manifest = {
        "pair_count": 2,
        "subset_size": 1,
        "annotators": ["ABHISHEK", "OWNER"],
        "source_sheet": "source.csv",
        "source_sheet_sha256": sha256_file(source),
        "files": files,
        "sealed_strategy_files": sealed,
    }

    if stage == "final":
        completed_rows(["p1", "p2"], "OWNER").to_csv(
            run_dir / "retrieval_annotation_owner.csv", index=False
        )
        final = final_rows(["p1", "p2"])
        final_path = run_dir / "retrieval_annotation_final.csv"
        final.to_csv(final_path, index=False)
        (run_dir / "annotation_finalization.json").write_text(
            json.dumps({"output_sha256": sha256_file(final_path)}),
            encoding="utf-8",
        )
    elif stage == "adjudication":
        completed_a = completed_rows(["p1", "p2"], "ABHISHEK")
        completed_a.loc[0, "direction_label"] = "CONTRADICT"
        completed_a.to_csv(run_dir / "retrieval_annotation_abhishek.csv", index=False)
        completed_rows(["p1", "p2"], "OWNER").to_csv(
            run_dir / "retrieval_annotation_owner.csv", index=False
        )
        pd.DataFrame(
            [
                {
                    "pair_id": "p1",
                    "final_direction_label": "SUPPORT",
                    "final_evidence_category": "MECHANISTIC",
                    "final_annotation_rationale": "The abstract supports SUPPORT.",
                }
            ]
        ).to_csv(run_dir / "annotation_disagreements.csv", index=False)
    return manifest


def test_package_preflight_accepts_all_three_stages(tmp_path) -> None:
    for stage in ("handoff", "final", "adjudication"):
        run_dir = tmp_path / stage
        run_dir.mkdir()
        manifest = write_package_run(run_dir, stage)
        result = validate_package(
            run_dir,
            stage,
            manifest=manifest,
            expected_pair_count=2,
            expected_subset_size=1,
            expected_work_count=2,
            duplicate_record_ids=(),
        )
        assert result["ok"], (stage, result["errors"])
