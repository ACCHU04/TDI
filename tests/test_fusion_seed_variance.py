from __future__ import annotations

import math

import pytest

from scripts.analysis.run_fusion_seed_variance import (
    aggregate_experiment,
    render_variance_markdown,
    summarize_values,
    validate_manifests_consistent,
)


def _fake_manifest(seed: int, offset: float) -> dict:
    splits = {}
    for idx, split in enumerate(("random", "drugcold", "targetcold", "temporal")):
        base = 0.8 + idx * 0.01 + offset
        splits[split] = {
            "sample_counts": {"train": 5000, "calib": 1000, "test": 2000},
            "roc_auc": base,
            "accuracy": base - 0.05,
            "balanced_accuracy": base - 0.04,
            "mondrian_coverage_percent": 90.0 + offset * 100.0,
            "temperature": 1.1,
            "mean_prediction_set_size": 1.2,
            "empty_set_count": 0,
        }
    return {
        "artifact_version": "fusion-v1-reproduction-1",
        "seed": seed,
        "model_id": f"fusion-v1-test-seed{seed}",
        "created_utc": "2026-12-07T00:00:00+00:00",
        "encoders": {"compound": "ChemBERTa", "protein": "ESM2"},
        "pooling": "mean",
        "input_dim": 704,
        "hidden_dim": 256,
        "dropout": 0.2,
        "alpha": 0.1,
        "sample_caps": {"train": 5000, "calib": 1000, "test": 2000},
        "splits": splits,
    }


def test_summarize_values_uses_sample_std_ddof_1():
    stats = summarize_values([1.0, 2.0, 3.0, 4.0, 5.0])
    assert stats["n"] == 5
    assert math.isclose(stats["mean"], 3.0)
    assert math.isclose(stats["std"], math.sqrt(2.5))
    assert stats["min"] == 1.0
    assert stats["max"] == 5.0


def test_aggregate_and_render_both_experiments():
    manifests = [_fake_manifest(seed, seed * 0.01) for seed in range(1, 6)]
    exp = aggregate_experiment(manifests)
    assert exp["n_seeds"] == 5
    assert exp["ddof"] == 1
    assert len({row["model_id"] for row in exp["per_seed"]}) == 5
    assert math.isclose(exp["summary"]["random"]["roc_auc"]["mean"], 0.83, rel_tol=1e-6)

    report = {
        "generated_utc": "2026-12-07T00:00:00+00:00",
        "experiment_a_full_dataset": exp,
        "experiment_b_pilot_5k": aggregate_experiment([_fake_manifest(s, s * 0.002) for s in range(1, 21)]),
        "targetcold_audit": {
            "reference_model_id": "fusion-v1-full-20261204T184537Z",
            "reference_seed": 42,
            "reference_best_epoch": 38,
            "reference_test_roc_auc": 0.892,
            "reference_test_accuracy": 0.8325,
            "five_seed_test_roc_auc_mean": 0.9024,
            "five_seed_test_roc_auc_std": 0.003,
            "five_seed_test_roc_auc_min": 0.8983,
            "five_seed_test_roc_auc_max": 0.9052,
            "config_and_counts_identical": True,
            "scaler_max_abs_mean_diff": 0.0,
            "scaler_max_abs_scale_diff": 0.0,
            "sampled_pairs_sha256": "abcdef0123456789",
            "partition_profile": {
                "train": {"rows": 1297577, "unique_proteins": 1618},
                "calib": {"rows": 250019, "unique_proteins": 347},
                "test": {"rows": 357980, "unique_proteins": 347},
            },
        },
        "targetcold_disjoint_val_check": {
            "val_unique_proteins": 162,
            "val_rows": 120000,
            "train_unique_proteins": 1456,
            "train_rows": 1177577,
            "protein_overlap": 0,
            "best_epoch": 15,
            "epochs_ran": 23,
            "best_disjoint_val_auc": 0.895,
            "test_roc_auc": 0.899,
            "test_accuracy": 0.835,
            "test_balanced_accuracy": 0.805,
            "mondrian_coverage_percent": 93.1,
        },
    }
    md = render_variance_markdown(report)
    assert "Experiment A" in md
    assert "Experiment B — 5k Row-Capped Pilot (Seeds 1–20)" in md
    assert "Target-Cold Discrepancy Audit" in md
    assert "Protein-Disjoint Validation Fold" in md
    assert "not a formal confidence interval" in md
    assert "fusion-v1-test-seed5" in md
    assert "0.7084" in md


def test_validate_manifests_consistent_rejects_mismatch():
    manifests = [_fake_manifest(seed, 0.01) for seed in range(1, 21)]
    validate_manifests_consistent(
        manifests,
        expected_caps={"train": 5000, "calib": 1000, "test": 2000},
    )
    manifests[7]["hidden_dim"] = 512
    with pytest.raises(AssertionError, match="hidden_dim"):
        validate_manifests_consistent(
            manifests,
            expected_caps={"train": 5000, "calib": 1000, "test": 2000},
        )
