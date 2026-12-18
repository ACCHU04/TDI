from __future__ import annotations

from pathlib import Path

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient

from api.main import create_app


def test_public_mode_disables_docs_and_live_scoring(monkeypatch):
    monkeypatch.setenv("TRUSTDTI_ENABLE_DOCS", "false")
    monkeypatch.setenv("TRUSTDTI_ENABLE_LIVE_SCORING", "false")
    client = TestClient(create_app())

    assert client.get("/docs").status_code == 404
    assert client.get("/redoc").status_code == 404
    assert client.get("/openapi.json").status_code == 404
    assert client.get("/api/health").status_code == 200

    score = client.post(
        "/api/fusion/score",
        json={"split": "random", "smiles": "CCO", "sequence": "M"},
    )
    assert score.status_code == 404
    assert score.json()["error"]["code"] == "live_scoring_disabled"

    candidate = client.post(
        "/api/fusion/score-candidate",
        json={"split": "random", "candidate_id": "example"},
    )
    assert candidate.status_code == 404
    assert candidate.json()["error"]["code"] == "live_scoring_disabled"


def test_public_mode_has_no_write_or_annotation_routes(monkeypatch):
    monkeypatch.setenv("TRUSTDTI_ENABLE_LIVE_SCORING", "false")
    app = create_app()
    api_routes = {
        route.path: set(getattr(route, "methods", set()))
        for route in app.routes
        if getattr(route, "path", "").startswith("/api")
    }

    assert all("POST" not in methods for methods in api_routes.values())
    assert not any("annotation" in path for path in api_routes)
    assert not any("sealed" in path for path in api_routes)


def test_local_mode_keeps_docs_and_scoring_routes(monkeypatch):
    monkeypatch.setenv("TRUSTDTI_ENABLE_DOCS", "true")
    monkeypatch.setenv("TRUSTDTI_ENABLE_LIVE_SCORING", "true")
    client = TestClient(create_app())

    assert client.get("/docs").status_code == 200
    assert client.get("/openapi.json").status_code == 200

    score = client.post("/api/fusion/score", json={"split": "random"})
    assert score.status_code == 422
    assert score.json()["error"]["code"] == "validation_error"


def test_disease_detail_links_to_candidate_triage():
    source = (
        Path(__file__).resolve().parents[1]
        / "frontend"
        / "src"
        / "app"
        / "(app)"
        / "disease"
        / "disease-view.tsx"
    ).read_text(encoding="utf-8")

    assert 'href="/candidates"' in source
    assert "Open candidate triage" in source
