# Frontend rebuild plan

Status: **Milestones 0-4, M5 accessibility/responsive QA and the M6 cutover are complete. The post-M6 split (`D-029`) and the reporting hardening (`D-030`, `D-031`) are complete: the showcase is the front door at `/`, the prototype is the five result views, and the full-dataset model is the public headline. Mobile Lighthouse performance remains below the 90 target.**

## Goal

Replace the Streamlit dashboard with a professional, accessible local web app that
keeps the research views and scientific guardrails. The new app is a Next.js
frontend backed by a small FastAPI service that reuses the existing Python data and
model layer. The showcase is the narrative front door; the prototype is the working
result surface.

The Next.js + FastAPI app is now the sole dashboard. Streamlit was retired on
6 December after all pages and the guided experience went live (`D-028`). The
post-M6 split (`D-029`) later moved Overview, About and the global boundaries
surface to the website, leaving five result views in the prototype.

## Locked decisions

- Website at `/`; prototype at `/disease`, `/candidates`, `/router`, `/models` and
  `/scoring`, with `/candidates` as the default entry. The full seven-page parity
  clause is historical and superseded by `D-029`; Overview and About now redirect
  to the website sections.
- Next.js 15 App Router, React 19, TypeScript, Tailwind CSS v4, shadcn-style Radix
  primitives, TanStack Query/Table, Recharts, Cytoscape.js.
- FastAPI backend importing `src/data_access.py` and `src/model/fusion_v1.py`; no
  duplicate data logic in TypeScript.
- Refined clinical light theme only. Professional, calm, readable; no dark mode.
- Balanced motion. Respect `prefers-reduced-motion`; animate transform/opacity only.
- Guided tour plus glossary help. Core journeys usable keyboard-only.
- Storybook is the design review surface before page-level data wiring.
- Local-only API on `127.0.0.1`; no external database or hosted service.
- No sealed cases, no annotation sheets, no Week 11 hashed package, and no raw
  datasets in the frontend or API responses.

## Architecture

```text
Next.js (frontend/)  ->  FastAPI (localhost)  ->  Python data/model layer
  typed client             read-only JSON        app_data.py, fusion_v1.py
  TanStack Query           local cache            processed Parquet, model artifacts
```

The API returns display-ready JSON: labels, provenance, display strings, chart-ready
series and explicit `null` values. It must not expose absolute filesystem paths,
raw model tensors, sealed annotation files or private retrieval keys.

## Milestones

### M0. Design foundation (complete)

- Tokens, palette, type scale, spacing, radii, motion.
- Copy deck with navigation, page copy, boundaries, glossary and empty states.
- UI primitives, AppShell, responsive sidebar/mobile sheet, boundary dialog.
- Eight route shells with labelled chart/table placeholders.
- Storybook gallery, including foundations, primitives, wireframes and router.
- Router policy extracted and unit-tested.
- Verified: typecheck, lint, unit tests, production build, Storybook build, route
  health (`/` 307; all other routes 200).

### M1. API foundation (complete)

1. Added `api/main.py`, `api/schemas.py` and `api/services.py`.
2. Added `requirements-api.txt`; FastAPI, Uvicorn and Pydantic install into the
   project venv.
3. Implemented `/api/health`, `/api/overview`, `/api/diseases`,
   `/api/diseases/{id}` and `/api/candidates`.
4. Used `lru_cache` over the disease index, candidates and Week 12 evidence; CORS
   allows only localhost frontend origins.
5. Added typed success and error envelopes, request IDs, explicit validation
   errors, 404/503 handling and nine API tests.
6. Added `scripts/dev/start_api.ps1` and `scripts/dev/start_web.ps1`.
7. Verified: `153 passed, 1 deselected`; live smoke checks all returned `200`
   for health, overview, disease search, disease detail and candidate filtering.

### M2. Typed client and remaining endpoints (complete)

1. Generated `frontend/src/lib/api/schema.ts` with `openapi-typescript`.
2. Added `/api/router/policy`, `/api/router/simulate`, `/api/models/evidence`,
   `/api/models/baseline/{split}`, `/api/fusion/status`,
   `/api/fusion/metrics/{split}`, `POST /api/fusion/score`,
   `POST /api/fusion/score-candidate`.
3. Added the typed client, TanStack Query hooks/provider, error boundary and
   loading/error states.
4. Added client tests with mocked fetch responses; full API suite is 16 tests and
   the full fast suite is `161 passed, 1 deselected`. Frontend tests are 9 passed.
