"""Tests for TrustDTI Hugging Face deployment staging and runtime bundle rules."""

from __future__ import annotations

from pathlib import Path

import pytest

from scripts.deploy.hf_bundle import (
    ROOT,
    RUNTIME_DIRS,
    RUNTIME_EXACT_FILES,
    build_space_readme,
    collect_runtime_relpaths,
    stage_image_bundle,
    stage_space_bundle,
)


def _populate_minimal_root(root: Path) -> None:
    for rel in RUNTIME_EXACT_FILES:
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("ok", encoding="utf-8")
    for rel_dir in RUNTIME_DIRS:
        p = root / rel_dir / "artifact.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("{}", encoding="utf-8")


def test_collect_runtime_relpaths_excludes_sensitive_and_cache_files(tmp_path: Path):
    _populate_minimal_root(tmp_path)
    # Add forbidden files that must never appear in the runtime bundle.
    for forbidden in (
        "outputs/week11/retrieval_runs/20261202T064516Z/retrieval_annotation_owner.csv",
        "cases/sealed.json",
        "data/raw/chembl_37.db",
        "outputs/fusion_v1_full/compound_embeddings.npy",
        "models/fusion_v1_full_seeds/seed_1/manifest.json",
    ):
        fp = tmp_path / forbidden
        fp.parent.mkdir(parents=True, exist_ok=True)
        fp.write_text("secret", encoding="utf-8")

    relpaths = collect_runtime_relpaths(tmp_path)
    assert len(relpaths) == len(RUNTIME_EXACT_FILES) + len(RUNTIME_DIRS)
    assert not any(p.startswith("outputs/week11/") for p in relpaths)
    assert not any(p.startswith("cases/") for p in relpaths)
    assert not any(p.startswith("data/raw/") for p in relpaths)
    assert not any(p.startswith("outputs/fusion_v1_full/") for p in relpaths)
    assert not any(p.startswith("models/fusion_v1_full_seeds/") for p in relpaths)


def test_collect_runtime_relpaths_raises_when_missing(tmp_path: Path):
    with pytest.raises(FileNotFoundError, match="Missing required runtime artifacts"):
        collect_runtime_relpaths(tmp_path)


def test_stage_space_bundle_produces_valid_docker_space(tmp_path: Path):
    out_dir = tmp_path / "hf_space"
    staged = stage_space_bundle(out_dir, root=ROOT)

    assert (staged / "Dockerfile").is_file()
    assert (staged / "requirements-space.txt").is_file()
    assert (staged / "entrypoint.py").is_file()
    assert (staged / "README.md").is_file()
    assert (staged / "api" / "main.py").is_file()
    assert (staged / "src" / "data_access.py").is_file()
    assert (staged / "scripts" / "deploy" / "hf_bundle.py").is_file()

    # Never copy heavy data, frontend, or blinded week11 outputs into the Space code bundle.
    assert not (staged / "data").exists()
    assert not (staged / "outputs").exists()
    assert not (staged / "models").exists()
    assert not (staged / "frontend").exists()

    readme = (staged / "README.md").read_text(encoding="utf-8")
    assert "sdk: docker" in readme
    assert "app_port: 7860" in readme


def test_stage_image_bundle_bakes_runtime_data(tmp_path: Path):
    runtime_root = tmp_path / "runtime"
    _populate_minimal_root(runtime_root)
    out_dir = tmp_path / "aca_image"

    staged = stage_image_bundle(out_dir, root=ROOT, runtime_root=runtime_root)

    dockerfile = (staged / "Dockerfile").read_text(encoding="utf-8")
    assert "COPY --chown=user:user data /app/data" in dockerfile
    assert "COPY --chown=user:user models /app/models" in dockerfile
    assert "COPY --chown=user:user outputs /app/outputs" in dockerfile
    assert "COPY --chown=user:user reports /app/reports" in dockerfile
    assert "HF_HUB_OFFLINE=1" in dockerfile
    assert "TRANSFORMERS_OFFLINE=1" in dockerfile
    assert (staged / "requirements-space.txt").is_file()
    assert (staged / "entrypoint.py").is_file()
    assert (staged / "api" / "main.py").is_file()
    assert (staged / "src" / "data_access.py").is_file()
    assert (staged / "scripts" / "deploy" / "hf_bundle.py").is_file()
    assert (staged / "data" / "processed" / "network1_v1.parquet").is_file()
    assert (staged / "models" / "fusion_v1_full" / "artifact.json").is_file()
    assert (staged / "outputs" / "week10" / "network2_validation_audit.json").is_file()
    assert (staged / "reports" / "model_baseline" / "artifact.json").is_file()
    assert not (staged / "README.md").exists()
    assert not (staged / "frontend").exists()


def test_build_space_readme_frontmatter():
    text = build_space_readme("TrustDTI Custom")
    assert text.startswith("---\n")
    assert "title: TrustDTI Custom\n" in text
    assert "sdk: docker\n" in text
    assert "app_port: 7860\n" in text
