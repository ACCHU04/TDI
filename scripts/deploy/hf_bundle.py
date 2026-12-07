"""Stage and publish TrustDTI backend code and runtime data for HF Spaces and ACA.

Keeps deployment strictly limited to read-only inference/dashboard artifacts and
explicitly excludes raw SQLite dumps, training embedding caches, multi-seed
checkpoints, sealed evaluation cases, and blinded annotation sheets.
"""

from __future__ import annotations

import argparse
import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

RUNTIME_EXACT_FILES = (
    "data/processed/network1_v1.parquet",
    "data/processed/network2_overall_direct.parquet",
    "data/processed/week10_candidates.csv",
    "data/interim/compounds_standardized.parquet",
    "data/interim/uniprot_human_sequences.parquet",
    "data/external/opentargets/26.09/disease/00000000.parquet",
    "outputs/week10/network2_validation_audit.json",
    "outputs/week09_network2/opentargets_target_validation_audit.json",
    "reports/week12/WEEK12_EXECUTION_EVIDENCE.json",
)

RUNTIME_DIRS = (
    "reports/model_baseline",
    "models/fusion_v1_full",
    "models/fusion_v1_reproduction",
)

FORBIDDEN_PREFIXES = (
    "outputs/week11/",
    "cases/",
    "data/raw/",
    "outputs/fusion_v1_full/",
    "outputs/fusion_v1_reproduction/",
    "outputs/fusion_v1_full_seeds/",
    "outputs/fusion_v1_pilot_seeds/",
    "models/fusion_v1_full_seeds/",
    "models/fusion_v1_pilot_seeds/",
)

ENCODER_REPOS = (
    "DeepChem/ChemBERTa-77M-MLM",
    "facebook/esm2_t6_8M_UR50D",
)


def _is_forbidden(rel_posix: str) -> bool:
    return any(rel_posix.startswith(prefix) for prefix in FORBIDDEN_PREFIXES)


def _is_runtime_relpath(rel_posix: str) -> bool:
    if rel_posix in RUNTIME_EXACT_FILES:
        return True
    return any(
        rel_posix.startswith(f"{rel_dir}/") for rel_dir in RUNTIME_DIRS
    )


def collect_runtime_relpaths(root: Path = ROOT) -> list[str]:
    """Return sorted repo-relative POSIX paths for the ~513 MB runtime bundle."""
    relpaths: list[str] = []
    missing: list[str] = []

    for rel in RUNTIME_EXACT_FILES:
        path = root / rel
        if not path.is_file():
            missing.append(rel)
        else:
            relpaths.append(rel)

    for rel_dir in RUNTIME_DIRS:
        base = root / rel_dir
        if not base.is_dir():
            missing.append(rel_dir)
            continue
        dir_files = sorted(
            p.relative_to(root).as_posix()
            for p in base.rglob("*")
            if p.is_file() and p.name != "__pycache__" and p.suffix != ".pyc"
        )
        if not dir_files:
            missing.append(rel_dir)
        else:
            relpaths.extend(dir_files)

    if missing:
        raise FileNotFoundError(
            "Missing required runtime artifacts: " + ", ".join(missing)
        )

    for rel in relpaths:
        if _is_forbidden(rel):
            raise ValueError(f"Refusing to include forbidden path in bundle: {rel}")

    return sorted(dict.fromkeys(relpaths))


def ensure_runtime_data(
    repo_id: str,
    root: Path = ROOT,
    *,
    token: str | None = None,
    force: bool = False,
) -> list[Path]:
    """Download any missing runtime artifacts from a Hugging Face Dataset repo."""
    from huggingface_hub import hf_hub_download, list_repo_files

    token = token or os.getenv("HF_TOKEN") or None
    known = [
        f
        for f in list_repo_files(repo_id=repo_id, repo_type="dataset", token=token)
        if _is_runtime_relpath(f)
    ]
    if force:
        target_files = known
    else:
        target_files = [f for f in known if not (root / f).is_file()]

    downloaded: list[Path] = []
    for rel in target_files:
        if _is_forbidden(rel):
            raise ValueError(f"Forbidden path encountered in dataset repo: {rel}")
        local = Path(
            hf_hub_download(
                repo_id=repo_id,
                repo_type="dataset",
                filename=rel,
                local_dir=str(root),
                token=token,
                force_download=force,
            )
        )
        downloaded.append(local)
    return downloaded


