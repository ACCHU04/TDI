# STATUS: current TrustDTI project state

*Last updated: 2026-12-18. Detailed history is maintained in `PROJECT_LOG.md`.*

## Public-surface hardening (18 December 2026)

- Live Vercel: `https://trustdti.vercel.app`, project `acchu04s-projects/trustdti`, root directory `frontend`, SSO protection disabled. Production deployment `dpl_497UoT3sSFYvdwJpKuCPXEn7wtdh` (`https://trustdti-b0w7r0x97-acchu04s-projects.vercel.app`) is aliased to the production URL. Static showcase links and footer/help About links open in the same tab; the prototype launch goes to `/candidates`.
- Live Azure backend: `https://trustdti-api.nicedune-ca0946fc.uaenorth.azurecontainerapps.io`; `/api/health` is `200` with cold starts around 17-26 seconds. Azure CLI management remains blocked by `AADSTS530035`, so no ACA image or env was changed.
- Owner-authorized commit/deploy set: API docs/live-scoring flags, `robots.ts`, noindex page metadata, `X-Robots-Tag` header, explicit `Open candidate triage` button in Disease Explorer, contract/public-surface/navigation tests and deployment docs.
- Vercel production/preview now have build-time `NEXT_PUBLIC_ENABLE_LIVE_SCORING=false`; the live deployment uses stored predictions. Azure Container App still needs `TRUSTDTI_ENABLE_LIVE_SCORING=false` and `TRUSTDTI_ENABLE_DOCS=false`. The AI-disclosure flag stays off until `D-040` is approved.
- Verification: Python `187 passed, 1 deselected`; frontend typecheck/lint clean, `57` tests passed, Next build and Storybook build succeeded; `git diff --check` clean. Commit and push were made in the owner-authorized deployment pass.

## One-line state

**TrustDTI has a validated measured DTI network, a curated protein–disease association network, a classical baseline, a full-dataset locally trained ChemBERTa + ESM-2 Fusion V1 model, a row-capped 5k pilot and a locally retrained reproduction for provenance, a small human-reviewed literature pilot, and a professional read-only Next.js + FastAPI research dashboard that is now publicly deployed on Vercel + Azure Container Apps.** The retrieval pipeline now returns mechanistic and counter-intent candidates under a documented full-text revision; a shared mechanical term-location index and a one-row annotation tool are ready for the 48 blinded pair rows across 47 publications from the 2 December run, but those labels are still being collected and are not yet locked, so the main adaptive-retrieval hypothesis is still not established. An isolated no-transformer temporal hybrid now outperforms the frozen transformer on 2020-2025 overall and compound-cold, while the transformer still wins 2020, 2023 and 2025; no primary replacement is made. The application operates on local curated Parquet data and is not a continuously updating knowledge graph. The Next.js + FastAPI rebuild has completed its design-foundation, local API-foundation, typed-client, page-wiring and guided-experience milestones. The narrative website now lives at `/`; the working prototype is the five result views at `/disease`, `/candidates`, `/router`, `/models` and `/scoring`, with `/candidates` as the default entry and a non-gating first-visit tour and glossary. Overview, About and the global boundaries dialog were moved out of the prototype under `D-029`. It is the sole dashboard; Streamlit was retired on 6 December under `D-028`. M5 accessibility and responsive QA passed in Chrome and Edge with zero axe violations and no document overflow, and the split website and five result views passed axe and responsive checks; the final browser/axe rerun for the reporting-hardening changes is complete with zero violations. Mobile Lighthouse performance remains below the 90 target.

## Fusion V1 target-cold and temporal tuning (9 December)

- Added split-aware validation and full-train refit support to `src/model/train_fusion_v1_reproduction.py`: protein-disjoint validation for `targetcold`, chronological validation for `temporal`, and no calib/test use for selection.
- Added `scripts/analysis/tune_fusion_v1_head.py` with reusable cached-embedding tuning, per-run checkpoint/scaler/JSON/prediction saving, and `--resume`.
- Finished all 30 training runs: 16 screen, 12 confirm, and 2 final refits. Every screened, confirmed, and final run is saved under `outputs/fusion_v1_tuning/runs/`; 30 run directories contain `fusion_head.pt`, `scaler.joblib`, `result.json`, and `predictions.npz`.
- Final artifact: `models/fusion_v1_full_tuned_20261208T223122Z`; model ID `fusion-v1-tuned-20261208T223122Z`; `FusionV1Scorer` artifact status is available and all four split heads load.
- `targetcold`: ROC-AUC `0.9043` (baseline `0.8920`), accuracy `84.16%` (baseline `83.25%`), Mondrian coverage `93.42%`, empty sets `0`.
- `temporal`: ROC-AUC `0.8022` (baseline `0.8030`), accuracy `71.93%` (baseline `71.84%`), Mondrian coverage `72.53%` (baseline `70.02%`), empty sets `6,357` (baseline `16,504`). Coverage remains far below nominal `90%`.
- Reporting correction (`D-039`): target-cold `0.9043` is inside the 5-seed full-dataset observed range `[0.8983, 0.9052]` (mean `0.9024 ± 0.0030`) and only `+0.0019` over that mean, so it is not a robust gain over the deployed seed-42 `0.8920`. The 5-seed temporal mean is `0.8026 ± 0.0098`; tuned `0.8022` is flat/slightly lower. These are observed seed spreads, not confidence intervals. The tuned artifact remains exploratory, not deployed.
- Temporal calibration policy selected on calib-internal 2019: `recent_1y`; test policy results are exploratory only.
- Full Python test suite: `176 passed, 1 deselected`.
- The earlier aborted tuning run left only 8 `targetcold` screen records; those were retrained so every run now has saved outputs. No commit or push was made.

## Temporal coverage diagnosis and walk-forward variant (9 December)

