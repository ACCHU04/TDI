from __future__ import annotations

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient

from api.main import app

client = TestClient(app)


def test_health_reports_artifact_presence():
    response = client.get("/api/health")

    assert response.status_code == 200
    body = response.json()
    assert body["data"]["status"] in {"ok", "degraded"}
    assert body["data"]["service"] == "trustdti-api"
    assert body["data"]["artifacts"]
    assert response.headers["X-Request-ID"]


def test_overview_matches_evidence_contract():
    response = client.get("/api/overview")

    assert response.status_code == 200
    data = response.json()["data"]
    keys = {metric["key"] for metric in data["metrics"]}
    assert {"measured_edges", "compounds", "curated_associations", "diseases"} <= keys
    assert [split["split"] for split in data["splits"]] == [
        "random",
        "drugcold",
        "targetcold",
        "temporal",
    ]
    assert data["retrieval"]["adaptive_benefit_claim_supported"] is False
    assert any("annotation" in notice.lower() for notice in data["notices"])
    assert "E:\\" not in response.text


def test_disease_search_finds_known_disease():
    response = client.get("/api/diseases", params={"q": "bilateral breast cancer", "limit": 5})

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["total"] >= 1
    assert data["count"] <= 5
    assert data["items"][0]["disease_id"] == "EFO_0022984"


def test_disease_detail_returns_bounded_associations_and_compounds():
    response = client.get(
        "/api/diseases/EFO_0022984",
        params={"proteins": 2, "compounds": 2, "association_limit": 5},
    )

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["disease"]["disease_id"] == "EFO_0022984"
    assert data["association_total"] >= 1
    assert len(data["associations"]) <= 5
    assert len(data["proteins"]) <= 2
    for protein in data["proteins"]:
        assert len(protein["compounds"]) <= 2
        assert protein["compound_count"] >= len(protein["compounds"])
    coverage = data["coverage"]
    assert coverage["release"] == "26.09"
    assert coverage["input_proteins"] == 2312
    assert coverage["mapped_proteins"] == 2295
    assert coverage["review_proteins"] == 17
    assert coverage["one_to_one_proteins"] == 2170
    assert coverage["one_to_many_total"] == 131
    assert coverage["one_to_many_resolved"] == 125
    assert coverage["one_to_many_unresolved"] == 6
    assert coverage["no_ensembl_mapping"] == 9
    assert coverage["no_open_targets_target"] == 2
    assert coverage["diseases"] == 21268
    assert coverage["target_disease_pairs"] == 1633220


def test_unknown_disease_returns_typed_404():
    response = client.get("/api/diseases/NOT_A_DISEASE")

    assert response.status_code == 404
    body = response.json()
    assert body["error"]["code"] == "disease_not_found"
    assert body["meta"]["request_id"]


def test_candidates_are_label_blind_and_filterable():
    response = client.get("/api/candidates")

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["total"] == 9
    assert data["label_blind"] is True
    assert sum(data["state_counts"].values()) == 9
    assert "label" not in data["items"][0]
    assert isinstance(data["items"][0]["search_terms"], list)

    uncertain = client.get("/api/candidates", params={"state": "UNCERTAIN"}).json()["data"]
    assert uncertain["total"] == 3
    assert {item["conformal_state"] for item in uncertain["items"]} == {"UNCERTAIN"}

    combined = client.get(
        "/api/candidates", params={"state": "UNCERTAIN,INACTIVE_ONLY"}
    ).json()["data"]
    assert combined["total"] == 6


def test_candidate_filter_validation_is_explicit():
    response = client.get("/api/candidates", params={"state": "BOGUS"})

    assert response.status_code == 400
    body = response.json()
    assert body["error"]["code"] == "invalid_filter"
    assert "ACTIVE_ONLY" in body["error"]["details"]["allowed"]