def build_space_readme(title: str = "TrustDTI API") -> str:
    """Return Hugging Face Docker Space README with required YAML frontmatter."""
    return (
        "---\n"
        f"title: {title}\n"
        "emoji: 🧬\n"
        "colorFrom: blue\n"
        "colorTo: teal\n"
        "sdk: docker\n"
        "app_port: 7860\n"
        "short_description: Read-only FastAPI backend and Fusion V1 scoring for TrustDTI\n"
        "---\n\n"
        "# TrustDTI Backend API (Hugging Face Space)\n\n"
        "Serves the read-only FastAPI endpoints under `/api/*` and interactive docs at `/docs`.\n"
        "Required runtime Space variables:\n"
        "- `HF_DATA_REPO`: private Hugging Face Dataset ID containing the ~513 MB runtime Parquet/model bundle.\n"
        "- `HF_TOKEN` (Secret): read token for `HF_DATA_REPO`.\n"
        "- `TRUSTDTI_WEB_ORIGINS`: comma-separated allowed frontend URLs (for example your Vercel URL).\n"
    )


def _ignore_python_junk(_dir: str, names: list[str]) -> set[str]:
    return {
        name
        for name in names
        if name in {"__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache"}
        or name.endswith(".pyc")
    }


def _copy_common_code(staging_dir: Path, *, root: Path = ROOT) -> None:
    """Copy the API, scientific modules, deploy scripts and entrypoint assets."""
    for folder in ("api", "src"):
        src_dir = root / folder
        if not src_dir.is_dir():
            raise FileNotFoundError(f"Missing required source folder: {src_dir}")
        shutil.copytree(src_dir, staging_dir / folder, ignore=_ignore_python_junk)

    deploy_scripts_src = root / "scripts" / "deploy"
    (staging_dir / "scripts").mkdir(parents=True, exist_ok=True)
    (staging_dir / "scripts" / "__init__.py").write_text(
        '"""Script helpers packaged for deployment."""\n', encoding="utf-8"
    )
    shutil.copytree(
        deploy_scripts_src,
        staging_dir / "scripts" / "deploy",
        ignore=_ignore_python_junk,
    )

    hf_assets = root / "deploy" / "hf"
    for src_name, dst_name in (
        ("requirements-space.txt", "requirements-space.txt"),
        ("entrypoint.py", "entrypoint.py"),
    ):
        src_file = hf_assets / src_name
        if not src_file.is_file():
            raise FileNotFoundError(f"Missing HF deploy asset: {src_file}")
        shutil.copy2(src_file, staging_dir / dst_name)


def stage_space_bundle(
    staging_dir: Path,
    *,
    root: Path = ROOT,
    space_title: str = "TrustDTI API",
) -> Path:
    """Build a clean directory containing only the files needed by the HF Docker Space."""
    if staging_dir.exists():
        shutil.rmtree(staging_dir)
    staging_dir.mkdir(parents=True, exist_ok=True)

    _copy_common_code(staging_dir, root=root)

    dockerfile = root / "deploy" / "hf" / "Dockerfile"
    if not dockerfile.is_file():
        raise FileNotFoundError(f"Missing HF deploy asset: {dockerfile}")
    shutil.copy2(dockerfile, staging_dir / "Dockerfile")

    (staging_dir / "README.md").write_text(
        build_space_readme(title=space_title), encoding="utf-8"
    )
    return staging_dir


def stage_image_bundle(
    staging_dir: Path,
    *,
    root: Path = ROOT,
    runtime_root: Path | None = None,
    data_repo_id: str | None = None,
    token: str | None = None,
) -> Path:
    """Build a clean Azure Container Apps context with baked runtime artifacts."""
    if staging_dir.exists():
        shutil.rmtree(staging_dir)
    staging_dir.mkdir(parents=True, exist_ok=True)

    _copy_common_code(staging_dir, root=root)

    dockerfile = root / "deploy" / "aca" / "Dockerfile"
    if not dockerfile.is_file():
        raise FileNotFoundError(f"Missing ACA deploy asset: {dockerfile}")
    shutil.copy2(dockerfile, staging_dir / "Dockerfile")

    if data_repo_id:
        ensure_runtime_data(data_repo_id, root=staging_dir, token=token)
    else:
        source_root = runtime_root or root
        for rel in collect_runtime_relpaths(source_root):
            destination = staging_dir / rel
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source_root / rel, destination)

    collect_runtime_relpaths(staging_dir)
    return staging_dir


def upload_runtime_data(
    repo_id: str,
    *,
    root: Path = ROOT,
    private: bool = True,
    token: str | None = None,
) -> list[str]:
    """Create the HF Dataset repo (if needed) and upload all allowlisted runtime artifacts."""
    from huggingface_hub import HfApi

    relpaths = collect_runtime_relpaths(root)
    api = HfApi(token=token or os.getenv("HF_TOKEN") or None)
    api.create_repo(repo_id=repo_id, repo_type="dataset", private=private, exist_ok=True)
    api.upload_folder(
        repo_id=repo_id,
        repo_type="dataset",
        folder_path=str(root),
        allow_patterns=relpaths,
        commit_message="Upload TrustDTI runtime Parquet and model artifacts",
    )
    return relpaths