5. Verified router policy/simulation, Week 12 evidence, baseline metrics, fusion
   status/metrics and a real local candidate score end to end. Pages stay as
   labelled placeholders until M3.

### M3. Page wiring (complete)

Order after API parity:

1. Overview — complete. Live metrics, provenance labels, recorded split chart
   and table, artifact health, retrieval summary and notices. Storybook has
   loaded and artifact-error states; formatting helpers have unit tests.
2. Disease explorer — complete. Live disease search and detail, bounded protein/compound
   controls, curated association table, protein profile, notes/legend and a layered
   Cytoscape graph. Disease-to-protein curated edges and protein-to-compound measured
   labels stay visually and textually separate; tables remain the accessible fallback.
   Storybook has loaded and no-curated-protein states; formatting/graph helpers have
   unit tests.
3. Candidates - complete. Live label-blind candidate table and Recharts map of
   classical baseline p(ACTIVE) against the curated anchor, with state/tier
   filters, free-text search, CSV export, selected-detail route policy and
   candidate-to-disease links. Storybook has loaded, empty and refreshing
   states; formatting, filtering, policy and CSV helpers have unit tests.
4. Router - complete. Live four-set by four-tier policy matrix, API-backed
   set/tier/budget simulator, strategy allocation table, STOP warning and the
   nine candidate routes with combined-policy intent counts and CSV export.
   Storybook has loaded, STOP and loading states; matrix, allocation, route and
   CSV helpers have unit tests.
5. Model evidence - complete. Live recorded Week 12 metrics by split, an
   accessible ROC-AUC chart/table, split-question cards, classical-baseline
   detail tabs, local Fusion V1 replica identity and pilot-status boundaries.
   Recorded evidence, baseline comparator and local reproduction stay separate;
   Storybook has loaded, temporal-baseline, baseline-loading and
   status-unavailable states; formatting and CSV helpers have unit tests.
6. Fusion V1 scoring - complete. Live split-specific local scorer with a
   `reproduction`/`full` training-set selector, Week 10-candidate and custom-pair
   modes, ready-gated submit, local test metric cards, probability/conformal
   detail, abstain and both-class alerts and a recorded-versus-live candidate
   comparison. Storybook has loaded, candidate-result, both-class, abstain,
   in-progress, full-dataset, public-precomputed, metrics-unavailable,
   candidates-unavailable and scorer-unavailable states (10); format/key helpers
   have unit tests.
7. About, provenance and glossary - complete. Live release status from
   `/api/health`, `/api/overview` and `/api/fusion/status`, artifact-health table,
   retrieval-pilot counts and replica identity, kept separate from the static
   boundaries, provenance, release notes and glossary. The page degrades to static
   content with an explicit notice when the API is unavailable. Storybook has
   loaded, loading-status, API-unavailable and degraded-artifact states;
   provenance helpers have unit tests.

Every page keeps visible source labels: measured, curated, predicted, uncertain.
Predictions never look like measurements. Placeholder copy is removed only when the
corresponding API is live and verified.

### M4. Guided experience (complete)

1. First-visit tour - complete. `GuidedTour` auto-opens after 900 ms for a new
   browser, stays in a non-modal corner card, never blocks a page, and supports
   Skip, Back, Next/Finish, `Left`/`Right` keys and `Esc`. State is persisted in
   `localStorage` under `trustdti.tour.v1`; unfinished tours resume on reload and
   can be restarted from Guide.
2. Glossary drawer - complete. `HelpCenter` opens from the header Guide button
   or `?`, provides a live search over the glossary, keyboard shortcuts and a
   restart/resume control, and keeps boundaries visible.
3. Contextual help - complete. `HelpTip` explains conformal state, p(ACTIVE) and
   anchor tier in Candidates; uncertainty and class-conditional sets in Scoring;
   cold splits and provenance in Models.
4. Local persistence and non-gating - complete. Blocked or full storage is
   tolerated; tour state never gates access to data.
5. Screen-reader support - complete. Tour steps announce through a polite live
   region and `RouteAnnouncer` announces page changes using the same navigation
   labels as the shell.
6. Added `guided-tour-state.ts` with pure persistence/resume helpers and three
   Vitest cases; added Help centre and guided-tour Storybook states; extended
   `Sheet` with a right-side drawer variant; removed the remaining literal `\n`
   text node in `app-shell.tsx`.

### M5. Accessibility and QA (complete; mobile performance residual)