- Temporal coverage diagnostics are saved in `reports/analysis/temporal_coverage_by_year.{json,md}`. Coverage is low in every test year, not only 2020: tuned Mondrian coverage is `77.56%`, `69.47%`, `68.33%`, `76.93%`, `66.07%` and `68.27%` for 2020-2025.
- The fixed Mondrian rule produces `0` two-label sets and an empty-set band; APS-Mondrian alone reaches `75.75%` overall, still far below nominal `90%`.
- Walk-forward class-conditional APS-Mondrian calibration reaches `87.38%` overall coverage on the 2020-2025 deployment simulation, with mean set size `1.348`, `1,022` empty sets and `137,850` two-label sets. By year: `81.59%`, `85.17%`, `84.37%`, `94.22%`, `86.79%`, `87.86%`.
- The walk-forward result uses 2019 plus earlier test years for each year, so it is not a clean single-shot held-out estimate. The single-shot tuned result remains `72.53%`.
- New artifact: `models/fusion_v1_full_walkforward_20261209T023454Z`; model ID `fusion-v1-walkforward-20261209T023454Z`. The tuned artifact is untouched.
- `FusionV1Scorer.score(..., year=Y)` and `conformal_sets(..., year=Y)` now select year-specific calibration; no year uses the latest saved year for the walk-forward artifact.
- API variant `walkforward` exposes the latest walk-forward artifact for status, metrics and scoring. Score requests accept optional `year`; omitting it uses the latest saved year. It remains opt-in and is not the default deployed model.
- Reports: `reports/analysis/temporal_walkforward_calibration.{json,md}` and `reports/analysis/temporal_conformal_comparison.{json,md}`. Decision `D-036`; full Python suite `180 passed, 1 deselected`.
- Owner decided to keep the walk-forward variant opt-in, not the default packaged model. Open: UI display of year-specific calibration; 2020 coverage remains `81.59%`, and the policy requires rolling labels.

## Temporal accuracy correction and cold baseline (9 December)

- Accuracy gap was inflated by prevalence. Calibration `n=127,926`, prevalence `0.6482`, accuracy `0.9057`, floor `0.6482`, lift `+0.2575`, AUC `0.9622`; temporal test `n=392,879`, prevalence `0.4690`, accuracy `0.7193`, floor `0.5310`, lift `+0.1882`, AUC `0.8022`. The real lift drop is `0.0693`, not `0.1864`; the AUC drop is `0.1600`, so ranking degradation is real.
- `2022` and `2023` are below their majority floors (`-0.0146` and `-0.0717`); raw accuracy is not comparable across years. `2025` has `11,418` rows, not a few hundred. Full per-year table: `reports/analysis/temporal_accuracy_diagnostics.{json,md}`.
- `2020` is inside temporal test, not a separate boundary fold: `TEMPORAL_CUTOFF=2020`, and `year >= cutoff` is assigned to test in `src/network/build_network1.py:157-165`. Its high accuracy is a prevalence/boundary effect, not smooth temporal decay.
- The temporal split is mainly a new-compound problem: `76.2%` of test compounds are unseen versus train+calib; only `2.1%` of targets are unseen.
- Temporal conformal limitation is now written up: split exchangeability is broken by construction, so the nominal `90%` guarantee is void on temporal, not weakened; realised coverage is `72.53%` fixed and `87.38%` walk-forward. See `reports/analysis/temporal_conformal_limitation.md`.
- Hard freeze under `D-037`: do not retrain, rethreshold, add features, rebuild primary artifacts, or change primary API/router behavior until the Week 11 48-row annotation is locked and kappa is computed. The exact model-derived state behind the 48 rows must remain frozen; annotation is in progress and those files must not be edited.
- Built the pre-2019/2019 compound-cold harness and cheap baseline before any hybrid: `scripts/analysis/temporal_cold_baseline.py`; report `reports/analysis/temporal_cold_baseline.{json,md}`. Train `668,830`; validation `56,080`; compound-cold `53,841`, prevalence `0.7413`. Cold AUC: ECFP-only `0.6887`; ECFP + target context `0.7799`; target-conditioned Tanimoto rule `0.8498`; target-context + rule rank `0.8549`; frozen confirm transformer `0.8399`.
- No transformer embeddings are used by the ECFP/rule baselines, and the Tanimoto rule uses pre-2019 training labels only. The rule and rank rows are ranking scores, not calibrated probabilities. No 2020+ test rows were loaded. No primary artifact was changed.

## Temporal forward cheap baseline (9 December)

- Added an isolated no-transformer hybrid: ECFP4 + target context + out-of-fold target-conditioned Tanimoto. Rule features for training are 5-fold `GroupKFold` by `pik`, so a row never sees its own fold; test rule features use pre-2019 training labels only. No 2020+ label is used for training or feature construction.
- 2019 compound-cold result: hybrid AUC `0.8569`, rule `0.8498`, frozen confirm transformer `0.8399`. This is a small but consistent signal over the rule.
- 2020-2025 forward test (train pre-2019 `668,830`; test `392,879`; compound-cold `308,762`; test prevalence `0.4690`, cold `0.5872`): hybrid AUC `0.8210` vs frozen `0.8022`; paired target-cluster gap `+0.0190` [95% CI `+0.0018`, `+0.0379`]. The rule alone is `0.8001` vs frozen `-0.0014` [`-0.0196`, `+0.0162`], effectively a tie. Hybrid minus rule is `+0.0205` [`+0.0142`, `+0.0277`].
- Compound-cold forward: hybrid `0.8204` vs frozen `0.7864`, gap `+0.0339` [`+0.0183`, `+0.0505`]; rule `0.8068`, gap `+0.0203` [`+0.0024`, `+0.0387`].
- The superiority is not uniform by year: frozen wins `2020` (`0.8477` vs `0.8370`), `2023` (`0.8237` vs `0.7726`) and `2025` (`0.7752` vs `0.7576`); hybrid wins `2021`, `2022` and `2024`. Those frozen-winning regimes need separate analysis before any replacement claim.
- Accuracy is secondary but recorded: hybrid `0.7598` vs frozen `0.7193` on all test, and `0.7254` vs `0.7265` on compound-cold. The rule is ranking-only; its 0.5-threshold accuracy is not meaningful.
- Reports: `reports/analysis/temporal_cold_hybrid.{json,md}` and `reports/analysis/temporal_forward_baseline.{json,md}`. `D-038` makes this the temporal reference challenger. No primary artifact was changed; annotation remains frozen under `D-037`.

## Week 11 mechanical term-location index and annotation tool (7 December)

