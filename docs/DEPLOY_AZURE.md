# Deploying TrustDTI on Azure Container Apps + GHCR + Vercel

This is the Azure Container Apps path. The existing Hugging Face Spaces path
remains documented in `docs/DEPLOY.md` and is still the simplest option when
strict $0/month is more important than control over the runtime.

## What this deploys

- **Backend:** FastAPI + Fusion V1 in a Docker image on Azure Container Apps.
- **Image:** `ghcr.io/acchu04/trustdti-api`, built by GitHub Actions.
- **Runtime data:** the ~513 MB allowlisted Parquet/model/report bundle and the
  frozen ChemBERTa/ESM-2 encoders are baked into the image. Azure does not need
  `HF_DATA_REPO` or an `HF_TOKEN` at runtime.
- **Frontend:** Next.js on Vercel, calling the Container Apps FQDN directly.
- **Scaling:** `min-replicas 0`, `max-replicas 1`, external ingress on port
  `7860`.

The image is public because GHCR public packages pull without credentials. The
baked data is therefore public too. The staging allowlist still excludes raw
data, sealed cases, embedding caches, multi-seed checkpoints and blinded
Week 11 outputs.

## Cost and cold-start reality

Azure's monthly Container Apps free grant is:

- `180,000` vCPU-seconds
- `360,000` GiB-seconds
- `2,000,000` requests

At `2.0 vCPU / 4 GiB`, both compute limits cover:

```text
180,000 / 2 = 90,000 active seconds = 25 hours
360,000 / 4 = 90,000 active seconds = 25 hours
```

So this is **not a free 24/7 backend**. Scale-to-zero removes idle compute
charges, but the first request after idle pays the cold-start cost: image pull,
Python imports, model-cache load and API startup. The default ingress timeout
is 240 seconds. Measure the first request after 5+ idle minutes; if it is near
that limit, use `min-replicas 1`, reduce the image, or switch to HF Spaces.

## Prerequisites

- Azure subscription with permission to create resource groups and Container
  Apps.
- Azure Cloud Shell at <https://shell.azure.com> (no local `az` install needed).
- GitHub write access to `ACCHU04/TDI`.
- Vercel account connected to the GitHub repository.
- A fresh Hugging Face **Read** token for the private runtime dataset.

## 1. Rotate the Hugging Face token

Revoke the previously exposed token (`hf_hkY...`) in Hugging Face settings.
Create a new read-only token. Add it to GitHub:

**Repository -> Settings -> Secrets and variables -> Actions -> New repository
secret**

- Name: `HF_TOKEN`
- Value: the fresh read token

The token is used only by the image-build staging step. It is never passed to
Docker, Azure, or the frontend.

## 2. Build and publish the image

The workflow is `.github/workflows/build-aca-image.yml`. It:

1. downloads the allowlisted runtime data from
   `Acchu04/trustdti-runtime-data`;
2. stages code, data and the ACA Dockerfile;
3. refuses to build if a token, `.env` or forbidden path is present;
4. builds `linux/amd64`;
5. pushes `ghcr.io/acchu04/trustdti-api:sha-<commit>` and `latest`.

Run it from **Actions -> Build TrustDTI ACA image -> Run workflow**, or push the
changes to `main`. If `HF_TOKEN` is not configured, the workflow skips with a
notice instead of failing; add the secret and run it manually. The first build
can take a while because PyTorch, Transformers, RDKit and the model cache are
installed.

After the first successful push:

1. Open the repository's **Packages** page.
2. Open `trustdti-api`.
3. **Package settings -> Change visibility -> Public**.

If the package stays private, configure a `read:packages` GitHub token as a
Container Apps registry secret instead.

Use the immutable `sha-...` tag for the Container App. Do not deploy `latest`;
a stable tag makes revisions and rollbacks unambiguous.

## 3. Create the Azure resources

Open Azure Cloud Shell and run:

```bash
az extension add --name containerapp --upgrade
az provider register --namespace Microsoft.App

RG=trustdti-rg
LOCATION=centralus
ENVIRONMENT=trustdti-env
APP=trustdti-api
IMAGE=ghcr.io/acchu04/trustdti-api:sha-REPLACE_WITH_COMMIT

az group create --name "$RG" --location "$LOCATION"

az containerapp env create \
  --name "$ENVIRONMENT" \
  --resource-group "$RG" \
  --location "$LOCATION"
```

Create the app with a placeholder CORS origin. Replace the Vercel URL after the
frontend is deployed:

```bash
az containerapp create \
  --name "$APP" \
  --resource-group "$RG" \
  --environment "$ENVIRONMENT" \
  --image "$IMAGE" \
  --target-port 7860 \
  --ingress external \
  --cpu 2.0 \
  --memory 4Gi \
  --min-replicas 0 \
  --max-replicas 1 \
  --env-vars TRUSTDTI_WEB_ORIGINS=https://REPLACE_ME.vercel.app
```

Register GHCR even though the package is public:

