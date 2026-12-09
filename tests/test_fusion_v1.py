from __future__ import annotations

from pathlib import Path

import pytest

from src.model import fusion_v1 as fv


def test_artifact_status_reports_incomplete_package(tmp_path: Path):
    status = fv.artifact_status(tmp_path)

    assert not status.available
    assert "manifest.json" in status.missing
    assert "fusion_head_random.pt" in status.missing


def test_artifact_status_accepts_complete_package(tmp_path: Path):
    (tmp_path / "manifest.json").write_text("{}", encoding="utf-8")
    for split in fv.SPLITS:
        for path in fv.artifact_paths(split, tmp_path).values():
            if path.name not in {"manifest.json", "metrics.json"}:
                path.write_text("placeholder", encoding="utf-8")

    status = fv.artifact_status(tmp_path)

    assert status.available
    assert status.missing == ()


def test_smiles_and_sequence_validation():
    assert fv.canonicalize_smiles("CCO") == "CCO"
    assert fv.validate_sequence("mkt ayi") == "MKTAYI"
    with pytest.raises(ValueError):
        fv.canonicalize_smiles("not-a-smiles")
    with pytest.raises(ValueError):
        fv.validate_sequence("MKTAYI!")


def test_conformal_sets_include_expected_labels():
    calibration = {
        "marginal": {"quantile": 0.6},
        "mondrian": {"quantiles": [0.85, 0.9]},
    }

    result = fv.conformal_sets([0.2, 0.8], calibration)

    assert result["marginal"] == "ACTIVE"
    assert result["class_conditional"] == "INACTIVE|ACTIVE"
    assert result["marginal_included"] == [False, True]
    assert result["class_conditional_included"] == [True, True]


def test_conformal_sets_can_abstain():
    calibration = {
        "marginal": {"quantile": 0.1},
        "mondrian": {"quantiles": [0.1, 0.1]},
    }

    result = fv.conformal_sets([0.5, 0.5], calibration)

    assert result["marginal"] == "EMPTY"
    assert result["class_conditional"] == "EMPTY"


def test_head_forward_shape():
    torch = pytest.importorskip("torch")
    head = fv.build_head()
    output = head(torch.zeros(3, fv.INPUT_DIM))

    assert output.shape == (3, 2)


def test_select_calibration_uses_walkforward_year_and_latest():
    calibration = {
        "alpha": 0.1,
        "temperature": 1.0,
        "marginal": {"quantile": 0.4},
        "mondrian": {"quantiles": [0.6, 0.3]},
        "walkforward": {
            "policy": "walkforward_aps_mondrian",
            "score": "aps",
            "latest_year": 2025,
            "years": {
                "2021": {
                    "temperature": 1.2,
                    "marginal_quantile": 0.7,
                    "mondrian_quantiles": [0.8, 0.6],
                }
            },
            "latest": {
                "temperature": 1.5,
                "marginal_quantile": 0.75,
                "mondrian_quantiles": [0.9, 0.8],
            },
        },
    }

    fixed = fv.select_calibration(calibration, 2019)
    selected = fv.select_calibration(calibration, 2021)
    latest = fv.select_calibration(calibration, 2026)

    assert fixed["temperature"] == 1.0
    assert selected["temperature"] == 1.2
    assert selected["calibration_year"] == 2021
    assert selected["score"] == "aps"
    assert latest["temperature"] == 1.5
    assert latest["calibration_year"] == 2025


def test_walkforward_aps_conformal_sets_can_return_two_labels():
    calibration = {
        "alpha": 0.1,
        "temperature": 1.0,
        "marginal": {"quantile": 0.4},
        "mondrian": {"quantiles": [0.6, 0.3]},
        "walkforward": {
            "policy": "walkforward_aps_mondrian",
            "score": "aps",
            "aps_u": 0.5,
            "latest_year": 2025,
            "years": {
                "2025": {
                    "temperature": 1.0,
                    "marginal_quantile": 0.9,
                    "mondrian_quantiles": [0.9, 0.9],
                }
            },
            "latest": {
                "temperature": 1.0,
                "marginal_quantile": 0.9,
                "mondrian_quantiles": [0.9, 0.9],
            },
        },
    }

    result = fv.conformal_sets([0.6, 0.4], calibration, year=2025)

    assert result["conformal_score"] == "aps"
    assert result["calibration_year"] == 2025
    assert result["class_conditional"] == "INACTIVE|ACTIVE"
    assert result["class_conditional_included"] == [True, True]