- Built one label-free index from the blinded `retrieval_annotation_sheet.csv`: `reports/week11/term_location_index.csv`, `.json`, `_manifest.json` and `_methods_note.md`, plus `reports/week11/term_location_uniprot_aliases.json`. It reports where drug and gene terms occur, not whether a pair is supported; no strategy file was read.
- Coverage is 48 rows: 37 `full_text_xml` and 11 `abstract_json_only`. Content hashes: CSV `49469b716f7846d15904ffb5fcb53df831877fe9d0ca3cef3c50efd9a22420a0`; JSON `c2d9614ee501280ec827ff87b6774629242a643723560a39a2596be3f41fb187`; manifest `9b5319e9d34ad1630e9fac4baae510f7cb92d2b6ae57d97d30493d57abd3c74e`.
- The index reports actual subsection paths (for example `Methods — Heroin Self-Administration Behavior.`), every hit offset in normalized document text, same-subsection co-occurrence, and the character gap between the nearest drug hit and nearest gene hit. The tool shows every hit snippet in document order, 200 characters either side, unfiltered and unranked; snippets are generated locally from cached text and are not stored in the index.
- Built `scripts/week11/annotate_week11.py`: local one-row UI, term highlighting, subsection/nearest-distance/snippet display, parse confidence, keyboard label entry, rationale and autosave to a new `retrieval_annotation_tool_<annotator>.csv`; no prefill and no edits to the frozen owner/Abhishek sheets.
- Rows 12/16 remain flagged as the user-requested same-work pair, but the inspected data names different records: data row 12 is `PMID:36764577` / `DAUNORUBICIN` / `OPRK1`; data row 16 is `PMID:42624953` / `PONATINIB` / `ACVRL1`. The index preserves the factual IDs.
- Verification: targeted pytest `33 passed`; tool payload checked on the long-paper row (drug in `METHODS — Heroin Self-Administration Behavior.`, gene in `METHODS — Serotonin and Opioid Receptor Functional Assays.`, no same-subsection co-occurrence, nearest gap `15,301` characters, 5 snippets); all 48 rows checked for offset/text alignment with zero mismatches; all 48 tool payloads checked with 598 snippets and zero term/section/snippet-range mismatches; test labels removed. OWNER tool restarted at `http://127.0.0.1:8765` with 48 rows and 0 completed. Annotation remains PENDING; `D-033` and `D-034` record the method.

## Azure Container Apps deployment path (7 December)

- Added a second backend deployment path alongside Vercel + HF Spaces: GitHub Actions stages the allowlisted runtime bundle, bakes it into `ghcr.io/acchu04/trustdti-api`, and publishes SHA-tagged images. `docs/DEPLOY_AZURE.md` covers the Azure Container Apps commands, probes, Vercel wiring and smoke tests.
- The ACA design is `2.0 vCPU / 4 GiB`, `min-replicas 0`, `max-replicas 1`, external ingress on `7860`. Azure needs no runtime HF token because the runtime data is baked into the image. GHCR is public, so the derived data in the image is public; the staging allowlist still excludes raw data, sealed cases, embeddings and blinded outputs.
- Cost is explicit: the monthly free grant covers about 25 active hours at this size, not 24/7. Probes target `/` rather than `/api/health` because health reads Parquet row counts. Cold start must be measured after idle; fallback is `min-replicas 1`, a smaller image, or HF Spaces.
- The model-cache step was fixed on 7 December (the inline Python used an illegal `for` after `;`). Commit `09adfb5` builds successfully in run `47746815914`, and the public `ghcr.io/acchu04/trustdti-api` image is available as `latest` and `sha-09adfb5`.
- Live deployment is up: backend `https://trustdti-api.nicedune-ca0946fc.uaenorth.azurecontainerapps.io` and frontend `https://trustdti.vercel.app`. The app `trustdti-api` runs image `sha-09adfb5` at `2.0 vCPU / 4 GiB`, `0..1` replicas, external ingress on `7860`, with an HTTP startup probe on `/` and TCP readiness/liveness probes on `7860`. HTTP readiness/liveness probes kept one replica warm; the TCP change restored scale-to-zero.
- Azure for Students policy rejected `centralus` (`RequestDisallowedByAzure`), so the ACA environment is in `uaenorth`. It is Express mode with `--logs-destination none`, so application log streaming may be unavailable; use revision health and HTTP checks.
- CORS is set to the exact production origin `https://trustdti.vercel.app`; the live API returns that `Access-Control-Allow-Origin`. Vercel project `trustdti` has Vercel Authentication disabled, and `NEXT_PUBLIC_API_BASE_URL` is saved for production and preview builds.
- Verified: backend `/`, `/api/health`, `/api/diseases`, `/api/candidates`, `/api/router/policy`, `/api/models/evidence` and `/api/fusion/status` return `200`; `POST /api/fusion/score-candidate` returned `200` for candidate `f8d80715ce1b0b22` in `7.1 s`; CORS preflight returned `200` with the exact origin; all eight Vercel routes return `200`; the headless public-text check passes all eight routes. After 10 idle minutes at `0` replicas, cold start was `16.475 s` for `/api/health`; the next warm request was `372 ms`.

## Result app hierarchy and deduplication (7 December)

- All five result views now use one eyebrow-free `PageHeader`: the H1 is the navigation name and the description explains the page in one sentence. Tour order is Disease, Candidates, Router, Models, Scoring.
- Disease search is rebuilt around one panel and recent searches. Query priority is URL `?q=`, then the latest stored search, then `bilateral breast cancer`; explicit searches persist in `trustdti.disease.recent.v1` (maximum five, case-insensitive, clearable). Examples and the duplicate search loader are gone; matching rows carry a restrained blue accent.
- Disease detail no longer repeats a disclaimer strip, `Read-only` badge, `Next step` card or separate Network 2 coverage card. Coverage is disclosed inside Evidence notes; the legend and metrics remain.
- Candidates dropped the header `Routing policy` action and three-card how-to; Router now uses one ordered policy strip and one Boundaries card; Models merged caveats and reading guidance into "Limits and reading notes"; Scoring dropped the header `Model evidence` action and "How to read a score" section, with the key checks folded into the provenance alert.
- Verification: `npm run verify` passes (typecheck, lint, `54 passed, 11 files`, public-text on eight routes); production build passes. Headless Chrome on the new build at 1440 and 390 px reports the expected H1 on all five views, zero horizontal overflow, zero axe WCAG 2.0/2.1 A/AA violations and zero page/console errors. Search history passed first visit, persist, URL override, reload restore and clear checks.
- The existing `3000` server predated this pass; the build was checked on `3100`, then the public `3000` server was restarted onto it. Owner visual review remains; annotation remains PENDING. Owner approved commit/push on 7 December.

## Showcase intro loader - light glass 3D first-visit screen (7 December)