- Keyboard-only core journeys: complete. Overview, Disease, Candidates, Router and
  Scoring were reached with a visible focus ring; Guide/help opened with `?` and
  closed with `Escape`.
- axe checks and manual focus-order review: complete. Fourteen page/viewport scans
  per browser produced zero WCAG A/AA violations. The remaining `color-contrast`
  incomplete items are caused by axe not resolving the background behind the fixed,
  blurred sidebar; the intended colours pass manual inspection.
- Lighthouse on desktop and mobile: complete. Desktop performance `0.98` and all
  other categories `1`; mobile performance `0.81` (range `0.81`-`0.84`) and all
  other categories `1`. Mobile performance is below the `>= 0.90` target; LCP is
  about `4.0 s` and CLS `0.108` comes from the footer moving after content settles.
- Visual regression at 375, 768 and 1440 for seven pages: complete. Twenty-one
  responsive scans per browser, zero document overflow, zero page exceptions or
  console errors.
- Reduced-motion and zoom/text-resize checks: complete. Reduced motion matched with
  no animation longer than 700 ms; 200% zoom and 200% text stayed within the viewport.
- Loading, empty, error and missing-artifact states: complete. API-unavailable
  Overview/About and an empty disease search degrade without overflow or false data.
- Cross-browser smoke test in Chrome and Edge: complete (Chrome `158.0.8127.108`,
  Edge `150.0.4078.65`).
- Ten report screenshots were refreshed after the final build.

### M6. Cutover (complete)

- Owner approved retiring the Streamlit fallback after all seven pages and the
  guided experience went live.
- Removed the Streamlit app, page package, configuration, assets, tests and
  dependencies; moved shared data access to `src/data_access.py`.
- Updated `README`, `docs/STATUS.md`, `docs/PROJECT_LOG.md` and `DECISIONS.md`
  (`D-028`).
- Commit/push only when the owner explicitly asks.

### Post-M6. Website / prototype split (complete)

- Added `D-029`. The showcase is served at `/` with `/showcase` as an alias; the
  root redirect to `/overview` was removed.
- The prototype navigation is now five result views: Disease explorer, Candidate
  triage, Evidence router, Model evidence and Fusion scoring. `/candidates` is the
  default entry.
- `/overview` redirects to `/#overview`; `/about` redirects to `/#about`. The
  global scientific-boundaries dialog and header/sidebar triggers were removed.
- The prototype keeps one footer disclaimer and a link to the website's About and
  scientific-boundaries sections. Result-specific caveats remain as Evidence notes.
- The website gained a dedicated About section, a four-card Scientific rules block,
  expanded nav/footer links, and direct links to the five result views. The
  prototype preview now shows the five-view app.
- The guided tour is six steps: intro then Candidates, Disease, Router, Models and
  Scoring. Live API/artifact/model status was dropped with the About app page;
  `/api/health` remains for QA and `/api/overview` remains for compatibility.
- QA at 1440, 768 and 390 px reports zero document overflow and zero page/console
  errors on the website and five result routes. Axe reports zero violations after
  fixing the website's contrast and brand-name findings; the site nav is exposed
  below 900 px as a compact horizontal scroller.
- Refreshed the Week 12 screenshots for the split and archived the old seven-page
  Overview/About images under `reports/week12/screenshots/legacy-seven-page/`.

### Post-M6. Reporting hardening (complete)

- Added `D-030`. `/models` and `/scoring` default to the full-dataset Fusion V1
  model. Full identity, random/temporal metrics, split cards and CSV export come
  first; the 5k pilot and original research checkpoint move under context. Scoring
  metrics, scorer, provenance and amber warning switch together, with agreement
  tests.
- Compound display names prefer the ChEMBL preferred name, then a useful synonym,
  then the ChEMBL ID, and fall back to `Compound <connectivity block>` without an
  ellipsis while retaining the full InChIKey in `pik`.
- Candidate-map and model-bar animations are disabled; report rendering uses a
  longer virtual-time budget so headless captures include data marks.
- Removed the `/design` route. `/design` returns `404`; component coverage remains
  in Storybook, and tour/announcer/copy references were removed. The stale design
  screenshot moved to `reports/week12/screenshots/legacy-seven-page/`.
- Added `scripts/qa/check_public_text.py`, `npm run check:public-text` and
  `npm run verify`. The check loads the built site in headless Chrome, strips
  markup and fails on visible `Week 10`-`Week 12`, `research 12` or `M0`-`M3`
  labels. It also asserts `/design` is `404`.