def test_query_validation_uses_error_envelope():
    response = client.get("/api/diseases", params={"limit": 0})

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_local_frontend_origin_is_allowed():
    response = client.get(
        "/api/health", headers={"Origin": "http://localhost:3000"}
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"


def test_router_policy_and_simulation_are_deterministic():
    policy = client.get("/api/router/policy")
    assert policy.status_code == 200
    data = policy.json()["data"]
    assert data["strategies"] == [
        "fixed",
        "uncertainty_only",
        "disease_only",
        "combined",
    ]
    assert data["intents"] == [
        "MECHANISTIC",
        "COUNTER",
        "DISEASE_CONTEXT",
        "GENERAL",
    ]
    assert {item["conformal_set"] for item in data["matrix"]} == {
        "ACTIVE",
        "UNCERTAIN",
        "INACTIVE",
        "EMPTY",
    }
    assert any(
        item["conformal_set"] == "INACTIVE"
        and item["anchor_tier"] == "STRONG"
        and item["policy"] == "STOP"
        for item in data["matrix"]
    )

    simulation = client.get(
        "/api/router/simulate",
        params={"conformal_set": "UNCERTAIN", "anchor_tier": "STRONG", "budget": 5},
    )
    assert simulation.status_code == 200
    body = simulation.json()["data"]
    assert body["policy"] == "CHALLENGE"
    assert body["state"] == "UNCERTAIN"
    assert sum(item["total"] for item in body["allocations"]) == 20
    combined = next(
        item for item in body["allocations"] if item["strategy"] == "combined"
    )
    assert combined["counts"]["COUNTER"] > combined["counts"]["MECHANISTIC"]
    assert any("maximum of 5 per candidate" in note for note in body["notes"])


def test_router_simulation_validation_is_explicit():
    response = client.get(
        "/api/router/simulate",
        params={"conformal_set": "BOGUS", "anchor_tier": "STRONG", "budget": 5},
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_model_evidence_exposes_local_reproduction_boundary():
    response = client.get("/api/models/evidence")

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["reporting_week"] == "Week 12"
    assert len(data["splits"]) == 4
    assert data["baseline_splits"] == [
        "random",
        "drugcold",
        "targetcold",
        "temporal",
    ]
    assert data["retrieval"]["adaptive_benefit_claim_supported"] is False
    assert any("original research checkpoint" in note for note in data["notes"])
    assert "E:\\" not in response.text


def test_baseline_metrics_hide_absolute_paths():
    response = client.get("/api/models/baseline/random")

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["split"] == "random"
    assert data["metrics"]["test_metrics"]["roc_auc"] > 0
    assert "output_paths" not in data["metrics"]
    assert "E:\\" not in response.text

    invalid = client.get("/api/models/baseline/not-a-split")
    assert invalid.status_code == 422
    assert invalid.json()["error"]["code"] == "validation_error"


def test_fusion_status_and_metrics_are_readable():
    status = client.get("/api/fusion/status")
    assert status.status_code == 200
    data = status.json()["data"]
    assert data["not_the_original_week12_checkpoint"] is True
    assert "random" in data["splits"]
    assert data["encoders"]["compound"] == "DeepChem/ChemBERTa-77M-MLM"

    metrics = client.get("/api/fusion/metrics/temporal")
    assert metrics.status_code == 200
    assert metrics.json()["data"]["split"] == "temporal"

    invalid = client.get("/api/fusion/metrics/not-a-split")
    assert invalid.status_code == 422


def test_fusion_score_endpoint_uses_local_reproduction_contract(monkeypatch):
    class FakeScorer:
        def score(self, smiles: str, sequence: str, year: int | None = None) -> dict:
            return {
                "split": "random",
                "model_id": "fusion-v1-reproduction-test",
                "smiles": smiles.strip(),
                "sequence_length": len(sequence.strip()),
                "p_inactive": 0.2,
                "p_active": 0.8,
                "predicted_label": "ACTIVE",
                "temperature": 1.0,
                "marginal": "ACTIVE",
                "class_conditional": "ACTIVE",
                "marginal_included": [False, True],
                "class_conditional_included": [False, True],
                "marginal_quantile": 0.1,
                "class_conditional_quantiles": [0.1, 0.1],
            }

    monkeypatch.setattr("api.services._cached_scorer", lambda split: FakeScorer())
    response = client.post(
        "/api/fusion/score",
        json={"split": "random", "smiles": "CCO", "sequence": "MKTAYI"},
    )

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["model_id"] == "fusion-v1-reproduction-test"
    assert data["p_active"] == 0.8
    assert data["candidate_id"] is None
    assert any("not the missing original" in note for note in data["notes"])

    invalid = client.post(
        "/api/fusion/score",
        json={"split": "random", "smiles": "", "sequence": "MKTAYI"},
    )
    assert invalid.status_code == 422


def test_fusion_walkforward_score_passes_explicit_year(monkeypatch):
    class FakeScorer:
        def __init__(self):
            self.years = []

        def score(self, smiles: str, sequence: str, year: int | None = None) -> dict:
            self.years.append(year)
            resolved = year or 2025
            return {
                "split": "temporal",
                "model_id": "fusion-v1-walkforward-test",
                "smiles": smiles.strip(),
                "sequence_length": len(sequence.strip()),
                "p_inactive": 0.3,
                "p_active": 0.7,
                "predicted_label": "ACTIVE",
                "temperature": 2.5,
                "calibration_policy": "walkforward_aps_mondrian",
                "calibration_year": resolved,
                "conformal_score": "aps",
                "marginal": "ACTIVE",
                "class_conditional": "ACTIVE or INACTIVE",
                "marginal_included": [False, True],
                "class_conditional_included": [True, True],
                "marginal_quantile": 0.8,
                "class_conditional_quantiles": [0.8, 0.8],
            }

    scorer = FakeScorer()
    monkeypatch.setattr(
        "api.services._cached_walkforward_scorer", lambda split: scorer
    )
    response = client.post(
        "/api/fusion/score",
        json={
            "split": "temporal",
            "variant": "walkforward",
            "year": 2020,
            "smiles": "CCO",
            "sequence": "MKTAYI",
        },
    )

    assert response.status_code == 200
    data = response.json()["data"]
    assert scorer.years == [2020]
    assert data["calibration_year"] == 2020
    assert data["calibration_policy"] == "walkforward_aps_mondrian"
    assert data["conformal_score"] == "aps"
    assert any("Temporal calibration year: 2020" in note for note in data["notes"])

    invalid = client.post(
        "/api/fusion/score",
        json={
            "split": "temporal",
            "variant": "walkforward",
            "year": 0,
            "smiles": "CCO",
            "sequence": "MKTAYI",
        },
    )
    assert invalid.status_code == 422


def test_fusion_candidate_scoring_reports_missing_candidate():
    response = client.post(
        "/api/fusion/score-candidate",
        json={"split": "random", "candidate_id": "not-a-candidate"},
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "candidate_not_found"


def test_fusion_full_variant_status_and_validation():
    status = client.get("/api/fusion/status", params={"variant": "full"})
    assert status.status_code == 200
    data = status.json()["data"]
    assert data["variant"] == "full"
    assert "random" in data["splits"]

    invalid = client.get("/api/fusion/status", params={"variant": "unknown"})
    assert invalid.status_code == 422
    assert invalid.json()["error"]["code"] == "validation_error"


def test_fusion_walkforward_variant_status_and_metrics():
    status = client.get("/api/fusion/status", params={"variant": "walkforward"})
    assert status.status_code == 200
    data = status.json()["data"]
    assert data["variant"] == "walkforward"
    assert data["available"] is True
    assert "walkforward" in data["model_id"]

    metrics = client.get(
        "/api/fusion/metrics/temporal", params={"variant": "walkforward"}
    )
    assert metrics.status_code == 200
    body = metrics.json()["data"]["metrics"]
    assert body["calibration_policy"] == "walkforward_aps_mondrian"
    assert body["walkforward_conformal"]["overall"]["empirical_coverage_percent"] > 80