- `frontend/public/showcase/index.html` now has a showcase-only intro overlay: a 3D orbit visual with three rotating evidence nodes around the brand mark, `TrustDTI / Evidence observatory`, `Preparing the evidence map`, an evidence-surfaces note, a steel-to-teal progress bar and a visible `Skip intro` button.
- `frontend/public/showcase/styles.css` styles it as light glass: translucent white gradient, `blur(20px) saturate(140%)`, a `blur(18px)` card, `#e5ebf2` progress track and a compact 520 px layout. The orbit uses CSS `perspective`, `preserve-3d`, three independently spinning rings and a slow scene tilt; no canvas or WebGL is needed. It matches the white UI rather than the two dark content panels.
- Timing: first visit per browser session (`trustdti.intro.v1` in `sessionStorage`), 1.6 s minimum, 4 s hard cap, dismissed when `load` and `document.fonts.ready` settle. The 4 s value is a cap, not a fixed delay.
- Accessibility and fallbacks: `role="dialog"` with `aria-modal`, `aria-busy`, labelled/described content and focus on the overlay then `main`; header, main and footer are `inert` while it is active; Skip and Escape dismiss; reduced motion and seen sessions skip it; `<noscript>` hides it without JavaScript; a 6 s fail-safe clears a stuck overlay and `inert`.
- Verification: `npm run verify` passes (typecheck, lint, `50 passed, 10 files`, public-text on eight routes). Headless Chrome/CDP at 1440x900 and 390x844 shows the overlay on a fresh session, a 430 px/342 px card, a 156 px/138 px 3D orbit visual with `intro-hover` plus three spin animations, three `inert` regions, focus on the overlay and no horizontal overflow; after the minimum it is removed, storage is set and focus moves to `main`. Reload, reduced-motion, Skip and no-JavaScript paths were checked; axe reports zero violations both while the overlay is active and after dismissal, and the run records zero console errors or warnings.
- Next: recheck mobile Lighthouse with the first-visit overlay; annotation remains PENDING. Owner approved commit/push on 7 December.

## Showcase redesign - white release page with icon nav (6 December)

- `frontend/public/showcase/index.html` is rewritten as a professional, white release page. Removed the hero "See the live surface" link and its motion, the fixed backdrop grid and the two blurred backdrop glows, plus grain and orbit decoration; flat surfaces and restrained steel/teal/amber accents replace them.
- `frontend/public/showcase/styles.css` uses a white/light token system (`#ffffff` page, `#f4f7fa` bands, dark ink type), flat buttons, a clean metrics strip, evidence bars and responsive rules down to 390 px. Dark colour appears only in the hero evidence panel and the prototype carousel. Section content reveals on scroll with reduced-motion fallbacks.
- Top navigation now has one outline icon per section (Overview grid, About info, System linked nodes, Evidence bars, Prototype browser, Boundaries shield) and a sticky frosted-glass header: translucent white gradient with `backdrop-filter: blur(16px) saturate(160%)`, a rounded glass nav capsule, and glass chips below 1120 px. `scroll-margin-top` keeps anchor targets clear of the bar; a solid-white fallback covers browsers without `backdrop-filter`.
- `frontend/public/showcase/scene.js` draws a structured compound/protein/disease graph on subtle rings with slow auto-spin, drag rotation and a static reduced-motion render.
- Section 05 is a spiral gallery of eight crisp `1440x900` (2x) viewport screenshots: disease overview, disease evidence, candidate triage, candidate detail, router policy, router simulator, model evidence and fusion scoring. The gallery sits on one deep-slate colour panel with no grid or vignette, consistent 16:10 card framing and a live `01 / 08` counter. It auto-spins every 4.2 s, pauses on drag/keys/focus, resumes after idle, and supports drag/swipe, arrows and dots. Images live in `frontend/public/showcase/screens/` with a mirror in `reports/week12/screenshots/gallery/`; the old full-page crops were removed because they showed mostly blank gutters.
- Release facts corrected: About says `Prediction surface: Local full-dataset Fusion V1 model`; the manifest says `Full-dataset local model (available)` with the 5k pilot kept as provenance (`D-030`). Removed `Research release 02`, `12-week research release`, `Concept 01` and all mojibake glyphs; footer says `Research prototype / not a clinical tool`.
- Accessibility: axe-core WCAG 2.0/2.1/2.2 A/AA reports zero violations on `/` at 1440 and 390 px and on all five result views at 1440 px. Fixed the pipeline `article[role="listitem"]` roles (now a labelled group of articles), raised the light-palette small-text contrast (`--muted-2` `#64727f`, `--muted` `#52616e`), and named the two complementary landmarks (`App sidebar`, `Disease context`) that collided on `/disease`.
- Verification: `npm run verify` passes (typecheck, lint, `50 passed, 10 files`, all eight rendered public-text routes). Headless Chrome/CDP at 1440x900 and 390x844 reports zero horizontal overflow and zero console/page errors; eight gallery cards load eight `2880x1800` images, the live counter and auto-spin work, the drag gallery works, the evidence canvas draws, and all 32 scroll-reveal targets show after scroll. Header checks at 1440/1024/768/390 px show six icons, `position: sticky`, computed backdrop blur, a wrapped two-row header with scrollable chips below 1120 px, and anchor landings 104 px (desktop) or 152 px (wrapped) from the viewport top, 36-50 px below the bar. Pixel sampling of the refreshed capture confirms white page/hero, `#f4f7fa` bands, two dark panels and a light-gray footer. `/showcase` returns `200`; `/design` returns `404`. `website.png` and `website-mobile.png` were refreshed.
- Next: mobile Lighthouse remains below `0.90`; annotation remains PENDING. Do not commit or push without owner approval.

## Frontend split - website front door and result-only prototype (6 December)

- `/` now serves the showcase; `/showcase` remains an alias. The old root redirect to `/overview` is removed. The root rewrite is in `beforeFiles` in `frontend/next.config.ts` so it wins over App Router files.
- Prototype navigation is now five result views: Disease explorer, Candidate triage, Evidence router, Model evidence and Fusion scoring. `/candidates` is the default entry and brand link.
- `/overview` redirects to `/#overview`; `/about` redirects to `/#about`. The global scientific-boundaries dialog, sidebar item and header trigger are removed from the app shell.
- The prototype keeps one footer guardrail: the research-use disclaimer plus an "About & scientific boundaries" link to the website in a new tab. Result-specific caveats remain, and the old "Boundaries and notes" headings are now "Evidence notes".
- The website now has a dedicated About section, a four-rule Scientific rules block, About in the nav/footer, and direct links to all five result views. The prototype preview shows the five-view app with `/candidates` active.
- The guided tour is six steps: intro then Candidates, Disease, Router, Models and Scoring. Guide copy points scientific boundaries at the website.
- Live API/artifact/model status is no longer shown as a prototype page; operational health remains available from `/api/health`. `/api/overview` remains available for compatibility.
- Verification: frontend `50 passed, 10 files`; typecheck, lint and production build pass. `/` and `/showcase` return `200`; the five result routes return `200`; `/design` returns `404`; `/overview` and `/about` return `307` to the website anchors. The rendered-text check passes all eight public routes and fails on any visible `Week 10`-`Week 12`, `research 12` or `M0`-`M3` label.
- Headless Chrome CDP at 1440, 768 and 390 px reports zero document overflow and zero page/console errors. Axe WCAG 2.0/2.1/2.2 A/AA reports zero violations on `/` and the five result routes at 1440 px, and on `/candidates`, `/disease` and `/scoring` at 390 px. The first website pass found 29 contrast failures and a brand-name mismatch; those styles are fixed and the rerun is clean.
- The website section nav is exposed at 390 and 768 px as a compact horizontal scroller; the result app exposes its five links with the correct current page. The six-step tour auto-opens, advances to `6 / 6`, and exposes Finish.
- Refreshed `website.png`, `website-mobile.png`, the five result-view screenshots and `disease-mobile.png`; archived the old seven-page `overview`/`about` images and the removed `/design` gallery under `reports/week12/screenshots/legacy-seven-page/`.
- Next: human annotation remains PENDING; matched-budget evaluation and adaptive-retrieval claims remain blocked.