```bash
az containerapp registry set \
  --name "$APP" \
  --resource-group "$RG" \
  --server ghcr.io
```

Get the backend URL:

```bash
az containerapp show \
  --name "$APP" \
  --resource-group "$RG" \
  --query properties.configuration.ingress.fqdn \
  -o tsv
```

## 4. Set health probes

The Azure CLI has no dedicated probe flags. Patch the exported app spec with
`jq` and re-apply it:

```bash
az containerapp show \
  --name "$APP" \
  --resource-group "$RG" \
  -o json \
  | jq '.properties.template.containers |= map(. + {probes: [
      {
        type: "Startup",
        httpGet: {path: "/", port: 7860},
        initialDelaySeconds: 1,
        periodSeconds: 5,
        timeoutSeconds: 3,
        failureThreshold: 48
      },
      {
        type: "Readiness",
        httpGet: {path: "/", port: 7860},
        initialDelaySeconds: 5,
        periodSeconds: 10,
        timeoutSeconds: 3,
        failureThreshold: 3
      },
      {
        type: "Liveness",
        httpGet: {path: "/", port: 7860},
        initialDelaySeconds: 30,
        periodSeconds: 30,
        timeoutSeconds: 3,
        failureThreshold: 3
      }
    ]})' > app-with-probes.json

az containerapp update \
  --name "$APP" \
  --resource-group "$RG" \
  --yaml app-with-probes.json

rm app-with-probes.json
```

The probes use `/` because it is a cheap JSON response. Do **not** probe
`/api/health`: that endpoint reads Parquet row counts and is too expensive for
a frequent liveness/readiness probe.

## 5. Deploy the frontend on Vercel

1. **Add New -> Project**, import the GitHub repository.
2. Set **Root Directory** to `frontend`.
3. Add environment variable:
   - `NEXT_PUBLIC_API_BASE_URL` = the Container Apps FQDN from step 3,
     without a trailing slash.
4. Deploy. Note the production Vercel URL.

`NEXT_PUBLIC_API_BASE_URL` is baked into the client build, so redeploy after
changing it.

## 6. Allow the Vercel origin

```bash
VERCEL_ORIGIN=https://your-production-app.vercel.app

az containerapp update \
  --name "$APP" \
  --resource-group "$RG" \
  --set-env-vars TRUSTDTI_WEB_ORIGINS="$VERCEL_ORIGIN"
```

Use a stable custom domain if possible. Vercel preview URLs change; if previews
need API access, comma-separate their exact origins or add them as needed. The
API does not use wildcard CORS.

## 7. Smoke test

```bash
APP_URL="https://$(az containerapp show \
  --name "$APP" \
  --resource-group "$RG" \
  --query properties.configuration.ingress.fqdn \
  -o tsv)"

curl -fsS "$APP_URL/api/health" | jq '.data.status'
curl -fsS "$APP_URL/api/diseases?q=breast&limit=3" | jq '.data.total'
curl -i -H "Origin: $VERCEL_ORIGIN" "$APP_URL/api/diseases?limit=1" \
  | grep -i access-control
```

Then open the Vercel site and check:

- all five result views load;
- disease search persists and restores;
- one candidate score request completes;
- browser console has no CORS or mixed-content errors.

Measure the cold start after at least five idle minutes:

```bash
sleep 360
time curl -fsS "$APP_URL/api/health" > /dev/null
```

If the first request fails with a 504 or takes close to 240 seconds, use
`--min-replicas 1` (accepting the cost), reduce the image, or use the HF Spaces
path.

## 8. Budget guard

In **Cost Management -> Budgets**, create a small monthly budget (for example
`$1` or `$5`) with alerts at 50% and 100%. This is the practical guard against
a forgotten warm replica or unexpected traffic.

## Updating the backend

Every push to `main` that changes backend or deployment inputs produces a new
SHA tag. Deploy it explicitly:

```bash
az containerapp update \
  --name trustdti-api \
  --resource-group trustdti-rg \
  --image ghcr.io/acchu04/trustdti-api:sha-NEW_COMMIT
```

Roll back to a previous SHA tag with the same command.

## Troubleshooting

- **Image pull failure:** make the GHCR package public, confirm
  `az containerapp registry set --server ghcr.io`, or add a `read:packages`
  token.
- **`artifact_missing` or degraded health:** inspect the revision logs; the
  entrypoint verifies the baked runtime files before starting Uvicorn.
- **First request 504:** cold start exceeded the ingress timeout. Set
  `min-replicas 1`, reduce image size, or use HF Spaces.
- **CORS failure:** the browser origin must match `TRUSTDTI_WEB_ORIGINS`
  exactly, without a trailing slash. Updating the env var creates a revision.
- **GitHub Actions build failure:** check the `HF_TOKEN` secret, the dataset
  ID and the workflow's `packages: write` permission.
- **Slow `/api/health`:** expected on a large runtime bundle; use `/` for
  probes and `/api/health` for manual checks.