- Added `D-031` for AI-assisted dashboard code provenance with entrypoint headers
  in `api/main.py`, `frontend/src/app/(app)/layout.tsx`,
  `frontend/src/lib/api/client.ts` and `scripts/qa/check_public_text.py`.

## Design system

- Canvas `#f2f6fa`, surface `#ffffff`, border `#d7e0ea`, ink `#183153`,
  muted `#5f6e81`.
- Blue `#2876b9`, teal `#159b85`, amber `#d99235`, red `#b24a4a`,
  purple `#7856a6`.
- Semantic: measured = teal, curated = blue, predicted = purple,
  uncertain = amber, negative = red. Never colour alone; pair with text/icon.
- Type: 40/32/24/18/16/14/12 with Inter. Body 16, line height 1.5.
- Spacing: 4px base; page max width 1440px.
- Radius: 8/12/16/pill. Borders 1px, shadows subtle.
- Motion: 120ms micro, 180ms standard, 240ms overlay, 320ms chart,
  600ms count-up; nothing over 700ms.
- Breakpoints: 640/768/1024/1280/1536.

## API contract

Response envelope:

```json
{
  "data": {},
  "meta": { "release": "...", "generated_at": "...", "source": "..." },
  "warnings": []
}
```

Rules:

- `200` with `data` or `data: null`; no fabricated values.
- `400` for invalid input; `404` for unknown ID; `503` for missing local artifacts.
- Include `provenance` for every measured/curated/predicted field group.
- Use `null` and an `unavailable_reason`, never placeholder numbers.
- No absolute paths, secrets, sealed labels or raw annotation rows.

## Guardrails

- Never label or adjudicate a candidate pair.
- Never open `cases/sealed.json` or hashed Week 11 packages.
- Never run `scripts/week11/run_week11_pipeline.py --phase prepare`.
- Keep the 48-pair/47-publication annotation state PENDING.
- Do not claim original Week 12 checkpoint parity for the local reproduction.
- Do not present Open Targets scores as causal probabilities.
- Do not make clinical, prospective or adaptive-retrieval benefit claims.

## Current verification

```text
npm run typecheck          pass
npm run lint               pass
npm run test               50 passed (10 files)
npm run build              pass
npm run build-storybook    pass
check:public-text          pass for 8 routes; `/design` 404; no visible internal
                           week or milestone labels
route health               / serves the showcase; /showcase 200,
                           /disease 200, /candidates 200, /router 200,
                           /models 200, /scoring 200; /design 404;
                           /overview 307 -> /#overview; /about 307 -> /#about
production route           showcase and five result routes 200 on port 3000
responsive                 site + five result routes at 1440, 768 and 390:
                           0 document overflow, 0 page/console errors; site nav
                           present at 390/768; app exposes five nav links
axe                        0 violations on `/` and the five result routes at
                           1440; 0 on /candidates, /disease and /scoring at 390
guided tour                auto-opens at 1/6, advances to 6/6, Finish exposed
screenshots                refreshed website, five result views and disease mobile;
                           old seven-page Overview/About archived
pytest -q                  159 passed, 1 deselected
API tests                  16 passed (included in pytest)
API smoke                  health, overview, disease search, disease detail,
                           candidates, router, models and fusion metadata 200;
                           POST /api/fusion/score-candidate 200
browser DOM                /disease loaded disease, metrics, graph and notes;
                           no graph fallback. /candidates loaded the map,
                           table, selected detail and route policy. /router
                           loaded the policy matrix, simulator and candidate
                           routes with no error state. /models loaded the
                           recorded chart/table, baseline detail tabs, local
                           replica identity and boundaries with no error or
                           loading state. /scoring loaded the local metric cards,
                           candidate selector, split selector and empty result
                           panel with no error or CORS state. /about loaded the
                           live status cards, artifact-health table, retrieval
                           counts, boundaries, provenance and glossary with no
                           error state. /scoring and /candidates also showed the
                           Guide trigger, auto-opened first-visit tour and
                           contextual-help text with no hydration or CORS error.
guided interaction         headless Chrome/CDP on /scoring verified auto tour,
                           Guide drawer, 9 -> 3 glossary search, tour start from
                           drawer with focus on the tour card, Right/Esc keys,
                           dismissed-state reload, `?` shortcut, resume/restart,
                           7/7 Finish, completed persistence, and route
                           announcement; no page exception or console error.
```