## Frontend reporting hardening (6 December)

- `/models` and `/scoring` now default to the full-dataset Fusion V1 model (`fusion-v1-full-20261204T184537Z`). Full identity, random/temporal metrics, split cards and CSV export come first; the 5k pilot and original research checkpoint remain visible under a context section (`D-030`).
- `/scoring` switches metrics, scorer, provenance and the amber warning together. `scoringModelAgreement` and its tests assert that the selected variant agrees with the displayed metrics.
- Full random test split: `1,333,906 / 285,834 / 285,836` train/calib/test; ROC-AUC `0.9850844521021458`, accuracy `0.9397451685581942`, average precision `0.9746007417445252`, balanced accuracy `0.9432240832790526`, Brier `0.04555318562212617`, Mondrian coverage `90.07157950712997%`, empty sets `19,201`. Full temporal accuracy `71.84%`, ROC-AUC `0.8030`.
- Compounds now show a preferred ChEMBL name, useful synonym or ChEMBL ID; unnamed compounds use `Compound <connectivity block>` without an ellipsis, while the full InChIKey stays in `pik`.
- Chart animation is disabled for the candidate map and model bars, and report rendering uses a longer headless virtual-time budget, so data marks no longer depend on animation timing.
- The `/design` route was removed; component coverage remains in Storybook. `/design` now returns `404`.
- Public-copy mappings cover internal week and milestone labels, and `scripts/qa/check_public_text.py` loads the built site in headless Chrome, strips markup and fails on visible `Week 10`-`Week 12`, `research 12` or `M0`-`M3` text. It also requires `/design` to return `404`. `npm run check:public-text` runs it; `npm run verify` chains typecheck, lint, tests and the check.
- Verification: frontend `50 passed, 10 files`; typecheck, lint and production build pass; rendered-text check passes all eight public routes. Python `159 passed, 1 deselected`; targeted API and compound-name tests `25 passed`.
- Decisions: `D-030` (full-dataset-first reporting) and `D-031` (AI-assisted dashboard code provenance with entrypoint headers).
- Screenshots: refreshed the website, five result views and two mobile views after the final build; the stale `/design` image moved to `reports/week12/screenshots/legacy-seven-page/`.
## Network 2 coverage transparency (6 December)

- Added `Network2Coverage` to the API and attached it to `DiseaseDetailData`. Counts are derived at read time from `outputs/week10/network2_validation_audit.json` and `outputs/week09_network2/opentargets_target_validation_audit.json`; there are no hardcoded display counts.
- Current audit coverage: `2,295 / 2,312` proteins mapped, `17` outside the bridge (`9` no Ensembl, `2` no Open Targets target, `6` unresolved one-to-many), `125 / 131` one-to-many resolved, `21,268` diseases and `1,633,220` target-disease associations.
- The Next.js disease detail page shows a global “Network 2 coverage” card beside the evidence legend; it is hidden if the audits are missing or inconsistent.
- Open Targets scores use `formatAssociationScore`: `0` renders as `0.000`, positive values below `0.001` render as `<0.001`, and null renders as `—`. Median pChEMBL keeps the three-decimal formatter.
- No rows are filtered or hidden, no data were rebuilt, no annotation was opened and no new source was added.

## Frontend rebuild – M5 accessibility and responsive QA (6 December)

- Chrome `158.0.8127.108` and Edge `150.0.4078.65` each ran 21 page/viewport scans across the seven research pages at 375, 768 and 1440 px: zero document overflow, zero page exceptions, console errors or error-level log entries, and the expected `<h1>` on every page.
- axe WCAG 2.0/2.1 A/AA ran on 14 page/viewport combinations per browser: zero violations. Each scan reports one `color-contrast` incomplete group because axe cannot determine the background behind the fixed, blurred sidebar; manual inspection of the intended colours passes and no violation is raised.
- Keyboard-only navigation reached Overview, Disease, Candidates, Router and Scoring with a visible focus ring; Guide/help opened with `?` and closed with `Escape`. Reduced motion matched with no animation longer than 700 ms; 200% zoom, 200% text, API-unavailable Overview/About and an empty disease search kept the document within the viewport.
- M5 fixes: explicit Boundaries accessible name; `--color-muted: #5f6e81`; amber badge text `#975f1a`; focusable table scroll wrapper; wrapping disease tabs; `min-w-0` grid children; `BaselineStat` note inside `<dd>`; removed low-opacity scoring/API-state text; footer and help text use the muted token. Chart tick/label colours and the design-token catalogue were aligned to the same muted value.
- Lighthouse on `/overview`: desktop performance `0.98`, accessibility/best-practices/SEO `1`, LCP `913 ms`, CLS `0.066`, TBT `0 ms`; mobile performance `0.81`, accessibility/best-practices/SEO `1`, LCP `4,005 ms`, CLS `0.108`, TBT `202 ms`. Mobile performance varies (`0.81`-`0.84`) and remains below the plan's `>= 0.90` target; the CLS is attributed to the footer moving after dynamically loaded content settles.
- Final screenshots: eight desktop images at `1425 px` content width plus overview and disease at `390 px`, ten files totalling `4,021,277` bytes, refreshed after the final build. `.gitignore` now excludes both full Fusion V1 directories and the locally rendered completion-plan PDF.
- Frontend: `49 passed, 10 files`; typecheck, lint, production build and Storybook build pass. Python is unchanged at `157 passed, 1 deselected`.
- Next: optional mobile performance work and owner visual review of the refreshed screenshots. Accessibility/responsive QA is complete; annotation remains PENDING.

## Frontend rebuild – M4 complete, guided experience live (5 December)

- New `frontend/` app: Next.js `15.5.29`, React `19.1.0`, TypeScript, Tailwind CSS v4, Radix/shadcn-style primitives, TanStack Query/Table, Recharts, Cytoscape.js and Storybook 11.
- Locked clinical light theme with semantic provenance colours, type/spacing/motion tokens, accessible primitives and a single scientific-boundaries dialog.
- Eight labelled routes: `/overview`, `/disease`, `/candidates`, `/router`, `/models`, `/scoring`,
  `/about`, `/design`; `/` redirects to `/overview`. All seven research pages are now live; `/design` remains
  the in-app design-system gallery.