def deploy_hf_space(
    space_id: str,
    data_repo_id: str,
    *,
    root: Path = ROOT,
    private: bool = False,
    web_origins: str | None = None,
    token: str | None = None,
) -> Path:
    """Create/update a Docker Hugging Face Space with code, Dockerfile, and HF_DATA_REPO."""
    from huggingface_hub import HfApi

    resolved_token = token or os.getenv("HF_TOKEN") or None
    api = HfApi(token=resolved_token)
    api.create_repo(
        repo_id=space_id,
        repo_type="space",
        space_sdk="docker",
        private=private,
        exist_ok=True,
    )
    api.add_space_variable(repo_id=space_id, key="HF_DATA_REPO", value=data_repo_id)
    if web_origins:
        api.add_space_variable(
            repo_id=space_id, key="TRUSTDTI_WEB_ORIGINS", value=web_origins
        )
    if resolved_token:
        api.add_space_secret(repo_id=space_id, key="HF_TOKEN", value=resolved_token)

    with tempfile.TemporaryDirectory(prefix="trustdti_hf_space_") as tmp:
        staged = stage_space_bundle(Path(tmp) / "space", root=root)
        api.upload_folder(
            repo_id=space_id,
            repo_type="space",
            folder_path=str(staged),
            commit_message="Deploy TrustDTI FastAPI Docker Space",
        )
    return Path(space_id)


def _format_size(num_bytes: int) -> str:
    return f"{num_bytes / (1024 * 1024):.2f} MB"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="TrustDTI deployment CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("verify", help="Verify local runtime artifacts and print bundle size")

    up = sub.add_parser("upload-data", help="Upload ~513 MB runtime bundle to HF Dataset")
    up.add_argument("--repo-id", required=True, help="Target HF Dataset ID (user/repo)")
    up.add_argument("--public", action="store_true", help="Create public dataset (default private)")

    dl = sub.add_parser("download-data", help="Download runtime bundle from HF Dataset")
    dl.add_argument("--repo-id", required=True, help="Source HF Dataset ID (user/repo)")
    dl.add_argument("--force", action="store_true", help="Re-download existing files")

    stage = sub.add_parser("stage-space", help="Stage clean HF Space files locally")
    stage.add_argument("--out-dir", required=True, type=Path, help="Output staging directory")

    stage_img = sub.add_parser("stage-image", help="Stage clean ACA image context with baked runtime data")
    stage_img.add_argument("--out-dir", required=True, type=Path, help="Output staging directory")
    stage_img.add_argument(
        "--data-repo-id",
        default=None,
        help="Optional HF Dataset ID to download runtime data from",
    )

    dep = sub.add_parser("deploy-space", help="Create/push Docker Space on Hugging Face")
    dep.add_argument("--space-id", required=True, help="Target HF Space ID (user/space)")
    dep.add_argument("--data-repo-id", required=True, help="HF Dataset ID with runtime bundle")
    dep.add_argument("--private", action="store_true", help="Make the Space private")
    dep.add_argument("--web-origins", default=None, help="TRUSTDTI_WEB_ORIGINS value")

    args = parser.parse_args(argv)

    if args.command == "verify":
        relpaths = collect_runtime_relpaths(ROOT)
        total = 0
        for rel in relpaths:
            sz = (ROOT / rel).stat().st_size
            total += sz
            print(f"  {rel:<68} {_format_size(sz):>10}")
        print(f"Total runtime bundle: {len(relpaths)} files, {_format_size(total)}")
        return 0

    if args.command == "upload-data":
        uploaded = upload_runtime_data(args.repo_id, private=not args.public)
        print(f"Uploaded {len(uploaded)} runtime files to dataset {args.repo_id}.")
        return 0

    if args.command == "download-data":
        downloaded = ensure_runtime_data(args.repo_id, force=args.force)
        print(f"Downloaded {len(downloaded)} missing runtime files from {args.repo_id}.")
        return 0

    if args.command == "stage-space":
        out = stage_space_bundle(args.out_dir)
        print(f"Staged clean Hugging Face Space bundle at: {out}")
        return 0

    if args.command == "stage-image":
        out = stage_image_bundle(args.out_dir, data_repo_id=args.data_repo_id)
        print(f"Staged clean Azure Container Apps image context at: {out}")
        return 0

    if args.command == "deploy-space":
        deploy_hf_space(
            args.space_id,
            args.data_repo_id,
            private=args.private,
            web_origins=args.web_origins,
        )
        print(f"Deployed Docker Space: https://huggingface.co/spaces/{args.space_id}")
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
