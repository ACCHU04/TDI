# Frontend + backend integration (local)

This connects the Next.js dashboard (`frontend/`, port 3000) to the local FastAPI backend (`api/`, port 8000). The dashboard reads existing local artifacts only; it does not regenerate datasets, run literature retrieval, or modify frozen Week 11/Week 12 research artifacts.

## Current workspace

- Repo: `E:\Project\Trust_DTI` (`ACCHU04/TDI`, canonical). `Itsabhirajurs/Trust_DTI` is a public/reference copy.
- Frontend code is already present in this repo (same file set as `feature/frontend-integration`; local copy includes newer timeout/UI/reporting fixes).
- Required local inputs (gitignored): `.venv`, `data/processed/*`, `data/interim/*`, `data/external/*` as needed by the API, `reports/model_baseline/`, and local Fusion artifacts (`models/fusion_v1_full/` for the default full view). Do not commit raw data, model binaries, caches, or secrets.

## Backend

```powershell
.\.venv\Scripts\Activate.ps1
python -m uvicorn api.main:app --host 127.0.0.1 --port 8000
```

Or:

```powershell
.\scripts\dev\start_api.ps1
```

Checks:

- `http://127.0.0.1:8000/api/health`
- `http://127.0.0.1:8000/docs`
- `http://127.0.0.1:8000/api/fusion/status?variant=full`
- `http://127.0.0.1:8000/api/fusion/metrics?split=targetcold&variant=full`

The API serves Network 1/2 read views, baseline metrics, router policy/simulation, and local Fusion V1 scoring. Supported scoring variants are `reproduction`, `full`, and `walkforward` (where the local artifact exists). The dashboard's full-dataset view uses the locally available full artifact; it is **not** the original missing research checkpoint. Treat scores as research triage signals, not proof of binding or efficacy.

## Frontend

```powershell
cd frontend
Copy-Item .env.example .env.local   # only if you need to override the API URL
npm install                           # first time only
npm run dev
```

Or from repo root:

```powershell
.\scripts\dev\start_web.ps1
```

Default API URL is `http://127.0.0.1:8000` (`frontend/.env.example`). For a deployed backend, set:

```text
NEXT_PUBLIC_API_BASE_URL=https://<backend-host>
```

Open `http://localhost:3000`.

## Verification

Backend:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m compileall -q api src
```

Frontend (`frontend/`):

```powershell
npm run check
npm run lint
npm run test -- --run
npm run build
```

Public-text guard (starts its own Next server; API must be running at `127.0.0.1:8000`):

```powershell
npm run check:public-text
```

## Safety / scope

- Do not commit `data/`, `models/`, `outputs/fusion_v1_tuning/`, `exports/`, `.env*`, HF/Azure/Vercel tokens, raw retrieval records, or sealed cases.
- Do not promote tuned/walkforward artifacts into the primary UI/API claim before the D-037 freeze lifts (annotation lock + κ). D-039 keeps the deployed seed-42 full target-cold reference as canonical and reports 5-seed spread separately.
- Azure/Vercel deployment steps are in `docs/DEPLOY_AZURE.md`; only redeploy when credentials/resources are intentionally recreated and the image/runtime bundle is the intended one.