- Storybook covers foundations, primitives, wireframes and the deterministic router simulator; framework migrated to `@storybook/nextjs-vite`.
- Router policy extracted to `frontend/src/lib/router-policy.ts` with six Vitest cases.
- M1 API complete: `api/main.py`, `api/schemas.py`, `api/services.py`; typed envelopes and errors; request IDs; localhost CORS; lru-cached disease index, candidates and Week 12 evidence.
- M1 endpoints: `/api/health`, `/api/overview`, `/api/diseases`, `/api/diseases/{id}` and `/api/candidates`.
- M2 API complete: `/api/router/policy`, `/api/router/simulate`, `/api/models/evidence`, `/api/models/baseline/{split}`, `/api/fusion/status`, `/api/fusion/metrics/{split}`, `POST /api/fusion/score` and `POST /api/fusion/score-candidate`.
- Generated OpenAPI types in `frontend/src/lib/api/schema.ts`; typed client, TanStack Query hooks, query provider, loading/error states, error boundary and API-state Storybook stories added.
- Overview live: `/overview` uses `/api/overview` and `/api/health` for five provenance-labelled metrics, a recorded Week 12 split chart/table, artifact health, retrieval-pilot counts and API notices. Storybook has loaded and artifact-error states; formatting helpers are unit-tested.
- Overview chart animation uses the 320 ms token and honours `prefers-reduced-motion`. The chart and table are labelled as model outputs, not measurements.
- Disease explorer live: `/disease` uses `/api/diseases` and `/api/diseases/{id}` for search, bounded protein/compound controls, curated metrics, association table, protein profile, notes and a layered Cytoscape graph. Curated disease-to-protein edges and measured protein-to-compound labels stay separate; tables remain the accessible fallback. It also accepts `/disease?q=<name-or-id>` so candidate links can open the matching disease.
- Candidates live: `/candidates` uses `/api/candidates` for the nine label-blind pairs, state/tier filters, free-text search, CSV export, a Recharts p(ACTIVE)-versus-anchor map, an accessible table, selected-detail route policy and candidate-to-disease links. The page keeps classical baseline predictions, curated anchors and conformal states explicitly separate.
- Router live: `/router` uses `/api/router/policy` and `/api/router/simulate` for the four-set by four-tier policy matrix, an API-backed set/tier/budget simulator, a strategy allocation table, a STOP warning and the nine candidate routes with combined-policy intent counts and CSV export. The page states that the router is deterministic and spends document slots without fetching or labelling papers.
- API smoke check: health, overview, disease search, disease detail, candidates, router, model and fusion metadata all returned `200`; real candidate scoring also returned `200`. API tests: 16 passed; full suite `161 passed, 1 deselected`.
- Model evidence live: `/models` uses `/api/models/evidence`, `/api/models/baseline/{split}` and `/api/fusion/status` for recorded Week 12 metrics, an accessible ROC-AUC chart/table, four split-question cards, classical-baseline detail tabs, local Fusion V1 replica identity and pilot-status limits. Recorded evidence, baseline comparator and local reproduction stay separate. Storybook has loaded, temporal-baseline, baseline-loading and status-unavailable states; formatting and CSV helpers are unit-tested.
- Fusion V1 Scoring live: `/scoring` uses `/api/fusion/status`, `/api/fusion/metrics/{split}`, `/api/candidates`, `POST /api/fusion/score` and `POST /api/fusion/score-candidate`, with a `reproduction`/`full` training-set selector passed through the API `variant` parameter. It has a split selector, Week 10-candidate and custom-pair tabs, ready-gated submit, local test metric cards, abstain/both-class alerts, probability and conformal detail, candidate recorded-versus-live comparison and provenance. Scores are labelled as the local model, not the missing original Week 12 checkpoint. Storybook has loaded, candidate-result, both-class, abstain, in-progress, full-dataset, public-precomputed, metrics-unavailable, candidates-unavailable and scorer-unavailable states (10); format/key helpers are unit-tested.
- About live: `/about` uses `/api/health`, `/api/overview` and `/api/fusion/status` for a live release-status strip, artifact-health table, retrieval-pilot counts and replica identity, alongside the static scientific boundaries, provenance, release notes and glossary. It degrades to static content with an explicit notice when the API is unavailable and never substitutes numbers. The 48-pair/47-publication annotation set stays separate from the eight-pair initial review. Storybook has loaded, loading-status, API-unavailable and degraded-artifact states; format helpers are unit-tested.
- Guided experience live (M4): `GuidedTour` auto-opens after 900 ms for a new browser, is non-modal and never gates a page, supports Skip, Back, Next/Finish, `Left`/`Right` and `Esc`, persists state in `localStorage` under `trustdti.tour.v1`, resumes unfinished tours and restarts from Guide. `HelpCenter` adds a searchable glossary drawer, keyboard shortcuts and a resume control, opened from the header Guide button or `?`. `HelpTip` explains conformal state, p(ACTIVE) and anchor tier on Candidates; uncertainty and class-conditional sets on Scoring; cold splits and provenance on Models. `RouteAnnouncer` announces page changes through a polite live region, and tour steps do the same.
- Guided-experience review surfaces: Help centre (closed/open) and guided-tour mid-tour Storybook states; `Sheet` now supports a right-side drawer; pure tour persistence/resume helpers have three Vitest cases. The remaining literal `\n` text node in `app-shell.tsx` was removed.
- Frontend: 49 Vitest tests passed (10 files); `npm run typecheck`, `npm run lint`, `npm run build` and `npm run build-storybook` pass. Production `/overview`, `/disease`, `/candidates`, `/router`, `/models`, `/scoring`, `/about` and `/design` routes returned `200`. Headless Chrome/CDP verified the M4 flow end to end: auto tour, Guide drawer, glossary search, start-from-drawer with focus on the tour card, Right/Esc keys, dismissed-state reload, `?`, restart, 7/7 Finish, completed persistence and route announcement, with no page exception or console error.
- Plan: [`docs/plans/frontend_rebuild.md`](plans/frontend_rebuild.md). Decisions: `D-026` (rebuild) and `D-028` (Streamlit retirement).
- Next: optional mobile performance work and owner visual review of the M5 screenshots. M5 accessibility/responsive QA and the M6 cutover are complete; Streamlit has been removed.

## Current verified checkpoint — 2 December 2026

