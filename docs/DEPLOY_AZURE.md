# Deploying TrustDTI on Azure Container Apps + GHCR + Vercel

This is the Azure Container Apps path. The existing Hugging Face Spaces path
remains documented in `docs/DEPLOY.md` and is still the simplest option when
strict $0/month is more important than control over the runtime.

## Live deployment (7 December 2026)

This path is live:

- **Frontend:** <https://trustdti.vercel.app>
- **Backend:** <https://trustdti-api.nicedune-ca0946fc.uaenorth.azurecontainerapps.io>
- **Image:** `ghcr.io/acchu04/trustdti-api:sha-09adfb5`
- **Azure:** resource group `trustdti-rg` in `centralus`; environment
  `trustdti-env` and app `trustdti-api` in `uaenorth`.
- **CORS:** `TRUSTDTI_WEB_ORIGINS=https://trustdti.vercel.app`; the live API
  returns that exact `Access-Control-Allow-Origin`.
- **Vercel Authentication:** disabled for this project. The default
  `all_except_custom_domains` setting would otherwise protect the
  `*.vercel.app` production URL with a login.
- **Verified:** backend `/`, `/api/health` and
  `/api/diseases?q=breast&limit=3` return `200`; Vercel `/`, `/candidates` and
  `/disease` return `200`; the headless public-text check passes all eight
  routes.
- **Cold start:** measured after 10 idle minutes at `0` replicas: first
  `/api/health` request returned `200` in `16.475 s`; the next warm request took
  `372 ms`. Readiness and liveness use TCP probes because HTTP probes kept the
  app at one replica.

The environment is Express mode with `--logs-destination none`, so
`az containerapp logs show` may not return application logs. Use revision
health and HTTP checks for this deployment.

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
- Azure CLI 2.94+ installed locally or Azure Cloud Shell at
  <https://shell.azure.com>. This deployment used the local CLI on Windows.
- GitHub write access to `ACCHU04/TDI`.
- Vercel account and CLI. This deployment used Vercel CLI 68.6.0; Git
  integration is optional.
- A fresh Hugging Face **Read** token for the private runtime dataset.

## 1. Rotate the Hugging Face token

Revoke the previously exposed token in Hugging Face settings. Create a new
read-only token. Add it to GitHub:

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
LOCATION=uaenorth
ENVIRONMENT=trustdti-env
APP=trustdti-api
IMAGE=ghcr.io/acchu04/trustdti-api:sha-REPLACE_WITH_COMMIT

az group create --name "$RG" --location centralus

az containerapp env create \
  --name "$ENVIRONMENT" \
  --resource-group "$RG" \
  --location "$LOCATION" \
  --logs-destination none
```

This subscription's policy rejected `centralus` with
`RequestDisallowedByAzure`; the allowed regions are `uaenorth`,
`indonesiacentral`, `indiasouthcentral`, `koreacentral` and `malaysiawest`.
The resource group can stay in `centralus`, but the ACA environment must use an
allowed region. The environment was created in Express mode, where
`--logs-destination none` is required because Azure Monitor logs are
unsupported. This deployment therefore has no container-app log stream.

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

Public GHCR packages pull anonymously, so no registry command is needed. The
attempted `az containerapp registry set --server ghcr.io` failed with
`Registry username and password are required if you are not using Azure
Container Registry`, and it was not required. Configure a registry only if the
package is private.

Get the backend URL:

```bash
APP_FQDN=$(az containerapp show \
  --name "$APP" \
  --resource-group "$RG" \
  --query properties.configuration.ingress.fqdn \
  -o tsv)
