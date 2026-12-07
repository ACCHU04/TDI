"""Container entrypoint for the TrustDTI FastAPI backend (HF Space or ACA)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from scripts.deploy.hf_bundle import collect_runtime_relpaths, ensure_runtime_data

ROOT = Path("/app")


def main() -> int:
    data_repo = os.getenv("HF_DATA_REPO", "").strip()
    if data_repo:
        print(f"[trustdti-entrypoint] Syncing runtime bundle from {data_repo}...")
        downloaded = ensure_runtime_data(data_repo, root=ROOT)
        print(f"[trustdti-entrypoint] Downloaded {len(downloaded)} missing file(s).")
    else:
        print("[trustdti-entrypoint] HF_DATA_REPO not set; expecting baked or mounted artifacts.")

    relpaths = collect_runtime_relpaths(ROOT)
    print(f"[trustdti-entrypoint] Verified {len(relpaths)} runtime artifact files on disk.")

    port = os.getenv("PORT", "7860").strip() or "7860"
    cmd = [
        sys.executable,
        "-m",
        "uvicorn",
        "api.main:app",
        "--host",
        "0.0.0.0",
        "--port",
        port,
    ]
    print(f"[trustdti-entrypoint] Starting API on 0.0.0.0:{port}")
    os.execv(sys.executable, cmd)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