- Independent ChEMBL 37 rebuild on different hardware/OS and a fresh Python 3.12.6 environment matched all Network 1 checkpoints; validation 13/13; fast suite 94 passed, 1 deselected. See `reports/week03_data_pipeline/REPRODUCIBILITY_2026-12-02.md`.
- Full five-script Open Targets 26.09 Network 2 rebuild reproduced 78,733 target-index rows, a 2,295-target bridge, 1,739,224 source-specific rows, 1,633,220 overall-direct rows and 21,268 disease IDs; validation 17/17; Network 2 tests 12/12; regenerated bridge/target CSVs identical after LF normalization.
- Fusion V1: 14/14 predictor tests passed; real-pair CPU parity smoke test passed within the 0.005 tolerance (absolute probability difference approximately 0.00013).
- Selected full regression suite: 99 passed, 1 deselected.
- Retrieval revision (2 December): ChEMBL 37 compound names, approved-drug filter, OR-joined terms and full-text MECHANISTIC/COUNTER/GENERAL queries. The 36-query gate passed (MECHANISTIC 8/9, 145 hits; COUNTER 8/9, 133 hits); four strategies produced 108 records with 0 failures and 48 candidate-publication pairs across 47 publications; the 48-row/47-publication blinded worksheet is PENDING. Fast suite: 132 passed, 1 deselected.
- Annotation setup (2 December): two identical blinded 48-pair/47-publication copies, a pre-drawn deterministic 20-pair fallback subset (seed 42, SHA-256 `3a6b7e55…`), setup manifest and sealed strategy-file hashes generated. Agreement/finalization scripts enforce explicit label sets, strict UNKNOWN, full-text access notes and `label_provenance`.
- Preflight validator (2 December): `scripts/week11/preflight_annotations.py` passes the handoff package read-only (48/48/20 rows, 47 works, hashes intact) and fails closed on hash drift, leaked strategy columns, partial labels, invalid labels, missing provenance or incomplete adjudication.
- Handoff re-check (4 December): the read-only handoff preflight still passes with 48 annotator rows, 48 owner rows, 20 subset rows and 47 distinct works. Both blinded sheets remain PENDING, so human annotation, adjudication, matched-budget evaluation and final-report results are still blocked on the two human annotators.
- Human evidence review: 8 unique candidate–publication pairs; 7 SUPPORT, 1 UNKNOWN, 0 CONTRADICT; all reviewed records were DISEASE_CONTEXT.
- Four-policy pilot: 15 strategy exposures across fixed (3), uncertainty_only (0), disease_only (8) and combined (4); 8 unique candidate–publication pairs. These are exposures, not 15 independent publications.
- Local Fusion V1 reproduction (4 December): 32,000 row-capped pairs (5,000 train / 1,000 calibration / 2,000 test per split), 28,267 unique compounds and 1,809 human proteins. Test ROC-AUC: random 0.8799, drug-cold 0.8732, target-cold 0.8385, temporal 0.6465. Four split-specific heads, scalers and temperature/conformal calibration files were trained. This is not the missing Week 12 checkpoint; its metrics and scores must remain separate.
- No external/prospective or experimental validation; no adaptive-retrieval benefit claim; no clinical or therapeutic claim.

## Data foundation

### Network 1 — measured compound–protein interactions
- 1,905,586 measured compound–protein pairs.
- 1,006,840 compounds and 2,312 proteins.
- 748,430 ACTIVE and 1,157,156 INACTIVE records.
- Random, drug-cold, target-cold and temporal split definitions.
- Independent rebuild from ChEMBL 37 on 2026-12-02 matched all manifest counts; validation passed 13/13 checks; one retained row per compound–protein pair.
- Unmeasured pairs remain untested; they are not relabelled INACTIVE.

### Network 2 — curated protein–disease associations
- Open Targets 26.09 target index: 78,733 targets; 2,301 of 2,312 input accessions mapped to an Open Targets target.
- High-confidence mapping bridge: 2,295 targets.
- Source-specific direct associations: 1,739,224 rows.
- Overall-direct associations: 1,633,220 rows.
- 21,268 disease IDs; 100% disease-name coverage in the overall-direct table.
- Full five-script rebuild on 2026-12-02 reproduced all expected checkpoints; corrected joint validation passed 17/17 critical checks with zero warnings.
- The Open Targets overall-direct score is an association/prioritisation signal, not a causal probability or proof of a compound–protein interaction.

## DTI models and evaluation

- Classical baseline: RDKit Morgan radius-2, 2,048-bit fingerprints + protein-family one-hot features + logistic regression.
- Fusion V1: frozen ChemBERTa (384 dimensions) + ESM-2 (320 dimensions), concatenated into 704 features and passed to a compact MLP head.
- Embeddings: 28,315/28,332 compounds; 17 overlength compound strings excluded from the pilot, not labelled inactive; 1,807 human proteins; 274 long sequences chunked.
- Raw ROC-AUC, baseline → fusion: random 0.8096 → 0.8663; drug-cold 0.7782 → 0.8698; target-cold 0.8002 → 0.8343; temporal 0.6108 → 0.7084.
- Fusion empirical conformal coverage: random 89.38%, drug-cold 88.99%, target-cold 93.35%, temporal 80.72%. Temporal classwise coverage is asymmetric: ACTIVE 95.19%, INACTIVE 67.98%.
- Local reproduction (4 December): 704-d ChemBERTa + ESM-2 features, compact MLP head, temperature scaling and marginal/Mondrian split conformal sets. Empirical Mondrian coverage: random 92.40%, drug-cold 88.30%, target-cold 93.70%, temporal 86.00%. These are reproduction metrics, not original Week 12 results.
- Full-dataset Fusion V1 (5 December): trained on all valid Network 1 pairs (`1,006,838` compounds, `2,312` proteins, `6,962,443` split rows; 2 invalid-valence SMILES / 10 rows excluded) into `models/fusion_v1_full/` (`D-027`). Test accuracy / ROC-AUC / Mondrian coverage: random 93.97% / 0.9851 / 90.07%; drug-cold 88.47% / 0.9617 / 89.13%; target-cold 83.25% / 0.8920 / 93.36%; temporal 71.84% / 0.8030 / 70.02%. Exposed via `variant=reproduction|full` in the local API and Next.js `/models` and `/scoring` views.
- The deployed full-dataset model is one seed-42 run; the 5-seed observed spread for the same full-dataset configuration is available (`reports/analysis/fusion_seed_variance.json`) and must be shown alongside single-seed comparisons (`D-039`). This is observed seed variation, not a confidence interval, and there is no external validation. Conformal coverage is empirical; temporal Mondrian coverage (70.02% on the full run) reflects pre-2020 vs. post-2020 distribution shift, and no distribution-free future guarantee is claimed.