echo "$APP_FQDN"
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
        tcpSocket: {port: 7860},
        initialDelaySeconds: 5,
        periodSeconds: 10,
        timeoutSeconds: 3,
        failureThreshold: 3
      },
      {
        type: "Liveness",
        tcpSocket: {port: 7860},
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

The startup probe uses `/` because it is a cheap JSON response and only runs
during startup. Readiness and liveness use TCP on `7860`: HTTP
readiness/liveness probes count as requests and kept the app at one replica,
preventing scale-to-zero. Do **not** probe `/api/health`: that endpoint reads
Parquet row counts and is too expensive for a frequent probe.

## 5. Deploy the frontend on Vercel

This deployment used the Vercel CLI from `frontend/`, not a Git connection:

```bash
cd frontend
vercel --prod \
  --build-env NEXT_PUBLIC_API_BASE_URL="https://$APP_FQDN" \
  --env NEXT_PUBLIC_API_BASE_URL="https://$APP_FQDN"
```

Persist the value for later builds and set the monorepo root directory:

```bash
vercel env add NEXT_PUBLIC_API_BASE_URL --project trustdti \
  --environment production --value "https://$APP_FQDN" --yes
vercel env add NEXT_PUBLIC_API_BASE_URL --project trustdti \
  --environment preview --value "https://$APP_FQDN" --yes
vercel project update trustdti --root-directory frontend --yes
```

If you use the dashboard instead, import the GitHub repository, set **Root
Directory** to `frontend`, add `NEXT_PUBLIC_API_BASE_URL` without a trailing
slash, and deploy.

`NEXT_PUBLIC_API_BASE_URL` is baked into the client build, so redeploy after
changing it.

### Disable Vercel Authentication for a public URL

New Vercel projects can default to deployment protection. This project had
`ssoProtection.deploymentType = all_except_custom_domains`, so
`https://trustdti.vercel.app` returned a login page until protection was
disabled:

```bash
vercel project protection disable trustdti --sso
```

Recheck with an anonymous request; the production URL must return the site, not
a Vercel login.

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

Measured on 7 December: preflight to `/api/fusion/score-candidate` returned
`200` with `POST` allowed, and scoring candidate `f8d80715ce1b0b22` returned
`200` in `7.14 s` (`fusion-v1-full-20261204T184537Z`, p(ACTIVE)
`0.11884022349851`).

Measure the cold start after at least five idle minutes:

```bash
sleep 360
time curl -fsS "$APP_URL/api/health" > /dev/null
```

Measured on 7 December: after 10 idle minutes at `0` replicas, the first
`/api/health` request returned `200` in `16.475 s`; the next warm request took
`372 ms`. Allow up to ~10 minutes for scale-to-zero because the last replica
has both the scale-down and cool-down windows.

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

- **Image pull failure:** make the GHCR package public; public packages need
  no registry secret. For a private package, add a `read:packages` token
  instead of retrying `az containerapp registry set` without credentials.
- **`artifact_missing` or degraded health:** the entrypoint verifies the baked
  runtime files before starting Uvicorn. This Express environment has no log
  stream, so check revision health, replica state and HTTP responses.
- **App never scales to zero:** HTTP readiness/liveness probes count as
  requests. Use TCP probes for readiness/liveness and keep HTTP only for the
  startup probe.
- **Vercel URL asks for login:** disable Vercel Authentication with
  `vercel project protection disable trustdti --sso`, then retry anonymously.
- **First request 504:** cold start exceeded the ingress timeout. Set
  `min-replicas 1`, reduce image size, or use HF Spaces.
- **CORS failure:** the browser origin must match `TRUSTDTI_WEB_ORIGINS`
  exactly, without a trailing slash. Updating the env var creates a revision.
- **GitHub Actions build failure:** check the `HF_TOKEN` secret, the dataset
  ID and the workflow's `packages: write` permission.
- **Slow `/api/health`:** expected on a large runtime bundle; use `/` for
  probes and `/api/health` for manual checks.

## Public-mode feature flags (18 December 2026)

The API and frontend now support a read-only public profile:

- Set `TRUSTDTI_ENABLE_LIVE_SCORING=false` on the Container App to disable
  `POST /api/fusion/score` and `POST /api/fusion/score-candidate`. GET routes
  remain available. Set it to `true` only for local/live-scoring deployments.
- Set `TRUSTDTI_ENABLE_DOCS=false` to disable `/docs`, `/redoc` and
  `/openapi.json`. Keep it enabled only for local development.
- Set `NEXT_PUBLIC_ENABLE_LIVE_SCORING=false` at Vercel build time to hide the
  pair-scoring form and show the stored candidate predictions instead. The
  production Vercel project also carries `NEXT_PUBLIC_API_BASE_URL`.
- All pages are `noindex, nofollow` via `robots.ts`, page metadata and an
  `X-Robots-Tag` response header. This is deliberately reversible after
  supervisor review.
- The About-page AI-assisted-development disclosure is gated behind
  `NEXT_PUBLIC_SHOW_AI_DISCLOSURE=true` and is not published until approved
  under `D-040`.
