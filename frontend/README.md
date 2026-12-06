# TrustDTI frontend

Next.js 15 + React 19 + TypeScript + Tailwind CSS v4 rebuild of the TrustDTI
research dashboard.

This folder contains **Milestone 0: design foundation**, the **Milestone 1
local API foundation**, the **Milestone 2 typed client**, the complete
**Milestone 3 page wiring** and the **Milestone 4 guided experience** in the repo
root (`api/`). The design tokens, copy deck, component primitives, Storybook
gallery, generated OpenAPI types, TanStack Query client and all seven live
research pages are in place: Overview, Disease explorer, Candidates, Router,
Model evidence, Fusion V1 Scoring and About. A non-gating first-visit tour,
searchable glossary drawer and contextual help sit over the same pages.

## Commands

```bash
npm install
npm run dev             # http://localhost:3000
npm run storybook       # http://localhost:6006
npm run build
npm run build-storybook
npm run typecheck
npm run lint
npm run test
npm run types:api       # regenerate with the local API running
```

## Local API

The frontend is backed by a read-only FastAPI service over the existing Python
data and model layer. Run it from the repo root in a second terminal:

```powershell
uv pip install --python .\.venv\Scripts\python.exe -r requirements-api.txt
.\.venv\Scripts\python.exe -m uvicorn api.main:app --host 127.0.0.1 --port 8000
```

Or use `scripts\dev\start_api.ps1`. API docs: `http://127.0.0.1:8000/docs`.
The typed client defaults to `http://127.0.0.1:8000`; override it with
`NEXT_PUBLIC_API_BASE_URL`. Regenerate `src/lib/api/schema.ts` with
`npm run types:api` while the API is running. Overview, the Disease explorer,
Candidates, Router, Model evidence, Fusion V1 Scoring and About are live.

## Routes

| Route        | Purpose                                      |
| ------------ | -------------------------------------------- |
| `/overview`  | Live release overview, split metrics and review path |
| `/disease`   | Live single-disease evidence explorer       |
| `/candidates`| Live label-blind candidate triage          |
| `/router`    | Live deterministic evidence router          |
| `/models`    | Live pilot model evidence by split           |
| `/scoring`   | Live local Fusion V1 pair scoring (5k pilot or full dataset) |
| `/about`     | Live provenance, boundaries, glossary        |
| `/design`    | In-app design system and wireframe gallery   |

`/` redirects to `/overview`.

## Structure

```text
src/
  app/
    (app)/              # Shared AppShell routes
      overview/         # Live overview, chart, tables, fixtures, stories
      disease/          # Live search/detail, graph, tables, fixtures, stories
      candidates/       # Live candidate map, table, detail, fixtures, stories
      router/           # Live policy matrix, simulator, routes, fixtures, stories
      models/           # Live evidence, baseline tabs, replica status, stories
      scoring/          # Live local Fusion V1 pair scoring, result, stories
      about/            # Live release status, provenance, boundaries, glossary
    globals.css         # Tailwind theme + design tokens
    layout.tsx          # Inter font, metadata, toaster
  components/
    ui/                 # Button, card, badge, inputs, tabs, alerts, etc.
    api-states.tsx      # Shared loading, error and boundary states
    app-shell.tsx       # Sidebar, topbar, guide, mobile sheet, boundaries
    guided-tour.tsx     # Non-modal first-visit tour and local persistence
    guided-tour-state.ts # Pure tour state/read/resume helpers
    help-center.tsx     # Guide drawer, glossary search and shortcuts
    help-tip.tsx        # Inline contextual glossary tooltip
    route-announcer.tsx # Polite route-change announcements
    wireframe.tsx       # Labelled chart/table/graph placeholders
    router-simulator.tsx
  content/copy.ts       # Copy deck, glossary, boundaries, page copy
  lib/
    api/                # Generated OpenAPI types, client, query hooks
    design-tokens.ts    # Palette, type scale, motion tokens
    router-policy.ts    # Pure deterministic router policy
    use-prefers-reduced-motion.ts
  stories/              # Foundations stories
```

## Design rules

- Refined clinical light theme only.
- Palette: ink `#183153`, blue `#2876b9`, teal `#159b85`, amber `#d99235`,
  red `#b24a4a`, purple `#7856a6`, canvas `#f2f6fa`.
- Measured = teal, curated = blue, predicted = purple, uncertain = amber,
  negative = red. Never colour-only.
- Motion: 120ms micro, 180ms standard, 240ms overlay, 320ms chart, 600ms
  count-up. Transform and opacity only. `prefers-reduced-motion` is honoured.
- Reading target: grade 8–10. Labels stay visible; errors explain the fix.
- Target: WCAG 2.2 AA, keyboard-first core journeys.

## Scientific boundaries

The UI never labels or adjudicates a pair, never turns a prediction into a
measurement, and never opens sealed cases. Pilot results are not clinical
validation. Human annotation remains pending.

## Next milestones

1. M1 API foundation: done for health, overview, diseases, disease detail and
   candidates.
2. M2 typed API client and TanStack Query wiring: done, including router, model
   evidence, baseline, fusion metrics and fusion scoring endpoints.
3. M3 page wiring: complete. Overview, the Disease explorer, Candidates, Router,
   Model evidence, Fusion V1 Scoring and About are live.
4. M4 guided experience: complete. First-visit tour with skip/resume and keyboard
   controls, searchable glossary drawer, contextual help and route announcements.
5. Visual regression, axe, Lighthouse, keyboard-only journey review and final QA
   (M5): complete. Chrome and Edge report zero axe violations and zero document
   overflow at 375, 768 and 1440 px; desktop Lighthouse performance is `0.98` and
   all accessibility/best-practices/SEO scores are `1`. Mobile performance is
   `0.81` and remains below the `0.90` target. The M6 cutover is complete;
   Streamlit has been removed.