## Evidence retrieval pilot

- Nine fixed label-blind candidates; maximum budget five documents per candidate per policy.
- 2 December 2026 coverage run: 108 candidate-strategy-publication records, 0 failures, 48 candidate-publication pairs across 47 publications, all 9 candidates covered; all records UNANNOTATED and the 48-row/47-publication worksheet PENDING. This is search coverage, not accepted evidence.
- 2 December annotation setup: independent Abhishek/owner 48-pair/47-publication copies, pre-drawn 20-pair fallback subset, `annotation_setup_manifest.json`, and hashes of the private strategy key/manifest are ready. The key stays sealed until the final adjudicated sheet is frozen.
- Evaluation will report metrics per retrieved record and per distinct work; `PMID:37031222` and `DOI:10.1101/2022.06.03.22275600` are collapsed only inside the evaluator. The annotation sheets remain unchanged.
- Initial pilot (22 November) human-reviewed accepted set: eight unique candidate-publication pairs (7 SUPPORT, 1 UNKNOWN, 0 CONTRADICT).
- Initial pilot: every reviewed item was disease-context evidence. No mechanistic or counter-evidence record was present.
- Initial pilot descriptive strategy precision: fixed 0.6667 (3 exposures); disease_only 0.875 (8); combined 0.75 (4); uncertainty_only returned zero records, so precision is undefined.
- Candidate-trait limitation: two frozen candidate rows carry GWAS-style traits (`EFO_0004875` "mathematical ability" and `EFO_0011011` "sitting height measurement"). The 9-candidate set is retained as-is for the current annotation; do not filter or replace candidates under `D-037`.
- These small, evidence-type-limited results do **not** establish that adaptive retrieval improves evidence precision or counter-evidence recall. UNKNOWN is not CONTRADICT; empty retrieval is not biological counter-evidence.

## Dashboard

The web surface is split under `D-029`. The showcase is the front door at `/`; it owns the release overview, About, System, Evidence, Prototype and Boundaries narrative. The prototype is the Next.js result app at `/disease`, `/candidates`, `/router`, `/models` and `/scoring`, backed by the local FastAPI service in `api/`. Component coverage now lives in Storybook; the former `/design` route was removed and returns `404`. Measured Network 1 edges, curated Open Targets disease associations and model predictions remain visually and textually distinct. Each result page keeps its own evidence notes, and the app footer links to the website's About and scientific-boundaries sections. The shared read-only data layer is `src/data_access.py`; it is not a live API ingestion service or continuously updating knowledge graph.

Run locally with:

```powershell
uv pip install --python .\.venv\Scripts\python.exe -r requirements-api.txt
# Optional, for the local Fusion V1 reproduction scorer:
uv pip install --python .\.venv\Scripts\python.exe -r requirements-fusion.txt
.\.venv\Scripts\python.exe -m src.model.train_fusion_v1_reproduction
# Terminal 1: local API
.\scripts\dev\start_api.ps1
# Terminal 2: Next.js dashboard
.\scripts\dev\start_web.ps1
```

The app does **not** run the original Week 12 Fusion V1 package because its checkpoints, scalers and calibration artifacts are absent from this checkout. It can run a clearly labelled local reproduction after `train_fusion_v1_reproduction` creates the gitignored artifacts. It does **not** open the blinded annotation sheets and does not include pair-level evidence labels. The Week 12 report records a separate DuckDB/Cytoscape prototype and its example graph counts; that source implementation is not present in this checkout, so those counts are not reproduced here.

## Next work

Actionable remaining plan: [`docs/plans/final_completion_plan.md`](plans/final_completion_plan.md). The handoff preflight passed on 4 December; annotation is in progress and not locked.

1. Hand off the two blinded sheets. Annotators must not discuss any pair or impression until both sheets are frozen; if Abhishek cannot do all 48 pair rows (47 works), use the pre-drawn 20-pair subset. Record full-text access and a rationale for every pair.
2. Freeze both sheets, compute Cohen's kappa on the 20 or 48, adjudicate disagreements into `retrieval_annotation_final.csv` with `label_provenance`, then run the matched-budget comparison with transparent denominators; report null or negative findings if that is what the data support.
3. Broaden and balance the human-reviewed evidence set, especially mechanistic and counter-evidence records.
4. Repeat fusion experiments with multiple seeds and evaluate modality ablations and temporal calibration.
5. Frontend rebuild: M0 design foundation, M1 local API, M2 typed client/endpoints, M3 page wiring, M4 guided experience,
   M5 accessibility/responsive QA and M6 cutover are complete. The narrative website is at `/`; the prototype is the five
   result views under `D-029`, with a non-gating tour and glossary. Streamlit has been retired under `D-028`. Mobile
   Lighthouse performance remains below the 90 target and optional performance work is queued. The full disease ->
   protein -> compound -> prediction -> evidence journey now has a local reproduction prediction stage, but still needs
   the original artifact parity check and an evaluated evidence stage.
6. Execute the Azure deployment path in `docs/DEPLOY_AZURE.md`: rotate the exposed HF token, add the GitHub `HF_TOKEN` secret, run the GHCR image workflow, make the package public, deploy ACA with probes and CORS, deploy Vercel with `NEXT_PUBLIC_API_BASE_URL`, then smoke-test and measure cold start. No claim of free 24/7 operation.
7. Keep LLM synthesis, explainable-AI attribution and live network expansion as future work until implemented and evaluated.

## Repository backup

- `origin` is now the owner's repository `ACCHU04/TDI`, using `ssh://git@ssh.github.com:443/ACCHU04/TDI.git` with the repo-scoped deploy key at `C:\Users\Acchutha KS\.ssh\trustdti_backup_ed25519`.
- `abhishek` is retained only as a read-only reference to `https://github.com/Itsabhirajurs/Trust_DTI`; do not push there.
- `origin/main` is now at `482f996`. The Next.js + FastAPI dashboard, showcase, result-app polish, Azure deployment path and documentation are pushed; local model artifacts are gitignored.
- No raw/interim/processed data or `.venv` is pushed.

## Research safeguards

- Keep measured DTI, predicted DTI and curated disease associations separate with provenance.
- Do not convert untested pairs, absent papers or technical failures into INACTIVE or CONTRADICT.
- Do not interpret Open Targets association scores as probabilities or causality.
- Do not claim prospective performance, clinical efficacy, adaptive retrieval benefit or guaranteed conformal coverage.
- Do not commit raw local Parquet datasets, local model checkpoints/caches, private annotation sheets or retrieval strategy keys.
- Weekly progress documentation is under `reports/week12/`.
