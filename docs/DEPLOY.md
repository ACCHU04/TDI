# Deploying TrustDTI (Vercel + Hugging Face Spaces)

For the Azure Container Apps + GHCR path, see `docs/DEPLOY_AZURE.md`. This guide
remains the simplest zero-cost option.

This guide deploys **TrustDTI** for **$0/month** with no local server required once live:
- **Frontend (`frontend/`):** Next.js 15 hosted on **Vercel**.
- **Backend (`api/` + `src/`):** FastAPI + Fusion V1 Docker container hosted on **Hugging Face Spaces** (`CPU Basic`, 16 GB RAM free tier).
- **Runtime Data (~513 MB):** Stored in a **private Hugging Face Dataset** and fetched automatically into the Space container on boot (excluding `1.7 GB` embedding caches, `10+ GB` ChEMBL SQLite, sealed evaluation cases, and `outputs/week11/` blinded annotation sheets).

---

## 1. Prerequisites
1. Create a free [Hugging Face](https://huggingface.co/) account and an **Access Token** with `Write` permission (`Settings -> Access Tokens`).
2. Create a free [Vercel](https://vercel.com/) account connected to your GitHub repo (`ACCHU04/TDI`).

Verify your local runtime bundle first (reads local paths only, makes no network call):
```powershell
Set-Location <repo-root>
.\.venv\Scripts\python.exe -m scripts.deploy.hf_bundle verify
```

---

## 2. Upload the ~513 MB Runtime Bundle to a Private HF Dataset
Replace `YOUR_HF_USER` with your Hugging Face username and paste your token:
```powershell
$env:HF_TOKEN = "hf_xxxxxxxxxxxxxxxxxxxxxxxxx"
.\.venv\Scripts\python.exe -m scripts.deploy.hf_bundle upload-data --repo-id YOUR_HF_USER/trustdti-runtime-data
```
This creates a **private** dataset repo and uploads only the read-only Parquet/model files needed by the API.

---

## 3. Deploy the FastAPI Backend to Hugging Face Spaces
```powershell
.\.venv\Scripts\python.exe -m scripts.deploy.hf_bundle deploy-space `
  --space-id YOUR_HF_USER/trustdti-api `
  --data-repo-id YOUR_HF_USER/trustdti-runtime-data
```
This creates a Docker Space, sets `HF_DATA_REPO` + `HF_TOKEN` (as a secret), and pushes `api/`, `src/`, `deploy/hf/Dockerfile`, `requirements-space.txt`, and `entrypoint.py`.
- Wait ~5–8 minutes for Hugging Face to finish building the container.
- Your live API base URL will be:
  `https://YOUR_HF_USER-trustdti-api.hf.space`
- Confirm `/api/health` returns `"status": "ok"` in your browser or via:
  ```powershell
  Invoke-RestMethod https://YOUR_HF_USER-trustdti-api.hf.space/api/health
  ```

---

## 4. Deploy the Next.js Frontend to Vercel
1. In Vercel, click **Add New... -> Project** and import your GitHub repository.
2. Under **Root Directory**, select `frontend`.
3. Under **Environment Variables**, add:
   - Name: `NEXT_PUBLIC_API_BASE_URL`
   - Value: `https://YOUR_HF_USER-trustdti-api.hf.space` *(no trailing slash)*
4. Click **Deploy**. Note your live Vercel URL, e.g. `https://trust-dti.vercel.app`.

---

## 5. Allow Your Vercel Origin in the Backend (CORS)
Set `TRUSTDTI_WEB_ORIGINS` on your Hugging Face Space (either in **Space Settings -> Variables**, or from PowerShell):
```powershell
.\.venv\Scripts\python.exe -m scripts.deploy.hf_bundle deploy-space `
  --space-id YOUR_HF_USER/trustdti-api `
  --data-repo-id YOUR_HF_USER/trustdti-runtime-data `
  --web-origins "https://YOUR_VERCEL_APP.vercel.app"
```
*(If you add a custom domain later, comma-separate both origins, e.g. `https://a.vercel.app,https://trustdti.org`.)*

---

## Notes on Free-Tier Behavior
- **Your PC can stay off:** Both Next.js (Vercel) and FastAPI Docker (Hugging Face) run completely in the cloud.
- **Idle sleep:** Hugging Face pauses free Spaces after 48 hours of zero traffic; the next visitor request automatically wakes the backend in ~30–60 seconds.
- **Live `/scoring` speed:** Custom ChemBERTa + ESM-2 pairs run on CPU in ~2–5 seconds (instead of sub-second local GPU).
