## 2026-12-18 - Public hardening deployed and internal links corrected

**Where:** Windows 11 workstation `E:\Project\Trust_DTI` - **Stage / project week:** Week 12 / public deployment hardening

**Done:**
- Committed and pushed the owner-authorized hardening set as `0af45d3 feat: harden public dashboard and clarify review flow`.
- Added Vercel build-time `NEXT_PUBLIC_ENABLE_LIVE_SCORING=false` to production and preview.
- Deployed the hardening set to Vercel production as `dpl_497UoT3sSFYvdwJpKuCPXEn7wtdh` (`https://trustdti-b0w7r0x97-acchu04s-projects.vercel.app`), aliased to `https://trustdti.vercel.app`.
- Fixed the remaining internal `/#about` links in the app shell and help center so they open in the same tab.
- Updated `docs/STATUS.md` with the live deployment and environment state.

**Found:**
- Direct Vercel CLI upload failed with `missing_archive` / `Request Entity Too Large`; local `vercel build` hit a Windows symlink `EPERM`. A clean staging copy with only `frontend/` and project settings deployed successfully with `--archive=tgz`.
- Live checks returned `200` for `/`, `/robots.txt`, `/disease`, `/candidates` and `/scoring`; all had `X-Robots-Tag: noindex, nofollow`.
- Live scoring HTML no longer renders the live pair form; it shows the precomputed panel instead.
- Azure CLI management is still blocked by `AADSTS530035`, so ACA env/image changes remain pending.

**Changed vs plan:** Deploy was retried via clean staging after the normal CLI upload/build paths failed; an internal-link regression found during live verification was fixed before final deployment.

**Decisions:** No research decision. `D-040` remains a draft and `D-037` freeze remains in force.

**Commits:** Hardening commit `0af45d3` was already pushed; the internal-link fix and deployment documentation are included in the follow-up commit (see `git log`).

**Verification:**
- Frontend after internal-link fix: `npm run typecheck`, `npm run lint` and `npm run build` passed.
- Live Vercel noindex, robots, route and scoring checks passed after the production deployment.

**Open / next:** Set `TRUSTDTI_ENABLE_LIVE_SCORING=false` and `TRUSTDTI_ENABLE_DOCS=false` on the Container App when Azure management access is restored. Annotation lock and kappa remain the gate for primary research work.

**For the owner to understand:** the public dashboard is now live with the hardening applied. Azure backend flags are the only deployment item still blocked; the AI disclosure and research conclusions have not changed.

---

## 2026-12-18 - Public-surface hardening and Vercel linkfix deployment

**Where:** Windows 11 workstation `E:\Project\Trust_DTI` - **Stage / project week:** Week 12 / public deployment hardening

**Done:**
- Redeployed the clean `544137a` frontend and then the static showcase linkfix to `https://trustdti.vercel.app`. The landing-page app links now open in the same tab, the header says `Open dashboard`, and the prototype launch goes to `/candidates`.
- Added an explicit `Open candidate triage` button to the selected disease detail in Disease Explorer. The intended review path is now disease context → candidate triage, not a new homepage search control.
- Added API feature flags: `TRUSTDTI_ENABLE_DOCS=false` disables `/docs`, `/redoc` and `/openapi.json`; `TRUSTDTI_ENABLE_LIVE_SCORING=false` disables the two Fusion POST routes and removes POST from CORS. GET routes remain read-only.
- Added `robots.ts`, per-page noindex metadata and an `X-Robots-Tag: noindex, nofollow` header. Added the same robots meta tag to the static showcase.
- Added API field-name snapshot tests, public-mode/route-surface tests and a frontend public-label test.
- Added `D-040` as a DRAFT AI-assisted-development disclosure. It stays unpublished until Dr. Hegde approves the wording.
- Documented the public/local feature-flag profiles in `docs/DEPLOY_AZURE.md`.

**Found:**
- The live Vercel project had been missing under `acchu04s-projects`; it was recreated with `rootDirectory=frontend`, SSO protection disabled and `NEXT_PUBLIC_API_BASE_URL` set for production/preview.
- The live Azure backend answered `/api/health` with `200` and returned the expected Vercel origin in CORS; cold starts take 17-26 seconds.
- Azure CLI management remained blocked by `AADSTS530035`, so no Azure Container App env or image was changed.
- The 48-row annotation sheets still do not support the claimed 11 annotated rows; public copy says annotation is in progress.

**Changed vs plan:** The earlier local-prep-only plan was superseded by the owner's explicit redeploy instruction, then by the owner's explicit commit-and-deploy instruction for the full hardening set.

**Decisions:** `D-040` draft: disclose AI-assisted implementation only after owner approval; the disclosure never covers pair labelling, adjudication or study outcomes. `D-037` freeze remains in force.

**Commits:** Committed and pushed to `origin/main` in the owner-authorized deployment pass; see `git log` for the exact hash.

**Verification:**
- Python: `187 passed, 1 deselected` (`pytest -q`); targeted new API/navigation tests `4 passed`.
- Frontend: `npm run typecheck`, `npm run lint`, `npm run test -- --run` (`57 passed` across 12 files), `npm run build`, and `npm run build-storybook -- --quiet` all succeeded.
- Live Vercel checks: `/`, `/disease`, `/candidates`, `/router`, `/models` and `/scoring` returned `200`; `/about` and `/overview` redirect to the homepage anchors. Final linkfix homepage HTML contains no `target="_blank"`.
- `git diff --check` clean after EOF whitespace cleanup.

**Open / next:** Set `TRUSTDTI_ENABLE_LIVE_SCORING=false` and `TRUSTDTI_ENABLE_DOCS=false` on the Container App when Azure management access is restored; `NEXT_PUBLIC_ENABLE_LIVE_SCORING=false` is applied to the Vercel build. Annotation lock and kappa remain the gate for primary research work.

**For the owner to understand:** the public site is live and now points users into the dashboard without opening new tabs. The hardening work was verified locally in this entry and deployed in the following entry; the public build must use stored predictions, not live pair scoring, and the AI disclosure must stay hidden until you approve it.

---

## 2026-12-09 - Reporting correction, documentation housekeeping, UI hierarchy and API timeout

**Where:** Windows 11 workstation `E:\Project\Trust_DTI` - **Stage / project week:** Week 12 / reporting

**Done:**
- Added `D-039`: keep the deployed seed-42 full model canonical, disclose the 5-seed observed spread, and treat tuned `0.9043` as exploratory.
- Corrected the tuning section in `docs/STATUS.md`; replaced the outdated “single-run without repeat-seed” claim.
- Added 5-seed context to `reports/analysis/fusion_v1_tuning.md`.
- Documented the two GWAS-style candidate traits in `docs/STATUS.md`; no candidate filtering.
- Fixed README/AGENTS working paths, README date and canonical `ACCHU04/TDI` links, the empty publication journal, raw italic entities and manual alias provenance.
- UI: added Instrument Serif display headings, a 20px subhead token, one emphasized metric per view, clearer candidate field labels, a trait caveat on the two GWAS-like rows, collapsible evidence notes, and reduced-motion-aware chart animation.
- API client: added a 30s default request timeout (60s for scoring) with a retryable `request_timeout` error.
- No model, threshold, router or artifact changes; `D-037` freeze remains in force.

**Found:**
- Target-cold 5-seed mean `0.9024 ± 0.0030`, range `[0.8983, 0.9052]`; tuned `0.9043` is inside the range and only `+0.0019` over the mean.
- Temporal 5-seed mean `0.8026 ± 0.0098`; tuned `0.8022` is flat/slightly lower.
- The deployed seed-42 `0.8920` is one low draw, not the centre of the configuration's distribution.

**Changed vs plan:** Documentation only. No tuning, retraining, threshold change or artifact replacement.

**Decisions:** `D-039` (reporting correction; do not rewrite locked `D-035`).

**Commits:** None.

**Verification:**
- Checked quoted values against `reports/analysis/fusion_seed_variance.json` and both full/tuned manifests.
- `.venv` Python suite: `180 passed, 1 deselected`.
- Frontend: typecheck and lint clean; `54 passed` across 11 files; production build succeeded.
- Public-text leakage check passed for 8 routes with the API running.

**Open / next:** Annotation lock and kappa remain the gate for primary work. Tuned promotion requires a separate decision and a like-for-like 5-seed comparison.

**For the owner to understand:** the published `0.8920` is a real deployed result, but the same setup can score about `0.898` to `0.905` depending on the seed. The tuned `0.9043` is within that normal variation, so it is not a proven improvement.

---

## 2026-12-09 - Target-conditioned hybrid and 2020-2025 forward baseline

**Where:** Windows 11 workstation `E:\Project\Trust_DTI`; CPU/RTX 3060, cached embeddings - **Stage / project week:** Week 12 / temporal baseline

**Done:**
- Added `scripts/analysis/temporal_cold_hybrid.py`; it builds ECFP4, target context and out-of-fold target-conditioned Tanimoto features, trains logistic models on pre-2019 temporal rows, and validates on clean 2019 rows.
- Added `scripts/analysis/temporal_forward_baseline.py`; it trains the same cheap models on pre-2019 rows and evaluates the saved 2020-2025 test split from the tuned artifact. It reports overall, compound-cold and per-year AUC plus a target-cluster paired bootstrap.
- Excluded the same compound from the target-similarity reference, so the rule cannot score a query from its own training label.
- Added `D-038`; updated `docs/STATUS.md` and this log.

**Found:**
- 2019 compound-cold: hybrid AUC `0.8569`, rule `0.8498`, frozen confirm transformer `0.8399`.
- 2020-2025 forward: train `668,830`; test `392,879`; compound-cold `308,762`; test prevalence `0.4690`, cold `0.5872`.
- All test: hybrid `0.8210` vs frozen `0.8022`; paired target-cluster gap `+0.0190` [`+0.0018`, `+0.0379`]. Rule `0.8001` vs frozen `-0.0014` [`-0.0196`, `+0.0162`], a tie. Hybrid minus rule `+0.0205` [`+0.0142`, `+0.0277`].
- Compound-cold: hybrid `0.8204` vs frozen `0.7864`, gap `+0.0339` [`+0.0183`, `+0.0505`]; rule `0.8068`, gap `+0.0203` [`+0.0024`, `+0.0387`].
- Per-year: frozen wins `2020` (`0.8477` vs `0.8370`), `2023` (`0.8237` vs `0.7726`) and `2025` (`0.7752` vs `0.7576`); hybrid wins `2021`, `2022` and `2024`. The overall advantage is not uniform.
- Accuracy: hybrid `0.7598` vs frozen `0.7193` on all test; `0.7254` vs `0.7265` on compound-cold. Rule accuracy is not meaningful because it is a ranking score.

**Changed vs plan:** No primary retraining, rethresholding, artifact replacement or router change. This is an isolated secondary baseline. The 2020+ labels are evaluation-only; they are not used for training or rule features. The target-conditioned signal is strong enough to require a regime analysis before any promotion.

**Decisions:** `D-038` (cheap target-conditioned hybrid is the temporal reference challenger).

**Commits:** None.

**Verification:**
- `py_compile` passed for both scripts.
- `temporal_cold_hybrid.py` wrote `reports/analysis/temporal_cold_hybrid.{json,md}`.
- `temporal_forward_baseline.py` wrote `reports/analysis/temporal_forward_baseline.{json,md}` with 300 valid target-cluster bootstrap draws per subset.
- Full Python suite: `180 passed, 1 deselected`.

**Open / next:** Annotation lock and kappa remain the gate for primary work. After that, investigate why frozen wins 2020 and 2023, and test whether a calibrated hybrid improves operating-point accuracy without hurting AUC. Do not replace the primary model before that review.

**For the owner to understand:** a model that never sees ChemBERTa or ESM beats the frozen transformer on the future-year test overall and on new compounds. The simplest "similar compounds for the same target" rule already ties the transformer overall. The transformer still wins 2020 and 2023, so this is not a blanket win, but it is strong evidence that the transformer is not earning its cost on temporal data.

---

## 2026-12-09 - Prevalence-aware temporal accuracy, compound-cold baseline, annotation freeze

**Where:** Windows 11 workstation `E:\Project\Trust_DTI`; RTX 3060 CUDA, cached embeddings - **Stage / project week:** Week 12 / temporal diagnosis and Week 11 annotation gate

**Done:**
- Added `scripts/analysis/temporal_accuracy_diagnostics.py`; it reports prevalence, majority floor, accuracy lift, AUC, per-year test metrics, compound/target novelty, calibration-year AUCs and the 2020 boundary check. Outputs: `reports/analysis/temporal_accuracy_diagnostics.{json,md}`.
- Added `scripts/analysis/temporal_cold_baseline.py`; it trains on pre-2019 temporal rows and validates on clean 2019 rows, with an all-2019 and a compound-cold subset. No 2020+ rows are loaded; no transformer embeddings are used by the ECFP/rule baselines.
- Added `reports/analysis/temporal_conformal_limitation.md` documenting the broken exchangeability and realised coverage.
- Added `D-037`: freeze the primary Fusion V1 model, thresholds, router, and the conformal state used to draw the Week 11 48-row annotation set until the annotation is locked and kappa is computed.
- Updated `docs/STATUS.md` with the corrected metrics, baseline result and freeze.

**Found:**
- The previously reported accuracy gap was inflated by prevalence. Calibration `n=127,926`, prevalence `0.6482`, accuracy `0.9057`, floor `0.6482`, lift `+0.2575`, AUC `0.9622`; test `n=392,879`, prevalence `0.4690`, accuracy `0.7193`, floor `0.5310`, lift `+0.1882`, AUC `0.8022`. Real lift drop: `0.0693`; AUC drop: `0.1600`.
- Per-year test: `2020` `n=63,313`, prevalence `0.7584`, accuracy `0.8120`, floor `0.7584`, lift `+0.0536`, AUC `0.8477`, new compounds `96.98%`; `2021` `112,772/0.4081/0.6739/0.5919/+0.0820/0.7780/77.51%`; `2022` `57,195/0.7390/0.7244/0.7390/-0.0146/0.7434/97.60%`; `2023` `117,231/0.2047/0.7236/0.7953/-0.0717/0.8237/52.28%`; `2024` `30,950/0.5411/0.6700/0.5411/+0.1289/0.7367/81.88%`; `2025` `11,418/0.6293/0.7179/0.6293/+0.0886/0.7752/98.41%`.
- `2022` and `2023` are below their majority floors; `2025` has `11,418` rows. The test split is mainly new-compound (`76.2%` unseen compounds) not new-target (`2.1%` unseen targets).
- `2020` is inside temporal test because `TEMPORAL_CUTOFF=2020` and `year >= cutoff` is assigned to test in `src/network/build_network1.py:157-165`; its high accuracy is a prevalence/boundary effect.
- Clean 2019 compound-cold harness: train `668,830`; validation `56,080`; cold `53,841`, prevalence `0.7413`. Cold AUC: ECFP-only `0.6887`; ECFP + target-context logistic `0.7799`; target-conditioned Tanimoto rule `0.8498`; target-context + rule rank `0.8549`; frozen confirm transformer `0.8399`. The rule uses pre-2019 labels only and is a strong ranking baseline.
- Split conformal exchangeability is broken by construction on temporal, so the nominal `90%` guarantee is void, not weakened. Realised coverage: `72.53%` fixed tuned Mondrian; `87.38%` walk-forward APS-Mondrian (deployment simulation, not single-shot).

**Changed vs plan:** No primary retraining, retuning, rethresholding or artifact replacement. The 48-row annotation is treated as in progress and frozen; all new work is secondary analysis. The cold harness and cheap baseline were completed before any transformer hybrid. ECFP bits stay raw; only continuous target-context blocks are scaled.

**Decisions:** `D-037` (freeze primary during Week 11 annotation; secondary experiments only).

**Commits:** None.

**Verification:**
- `temporal_accuracy_diagnostics.py` ran and wrote both report formats.
- `temporal_cold_baseline.py` ran after fixing invalid-fingerprint rows and wrote both report formats; 9 invalid-SMILES train rows dropped, 0 validation rows dropped.
- `py_compile` passed for both new scripts.
- Full Python suite: `180 passed, 1 deselected`.

**Open / next:** Lock the owner/Abhishek annotations and compute kappa before any primary model, threshold or router change. After that, add a trained target-conditioned hybrid that includes the strong Tanimoto feature, and audit the router if the threshold changes. `2020` coverage and the reliance on prior-year labels remain explicit limitations. No commit or push without owner approval.

**For the owner to understand:** the earlier "18-point accuracy drop" was mostly because the test set has a different mix of active/inactive pairs, not because the model got 18 points worse. The model still ranks future pairs substantially worse (AUC `0.9622` to `0.8022`). A simple "has this target seen a similar compound before?" rule scores `0.8498` on clean 2019 versus `0.8399` for the frozen transformer, so the transformer is not yet earning its cost over that baseline. The 48 annotations must be finished before changing the model underneath them.

---

## 2026-12-09 - Temporal coverage diagnosis and walk-forward Fusion V1 artifact

**Where:** Windows 11 workstation `E:\Project\Trust_DTI`; RTX 3060 CUDA, cached embeddings - **Stage / project week:** Week 12 / temporal calibration hardening

**Done:**
- Added `scripts/analysis/diagnose_temporal_coverage.py`; it reports tuned vs baseline temporal test metrics and Mondrian coverage by year (`2020-2025`) and by confidence bin, without retraining or using test for selection.
- Added `scripts/analysis/compare_temporal_conformal.py`; it compares fixed one-minus-probability Mondrian, marginal, APS-marginal and APS-Mondrian sets calibrated on 2019 only. Test results are labelled exploratory.
- Added `scripts/analysis/walkforward_temporal_calibration.py`; each year uses 2019 plus earlier test years only, refits temperature on that expanding pool, and reports fixed-temperature and refit-temperature results.
- Added `scripts/analysis/build_walkforward_artifact.py`; it copies the tuned artifact to a new directory, writes the year-aware schedule, preserves the fixed recent-1y calibration for audit, and updates manifest/metrics.
- Extended `FusionV1Scorer.score(..., year=Y)` and `conformal_sets(..., year=Y)` to select a walk-forward calibration. `FusionV1Scorer` without a year uses the latest saved year for the walk-forward artifact; pre-2020 years fall back to the fixed calibration.
- Added API variant `walkforward`, backed by the latest `models/fusion_v1_full_walkforward_*` artifact. Score requests accept optional `year`; omitting it uses the latest saved year. New tests cover year selection, APS two-label sets, walk-forward status, metrics and explicit-year scoring.
- Added `D-036`; updated `docs/STATUS.md` and this log.

**Found:**
- Temporal coverage is low in every test year, not only 2020: current tuned Mondrian coverage is `77.56%` (2020), `69.47%` (2021), `68.33%` (2022), `76.93%` (2023), `66.07%` (2024) and `68.27%` (2025). Baseline coverage is also low in every year.
- The fixed Mondrian calibration has `0` two-label sets and an empty-set band where neither class is included; its coverage cannot approach `90%` while high-confidence sets remain singleton. APS-Mondrian alone raises overall test coverage from `72.58%` to `75.75%`, still well below target.
- Walk-forward APS-Mondrian raises the 2020-2025 deployment-simulation coverage from `72.53%` to `87.38%`, with mean set size `1.348`, `1,022` empty sets and `137,850` two-label sets. By year: `81.59%`, `85.17%`, `84.37%`, `94.22%`, `86.79%`, `87.86%`.
- Temperature refit and fixed temperature produce the same APS-Mondrian sets in this run; the main gain is the expanding calibration pool and APS score, not temperature.
- 2020 remains the hardest year because only 2019 calibration labels are available; adding 2018 did not improve it (`81.59%` vs `81.60%`).

**Changed vs plan:** The tuned artifact was not overwritten. The improvement is a separate artifact variant with a rolling calibration policy, because a single static calibration cannot represent year-specific shift. No model retraining was needed. The `87.38%` result is a deployment simulation using prior-year labels, not a clean single-shot held-out result.

**Decisions:** `D-036` (separate walk-forward APS-Mondrian artifact, year-aware scorer, API variant).

**Commits:** None for these changes yet.

**Verification:**
- Full Python suite: `180 passed, 1 deselected`.
- New artifact: `models/fusion_v1_full_walkforward_20261209T023454Z`; model ID `fusion-v1-walkforward-20261209T023454Z`; status available with no missing files.
- Reproduced the artifact calibration on the saved test logits: overall `87.38%`, mean set size `1.348`, `1,022` empty sets, `137,850` two-label sets.
- Smoke-scored the temporal artifact with a dummy encoder, including `year=2025` and default-year selection; both returned the expected walk-forward policy and sets.
- API tests for `variant=walkforward` status and temporal metrics pass.

**Open / next:** Owner decided on 9 December to keep the walk-forward variant opt-in, not the default packaged/deployed model. The 2020 fold and the reliance on prior-year labels remain explicit limitations. UI display of year-specific calibration and the `/models` stale run-status wording remain open. No commit or push without owner approval.

**For the owner to understand:** the model's confidence sets were too narrow and got worse over time. Instead of retraining, we let the calibration use labels from earlier years, which widened the sets when needed and raised measured coverage from about `73%` to `87%`. It is more honest but less decisive, and it needs an update as new labelled years arrive.

---

## 2026-12-09 - Fusion V1 target-cold and temporal tuning with full per-run outputs

**Where:** Windows 11 workstation `E:\Project\Trust_DTI`; RTX 3060 CUDA, cached ChemBERTa + ESM-2 embeddings - **Stage / project week:** Week 12 / model consolidation

**Done:**
- Added `make_validation_split`, pair metadata attachment, configurable head training and explicit-validation/full-train-refit support in `src/model/train_fusion_v1_reproduction.py`.
- Built `scripts/analysis/tune_fusion_v1_head.py`: 8-config screen, top-3 confirmation with seeds 1 and 2, final refit on 100% of train, temperature scaling on calib, and one test evaluation.
- Added per-run saving: every screen, confirm and final run writes `fusion_head.pt`, `scaler.joblib`, `result.json` and `predictions.npz` under `outputs/fusion_v1_tuning/runs/`.
- Added `--resume`; it reuses only runs whose four output files exist. The earlier aborted run had 8 screen records but no per-run outputs, so those runs were retrained rather than silently skipped.
- Final artifact: `models/fusion_v1_full_tuned_20261208T223122Z`, model ID `fusion-v1-tuned-20261208T223122Z`. It copies the baseline `random` and `drugcold` heads unchanged, includes tuned target-cold/temporal heads, final test/calib prediction arrays, tuning runs and tuning reports.
- Added `tests/test_fusion_tuning.py` for protein-disjoint validation, chronological validation, metadata merge, full-train refit and resumable per-run saving.
- Added `D-035`; updated `docs/STATUS.md` and this log.

**Found:**
- Target-cold improved: ROC-AUC `0.9043` vs baseline `0.8920`; accuracy `84.16%` vs `83.25%`; Mondrian coverage `93.42%`; empty sets `0`.
- Temporal ranking was essentially flat: ROC-AUC `0.8022` vs baseline `0.8030`; accuracy `71.93%` vs `71.84%`. Mondrian coverage improved from `70.02%` to `72.53%`, but remains well below nominal `90%`.
- Temporal empty sets fell from `16,504` to `6,357`; mean Mondrian set size is `0.984`.
- The temporal calibration selector chose `recent_1y` on internal 2019 validation. Its exploratory test coverage was `72.53%`, close to the `full` policy (`72.26%`) and `recent_2y` (`72.95%`).
- Protein-disjoint validation AUC (`0.7958-0.8058` across screen configs) is much lower than target-cold test AUC (`0.9043`), so validation is useful for ranking but not an unbiased test estimate.
- The full run took about 70 minutes; prior 20-30 minute estimate was too optimistic.

**Changed vs plan:** The user asked that every output be retained. The runner now saves every tuning checkpoint, scaler, result and prediction array, not only the final artifact. Resume support was added after the first aborted run.

**Decisions:** `D-035` (split-aware selection, full-train refit, pre-registered temporal calibration, retain every run output).

**Commits:** None for these changes yet.

**Verification:**
- Full Python test suite: `176 passed, 1 deselected`; targeted tuning/model tests pass.
- 30 run directories contain all four required files; no missing per-run outputs.
- `FusionV1Scorer` reports `available=True`, missing `()`; sample scoring loads `random`, `drugcold`, `targetcold` and `temporal`.
- Artifact contains 4 head checkpoints, 4 scalers, 4 calibration files, 4 metrics files, 2 final prediction NPZ files, manifest, tuning runs and tuning reports.

**Open / next:** Temporal conformal coverage is still below target; the next model-side question is whether the temporal split can support nominal coverage at all, not whether another MLP configuration will close a 17-point gap. Packaging/UI can be updated to the tuned artifact after a decision to replace the primary model. No commit or push without owner approval.

**For the owner to understand:** the tuned `targetcold` model is genuinely better on the held-out test split; the tuned `temporal` model did not improve ranking, and its confidence sets are still too small to reach 90% coverage. Every training run is now saved, so an interruption no longer loses work.

---

## 2026-12-07 - Subsection-level term locations, nearest-hit distance and raw hit snippets

**Where:** Windows 11 workstation `E:\Project\Trust_DTI`; local rebuild from cached text - **Stage / project week:** Week 11 / annotation support

**Done:**
- Refined `scripts/week11/build_term_location_index.py` to retain every drug/gene hit as a document offset with the actual JATS subsection path and display label. Same-subsection co-occurrence now uses subsection IDs, not the coarse section name.
- Added `nearest_drug_gene_char_distance` and `nearest_drug_gene_pair`. The distance is the gap between the nearest drug and gene hit edges in normalized document text; `0` means overlap and `null` means one side has no hits.
- Refined `scripts/week11/annotate_week11.py` to show every hit in document order with about 200 characters either side, unfiltered and unranked. Raw snippets are generated locally from the cached text and are not stored in the committed index.
- Added `tests/test_week11_term_location_index.py` for document offsets, snippet radius, subsection attribution, all-hit document order, same-subsection co-occurrence and nearest distance.
- Rebuilt the index with `--cache-only`: still 48 rows, 37 `full_text_xml` and 11 `abstract_json_only`. New hashes: CSV `49469b716f7846d15904ffb5fcb53df831877fe9d0ca3cef3c50efd9a22420a0`; JSON `c2d9614ee501280ec827ff87b6774629242a643723560a39a2596be3f41fb187`; manifest `9b5319e9d34ad1630e9fac4baae510f7cb92d2b6ae57d97d30493d57abd3c74e`.
- Added `D-034`; updated `scripts/week11/README.md`, `docs/STATUS.md` and this log.

**Found:**
- The old section-level `co-occurrence sections: methods` was a false positive on a long Nature paper. The drug hit was in `METHODS — Heroin Self-Administration Behavior.` and the gene hit was in `METHODS — Serotonin and Opioid Receptor Functional Assays.`, 15,301 characters apart. The rebuilt row reports no same-subsection co-occurrence.
- The paper has 38 extracted sections, so flattening to `methods` hid the actual location.
- Raw snippet text should not be committed: the index keeps offsets, and the local tool reconstructs snippets from cache.

**Changed vs plan:** The index schema moves from section-level co-occurrence to subsection-level co-occurrence. It adds all hit spans, subsection summaries, nearest-hit distance and a schema version. The tool adds a snippet list; it still does not rank or select hits.

**Decisions:** `D-034` refines `D-033`; all label-free and no-verdict rules remain.

**Commits:** None for these changes yet.

**Verification:**
- Targeted pytest: `33 passed` for `tests/test_week11_pipeline.py`, `tests/test_annotation_agreement.py`, `tests/test_annotation_preflight.py`, `tests/test_retrieval_pipeline.py` and `tests/test_week11_term_location_index.py`.
- Row 1 payload: 38 sections, 5 snippets, drug subsection `METHODS — Heroin Self-Administration Behavior.`, gene subsections include `METHODS — Serotonin and Opioid Receptor Functional Assays.`, same-subsection co-occurrence `[]`, nearest gap `15,301`.
- All 48 tool payloads checked: 598 snippets, zero term/section/snippet-range mismatches; 30 rows have no nearest pair because one side has no hits, and 4 rows have a same-subsection co-occurrence.
- Headless Chrome render confirmed the restarted tool displays the snippet section and nearest-distance text.
- Index and manifest rebuilt from cache; no strategy file read.

**Open / next:** The OWNER tool is restarted on the new index at `http://127.0.0.1:8765` (48 rows, 0 completed); leave Abhishek alone and continue annotation. The 11 abstract-only rows still have no full-text subsection parse.

**For the owner to understand:** the tool now shows the exact subsection, how far apart the nearest drug and gene hits are, and the raw text around every hit. It still does not decide relevance; it only makes the locations inspectable.

---

## 2026-12-07 - Mechanical Week 11 term-location index and annotation tool ready

**Where:** Windows 11 workstation `E:\Project\Trust_DTI`; local build with read-only Europe PMC fetches - **Stage / project week:** Week 11 / annotation support

**Done:**
- Built `scripts/week11/build_term_location_index.py` against the blinded `retrieval_annotation_sheet.csv`. It resolves metadata by PMID/PMCID/DOI, fetches full-text JATS XML through the PMCID endpoint, retries transient failures, parses the Week 10 candidate JSON `search_terms`, and reports section hits, matched terms, same-section co-occurrence sections and section-parse confidence without producing labels or verdicts.
- Added `reports/week11/term_location_uniprot_aliases.json`: drug terms come from the blinded drug name plus candidate search terms; gene terms come from UniProt gene names/synonyms, UniProt protein names and a small transparent manual alias list (`5-HT2B`, `5HT2B`, `hERG`, `KOR`, etc.).
- Built the 48-row index: `reports/week11/term_location_index.csv`, `.json` and `_manifest.json`. Coverage is 37 `full_text_xml` and 11 `abstract_json_only`; manifest counts and parse confidences match.
- Content hashes: CSV `d93f850e20e48c6a914e26c960ebaf93e61459f56dec97036531e3760bcfa5dd`; JSON `5adf6322478262f9b7cf98d9ca9ab50f78da0b0d60491e353c14b8dc1777d3b7`; manifest `0c66226d78a1c01a81083c2fb72d132c66628be4cd62ba6b230e2f8c33d9be66`.
- Built `scripts/week11/annotate_week11.py`: a local one-row-at-a-time UI that highlights drug/gene terms, shows mechanical locations and section confidence, supports direction/category/full-text labels plus rationale, saves to a new annotator-specific CSV without prefill, and never edits the frozen owner/Abhishek sheets.
- Added `D-033` and documented the tool in `scripts/week11/README.md`; updated `docs/STATUS.md` and this log in the same change.
- Removed local test labels and the old empty `reports/week11/term_index_cache/`; caches remain under `outputs/week11/retrieval_runs/20261202T064516Z/fulltext_cache/`.

**Found:**
- Europe PMC full text is not reliably available through `/MED/{pmid}/fullTextXML`; use the PMCID `/PMC{pmcid}/fullTextXML` route. Eight rows lack a PMCID and three return HTTP `500`, leaving 11 rows abstract-only.
- Gene-symbol-only search misses common receptor aliases; the index records which alias matched.
- `search_terms` in `data/processed/week10_candidates.csv` is a JSON array, not a semicolon-separated field.
- The user-requested rows 12/16 same-work instruction conflicts with inspected data: data row 12 is `PMID:36764577` / `DAUNORUBICIN` / `OPRK1`, data row 16 is `PMID:42624953` / `PONATINIB` / `ACVRL1`; no duplicate `record_id` or title. The index flags both but preserves the factual IDs.
- The annotation tool needed no prefill; existing label files can be resumed, and the frozen sheets remain untouched.

**Changed vs plan:** Full-text prefetch is partial rather than complete because unavailable XML was not bypassed. The index records `abstract_json_only` and a confidence label instead of pretending a section parse exists. The annotation tool writes only a new label file.

**Decisions:** `D-033` (shared mechanical index; label-free location aid; identical artifact for both annotators; commit content hashes).

**Commits:** `4ba0b01` (initial index/tool) plus this follow-up (refresh full-text coverage and hashes).

**Verification:**
- Targeted pytest: `29 passed` for `tests/test_week11_pipeline.py`, `tests/test_annotation_agreement.py`, `tests/test_annotation_preflight.py` and `tests/test_retrieval_pipeline.py`.
- Annotation tool endpoints checked on the refreshed index: `/api/meta` reported 48 rows, row 47 loaded `PMID:34421821`, and `POST /api/save` wrote a temporary label; the temp file was removed.
- Index coverage and hashes rechecked after the final rebuild; `abstractText` is not present in the JSON.
- No strategy file was read while building or testing the index/tool.

**Open / next:** Run `python scripts/week11/annotate_week11.py --annotator OWNER` and `--annotator ABHISHEK`, then freeze both label files and compute agreement. Retrying the 11 abstract-only full texts is optional and must not bypass paywalls. Human annotation remains PENDING.

**For the owner to understand:** the new index answers "where do the drug and gene terms appear?" mechanically; it does not answer "does this support or contradict the pair?" Both annotators can use the same index, but their labels are still independent. The tool highlights the terms and records your choice; it does not suggest one.

---

## 2026-12-07 - Public ACA + Vercel deployment live

**Where:** Windows 11 workstation `E:\Project\Trust_DTI`; local Azure CLI and Vercel CLI - **Stage / project week:** Week 12 / deployment

**Done:**
- Installed and authenticated local Azure CLI `2.94.0`; reused `trustdti-rg` in `centralus`; registered `Microsoft.App` and `Microsoft.OperationalInsights`.
- Azure policy rejected a `centralus` ACA environment with `RequestDisallowedByAzure`. Created `trustdti-env` in `uaenorth` with `--logs-destination none`; the environment runs in Express mode.
- Created `trustdti-api` from `ghcr.io/acchu04/trustdti-api:sha-09adfb5` with `2.0 vCPU / 4 GiB`, `min-replicas 0`, `max-replicas 1`, external ingress on `7860`, an HTTP startup probe on `/`, and TCP readiness/liveness probes on `7860`.
- Deployed the frontend with Vercel CLI `68.6.0` to project `acchu04s-projects/trustdti`; production alias is `https://trustdti.vercel.app`.
- Found Vercel's default `ssoProtection.deploymentType = all_except_custom_domains`, which protected the `*.vercel.app` URL. Disabled it with `vercel project protection disable trustdti --sso`; the site now returns `200` anonymously.
- Saved `NEXT_PUBLIC_API_BASE_URL=https://trustdti-api.nicedune-ca0946fc.uaenorth.azurecontainerapps.io` for production and preview, and set the Vercel project root directory to `frontend` for future builds.
- Updated ACA `TRUSTDTI_WEB_ORIGINS` from the placeholder to `https://trustdti.vercel.app`.
- Updated `docs/DEPLOY_AZURE.md`, `docs/STATUS.md` and `DECISIONS.md` with the live resources, region and protection caveats.

**Found:**
- Public GHCR packages pull anonymously; `az containerapp registry set --server ghcr.io` failed because it requires username/password and was not needed.
- Express ACA environments do not support Azure Monitor log destination, so `--logs-destination none` is required and `az containerapp logs show` may return nothing.
- HTTP readiness/liveness probes counted as requests and kept one replica warm, so the app never reached zero. Switching those two probes to TCP restored scale-to-zero.
- After 10 idle minutes at `0` replicas, the first `/api/health` request returned `200` in `16.475 s`; the next warm request took `372 ms`. This is well inside the 240-second ingress timeout.
- Metrics showed continuous requests even when no browser was active, consistent with HTTP probes plus public traffic.
- The ACA environment region must respect the subscription policy even when the resource group is in `centralus`.
- The Vercel URL initially looked deployed but was behind Vercel Authentication. Disabling SSO protection was required for a genuinely public site.

**Changed vs plan:** Region changed from `centralus` to `uaenorth`; environment is Express with no log stream; skipped GHCR registry configuration; disabled Vercel Authentication; used the Vercel CLI rather than a Git connection; switched readiness/liveness from HTTP to TCP to preserve scale-to-zero.

**Decisions:** `D-032` updated with the live deployment and deviations. No new decision.

**Commits:** documentation commit pending.

**Verification:**
- Backend: `/`, `/api/health` (826 bytes), `/api/diseases?q=breast&limit=1`, `/api/candidates?limit=1`, `/api/router/policy`, `/api/models/evidence` and `/api/fusion/status` all return `200`.
- CORS: `Origin: https://trustdti.vercel.app` returns `200` and `Access-Control-Allow-Origin: https://trustdti.vercel.app`; preflight to `/api/fusion/score-candidate` returns `200` with the exact origin and `POST` allowed.
- Scoring: `POST /api/fusion/score-candidate` returned `200` for candidate `f8d80715ce1b0b22` in `7.14 s`, model `fusion-v1-full-20261204T184537Z`, p(ACTIVE) `0.11884022349851`.
- Frontend: `/`, `/disease`, `/candidates`, `/router`, `/models`, `/scoring`, `/about` and `/overview` return `200`; `/` renders 48,742 bytes and `/candidates` 22,390 bytes.
- `scripts/qa/check_public_text.py --base https://trustdti.vercel.app` passes all eight routes.
- Vercel deployment `dpl_GKFmxGuVPS8xjVH9N1cybhP8q4jM` is `Ready`; aliases include `https://trustdti.vercel.app`.
- The production JS chunks contain the ACA API base URL.
- Scale-to-zero: `az containerapp replica list` returned `0` after 10 idle minutes with TCP readiness/liveness. Cold `/api/health` was `200` in `16.475 s`; the next warm request was `200` in `372 ms`; CORS remained `https://trustdti.vercel.app`.

**Open / next:** Create the Azure cost budget guard; commit/push the docs; rotate the exposed HF token; owner visual review remains pending. Recheck cold start if the image or startup path changes.

**For the owner to understand:** the public site is genuinely public now, not hidden behind a Vercel login. The backend is healthy, CORS-correct and does scale to zero; the first request after idle takes about 16 seconds, and later requests take under half a second. HTTP probes were silently keeping one replica warm, so TCP probes are the correct setting for this cost model.

---

## 2026-12-07 - ACA image build fixed and published

**Where:** Windows 11 workstation `E:\Project\Trust_DTI`; pushed to `origin/main` - **Stage / project week:** Week 12 / deployment

**Done:**
- Reproduced GitHub run `47745387687` locally with Docker. The model-cache step used a one-line `python -c` containing `from ...; for ...`, which Python rejects with `SyntaxError: invalid syntax`; replaced the loop with a list-comprehension expression.
- The corrected local Docker build passed the model-cache step and copied the API, scientific modules and `data/`; it later stopped at `COPY models` on a host `C:` disk-full/read-only Docker error, not an image error.
- Committed `09adfb5` (`fix: correct ACA model cache command`) and pushed. GitHub Actions run `47746815914` completed successfully. GHCR tags `latest` and `sha-09adfb5` are anonymously pullable.

**Found:** The original multiline `RUN` looked valid in the Dockerfile, but Docker joins the backslash-continued lines into one shell string. Python cannot start a compound `for` statement after a semicolon, so the build failed before downloading any model weights.

**Changed vs plan:** Kept the cache inline instead of adding a separate helper script; the list comprehension is valid in a single `python -c` invocation and preserves the same model downloads.

**Decisions:** none.

**Commits:** `09adfb5` (`fix: correct ACA model cache command`), pushed to `origin/main`.

**Verification:** `pytest -q`: `167 passed, 1 deselected`. GitHub Actions `Build TrustDTI ACA image` run `47746815914`: `success`. `docker manifest inspect ghcr.io/acchu04/trustdti-api:sha-09adfb5`: anonymous pull OK; tags are `latest` and `sha-09adfb5`.

**Open / next:** Deploy the public image to Azure Container Apps, then deploy the Vercel frontend, configure CORS, run the smoke tests and measure cold start. Owner visual review of the result app and human annotation remain pending.

**For the owner to understand:** the build failed because the Python loop was written in a form Docker could not pass to Python. The fix is small; the image now builds and is published, so the next step is creating the Azure app.

---

## 2026-12-07 - Azure Container Apps deployment path

**Where:** Windows 11 workstation `E:\Project\Trust_DTI`; pushed to `origin/main` - **Stage / project week:** Week 12 / deployment

**Done:**
- Added `deploy/aca/Dockerfile` for a baked-image backend: frozen ChemBERTa/ESM-2 encoders are cached during build, runtime uses offline Hugging Face mode, and the allowlisted `data/`, `models/`, `outputs/` and `reports/` bundle is copied with `--chown` instead of a costly recursive `chown`.
- Extended `scripts/deploy/hf_bundle.py` with `stage-image` / `stage_image_bundle`. It stages only API, scientific modules, deploy scripts, entrypoint assets and the runtime allowlist; dataset downloads are filtered to runtime paths, so extra repository files cannot leak into the public image.
- Added `.github/workflows/build-aca-image.yml`: stages the bundle from the private HF dataset using `HF_TOKEN`, guards against tokens, `.env*` files and forbidden paths, builds `linux/amd64`, and pushes SHA + `latest` tags to `ghcr.io/acchu04/trustdti-api`.
- Added `docs/DEPLOY_AZURE.md` with cost math, Cloud Shell commands, probe patching, Vercel wiring, smoke tests, cold-start measurement, budget guard and rollback. Linked it from `docs/DEPLOY.md` and added ACA guidance to `frontend/.env.example`.
- Recorded the deployment choice as `D-032`. Added `.aca-context/` to `.gitignore` so the 513 MB staging directory cannot be committed accidentally.

**Found:** ACA has no dedicated CLI probe flags, so the guide exports the app JSON, patches the probe array with `jq`, and reapplies it. Probes target `/` instead of `/api/health` because health reads Parquet row counts. The public GHCR image necessarily makes the baked derived data public; the allowlist still excludes raw data, sealed cases, embeddings, multi-seed checkpoints and blinded Week 11 outputs.

**Changed vs plan:** Kept Azure runtime fully offline and token-free because the encoders and data are baked. The image uses an immutable SHA tag for deployment; `latest` is build output only. No Azure resource was created yet.

**Decisions:** `D-032` (ACA + baked data + public GHCR).

**Commits:** `482f996` (`feat: add Azure ACA deployment and finish result-app polish`), pushed to `origin/main`.

**Verification:** `python -m scripts.deploy.hf_bundle verify` reports `51 files, 513.49 MB`. Local `stage-image` produced 92 files / 513.80 MB in `.aca-context`, with no token, `.env*` or forbidden paths found. Full `pytest -q` passes `167 passed, 1 deselected`; `npm run verify` passes `54 passed` and public-text on eight routes; `npm run build` passes. Local Docker build is unavailable because the Docker daemon is down.

**Open / next:** Rotate the exposed HF token, add GitHub secret `HF_TOKEN`, run the image workflow, make the GHCR package public, deploy ACA and Vercel, then smoke-test and measure cold start. Owner visual review of the result app remains pending.

**For the owner to understand:** this adds a second backend route, not a replacement. Azure gives control and a public URL, but the free grant covers only about 25 active hours per month at 2 vCPU / 4 GiB, and the first request after idle may be slow. HF Spaces remains the simplest zero-cost fallback.

---

## 2026-12-07 - Result app hierarchy, deduplication and disease search history

**Where:** Windows 11 workstation `E:\Project\Trust_DTI`; no push - **Stage / project week:** Week 12 / result-app UI

**Done:**
- Removed the blue eyebrow from `PageHeader`, so every result view opens with one H1 naming the page and a single plain-language description. Simplified the five titles/descriptions and reordered the guided tour to Disease, Candidates, Router, Models, Scoring.
- Rebuilt the disease search panel around one title, one helper line and recent searches instead of examples. A URL `?q=` value wins, then the last stored search, then the default `bilateral breast cancer`. Explicit searches persist in `trustdti.disease.recent.v1` (maximum five, case-insensitive deduplication) and can be cleared. Matching rows use a restrained brand-blue accent and selected check.
- Removed disease detail duplication: the separate disclaimer strip, `Read-only` badge, `Next step` card and Network 2 coverage card are gone. Coverage is now a disclosure inside Evidence notes; legend and metrics remain.
- Candidates: removed the header `Routing policy` action and the three-card "How to read this page" block; shortened the label-blind and filter copy. Router: replaced the four metric cards plus four flow cards with one ordered pipeline strip and merged the warning and how-to into one Boundaries card. Models: kept `Score a pair`, shortened pilot/baseline copy and merged caveats and reading guidance into one "Limits and reading notes" card.
- Scoring: removed the header `Model evidence` action and the separate "How to read a score" section. The provenance alert now carries the split/model-ID and uncertainty checks, keeps the provenance-mismatch warning, and still states that scores are triage evidence, not a verdict. Moved the Models provenance help trigger outside the H2 so the heading name stays clean.

**Found:** The running `127.0.0.1:3000` server was a production `next start` from before this pass, so it still showed the old page headers, examples and scoring helper. The current production build was therefore checked on `127.0.0.1:3100`, then the public `3000` server was restarted onto the new build.

**Changed vs plan:** Kept the candidate metric cards, model baseline data and `Score a pair` action rather than deleting useful scientific content. Consolidation targeted duplicate framing, not evidence.

**Decisions:** none.

**Commits:** none.

**Verification:** `npm run verify` passes: typecheck, lint, `54 passed, 11 files` and public-text on eight routes. `npm run build` passes. Headless Chrome `158.0.8127.108` on the production build at 1440x1000 and 390x844 reported the expected single H1 on all five result views, zero horizontal overflow, zero axe WCAG 2.0/2.1 A/AA violations, zero page/console errors and no old how-to/header-action copy. Disease checks covered first visit, explicit search persistence, URL precedence, reload restoration and clear-history. Screenshot capture was not visually reviewed because the current model cannot read images.

**Open / next:** Owner visual review. Human annotation remains PENDING. No commit or push without owner approval.

**For the owner to understand:** the result app now reads as five named pages rather than a stack of repeated banners and explainer cards. Disease search remembers real searches, and the remaining caveats sit where the score or evidence is shown.

---

## 2026-12-07 - Showcase intro loader: light glass first-visit screen

**Where:** Windows 11 workstation `E:\Project\Trust_DTI`; no push - **Stage / project week:** Week 12 / public showcase

**Done:**
- Added a showcase-only intro overlay to `frontend/public/showcase/index.html`: a 3D orbit visual with three rotating evidence nodes around the brand mark, `TrustDTI / Evidence observatory` eyebrow, `Preparing the evidence map` title, short evidence-surfaces note, steel-to-teal progress bar and a visible `Skip intro` button.
- Added matching light glass styles to `frontend/public/showcase/styles.css`: translucent white gradient over the page, `blur(20px) saturate(140%)`, a glass card with `blur(18px)`, `#e5ebf2` progress track and steel/teal fill, plus a compact 520 px layout. The orbit visual uses CSS `perspective`, `preserve-3d`, three independently spinning rings and a slow scene tilt; it needs no canvas or WebGL.
- Timing is first-visit-per-session, not every load: `sessionStorage` key `trustdti.intro.v1`; 1.6 s minimum and a 4 s hard cap; dismisses when `window.load` and `document.fonts.ready` settle. The 4 s value is a cap, not a fixed delay.
- Accessibility: `role="dialog"`, `aria-modal="true"`, `aria-labelledby`/`aria-describedby`, `aria-busy`, focus moved to the overlay then to `main` on exit; `.site-header`, `main` and `.site-footer` are `inert` while the overlay is active. Skip button and Escape dismiss immediately.
- Fallbacks: `prefers-reduced-motion` and already-seen sessions skip the overlay entirely; a `<noscript>` style hides it when JavaScript is off; a 6 s inline fail-safe hides any stuck overlay and removes `inert`.

**Found:** A fixed 4 s blocker would punish repeat visits and work against the mobile performance target, so the loader is first-visit-only and clears as soon as the page and fonts are ready. `load` and `document.fonts.ready` can settle independently, so the implementation uses `Promise.allSettled` plus the hard cap. The overlay is deliberately light glass to match the white UI, not the dark hero/gallery panels.

**Changed vs plan:** Implemented the recommended first-visit branded loader with a 1.6 s minimum and 4 s cap, light glass styling and a Skip control, rather than a fixed 4 s delay on every load.

**Verification:** `npm run verify` passes (typecheck, lint, `50 passed, 10 files`, public-text check on eight routes). Headless Chrome/CDP at 1440x900 and 390x844: the overlay is visible on a fresh session with a 430 px desktop card and 342 px mobile card, a 156 px/138 px 3D orbit visual running the `intro-hover` and `intro-spin-a/b/c` animations, three `inert` regions, focus on the overlay and no horizontal overflow; it is removed after the minimum, `trustdti.intro.v1` is stored and focus moves to `main`. Reload and reduced-motion runs skip it; the Skip path dismisses immediately; disabling JavaScript leaves the overlay `display: none`. axe-core reports zero violations both while the overlay is active and after dismissal, and the run records zero console errors or warnings.

**Open / next:** Recheck mobile Lighthouse with the new first-visit overlay; human annotation remains PENDING. No commit or push without owner approval.

**For the owner to understand:** the site now has a short light-glass intro on a first visit, not a four-second toll on every reload. It shows once per browser session, can be skipped, respects reduced motion and disappears immediately for no-JavaScript visitors.

---

## 2026-12-06 - Showcase navigation: icon set and frosted-glass sticky header

**Where:** Windows 11 workstation `E:\Project\Trust_DTI`; no push - **Stage / project week:** Week 12 / public showcase

**Done:**
- Added one outline SVG icon beside each top-nav label: Overview (grid), About (info), System (linked nodes), Evidence (bar chart), Prototype (browser window) and Boundaries (shield). Icons are `aria-hidden`, `focusable="false"` and inherit `currentColor`; labels remain visible.
- Wrapped the header content in `.header-inner` and made `.site-header` sticky with a light glass treatment: translucent white gradient, `backdrop-filter: blur(16px) saturate(160%)`, hairline border and soft shadow.
- Styled the nav as a rounded glass capsule on desktop; below 1120 px the header wraps to two rows and each link becomes its own glass chip in a horizontally scrollable row. The desktop capsule uses `blur(10px)`.
- Added a solid-white `@supports` fallback for browsers without `backdrop-filter`.
- Reduced hero top padding to offset the in-flow sticky header and added `scroll-margin-top: 104px` (`152px` when wrapped) so anchor jumps clear the bar.
- Refreshed `reports/week12/screenshots/website.png` and `website-mobile.png`; updated `docs/STATUS.md`.

**Found:** The header was `position: absolute` and overlaid the hero, so converting it to sticky added its height to the page flow; hero padding needed to come down and anchor targets needed `scroll-margin-top`. With icon labels the inline nav is about 585 px wide, so the two-row chip layout starts at 1120 px rather than the old 900 px breakpoint.

**Verification:** `npm run verify` passes (typecheck, lint, `50 passed, 10 files`, public-text check on eight routes). Headless Chrome/CDP at 1440/1024/768/390 px: zero horizontal overflow, six icons, sticky header, computed backdrop blur, wrapped header at ≤1120 px, CTA hidden at 390 px, and the mobile nav scrolls horizontally. Anchor clicks land 104 px (desktop) or 152 px (wrapped) from the viewport top, leaving 36-50 px below the bar. axe-core returns zero violations and zero console errors on `/` at 1440 and 390 px and on all five result views. Refreshed full-page screenshots are 6674 px (desktop) and 11278 px (mobile).

**Open / next:** Mobile Lighthouse is still below `0.90`; the added backdrop blur is a performance risk to recheck there. Human annotation remains PENDING. No commit or push without owner approval.

---

## 2026-12-06 - Showcase redesign: white editorial system, corrected release facts, interactive prototype gallery

**Where:** Windows 11 workstation `E:\Project\Trust_DTI`; no push - **Stage / project week:** Week 12 / public showcase

**Done:**
- Rewrote `frontend/public/showcase/index.html` into a clean, white editorial layout: professional hero, flat surfaces, restrained steel/teal/amber accents, no grain, glow or orbit decoration, and a single primary CTA. Removed the hero "See the live surface" link and its motion.
- Rebuilt `frontend/public/showcase/styles.css` around a white/light token system (white page, `#f4f7fa` bands, dark ink type), flat buttons, a clean metrics strip, pipeline, evidence bars, and responsive rules down to 390 px. Added scroll-reveal with `prefers-reduced-motion` fallbacks.
- Replaced the particle starfield in `frontend/public/showcase/scene.js` with a structured three-cluster evidence graph (compound/protein/disease) on subtle rings, with slow auto-spin, drag rotation and a static reduced-motion render.
- Rebuilt section 05 as a spiral gallery of eight crisp `1440x900` (2x -> `2880x1800`) viewport screenshots: disease overview, disease evidence, candidate triage, candidate detail, router policy, router simulator, model evidence and fusion scoring. The gallery sits on a single deep-slate colour panel with no grid or vignette, so the light app screenshots carry the visuals; cards use consistent 16:10 framing and an active ring, and a live `01 / 08` counter sits beside the drag hint.
- Captured the eight gallery images into `frontend/public/showcase/screens/` (mirrored under `reports/week12/screenshots/gallery/`) and removed the five old full-page crops. The old full-page shots were the reason the gallery looked bad: they were cropped to the top of a 2,000-4,600 px page, so they showed mostly blank gutters.
- The gallery auto-spins every 4.2 s, pauses during pointer/keys/focus, resumes after idle, and supports drag/swipe, arrows and dots.
- Corrected release facts: About now states `Prediction surface: Local full-dataset Fusion V1 model`; the manifest says `Full-dataset local model (available)` and keeps the 5k pilot as provenance (`D-030`). Removed `Research release 02`, `12-week research release`, `Concept 01` and all mojibake glyphs; footer now reads `Research prototype / not a clinical tool`.
- Accessibility pass: raised small-text contrast in the light palette (`--muted-2` -> `#64727f`, `--muted` -> `#52616e`), replaced the invalid `article[role="listitem"]` pipeline roles with a labelled group, and named the two complementary landmarks (`App sidebar`, `Disease context`) that made `/disease` fail `landmark-unique`.
- Converted the whole showcase from dark to white after owner feedback: removed the fixed grid and the two blurred backdrop glows, set a white page with light-gray section bands and dark ink type, and kept exactly two dark colour panels where they earn their place, the hero evidence graph and the prototype carousel.
- Kept the gallery self-contained by serving the eight images from `frontend/public/showcase/screens/`; restarted the local production server to pick up the new public assets (Next caches `public` at server boot).

**Found:** The production server returned `404` for the new gallery images until restarted, because Next had cached the `public` directory at boot. The gallery initially rendered off-centre because the inline transform lacked a `translate(-50%, -50%)` base; fixed. Lazy-loaded images stay unloaded until the gallery scrolls into view, which is expected.

**Changed vs plan:** The user asked for auto-spin in addition to touch/drag control, so the gallery now auto-spins and resumes after idle rather than moving only on input. Colour direction is now a white/light editorial page with two dark colour panels, after the owner asked to make the full website white and add colour panels only where required.

**Verification:** `npm run verify` passes: typecheck, lint (clean), `50 passed, 10 files`, and the rendered public-text check across all eight routes. Headless Chrome/CDP at 1440x900 and 390x844 reports zero horizontal overflow, zero console/page errors, eight gallery cards with eight loaded `2880x1800` images, one active card, a live `01 / 08` counter, working auto-spin (`Disease explorer` -> `Disease evidence`), a non-empty evidence canvas, and all 32 scroll-reveal targets shown after scroll. axe-core WCAG 2.0/2.1/2.2 A/AA returns zero violations on `/` at 1440 and 390 px and on all five result views at 1440 px. Pixel sampling of the refreshed full-page capture confirms a white `#ffffff` page and hero, `#f4f7fa` section bands, the dark hero and gallery panels, and the light-gray footer. `/showcase` returns `200`; `/design` returns `404`. Refreshed `reports/week12/screenshots/website.png` (1440 px) and `website-mobile.png` (390 px).

**Open / next:** Human annotation remains PENDING. Mobile Lighthouse performance is still below `0.90`. Do not commit or push without owner approval.

**For the owner to understand:** the website is now a white research release page rather than a dark concept page. Dark colour is used only in two places where it helps the content: the hero evidence graph and the prototype screenshot carousel. The headline facts are the verified full-dataset numbers, the About card no longer calls the prediction surface a reproduction, and the prototype strip is a real screenshot carousel that spins on its own and responds to touch or drag.

---

## 2026-12-06 - Public reporting hardening: full-dataset first, readable compounds, leakage QA and AI provenance

**Where:** Windows 11 workstation `E:\Project\Trust_DTI`; base commit `2175c8f`; no push - **Stage / project week:** Week 12 / frontend reporting

**Done:**
- Made the full-dataset Fusion V1 model (`fusion-v1-full-20261204T184537Z`) the default on `/models` and `/scoring`. `/models` now leads with full identity, full random/temporal metrics, full split cards and full CSV export; the 5k pilot and original research checkpoint moved under a labelled context section. `/scoring` switches metrics, scorer, provenance and the amber warning together, and `scoringModelAgreement` tests the coupling.
- Replaced the compound-name fallback with readable labels. Preferred name, useful synonym and ChEMBL ID are used in that order; unnamed compounds fall back to `Compound <connectivity block>` without an ellipsis, while the full InChIKey stays in `pik`.
- Made the candidate map, model bars and report chart determinism explicit with `isAnimationActive={false}` and a longer headless virtual-time budget.
- Removed the `/design` route and its tour, announcer and copy references. Component coverage remains in Storybook. Refreshed the website, five result-view and two mobile screenshots after the final build; moved the stale `/design` image under `reports/week12/screenshots/legacy-seven-page/`.
- Added public-copy mappings for internal `Week 10`-`Week 12`, `research 12` and `M0`-`M3` labels; applied them to disease and candidate notes, About release text and overview loading copy.
- Neutralised visible model notes: notices now say "Human annotation remains in progress" and model provenance says "original research checkpoint" rather than a week label.
- Added `scripts/qa/check_public_text.py` and `npm run check:public-text`. It loads the trailing-slash routes in headless Chrome, strips markup, fails on internal week/milestone labels in visible text, and requires `/design` to return `404`. `npm run verify` chains typecheck, lint, tests and this check.
- Removed the last visible leakage from the static showcase (`original research checkpoint`) and from the router simulator note (`recorded retrieval workflow`).
- Updated `models/fusion_v1_full/manifest.json` to `artifact_version` `fusion-v1-full-1` and a description that says locally trained full-dataset, not the original research checkpoint and not external validation.
- Added `D-030` (full-dataset-first reporting) and `D-031` (AI-assisted dashboard code provenance with entrypoint headers). Added `D-031` pointers to `api/main.py`, `frontend/src/app/(app)/layout.tsx`, `frontend/src/lib/api/client.ts` and `scripts/qa/check_public_text.py`.

**Found:** The prior `scoring-format` collision test assumed a pilot default; with full as the default, candidate input without a variant correctly collides with explicit `full` and differs from `reproduction`. The compound-name unit fixture returned short fake keys while production looks up full InChIKeys, so the fixture was corrected rather than loosening the lookup. The first rendered-text pass caught two pieces of copy that the source-level map could not touch: the static showcase and the router simulator note. The stale `.next/types` directory referenced the deleted `/design` route and had to be cleared before typecheck.

**Changed vs plan:** Chose the full model as the public headline while keeping both the 5k pilot and the original research checkpoint visible as context. Chose Storybook rather than a public `/design` page for component coverage. The public-copy check is a rendered-text assertion, not a manual audit.

**Decisions:** `D-030` and `D-031`.

**Verification:** `npm run typecheck`, `npm run lint`, `npm run test` (`50 passed, 10 files`) and `npm run build` pass. `python scripts/qa/check_public_text.py --base http://127.0.0.1:3000` passes all eight routes and confirms `/design` returns `404`. Python full suite `159 passed, 1 deselected`. API and compound-name tests pass (`25 passed` in the targeted run). The production build lists only the showcase, the five result routes and the two website redirects; `/design` is absent. Screenshots were regenerated at 1440 px (website, disease, candidates, router, models, scoring) and 390 px (website, disease).

**Open / next:** Human annotation remains PENDING; matched-budget evaluation and adaptive-retrieval claims remain blocked. Mobile Lighthouse performance remains below the `0.90` target. A final browser/axe rerun is still outstanding. Do not commit or push without owner approval.

**For the owner to understand:** the public report now opens on the full model and treats the pilot as provenance, names compounds instead of showing only keys, and fails its own QA if internal week or milestone labels reach visible text. AI-assisted dashboard code is now disclosed in a decision entry and in four file headers, separate from the owner's scientific work.

---

---

## 2026-12-06 - Website becomes the front door; prototype reduced to result views

**Where:** Windows 11 workstation `E:\Project\Trust_DTI`; base commit `378d423` with the dashboard source committed as `2175c8f`; no push - **Stage / project week:** Week 12 / frontend split

**Done:**
- Made the showcase the root page at `/` with a Next rewrite to `/showcase/index.html`; `/showcase` remains an alias. Removed the old root redirect to `/overview`.
- Reduced the prototype navigation to Disease explorer, Candidate triage, Evidence router, Model evidence and Fusion scoring. `/candidates` is the default entry.
- Converted `/overview` to redirect to `/#overview` and `/about` to `/#about`. Removed the global scientific-boundaries dialog, sidebar item and header trigger from the app shell.
- Kept one footer guardrail in the prototype: research-use disclaimer plus an "About & scientific boundaries" link to the website in a new tab.
- Kept result-specific caveats and page notes, renamed "Boundaries and notes" to "Evidence notes"; removed page-header Glossary/Boundaries links that pointed to the retired About page.
- Added a dedicated About section and a four-card Scientific rules block to the website; added About to the site nav and footer, expanded the boundaries section, and updated the prototype preview to the five-view result app with direct links to each view.
- Updated all website "Open prototype" and "Launch" links to `/candidates`, changed the preview URL/sidebar, and updated the design gallery from seven pages to five result pages.
- Updated the guided tour to six steps: intro then Candidates, Disease, Router, Models and Scoring. Updated Guide copy to point scientific boundaries at the website.
- Ran visual, responsive and axe QA on `/` plus the five result routes at 390, 768 and 1440 px. Fixed the website's low-contrast metric, mock-browser, mock-panel and footer text, and its accessible brand name. Restored the website section nav below 900 px as a compact horizontal scroller and adjusted the mobile hero spacing.
- Refreshed the Week 12 report screenshots for the website, the five result views, the design gallery and the disease mobile view; archived the old seven-page `overview`/`about` screenshots under `reports/week12/screenshots/legacy-seven-page/`.

**Found:** The old root `/` route competed with the public showcase, so the App Router page was removed and the root rewrite was placed in `beforeFiles`. The production build still compiles the legacy Overview/About content modules for their redirects and Storybook stories, but they are no longer linked or rendered in the prototype. The API `/api/overview` endpoint remains available for compatibility and tests. The first axe pass found 29 contrast failures and a brand-name mismatch on the website; all are fixed and the rerun is clean.

**Changed vs plan:** Implemented the approved split: website at `/`, result app at the five top-level result routes, candidate triage as the default, one footer boundary link, and About on the website. Dropped the live API/artifact/model status surface with About as agreed. No data, model, annotation or retrieval change.

**Decisions:** Added `D-029`, which supersedes the seven-page-parity clause of `D-026` and the current seven-live-page scope statement in `D-028`; Streamlit retirement remains locked.

**Verification:** `npm run typecheck`, `npm run lint`, `npm run test` (`49 passed, 10 files`) and `npm run build` pass. Production route checks: `/` serves the showcase with title `TrustDTI - Evidence Observatory`; `/showcase` also returns `200`; `/candidates`, `/disease`, `/router`, `/models`, `/scoring` and `/design` return `200`; `/overview` returns `307` to `/#overview` and `/about` returns `307` to `/#about`; the app page contains no `/overview`, `/about`, "Scientific boundaries" or "Boundaries" text in its HTML. Headless Chrome CDP at 1440, 768 and 390 px reports zero document overflow and zero page/console errors. Axe WCAG 2.0/2.1/2.2 A/AA reports zero violations on `/` and the five result routes at 1440 px, and on `/candidates`, `/disease` and `/scoring` at 390 px. The six-step tour auto-opens, advances to `6 / 6`, and exposes Finish. The website nav exposes all six section links at 390 and 768 px; the result app exposes five nav links with the correct current page.

**Open / next:** The 48-pair/47-publication annotation remains PENDING; matched-budget evaluation and adaptive-retrieval claims remain blocked.

**For the owner to understand:** the website is now what opens at the base address, and the prototype is the five working evidence views. The detailed story, About and scientific rules live on the website; each result page keeps only its own evidence notes and a single footer link back to those rules.

---

## 2026-12-06 - M5 accessibility and responsive QA complete

**Where:** Windows 11 workstation `E:\Project\Trust_DTI`; base commit `378d423`; approved dashboard-source commit follows this entry; no push - **Stage / project week:** Week 12 / frontend M5

**Done:**
- Fixed the M5 defects found in the first QA pass: the Boundaries trigger now has an explicit accessible name; muted text and the amber badge text meet AA contrast; the table scroll wrapper is keyboard-focusable with a visible focus ring; overview/candidates/models/disease/scoring/about grids can shrink without document overflow; disease tabs wrap instead of trapping horizontal focus; the `BaselineStat` note is inside its `<dd>`; low-opacity text was removed from scoring and API-state surfaces; footer and help text use the muted token.
- Aligned the remaining hard-coded chart tick/label colours and the design-token catalogue with `--color-muted: #5f6e81`.
- Ran a headless Chrome `158.0.8127.108` and Edge `150.0.4078.65` audit over the seven research pages at 375, 768 and 1440 px: 21 page/viewport scans per browser, zero document overflow, zero page exceptions, console errors or error-level log entries. Every scanned page exposed its expected `<h1>`.
- Ran axe WCAG 2.0/2.1 A/AA on the same 14 page/viewport combinations per browser: zero violations. Axe reported one `color-contrast` incomplete group per scan because the fixed, blurred sidebar makes the background under some brand/nav text indeterminate; manual inspection of the intended colours passed and no contrast violation was raised.
- Verified the keyboard journey reached `/overview`, `/disease`, `/candidates`, `/router` and `/scoring` with a visible focus ring; the Guide/help dialog opened with `?` and closed with `Escape`.
- Verified `prefers-reduced-motion: reduce` matched, with no animation longer than 700 ms; 200% zoom, 200% text size, API-unavailable Overview/About and an empty disease search all kept the document within the viewport.
- Lighthouse on `/overview`: desktop performance `0.98`, accessibility/best-practices/SEO `1`, LCP `913 ms`, CLS `0.066`, TBT `0 ms`; mobile performance `0.81`, accessibility/best-practices/SEO `1`, LCP `4,005 ms`, CLS `0.108`, TBT `202 ms`. An earlier mobile run scored `0.84` and desktop `0.99`, so mobile performance is variable and remains below the plan's `>= 0.90` target.
- Refreshed all ten report screenshots after the final build: eight desktop images at `1425 px` content width and `overview-mobile.png` / `disease-mobile.png` at `390 px`; total `4,021,277` bytes.
- Added `models/fusion_v1_full/`, `outputs/fusion_v1_full/` and the locally rendered completion-plan PDF to `.gitignore`; the two full Fusion directories total `1,749,242,007` bytes (about `1.63 GiB`) and must stay untracked.

**Found:** The mobile Lighthouse CLS `0.108` is attributed to the footer being pushed down after dynamically loaded content settles; it occurs below the main accessibility work and did not produce an axe violation. Mobile LCP is about `4.0 s` on the throttled profile, consistent with the overview page's `308 kB` first-load JavaScript and chart work. Desktop comfortably meets the performance target; mobile does not.

**Changed vs plan:** No functional or scientific scope change. M5 is complete for accessibility, keyboard use, responsive layout and cross-browser behaviour; mobile performance remains a documented residual rather than a hidden pass. No data rebuild, annotation access, decision entry or push.

**Decisions:** No new `D-NNN`. The scientific boundaries and the deterministic router are unchanged.

**Verification:** `npm run typecheck`, `npm run lint`, `npm run test` (`49 passed, 10 files`), `npm run build` and `npm run build-storybook` pass. Python was unchanged in M5 and remains `157 passed, 1 deselected`. Chrome and Edge QA both report `21` responsive scans with `0` overflow and `0` events, and `14` axe scans with `0` violations. The production server serves `/overview` with `200`.

**Open / next:** Optional mobile performance work (code-splitting the overview chart, reserving footer space, reducing first-load JavaScript); owner visual review of the refreshed screenshots. The 48-pair/47-publication annotation remains PENDING; matched-budget evaluation and adaptive-retrieval claims remain blocked.

**For the owner to understand:** the dashboard now passes the accessibility and responsive checks in both installed browsers, and its tables, tabs and small text no longer create the problems found earlier. The main remaining web issue is speed on a throttled phone, not access to the content. The screenshots in the Week 12 report match the final build.

---

## 2026-12-06 - Streamlit retired; Next.js + FastAPI is the sole dashboard

**Where:** Windows 11 workstation `E:\Project\Trust_DTI`; base commit `378d423` (all changes still uncommitted) - **Stage / project week:** Week 12 / frontend cutover

**Done:**
- Stopped the Streamlit server on `127.0.0.1:8501` and removed `streamlit_app.py`, `src/ui/`, `.streamlit/`, the Streamlit logo asset, `requirements-app.txt`, `tests/test_streamlit_app.py` and ignored Streamlit logs.
- Moved the shared read-only helpers from `src/ui/app_data.py` to `src/data_access.py`; updated `api/services.py`, `tests/test_app_data.py` and the CI path filter. No data or model logic changed.
- Added `D-028`, which retires the Streamlit fallback and supersedes only that clause of `D-026`. Updated current-state docs, the frontend README, the rebuild plan, the final-completion plan and the root run instructions.
- Added screenshots for all eight dashboard routes at desktop width plus overview and disease at mobile width under `reports/week12/screenshots/`; added the folder to the Week 12 report index.

**Found:** The only remaining `Streamlit` references outside historical records are the intended retirement notes in `STATUS`, `PROJECT_LOG`, `DECISIONS` and the Week 12 report archive. `networkx` and `plotly` were Streamlit-only dependencies and are gone with `requirements-app.txt`.

**Changed vs plan:** none. Streamlit is permanently retired; historical log/archive entries and `D-026` are preserved as records. No data rebuild, annotation access, commit or push.

**Decisions:** `D-028` is LOCKED. Next.js + FastAPI is the sole operational dashboard.

**Verification:** Python `157 passed, 1 deselected`; frontend `49 passed, 10 files`; `npm run typecheck`, `npm run lint`, `npm run build` and `npm run build-storybook` pass (Storybook emitted existing chunk-size and `use client` bundling warnings). API health and disease detail return `200`, coverage is `2295/2312` mapped with `17` outside the bridge, and no absolute path leaks. All eight Next.js routes return `200`; port `8501` is closed. Ten screenshots were captured via headless Chrome after suppressing the first-visit tour.

**Open / next:** M5 accessibility and visual QA. The 48-pair/47-publication annotation remains PENDING; matched-budget evaluation and adaptive-retrieval claims remain blocked.

**For the owner to understand:** there is now one web app to run. The API reads its data from a neutral Python module, and the Streamlit copy is no longer part of the project. The screenshots show the current Next.js pages, not the retired prototype.

---

## 2026-12-06 - Network 2 coverage and score transparency

**Where:** Windows 11 workstation `E:\Project\Trust_DTI`; base commit `378d423` (all changes still uncommitted) - **Stage / project week:** Week 12 / Network 2 hardening

**Done:**
- Added `Network2Coverage` and `DiseaseDetailData.coverage` in `api/schemas.py`; the API returns the same audit-backed coverage object on populated and empty disease details.
- Added `derive_network2_coverage()` and `load_network2_coverage()` in `src/ui/app_data.py`. Counts are read from `outputs/week10/network2_validation_audit.json` and `outputs/week09_network2/opentargets_target_validation_audit.json`; the loader returns `None` when audits are missing, malformed, fail checks or disagree arithmetically.
- Added a global Network 2 coverage card to the Next.js disease detail page and a matching audit caption/expander to the Streamlit disease page. The card is explicitly global, not disease-specific.
- Added `formatAssociationScore` / `format_association_score` so a real `0.000` stays distinct from a positive score below `0.001`; median pChEMBL still uses the ordinary three-decimal formatter.
- Added a Streamlit score-label column and captions, regenerated `frontend/src/lib/api/schema.ts`, and updated API, loader, formatter and Streamlit tests.

**Found:** The mapping audit reconciles exactly: `2,170` one-to-one + `125` resolved one-to-many = `2,295` mapped; `17` outside = `9` no Ensembl + `2` no target + `6` unresolved one-to-many. Regenerating the OpenAPI types also exposed stale fixtures missing the existing `variant` field; those fixtures were corrected and typecheck now passes.

**Changed vs plan:** No scope change. The study guide and PDF were not edited; their correction list remains separate. No data rebuild, filtering, annotation access, decision entry, commit or push.

**Decisions:** No new decision. This is presentation-only transparency; Network 2 data and scientific claims are unchanged.

**Verification:** Python `165 passed, 1 deselected`; frontend `49 passed, 10 files`; `npm run typecheck`, `npm run lint`, `npm run build` and `npm run build-storybook` pass. API smoke check returns `coverage={mapped: 2295, input: 2312, review: 17, one_to_many_total: 131, one_to_many_resolved: 125, one_to_many_unresolved: 6, diseases: 21268, pairs: 1633220}` with no absolute-path leak.

**Open / next:** Owner visual review of the disease coverage card and low-score labels. The 48-pair/47-publication annotation remains PENDING; matched-budget evaluation and any adaptive-retrieval claim remain blocked.

**For the owner to understand:** the app now tells you how complete the protein-to-disease bridge is, and it no longer makes a tiny positive association score look like a true zero. It still does not turn a score into causality, and it does not hide low-scoring rows.

---

## 2026-12-05 - M4 guided experience: tour, glossary drawer and keyboard journey

**Where:** Windows 11 workstation `E:\Project\Trust_DTI`; base commit `378d423` (all changes still uncommitted) - **Stage / project week:** Week 12 / frontend rebuild M4

**Done:**
- Added `GuidedTour` and pure `guided-tour-state` helpers: seven non-modal steps, auto-start after 900 ms only for a new browser, Skip/Back/Next/Finish, `Left`/`Right`/`Esc`, focus on the card when the user explicitly starts from Guide, and persistence in `localStorage` under `trustdti.tour.v1` (`in_progress` with step, `dismissed`, `completed`).
- Added `HelpCenter`: a right-side Sheet with a searchable glossary, keyboard-shortcut list, resume control and a Start/restart control, opened from the header Guide button or `?`. Added `HelpTip` help on Candidates (`State`, `p(ACTIVE)`, `Anchor`), Scoring (`Mondrian coverage`, `Class-conditional set`) and Models (cold splits, provenance).
- Added `RouteAnnouncer` using the same `navItems` labels as the shell, a polite tour live region, a global `TooltipProvider`, `SheetContent side="left" | "right"`, Help-centre (closed/open) and mid-tour Storybook states, and three Vitest cases for tour state/resume.
- Removed the remaining literal `\n` text node in `app-shell.tsx`.
- Restarted the production Next server after the final build. Current processes: API PID `14936` on `127.0.0.1:8000`; production Next PID `16372` on `127.0.0.1:3000`.

**Found:** Radix focus restoration initially returned focus to the Guide trigger (or body) after starting the tour from the drawer. Deferring the tour-start event until `onCloseAutoFocus` completes and adding a focus-request counter makes the tour card the active element in the normal skip-then-restart flow (verified as `ASIDE`, `aria-labelledby="guided-tour-title"`). Starting the tour while it is already open is also handled by the focus-request counter.

**Changed vs plan:** none. M4 is functionally complete; Streamlit is untouched and there is no commit or push.

**Decisions:** No new decision; `D-026` and `D-027` still govern. The tour is non-gating and never labels, ranks truth or adjudicates a pair. Week 11 annotation remains PENDING.

**Verification:** `npm run typecheck`, `npm run lint`, `npm run test` (**49 passed, 10 files**), `npm run build` and `npm run build-storybook` pass; Python `161 passed, 1 deselected`. All eight routes return `200`; `/` redirects `307` to `/overview`; `/api/health` returns `ok` and full Fusion status reports `available=True`, model `fusion-v1-full-20261204T184537Z`, alpha `0.1`. A headless Chrome/CDP pass on `/scoring` verified auto tour, Guide drawer, 9 -> 3 glossary search, start-from-drawer focus, Right/Esc, dismissed-state reload, `?` shortcut, restart, 7/7 Finish, completed persistence and About route announcement, with no page exception or console error.

**Open / next:** M5 accessibility/QA and M6 cutover. Owner visual review of the Guide drawer, tour card and Storybook M4 states is still needed; the agent has no screenshot capability.

**For the owner to understand:** the Guide now teaches the review path without hiding data. Skip is always available, the tour remembers where you stopped, and the glossary explains uncertainty and provenance terms in place. The tour is an aid, not evidence, and it does not change the scientific boundaries.

---

## 2026-12-05 - Scoring final verification: full-dataset states and production smoke

**Where:** Windows 11 workstation `E:\Project\Trust_DTI`; base commit `378d423` (all changes still uncommitted) - **Stage / project week:** Week 12 / frontend rebuild M3 verification

**Done:**
- Finished the `/scoring` review surface with live-derived full-dataset fixtures (`fusion-v1-full-20261204T184537Z`, random ROC-AUC 0.9851, average precision 0.9746, Mondrian coverage 90.07%, 19,201 empty sets) and separate reproduction fixtures.
- Expanded Storybook `Pages/Fusion scoring` to 10 states: loaded, candidate result, both-class, abstain, in-progress, full-dataset, public-precomputed, metrics-unavailable, candidates-unavailable and scorer-unavailable.
- Kept the recorded Week 10 candidate state separate from the local score: TAUROLIDINE/HTR2B remains recorded `p_active` 0.9407 / ACTIVE_ONLY versus local reproduction `p_active` 0.0776 / INACTIVE.
- Updated the app copy version to `Rebuild - all seven research pages live`.
- Restarted the local API and production Next server, then verified `/scoring` `200` and a headless DOM load containing the pair form, local metric cards, TAUROLIDINE candidate and submit control with no error or CORS state.
- Verified full-dataset API paths: `/api/fusion/status?variant=full` and `/api/fusion/metrics/random?variant=full` returned `200`; full candidate scoring returned `p_active` 0.1188 / INACTIVE, while reproduction candidate scoring returned `p_active` 0.0776 / INACTIVE.
- Verified `npm run typecheck`, `npm run lint`, `npm run test` (46 passed, 9 files), `npm run build`, `npm run build-storybook`, and Python `161 passed, 1 deselected`.

**Found:** The production `next start` process again needed a restart after `next build`; the old process was gone when checked and both servers were restarted cleanly. The full-dataset model gives much stronger recorded test metrics than the 5k reproduction, but it is still a local model, not the original Week 12 checkpoint, and its temporal Mondrian coverage is only 70.02%.

**Changed vs plan:** none. This closes the M3 scoring verification; all seven research pages are live. Streamlit remains untouched, and no commit or push was made.

**Decisions:** none new; `D-026` and `D-027` still govern the rebuild. No pair labelling, truth ranking, original-checkpoint parity, clinical, prospective or adaptive-retrieval benefit claim was added. The Week 11 annotation sheets remain PENDING.

**Open / next:** M4 guided experience (first-visit tour, glossary drawer, contextual help, keyboard journeys), then M5 accessibility/QA and M6 cutover. Owner visual review of `/scoring` and the Storybook scoring stories is still needed; the agent has no screenshot capability.

**For the owner to understand:** the scoring page now lets you choose either the small 5k pilot model or the full-dataset model. Both are local models trained in this project, not the original Week 12 checkpoint. The full model scores much better on its recorded test set, but a high score is still a ranking signal, not proof that a drug works. The candidate table shows what the earlier Week 10 pipeline said; the live result can disagree because it is a different model pipeline.

---

## 2026-12-05 - Full-dataset Fusion V1 training, API/UI wiring and lint fixes

**Where:** Windows 11 workstation `E:\Project\Trust_DTI`; base commit `378d423` (uncommitted local workspace) - **Stage / project week:** Week 12 / full-dataset DTI training & Next.js/API integration

**Done:**
- Extended `src/model/train_fusion_v1_reproduction.py` with configurable split caps (`--train-cap`, `--calib-cap`, `--test-cap`), incremental embedding caching (`--seed-cache-dir`, `--reuse-pairs`), RDKit valence error filtering (2 invalid-valence SMILES / 10 rows excluded), and low-memory GPU-gather training on CUDA (RTX 3060).
- Encoded and trained Fusion V1 on all valid Network 1 pairs (`1,006,838` compounds, `2,312` proteins, `6,962,443` rows across `random`, `drugcold`, `targetcold`, `temporal`) into `models/fusion_v1_full/` and `outputs/fusion_v1_full/`, keeping `models/fusion_v1_reproduction/` intact.
- Full-dataset test metrics: `random` acc 93.97% / ROC-AUC 0.9851 / Mondrian 90.07%; `drugcold` acc 88.47% / ROC-AUC 0.9617 / Mondrian 89.13%; `targetcold` acc 83.25% / ROC-AUC 0.8920 / Mondrian 93.36%; `temporal` acc 71.84% / ROC-AUC 0.8030 / Mondrian 70.02%.
- Fixed literal `` `r`n `` newline escapes in `models-view.tsx` and `app-shell.tsx`, fixed `candidateStateTone` lookup in `scoring-view.tsx`, and cleared all 7 unused-variable ESLint warnings across `candidates-view.tsx`, `disease-view.tsx`, `models-view.tsx`, and `overview-view.tsx`.
- Exposed `variant="reproduction" | "full"` on `/api/fusion/status`, `/api/fusion/metrics/{split}`, `/api/fusion/score`, `/api/fusion/score-candidate`, and `/api/health`, added a Full-dataset Fusion V1 benchmark table to `/models`, and added a training-set selector (`5k pilot` vs. `Full dataset`) on `/scoring`.
- Recorded decision `D-027` in `DECISIONS.md` and updated `docs/STATUS.md`.

**Found:** Full-dataset training improved test ROC-AUC and accuracy substantially across all splits (`temporal` ROC-AUC 0.6465 -> 0.8030), while `temporal` Mondrian coverage dropped to 70.02% because pre-2020 calibration logits are sharper than post-2020 test pairs.

**Changed vs plan:** none; `models/fusion_v1_reproduction/` and the Week 11 blinded annotation workflow remain untouched.

**Decisions:** `D-027` added to `DECISIONS.md`.

**Open / next:** Complete WP1 human annotation of the 48 blinded retrieval pairs (`outputs/week11/retrieval_runs/20261202T064516Z/`), then WP2–WP6 evaluation and M4–M6 frontend QA/cutover.

---

## 2026-12-05 - Frontend rebuild M3: About wired to the local API (M3 complete)

**Where:** Windows 11 workstation `E:\Project\Trust_DTI`; base commit `378d423` (all changes still uncommitted) - **Stage / project week:** Week 12 / frontend rebuild M3, page 7 of 7

**Done:**
- Replaced the static `/about` page with a live version reading `/api/health`, `/api/overview` and `/api/fusion/status`.
- Added a live release-status strip (API health, data release, artifact coverage, Fusion replica availability) and an artifact-health table with explicit present/missing badges and row counts.
- Added retrieval-pilot counts from `/api/overview` (nine candidates, five-document cap, 15 strategy exposures, eight unique reviewed pairs, 7 SUPPORT / 1 UNKNOWN / 0 CONTRADICT, benefit claim not supported), keeping them separate from the 48-pair/47-publication annotation set.
- Kept the static scientific boundaries, provenance, what-it-does/does-not, release notes and glossary; updated release notes to M0-M2 foundation, M3 all-seven-pages complete, and the next guided-experience/QA/cutover work.
- The page now degrades safely: if the API is down it keeps the static content and shows an explicit notice, with no substituted numbers. A retry refreshes all three queries.
- Added `about-format.ts` helpers, live-derived fixtures, six Vitest cases and four Storybook states (loaded, loading, API-unavailable, degraded artifacts).
- Updated the app-shell version string to `Rebuild · all seven pages live`.
- Verified `npm run typecheck`, `npm run lint`, `npm run test` (46 passed, 9 files), `npm run build`, `npm run build-storybook`, Python `160 passed, 1 deselected`, `/about` `200`, and all eight routes `200` on production port 3000.
- A headless-browser load of `/about` showed the live status cards, artifact table, retrieval counts, boundaries, provenance and glossary with no error or CORS state.

**Found:** `/about` had been a polished static page, so the work was wiring live provenance rather than building layout. The overview retrieval summary reports eight unique reviewed pairs from the initial pilot, which is not the same as the 48 pairs across 47 publications in the still-PENDING annotation set; the page labels both explicitly. The production `next start` server again needed a restart to serve the rebuilt page. Health artifacts and fusion status can be missing independently, so the status strip treats them as separate degraded states.

**Changed vs plan:** none. About was the last M3 placeholder; all seven research pages are now live. Streamlit remains untouched, and no commit or push was made.

**Decisions:** none new; `D-026` still governs the rebuild. No pair labelling, truth ranking, original-checkpoint parity, clinical, prospective or adaptive-retrieval benefit claim was added. The Week 11 annotation sheets remain PENDING.

**Open / next:** M4 guided experience (first-visit tour, glossary drawer, contextual help, keyboard journeys), then M5 accessibility/QA and M6 cutover. Owner visual review of `/about` and the Storybook `Pages/About & boundaries` stories is still needed; the agent has no screenshot capability.

**For the owner to understand:** this page explains where every number comes from and what the system refuses to claim. The live cards show whether the local API, its files and the scoring replica are actually present. The artifact table says what exists; a missing row is shown as missing, not as zero. The retrieval counts describe a small initial human review, while the 48-pair annotation set is still waiting for people. The boundaries and glossary are deliberately static so a reviewer can still read them when the API is offline.

---

## 2026-12-05 - Frontend rebuild M3: Fusion V1 scoring wired to the local API

**Where:** Windows 11 workstation `E:\Project\Trust_DTI`; base commit `378d423` (all changes still uncommitted) - **Stage / project week:** Week 12 / frontend rebuild M3, page 6 of 7

**Done:**
- Replaced the `/scoring` placeholder with live local Fusion V1 scoring through `/api/fusion/status`, `/api/fusion/metrics/{split}`, `/api/candidates`, `POST /api/fusion/score` and `POST /api/fusion/score-candidate`.
- Added a split selector (random, drugcold, targetcold, temporal), controlled Week 10-candidate and custom-pair tabs, ready-gated submit, scoring spinner and a result key that only shows a stored result when the current mode, split, candidate and trimmed inputs still match.
- Added local split-specific test metric cards (ROC-AUC, average precision, Mondrian coverage, empty sets) that stay independent of the form and do not block scoring when unavailable.
- Added the result panel: P(ACTIVE), P(INACTIVE), predicted label, class-conditional set, abstain and both-class alerts, probability table, marginal/class sets, temperature, sequence length, split, model ID, pair, notes, API warnings and request/source provenance.
- Added a recorded-candidate-versus-live-reproduction comparison that says the two pipelines are different and neither output is a label.
- Added an unavailable state that names the missing artifacts and points to the rebuild command; no fabricated or fallback score.
- Added `scoring-format.ts` helpers (split labels, input keys, readiness, conformal outcomes, metric extraction, formatting), live-derived fixtures, six Vitest cases and eight Storybook states.
- Verified `npm run typecheck`, `npm run lint`, `npm run test` (40 passed, 8 files), `npm run build`, `npm run build-storybook`, Python `160 passed, 1 deselected`, `/scoring` `200`, and all eight page routes `200` on production port 3000.
- A headless-browser load of `/scoring` showed the local warning, metric cards (random ROC-AUC 0.8799, average precision 0.7770, Mondrian coverage 92.4%, 0 empty sets), the TAUROLIDINE candidate selector and the empty result panel with no error or CORS state.
- Restarted the production Next server on port 3000 because the previously running `next start` kept serving the pre-build placeholder HTML; API stayed on port 8000.

**Found:** the production server does not pick up a new `next build` without a restart, so the first DOM read still showed the old "Preview only" copy. The scoring page uses the four explicit split unions from the generated schema; an early string state caused a type error and is now narrowed with `isFusionSplit`. A live candidate score via the API returned `p_active` 0.0776, `class_conditional` INACTIVE for TAUROLIDINE/HTR2B, while the recorded Week 10 candidate reports `p_active` 0.9407 and ACTIVE_ONLY; the page keeps these separate by design.

**Changed vs plan:** none. Fusion V1 Scoring is the sixth M3 page; About is the last remaining placeholder. Streamlit remains untouched, and no commit or push was made.

**Decisions:** none new; `D-026` still governs the rebuild. No pair labelling, truth ranking, original-checkpoint parity, clinical, prospective or adaptive-retrieval benefit claim was added. The Week 11 annotation sheets remain PENDING.

**Open / next:** About, provenance and glossary. Owner visual review of `/scoring` and the Storybook `Pages/Fusion scoring` stories is still needed; the agent has no screenshot capability.

**For the owner to understand:** the page scores one pair with a local copy of the model, not the missing Week 12 checkpoint. P(ACTIVE) is the model's ranking signal; the conformal set says which labels remain plausible. A set with both classes means "uncertain", and an empty set means "abstain"; neither is a label. The recorded candidate and the live reproduction can disagree because they come from different pipelines. The page is triage support, not a decision tool.

---

## 2026-12-05 - Frontend rebuild M3: Model evidence wired to the local API

**Where:** Windows 11 workstation `E:\Project\Trust_DTI`; base commit `378d423` (all changes still uncommitted) - **Stage / project week:** Week 12 / frontend rebuild M3, page 5 of 7

**Done:**
- Replaced the `/models` placeholder with live recorded Week 12 evidence from `/api/models/evidence`, split-specific baseline detail from `/api/models/baseline/{split}` and local replica identity from `/api/fusion/status`.
- Added a server page wrapper plus `ModelsContent` for query/state ownership and `ModelsView` for the recorded split chart, accessible table, four metric cards and split-question cards.
- Added classical-baseline detail tabs with test metrics, confusion matrix, sample composition, model setup, conformal diagnostic, integrity checks and limitations.
- Kept recorded Week 12 evidence, the classical comparator and the local reproduction separate: the page names the local replica, states that it is not the original Week 12 checkpoint, and says what the pilot cannot support.
- Added CSV export for the recorded split metrics, null-safe formatting helpers and pure baseline extraction helpers in `models-format.ts`.
- Added actual evidence/baseline/status fixtures, seven Vitest cases, and loaded, temporal-baseline, baseline-loading and status-unavailable Storybook states.
- Updated the sidebar version string to include Models.
- Verified `npm run typecheck`, `npm run lint`, `npm run test` (34 passed, 7 files), `npm run build`, `npm run build-storybook`, Python `160 passed, 1 deselected`, dev `/models` (`200`) and production `/models` (`200` on port 3000).
- A headless-browser load of `/models` showed the recorded chart/table, baseline detail tabs, local replica identity, caveats and reading guide with no error or loading state.

**Found:** the recorded summary baseline random ROC-AUC is `0.8096`, while the detailed baseline artifact reports `0.810333...` (`0.8103`). The page presents each from its own source; a future note could explain the source/rounding difference. Production smoke must run on port `3000` (or `3100`) because the API CORS allowlist is limited to those localhost origins; an arbitrary port produces browser CORS errors and the client error state.

**Changed vs plan:** none. Model evidence is the fifth M3 page; scoring and About remain placeholders. Streamlit remains untouched, and no commit or push was made.

**Decisions:** none new; `D-026` still governs the rebuild. No clinical, prospective, original-checkpoint-parity or adaptive-retrieval benefit claim was added. The Week 11 annotation sheets remain PENDING.

**Open / next:** Fusion V1 scoring form and result. Owner visual review of `/models` and the Storybook `Pages/Model evidence` stories is still needed; the agent has no screenshot capability.

**For the owner to understand:** this page shows what the pilot recorded, not what the model guarantees. The random split is the easiest comparison; drug-cold, target-cold and temporal splits deliberately remove information and are stress tests. The baseline is a classical comparator, and the local replica is a separate live scorer, not the missing original Week 12 checkpoint. A lower ROC-AUC is a generalisation warning, not proof that a pair is inactive.

---

## 2026-12-05 - Frontend rebuild M3: Router wired to the local API

**Where:** Windows 11 workstation `E:\Project\Trust_DTI`; base commit `378d423` (all changes still uncommitted) - **Stage / project week:** Week 12 / frontend rebuild M3, page 4 of 7

**Done:**
- Replaced the `/router` placeholder with the live policy matrix and simulator from `/api/router/policy` and `/api/router/simulate`.
- Added four summary metrics, a four-set by four-tier matrix with the current simulation highlighted, and set meanings from the API.
- Added an API-backed simulator for conformal set, anchor tier and a 0-20 document budget, with a strategy allocation table and an explicit STOP warning.
- Added the "How the nine candidates are routed" table using the combined policy, candidate conformal states and anchor tiers, with intent-slot counts, candidate-to-disease links and `week10_candidate_routes.csv` export.
- Added pure matrix, budget-allocation, normalisation, candidate-route and CSV helpers with five Vitest cases, plus loaded, STOP and loading Storybook states.
- Fixed the API simulation note that said the Week 11 pilot cap was 3 documents; the runner default and retrieval metadata use 5. Added a test assertion for the corrected note.
- Verified `npm run typecheck`, `npm run lint`, `npm run test` (27 passed), `npm run build`, `npm run build-storybook`, Python `160 passed, 1 deselected`, and `200` responses for `/router`.
- A headless-browser load of `/router` showed the policy matrix, CHALLENGE simulation, strategy table, nine candidate routes, export control and no error state.

**Found:** the `/api/router/policy` schema still types `conformal_sets` as `list[dict[str, str]]`, so the frontend has to narrow the `label`/`meaning` objects locally. The UI uses four sets (including EMPTY) even though the legacy Streamlit matrix displayed three; EMPTY routes as uncertain/low priority in the API.

**Changed vs plan:** none. Router is the fourth M3 page; models, scoring and About remain placeholders. Streamlit remains untouched, and no commit or push was made.

**Decisions:** none new; `D-026` still governs the rebuild. No search, retrieval ranking, evidence labelling, causal, clinical or adaptive-benefit claim was added. The Week 11 annotation sheets remain PENDING.

**Open / next:** model evidence, separating recorded Week 12, baseline and local reproduction. Owner visual review of `/router` and the Storybook `Pages/Evidence router` stories is still needed; the agent has no screenshot capability.

**For the owner to understand:** the conformal set is how sure the model is, and the anchor tier is how strong the curated disease link is. The router multiplies neither into a truth claim; it simply looks up a fixed policy and turns that policy into caps on how many documents each search intent may receive. The candidate route table shows those caps, not papers that were found or evidence that was judged.

---

## 2026-12-05 - Frontend rebuild M3: Candidates wired to the local API

**Where:** Windows 11 workstation `E:\Project\Trust_DTI`; base commit `378d423` (all changes still uncommitted) - **Stage / project week:** Week 12 / frontend rebuild M3, page 3 of 7

**Done:**
- Replaced the `/candidates` placeholder with the live nine-pair label-blind review set from `/api/candidates`.
- Added four candidate counts, conformal-state and anchor-tier filters, free-text search across compound/target/disease/identifiers, and a CSV export that excludes truth labels.
- Added a Recharts map of classical baseline p(ACTIVE) against the curated anchor, coloured by conformal state, with the table as the accessible fallback.
- Added a candidate table and selected-detail panel with ChEMBL/UniProt identifiers, phase, evidence count, novelty, search aliases, conformal set, deterministic route policy and the policy rationale.
- Added candidate-to-disease links via `/disease?q=<disease-id>`; the disease page now reads the `q` search parameter on the server and starts its search from it.
- Added pure formatting, filtering, policy and CSV helpers with five Vitest cases, actual candidate fixtures, and Storybook loaded/empty/refreshing states.
- Added a Vitest `@` alias to match the TypeScript path alias so tests can import shared router policy code.
- Verified `npm run typecheck`, `npm run lint`, `npm run test` (22 passed), `npm run build`, `npm run build-storybook`, and `200` responses for `/candidates` and `/disease?q=MONDO_0005090`.
- A headless-browser load of `/candidates` showed the map, table, selected detail and CONFIRM route policy; `/disease?q=MONDO_0005090` opened the schizophrenia slice.

**Found:** the current candidate artifact has all nine anchors at `STRONG`, so the tier selector has only one real option but stays future-proof. The map is intentionally paired with the table because nine overlapping labels would reduce readability and the tooltip is not keyboard-accessible on its own.

**Changed vs plan:** none. Candidates is the third M3 page; router, models, scoring and About remain placeholders. Streamlit remains untouched, and no commit or push was made.

**Decisions:** none new; `D-026` still governs the rebuild. No pair labelling, truth ranking, causal, clinical, original-checkpoint-parity or adaptive-retrieval benefit claim was added. The Week 11 annotation sheets remain PENDING.

**Open / next:** router matrix and simulator. Owner visual review of `/candidates`, `/disease?q=...` and the Storybook `Pages/Candidate triage` stories is still needed; the agent has no screenshot capability.

**For the owner to understand:** the candidate page compares two different signals: a classical model probability and a curated disease anchor. Neither is a truth label. The conformal state says how confident the model is, and the router turns that state plus the anchor tier into a fixed evidence-search policy. The page is for triage and human review, not for deciding that a drug interacts with a protein.

---

## 2026-12-04 - Frontend rebuild M3: Disease explorer wired to the local API

**Where:** Windows 11 workstation `E:\Project\Trust_DTI`; base commit `378d423` (all changes still uncommitted) - **Stage / project week:** Week 12 / frontend rebuild M3, page 2 of 7

**Done:**
- Replaced the `/disease` placeholder with live disease search and detail from `/api/diseases` and `/api/diseases/{disease_id}`.
- Added a searchable result list, example searches, selectable disease rows, bounded protein/compound controls, four curated metrics, an association table, a protein profile, notes, legend and a layered Cytoscape graph.
- Kept provenance explicit: disease-to-protein edges are curated associations; protein-to-compound edges are measured Network 1 assay labels. The graph and both tables use the same bounded slice, and the tables are the accessible fallback.
- Added pure disease formatting and graph builders, four Vitest cases, actual `EFO_0022984` fixtures and `Pages/Disease explorer` loaded/no-curated-protein stories.
- Fixed the generated-type gap where `compounds` is optional by deriving the compound type from `DiseaseDetailData` and coalescing optional arrays; removed the unused icon and memoized the graph so local tab/profile state does not rebuild the Cytoscape instance.
- Corrected the protein-profile copy so `compound_count` is described as the total measured compounds for that protein, not the current bounded graph slice.
- Verified `npm run typecheck`, `npm run lint`, `npm run test` (17 passed), `npm run build`, `npm run build-storybook`, a production `/disease` response (`200`) and a headless-browser load showing the disease, metrics, graph and notes with no graph fallback.
- Full Python suite: `160 passed, 1 deselected` (including 16 API tests). Live API detail returned 5 curated proteins and 15 bounded compound rows for `proteins=6&compounds=3`.

**Found:** the disease detail can legitimately return fewer proteins than requested because a disease may have fewer curated proteins. The graph is a bounded neighbourhood under the selected controls, not the complete Network 1/Network 2 graph. `compound_count` reports all measured compounds for the protein, while `compounds` reports only the requested slice. The 0.5 ACTIVE fraction threshold used for the display edge label matches the existing Streamlit chart convention.

**Changed vs plan:** none. Disease is the second M3 page; candidates, router, models, scoring and About remain placeholders. Streamlit remains untouched, and no commit or push was made.

**Decisions:** none new; `D-026` still governs the rebuild. No causal, clinical, original-checkpoint-parity or adaptive-retrieval benefit claim was added. The Week 11 annotation sheets remain PENDING.

**Open / next:** candidates table/map and candidate-to-disease links. Owner visual review of `/disease` and the Storybook `Pages/Disease explorer` stories is still needed; the agent has no browser screenshot capability.

**For the owner to understand:** the disease page now reads the same local disease and measured-edge tables as Streamlit. It deliberately draws two different relationships: a curated disease-to-protein link and a measured protein-to-compound label. A compound marked INACTIVE is an observed assay result, not evidence against a disease and not a literature claim.

---

## 2026-12-04 - Frontend rebuild M3: Overview wired to the local API

**Where:** Windows 11 workstation `E:\Project\Trust_DTI`; base commit `378d423` (all changes still uncommitted) - **Stage / project week:** Week 12 / frontend rebuild M3, page 1 of 7

**Done:**
- Replaced the Overview wireframe with live data from `/api/overview` and `/api/health`.
- Added five provenance-labelled release metrics, a grouped ROC-AUC chart for the four recorded Week 12 splits, an accessible split table, artifact presence/row counts, the retrieval-pilot summary and the API notices.
- Kept the chart and table explicitly separate from measured evidence: both ROC-AUC series are labelled as model outputs, and the page says the Week 11 annotation sheet remains PENDING.
- Added reduced-motion-aware chart animation, a Storybook loaded state and artifact-error state, reusable overview fixtures, and pure formatting helpers with unit tests.
- Corrected the overview notice so it says live Fusion V1 *scoring* uses a local reproduction, while the displayed split metrics are the recorded Week 12 execution evidence. This avoids implying the recorded 0.7084 temporal result is the local reproduction.
- Verified `npm run typecheck`, `npm run lint`, `npm run test` (13 passed), `npm run build`, `npm run build-storybook`, `pytest -q` (160 passed, 1 deselected) and a production `/overview` route response (`200`).
- Confirmed the page loads through the local API shape; `/api/overview` returns recorded Week 12 metrics with no absolute paths or sealed/label data.

**Found:** the overview notices were generic enough to blur two different things: recorded Week 12 split metrics and the live local reproduction scorer. The notice now names the live scorer explicitly. Overview also shows the retrieval-pilot counts (9 candidates, 15 exposures, 8 candidate–publication pairs, 7 support / 0 contradict / 1 unknown) while keeping the separate Week 11 annotation sheet PENDING.

**Changed vs plan:** none. Overview is the first M3 page; the remaining six pages stay labelled placeholders. Streamlit remains untouched, and no commit or push was made.

**Decisions:** none new; `D-026` still governs the rebuild. No claim of adaptive-retrieval benefit, original Week 12 checkpoint parity, clinical validity or prospective validation was added.

**Open / next:** disease explorer, including search/detail data and the layered Cytoscape graph. Owner visual review of `/overview` and the Storybook `Pages/Overview` stories is still needed; the agent has no browser screenshot capability.

**For the owner to understand:** the first live page now reads the same local data the Streamlit app reads. The chart is a recorded Week 12 result, not the local Fusion reproduction used by the live scoring page; the notice language now makes that distinction explicit.

---

## 2026-12-04 - Frontend rebuild M2: typed client, router/model/fusion endpoints

**Where:** Windows 11 workstation `E:\Project\Trust_DTI`; base commit `378d423` (all changes still uncommitted) - **Stage / project week:** Week 12 / frontend rebuild M2

**Done:**
- Extended the local API with `/api/router/policy`, `/api/router/simulate`, `/api/models/evidence`, `/api/models/baseline/{split}`, `/api/fusion/status`, `/api/fusion/metrics/{split}`, `POST /api/fusion/score` and `POST /api/fusion/score-candidate`.
- Reused `src/network/router.py` for the seven-policy matrix and four strategy allocations; reused Week 12 evidence, baseline metrics and local Fusion V1 reproduction artifacts without exposing absolute paths.
- Added typed M2 response/request contracts and kept Fusion scoring fail-closed: missing artifacts or dependencies return explicit `503` errors, and scoring is labelled as local reproduction, not the missing Week 12 checkpoint.
- Generated `frontend/src/lib/api/schema.ts` with `openapi-typescript`; added the typed `frontend/src/lib/api/client.ts`, TanStack Query hooks in `frontend/src/lib/api/queries.ts`, a `QueryClientProvider`, and reusable loading/error states and an error boundary.
- Added `frontend/src/lib/api/client.test.ts`; frontend suite is now 9 passed (6 router, 3 client). Added Storybook coverage for the API loading and artifact-error states.
- Added seven API tests; `tests/test_api.py` is 16 passed; full fast suite is `160 passed, 1 deselected`.
- Live scoring smoke test through `POST /api/fusion/score-candidate` returned `200` for `f8d80715ce1b0b22` (TAUROLIDINE / HTR2B), confirming the local reproduction path works end to end.
- Verified `npm run typecheck`, `npm run lint`, `npm run test`, `npm run build` and `npm run build-storybook`.

**Found:** `route_prediction_set` takes `(conformal_set, anchor_tier)` and `allocate_intent_budget` takes `(strategy, conformal_set, anchor_tier, budget)`; the API was aligned to those exact signatures. Router simulation now accepts both `UNCERTAIN` and `ACTIVE|INACTIVE`, while matrix rows use the frontend label `UNCERTAIN`. Baseline metric output paths are removed before the response leaves the API. Candidate scoring resolves SMILES and protein sequence from existing local compound/sequence parquet files, so it fails honestly when those inputs are absent.

**Changed vs plan:** none. Pages remain labelled placeholders because M3 owns page wiring. No Streamlit, annotation, sealed-case or raw artifact was changed. No commit or push was made.

**Decisions:** none new; `D-026` still governs the rebuild. The API remains read-only and localhost-only.

**Open / next:** M3 page wiring in the planned order, starting with Overview; owner visual review of the new typed-client states and Storybook remains useful. Human annotation and matched-budget evaluation remain blocked on the two annotators.

**For the owner to understand:** the frontend can now call every local data endpoint with TypeScript-checked request and response types. The pages are still deliberately showing placeholders; the next stage replaces them one page at a time with real charts, tables and scoring results.

---

## 2026-12-04 - Frontend rebuild M1: typed local FastAPI foundation

**Where:** Windows 11 workstation `E:\Project\Trust_DTI`; base commit `378d423` (all changes still uncommitted) - **Stage / project week:** Week 12 / frontend rebuild M1

**Done:**
- Added `requirements-api.txt` and installed FastAPI `0.141.1`, Uvicorn `0.55.0` and Pydantic `2.14.4` into the project venv.
- Added `api/main.py` with a `/api` router, localhost CORS, request-ID/process-time middleware, typed success envelopes and typed error envelopes for HTTP, validation and unexpected errors.
- Added `api/schemas.py` with Pydantic contracts for health, overview metrics/splits/retrieval pilot, disease search/detail, associations, measured compounds and label-blind candidates.
- Added `api/services.py` reusing `src/ui/app_data.py`: `lru_cache` over the disease index, candidates and Week 12 evidence; filtered Parquet reads for disease associations and measured edges; explicit null handling; no absolute paths.
- Implemented `/api/health`, `/api/overview`, `/api/diseases`, `/api/diseases/{id}` and `/api/candidates` (with state/tier filters and comma-separated values).
- Added `tests/test_api.py`: 9 tests covering health, overview contract, disease search, bounded disease detail, typed 404, label-blind candidates, filters, validation errors and CORS.
- Added `scripts/dev/start_api.ps1` and `scripts/dev/start_web.ps1`; documented the API command and docs URL in `frontend/README.md` and `docs/plans/frontend_rebuild.md`.
- Full fast suite: `153 passed, 1 deselected`. Live API smoke checks on `127.0.0.1:8000` returned `200` for health, overview, disease search, disease detail and candidate filtering.

**Found:** the project venv already had newer Pydantic/Uvicorn than the system Python, so the API requirements were pinned to the existing venv versions to avoid unnecessary downgrades. FastAPI type-checking through Pydantic generics worked cleanly; explicit `None` conversion is required because pandas `NaN` is not valid JSON.

**Changed vs plan:** M1 is complete in one pass. The API is read-only and localhost-only. It does not run retrieval, open sealed cases or read blinded annotation sheets. The frontend is not wired yet; M2 adds the typed client and remaining router/model/fusion endpoints.

**Decisions:** none new beyond `D-026`; the API follows the existing data and provenance boundaries.

**Open / next:** M2 typed client and remaining endpoints, then M3 page wiring. Do not commit or push until explicitly asked.

**For the owner to understand:** the new app now has a real data service behind it, but the pages still show placeholders. You can open `http://127.0.0.1:8000/docs` to see the API. The next step makes the frontend read these typed responses.

---

## 2026-12-04 - Frontend rebuild M0: Next.js design foundation, Storybook, eight labelled routes

**Where:** Windows 11 workstation `E:\Project\Trust_DTI`; base commit `378d423` (all changes still uncommitted) - **Stage / project week:** Week 12 / frontend rebuild M0

**Done:**
- Scaffolded `frontend/` with Next.js `15.5.29`, React `19.1.0`, TypeScript, Tailwind CSS v4 and the App Router. Added Radix/shadcn-style primitives, `lucide-react`, `sonner`, Recharts, Cytoscape, TanStack Query/Table, `zod`, `cva`, `clsx` and `tailwind-merge`.
- Added the design foundation: palette, semantic provenance colours, type scale, spacing, radii, shadows and motion tokens in `frontend/src/app/globals.css`; exported token metadata and a single copy deck for navigation, page copy, boundaries, glossary and empty states.
- Built reusable UI primitives (button, badge, card, inputs, tabs, alert, skeleton, progress, separator, table, tooltip, dialog, sheet, select, page/section headers, metric card, empty state) and domain wireframe components for charts, tables, filters, provenance legends, evidence networks and stat strips.
- Added a responsive `AppShell` with sidebar, mobile sheet, breadcrumbs, release badges, palette link and one persistent scientific-boundaries dialog.
- Added eight routes: `/overview`, `/disease`, `/candidates`, `/router`, `/models`, `/scoring`, `/about`, `/design`; `/` redirects to `/overview`. Every page is a labelled wireframe with no live data wiring. The Models page deliberately shows `—` rather than hard-coded pilot metrics.
- Built the `/design` gallery covering palette, type, buttons, badges, cards, forms, tabs, alerts, skeletons, empty states, data placeholders, motion and accessibility notes.
- Built a deterministic router simulator from the seven-policy matrix in `src/network/router.py`; no search is executed. Extracted the matrix and intent weights into `frontend/src/lib/router-policy.ts`, refactored the simulator, and added six Vitest cases.
- Added Storybook 11 with foundations, primitive, wireframe and router stories. Removed deprecated `@storybook/nextjs` and migrated to `@storybook/nextjs-vite`; Storybook now builds without the framework deprecation warning.
- Updated `frontend/README.md`, added `docs/plans/frontend_rebuild.md`, recorded ADR `D-026`, and updated `docs/STATUS.md`.
- Verified: `npm run typecheck` pass; `npm run lint` pass; `npm run test` 6 passed; `npm run build` pass; `npm run build-storybook` pass; route health `/` 307 and all eight pages 200 on port 3100.

**Found:** C: had only about 2.86 GB free, and npm installs failed with `ENOSPC`. Moved the npm cache to `E:\npm-cache` and used `E:\tmp` for npm temporary files. The deprecated `@storybook/nextjs` package also pulled a large dependency tree; `@storybook/nextjs-vite` is smaller and current. A `.mts` Vitest config removes the Vite CommonJS loading warning.

**Changed vs plan:** none. M0 was delivered as the design foundation before API work, with data placeholders rather than mock numbers. No Streamlit, data, model or annotation artifact was changed.

**Decisions:** `D-026` locks the Next.js + FastAPI rebuild direction and keeps Streamlit as the fallback.

**Open / next:** owner visual review of `/design`, the seven page wireframes and Storybook; then M1 FastAPI foundation (`/api/health`, overview, diseases, candidates) and M2 typed client. Human annotation and matched-budget evaluation remain blocked on the two annotators. Do not commit or push until explicitly asked.

**For the owner to understand:** the new app is now a complete clickable design prototype, not a live dashboard. It shows the final navigation, visual language and page structure, and it deliberately avoids inventing chart values. Review the look and wording first; the next stage connects the existing Python data and model to these pages.

---

## 2026-12-04 - Dashboard cleanup: single boundary panel, less developer clutter

**Where:** Windows 11 workstation `E:\Project\Trust_DTI`; base commit `378d423` (all changes still uncommitted) - **Stage / project week:** Week 12 / local prototype

**Done:**
- Removed the sidebar `Root: …` path and the dataset-release caption from `streamlit_app.py`; moved the data release to the About page as provenance.
- De-duplicated the **Scientific boundaries** content: the sidebar panel is now the single persistent copy. Removed the main-area boundary strip, the unused `boundary_strip()` helper and its CSS, and the three repeated Overview boundary callouts.
- Overview: dropped the absolute `path` column from the local artifact-readiness table (Artifact / Status / Rows only) and replaced the duplicate boundary column with a link to About.
- Model evidence: replaced the raw `Repeat-seed runs: False. External validation: False.` caption with a readable one-run/no-external-validation sentence.
- Trimmed duplicate "not Fusion / label-blind" wording on the Candidates page and removed stray blank lines in the Router page.
- Added a regression test asserting `Root:` and `Repeat-seed runs: False` no longer render. Focused suite: 16 passed; full fast suite: `144 passed, 1 deselected`.
- Updated `docs/STATUS.md` and the final completion plan to reflect the sidebar-only boundary panel and 144 tests.

**Found:** the boundary text was rendered three times (sidebar, main strip, Overview callouts), and the artifact table exposed absolute disk paths. Both were developer-facing and redundant.

**Changed vs plan:** none; executed the agreed cleanup with the owner's chosen tradeoffs (sidebar-only boundary panel, hidden artifact paths, release line moved to About).

**Decisions:** none new; UI-only cleanup.

**Open / next:** owner visual review of the running app; commit/push only when asked. Human annotation and matched-budget evaluation remain blocked on the two annotators.

**For the owner to understand:** the app now keeps the scientific limits in one always-visible sidebar panel instead of repeating them on every page, and no longer shows local file paths or raw `False` flags.

---

## 2026-12-04 - Local Fusion V1 reproduction trained and wired into a live scoring page

**Where:** Windows 11 workstation `E:\Project\Trust_DTI`; base commit `378d423` (all changes still uncommitted) - **Stage / project week:** Week 12 / local prototype

**Done:**
- Confirmed the original Week 12 Fusion V1 checkpoint, scaler and calibration package is genuinely absent from this checkout. With owner approval, retrained a clearly labelled **local reproduction** rather than claiming parity.
- Added `src/model/train_fusion_v1_reproduction.py`: joins measured Network 1 edges to standardized parent SMILES and UniProt sequences, samples 32,000 row-capped pairs (5,000 train / 1,000 calibration / 2,000 test per split), caches frozen ChemBERTa-77M (384-d) and ESM-2 8M (320-d) embeddings, and trains one 704-d MLP head per split with class-weighted cross-entropy, temperature scaling and marginal + Mondrian split conformal calibration.
- Added `src/model/fusion_v1.py` for artifact status, lazy encoder/scorer loading, input validation and conformal prediction sets.
- Added `src/ui/pages/scoring.py` (Fusion V1 scoring) with candidate/custom input modes, split selector, metrics, probabilities, prediction sets and abstention. Updated navigation to seven pages, Overview cards, Model evidence, About, Candidates and the shared boundary text.
- Added `tests/test_fusion_v1.py`, updated `tests/test_streamlit_app.py`, added `requirements-fusion.txt`, and gitignored `models/fusion_v1_reproduction/` and `outputs/fusion_v1_reproduction/`.
- Full fast suite: `143 passed, 1 deselected`. `AppTest` rendered all seven pages without exceptions and a candidate scoring click completed successfully.
- Re-checked the independent annotation handoff with the read-only preflight: both 48-row sheets, the 20-row fallback subset and all 47 distinct works pass with no errors. Both sheets remain PENDING, so no annotation, adjudication or matched-budget result is claimed. Added the exact post-finalization evaluation command to `docs/stages/retrieval_router.md`.
- Added `docs/plans/final_completion_plan.md`: the current human-annotation, agreement, adjudication, matched-budget evaluation, report-update and owner-review checklist with exact paths, commands and acceptance criteria. Marked the older Week 11 plan as superseded and warned not to run `--phase prepare` against the hashed package.

**Reproduction metrics (test):** random ROC-AUC 0.8799 / AP 0.7770 / Mondrian coverage 92.4%; drug-cold 0.8732 / 0.8019 / 88.3%; target-cold 0.8385 / 0.6796 / 93.7%; temporal 0.6465 / Mondrian coverage 86.0%. The temporal ROC-AUC is below the recorded Week 12 value (0.7084); truncation at 128 compound tokens and different sampling are likely causes. This is evidence of a working reproduction, not equality with the missing original.

**Found:** the earlier dashboard boundary ("no live Fusion V1 scoring") became inaccurate once a local reproduction existed. All copy now says the original Week 12 package is unavailable and the reproduction's scores are separate. The candidate CSV's `conformal_state` still comes from the earlier candidate pipeline, not from this reproduction, and the UI labels it that way.

**Changed vs plan:** instead of leaving prediction as future work, the owner chose local retraining. No annotation artifact was opened, no raw data or model weights were committed, and no clinical or adaptive-retrieval claim was added.

**Decisions:** label the scorer as a local reproduction; keep its metrics separate from recorded Week 12 evidence; do not claim checkpoint parity without the original artifacts.

**Open / next:** owner review and commit/push when asked. Optional follow-up: repeat-seed variance, longer compound token limit, and a documented comparison against the recorded Week 12 metrics.

**For the owner to understand:** the new scoring page runs a model we trained here, not the lost Week 12 model. It can answer "what does this pair look like to our reproduction?" and show a calibrated set. It cannot verify the original report's exact numbers, and nothing here is a clinical result.

---

## 2026-12-02 - Streamlit UI/UX completed: retrieval router page, candidate map, cross-page links

**Where:** Windows 11 workstation `E:\Project\Trust_DTI`; base commit `378d423` (UI files still uncommitted) - **Stage / project week:** Week 12 / local prototype

**Done:**
- Added a sixth page, `src/ui/pages/router.py` (Retrieval router). It shows the locked seven-policy table, an interactive router playground (prediction set + anchor tier + budget -> policy, rationale, and intent slots for all four strategies), and the combined-strategy plan for the nine Week 10 candidates at the Week 11 budget of 5. Everything is computed by the unit-tested `src.network.router`; no search is run and no retrieved paper or evidence label is shown.
- Candidates page: added a candidate map (p(ACTIVE) vs anchor score, coloured by conformal state), a per-candidate retrieval-route panel, an "Open disease explorer" button that pre-fills the candidate's disease, and readable search terms.
- Overview: removed the duplicated page title (the hero now carries it) and added a fourth start card for the router.
- Theme: flow-strip styles and a responsive layout for narrow screens; removed an empty sidebar divider. Charts: `candidate_map_figure` and `intent_allocation_figure` in `src/ui/charts.py`.
- Tests: router page added to the page-render test; new tests for policy-matrix coverage, budget totals (including STOP behaviour per strategy) and the candidate -> disease navigation. Full fast suite: `137 passed, 1 deselected`. Headless-browser screenshots checked for Overview, Candidates and Router.

**Found:** a page module whose docstring comes after `from __future__` has it rendered as text by Streamlit magic. Docstrings now go first in page files. Under STOP, Fixed and Disease-only still spend budget because they ignore the prediction set; the page says so explicitly.

**Changed vs plan:** UI only. No data, model, retrieval or annotation artifact was regenerated or opened.

**Decisions:** none new; the router page only visualises existing locked policy (no DECISIONS.md entry needed).

**Open / next:** owner review of the full app; commit/push when the owner asks. Fusion V1 live scoring and the annotation gate are unchanged.

**For the owner to understand:** the new Router page is the clearest picture of the project's main idea: how sure the model is, plus how strong the disease link is, decides whether the agent looks for supporting or counter-evidence. The bars are search plans, not results.

---

## 2026-12-04 - Professional Streamlit UI/UX redesign implemented and previewed

**Where:** Windows 11 workstation `E:\Project\Trust_DTI`; base commit `378d423` - **Stage / project week:** Week 12 / local prototype

**Done:**
- Replaced the initial single-file prototype presentation with a disease-first clinical research dashboard: shared theme, brand mark, file-based navigation and six dedicated pages.
- Added `src/ui/theme.py`, `src/ui/components.py`, `src/ui/loaders.py`, `src/ui/charts.py` and page modules under `src/ui/pages/`.
- Added a layered interactive Plotly disease graph: measured compound links are visually distinct from curated protein-disease associations; predicted evidence is kept for the candidate page only.
- Added explicit page-level boundaries for the missing Fusion V1 artifacts, the sealed 48-pair/47-publication annotation package, and the absence of clinical claims.
- Added a persistent **Scientific boundaries** panel to the main area and sidebar so the Fusion, annotation and clinical limits are visible on every page.
- Updated `streamlit_app.py` to use `st.navigation`/`st.Page`; added `assets/trustdti_mark.svg` and `.streamlit/config.toml`.
- Added `plotly==7.2.0` to `requirements-app.txt` and added `tests/test_streamlit_app.py` for all six pages.
- Full fast suite: `137 passed, 1 deselected`. Streamlit `AppTest` reported zero exceptions on every page. Local server health at `http://127.0.0.1:8501/_stcore/health` returned `200 ok`.

**Found:** file-based `st.Page` scripts need their own `render()` call; without it, navigation renders blank pages. AppTest also caught mixed Arrow-incompatible table values, now normalised to strings.

**Changed vs plan:** the visual direction is now a clinical research dashboard with an interactive graph and explicit provenance chips rather than the earlier basic Streamlit layout. No data, annotation, retrieval or model artifacts were regenerated.

**Decisions:** keep the app read-only; show recorded Week 12 Fusion evidence only; do not open sealed annotations; do not add pair-level judgments; preview before committing or pushing.

**Open / next:** owner preview; then commit/push only if requested. Fusion V1 live scoring still needs the missing checkpoints, scalers and calibration artifacts. Human annotation/adjudication remains the gate for evaluation.

**For the owner to understand:** the app now has a consistent visual system and six pages: Overview, Disease explorer, Candidates, Retrieval router, Model evidence, and About. It is still an honest local viewer, not a live model service.

---

## 2026-12-02 · Local read-only Streamlit prototype built and running

**Where:** Windows 11 workstation `E:\Project\Trust_DTI`; base commit `378d423` · **Stage / project week:** Week 12 / local prototype

**Done:**
- Confirmed that no Streamlit app source, DuckDB/Cytoscape implementation, Fusion V1 checkpoints, scalers or calibration artifacts exist in the checkout, remotes or improvement zip.
- Built `streamlit_app.py` and `src/ui/app_data.py` as a read-only local prototype over existing Parquet/CSV/JSON artifacts. It provides disease search, a disease -> curated protein -> measured compound graph, protein/compound tables, the nine Week 10 label-blind candidates, and recorded classical-baseline metrics.
- Kept measured Network 1 edges separate from curated Open Targets disease associations and labelled the graph edges accordingly.
- Did not open the blinded 48-pair/47-publication annotation package and did not add any retrieval evidence labels.
- Did not invent Fusion V1 inference: the app states that checkpoints are absent and shows the Week 12 reported Fusion numbers as recorded evidence only.
- Added `requirements-app.txt` with `streamlit==1.68.0` and `networkx==3.7`, plus four tests in `tests/test_ui_app_data.py`.
- Reconfigured local Git remotes: `origin` is now the owner's `ACCHU04/TDI` over `ssh.github.com:443`; Abhishek's repository is retained only as the read-only reference remote `abhishek`. Local `main` tracks `origin/main` at `378d423`.
- Ran the local server at `http://127.0.0.1:8501`; `/_stcore/health` returned `200 ok`. Streamlit `AppTest` ran Overview, Disease explorer, Candidate explorer, Model evidence and About with zero exceptions.
- Full fast suite: `132 passed, 1 deselected`.

**Found:** the Week 12 status text describes a more capable DuckDB/Cytoscape app with pair-level Fusion V1 prediction, but that implementation is not recoverable from the current checkout. A smaller artifact-backed app can still demonstrate the disease -> protein -> measured-compound path honestly.

**Changed vs plan:** instead of restoring an unavailable app, built a minimal read-only explorer that uses only local data and does not claim model inference that cannot be reproduced.

**Decisions:** do not present the classical baseline as Fusion V1; do not open sealed annotation sheets; do not add pair-specific evidence labels; keep app server logs under ignored `outputs/streamlit/`.

**Open / next:** decide whether to commit and push the app; improve graph layout/labels; restore Fusion V1 checkpoints and calibration artifacts if pair-level scoring is required; keep the human annotation gate unchanged.

**For the owner to understand:** the app now gives a local visual route from a disease to curated proteins and measured compounds, plus the candidate and baseline tables. It is a real, runnable prototype, but it is deliberately narrower than the Week 12 report because the original app code and Fusion checkpoints are not present on this machine.

---

## 2026-12-02 · Week 11 independent annotation setup and agreement tooling

**Where:** Windows 11 workstation `E:\Project\Trust_DTI`; base commit `c226c81` · **Stage / project week:** Week 11 annotation gate

**Done:**
- Froze the Week 11 annotation protocol in `docs/stages/retrieval_router.md`, report section 9 and D-023: strict `UNKNOWN`, five evidence categories including `SAFETY`, full-text access field, no communication between annotators, parallel annotation allowed, deterministic 20-pair fallback subset, and `ADJUDICATED` / `SINGLE_ANNOTATOR` provenance.
- Added `scripts/week11/prepare_independent_annotations.py`: creates two identical blinded 48-pair/47-publication sheets, the pre-drawn 20-pair Abhishek subset (seed 42), an ID/hash file, and a setup manifest with sealed hashes for the private strategy key/manifest.
- Added `scripts/week11/compute_annotation_agreement.py`: explicit label lists for Cohen's kappa and confusion matrices, observed agreement, label distributions, full-text-access counts, null kappa when undefined, and a disagreements worksheet with blank adjudication fields.
- Added `scripts/week11/finalize_annotations.py`: validates complete labels, requires adjudication for every disagreement, merges full-text access conservatively (`NO` wins), and writes `retrieval_annotation_final.csv` with `label_provenance` and a finalization summary.
- Generated setup in `outputs/week11/retrieval_runs/20261202T064516Z/`: 48-pair/47-publication Abhishek and owner sheets, 20-pair fallback sheet, subset hash `3a6b7e55…`, and `annotation_setup_manifest.json`. All rows PENDING; strategy columns remain absent.
- Identified the only duplicate work: `PMID:37031222` and `DOI:10.1101/2022.06.03.22275600` are the published and medRxiv versions of the same taurolidine/HTR2B/schizophrenia study. The 48 pair rows therefore cover 47 publications; read the duplicate once and keep both rows in the sheets.
- Added evaluator-only work grouping in `scripts/week10/evaluate_retrieval.py`: the published/preprint pair is collapsed for work-level metrics, while record-level metrics and the annotation sheets stay unchanged. Added work-level counts, coverage, precision, evidence shares, recall and conflict checks.
- Added `scripts/week11/preflight_annotations.py`: read-only `handoff`, `final` and `adjudication` checks for hashes, pair/work counts, forbidden columns, blank/PENDING state, valid labels, provenance and complete adjudication. It never rewrites or regenerates an annotation sheet.
- Restored D-024 as the code-provenance entry for `chembl_drug_names.py`, `class_conditional_conformal.py`, `random_policy_arm.py`, `uncertainty_accuracy_table.py` and `test_improvements.py`, with matching file headers and an analysis-report note; renumbered the duplicate-work decision to D-025.
- Added `tests/test_annotation_agreement.py`, `tests/test_annotation_preflight.py` and evaluator work-group tests; full fast suite: 128 passed, 1 deselected.
- Pushed `main` to `ACCHU04/TDI` using a repo-scoped SSH deploy key over `ssh.github.com:443`; verified remote `refs/heads/main` at `e352237`. The HTTPS PAT route was rejected because it lacked `workflow` scope; no workflow file was removed.

**Found:** the existing blinded sheet hides strategy and intent, but independent copies, a pre-drawn fallback subset and explicit provenance were still missing. Full-text retrieval makes access checking mandatory; otherwise an inaccessible methods/table mention can be misread as `UNKNOWN` or a negative finding.

**Changed vs plan:** annotation protocol strengthened per owner direction: no discussion between annotators, pre-drawn 20-pair fallback, strict `UNKNOWN`, explicit `SAFETY`, explicit kappa labels, inaccessible full-text count, and `label_provenance`.

**Decisions:** D-023 independent annotation, strict UNKNOWN and provenance for Week 11; D-024 provenance for the contributed analysis and retrieval modules; D-025 collapse the published/preprint duplicate only in the evaluator.

**Open / next:** hand off both blinded sheets; freeze and hash the completed sheets; compute kappa on 20 or 48; adjudicate into the final sheet; then unblind and run the matched-budget evaluation. Backup push is complete via the SSH deploy key.

**For the owner to understand:** Abhishek is not labelling a different set of papers. He gets the same 48 blinded pair rows across 47 publications, or the pre-drawn 20 if time is short. Until both sheets are frozen, neither annotator should discuss a paper, a label or a general impression. Only after that do we measure agreement and resolve disagreements.

---

## 2026-12-02 · Week 11 retrieval fix: ChEMBL names, full-text gate, four-strategy run

**Where:** Windows 11 workstation `E:\Project\Trust_DTI`; base commit `c226c81` - **Stage / project week:** Week 11 retrieval completion

**Done:**
- Replaced the PubChem/InChIKey compound-name fallback with ChEMBL 37 identity (`pref_name` plus `molecule_synonyms`); filtered to `max_phase = 4`, capped search terms at 4 and added a per-state fill guard.
- Regenerated the 9-candidate set (3 per conformal state); all 9 ChEMBL EXACT, all approved, mean 3.11 terms. Post-filter survival: ACTIVE_ONLY 7, UNCERTAIN 58, INACTIVE_ONLY 28.
- Added OR-joined search terms, a hit `count()` method, `ReadTimeout` retry, and selectable search fields in the query builder, pipeline and demo runner.
- The 36-query `TITLE_ABS` diagnostic returned 0 MECHANISTIC, 0 COUNTER and 0 GENERAL hits; DISEASE_CONTEXT returned 430 hits across 7 candidates. The imatinib/ABL1 control returned 959 MECHANISTIC hits, and target aliases did not change the title/abstract zeros; a partial field probe found full-text co-mention instead.
- Recorded D-022: MECHANISTIC, COUNTER and GENERAL use unfielded full-text search; DISEASE_CONTEXT keeps `TITLE_ABS`.
- Reran the 36-query gate: MECHANISTIC 8/9 (145 hits), COUNTER 8/9 (133 hits), GENERAL 8/9 queries (136 hits; one transient HTTP 503), DISEASE_CONTEXT 7/9 (430 hits). Gate passed.
- Ran all four strategies into `outputs/week11/retrieval_runs/20261202T064516Z/`: 108 candidate-strategy-publication records, 0 failures, 48 candidate-publication pairs across 47 publications, all 9 candidates covered, maximum 5 records per candidate-strategy cell.
- Prepared a 48-row/47-publication blinded annotation worksheet; all rows PENDING. The private strategy manifest (108 rows) and four-code key remain in the local run directory.
- Fast suite: 110 passed, 1 deselected.

**Found:** ChEMBL name integration was necessary but not sufficient. The limiting factor was the search field: title/abstract returned zero co-mentions, while full text returned mechanistic and counter-intent candidates for 8 of 9 fixed pairs. These are unannotated search hits, not accepted evidence.

**Changed vs plan:** documented protocol revision D-022. No candidate or policy-weight change was made to inflate results; the initial `TITLE_ABS` diagnostic and probe log are retained locally.

**Decisions:** D-022 full-text field for mechanistic/counter/general retrieval. Keep UNKNOWN distinct from CONTRADICT; do not unblind the strategy key before annotation is frozen; candidate-set pooled counter-evidence recall is not exhaustive literature recall.

**Open / next:** human-annotate the 48 blinded pair rows across 47 publications (Gate 4); run the matched-budget evaluator after annotation is complete (Gate 5); update the interim report and checklist. The backup push was blocked at that time by the personal-access-token `workflow` scope and was later completed via the SSH deploy key.

**For the owner to understand:** the queries now find real mechanistic and counter-intent publications for most fixed pairs, but a hit only means that a paper mentions the drug, the target and words such as inhibit or resistant. A human must read the paper before it counts as SUPPORT or CONTRADICT.

---

## 2026-12-02 · Full Open Targets 26.09 Network 2 rebuild on new workstation

**Where:** Windows 11 workstation `E:\Project\Trust_DTI`; base commit `c226c81` · **Stage / project week:** reproducibility audit / Week 12
**Done:**
- Ran the full five-script Open Targets 26.09 Network 2 rebuild: target validation, bridge preparation, source-specific extraction, overall-direct extraction and joint validation.
- Target audit: `78,733` target-index rows; `2,312` input UniProt accessions; `2,303` with Ensembl mapping; `2,301` with an Open Targets target; `99.52%` target-found rate.
- High-confidence bridge: `2,295` targets; `17` accessions requiring review; `1` non-protein-coding target.
- Source-specific direct associations: `7,522,466` input rows filtered to `1,739,224` retained rows; `2,295` targets; `21,268` diseases; `0` duplicate keys.
- Overall-direct associations: `7,225,847` input rows filtered to `1,633,220` rows; `2,295` targets; `21,268` diseases; `100%` disease-name coverage; no unmatched disease metadata.
- Network 2 validation passed `17/17` critical checks with zero warnings. Network 2 tests passed `12/12`; full fast suite passed `94` with `1` deselected.
- Regenerated target index, target bridge and primary bridge were identical to the pre-rebuild copies after LF normalization. Recorded row counts, artifact sizes and SHA-256 fingerprints in `reports/week03_data_pipeline/REPRODUCIBILITY_2026-12-02.md`.
- Fixed two execution-safety issues exposed by the rebuild: close the PyArrow reader before the Windows atomic rename in the target validator; normalize null-like `aggregationValue` values and mark the curated field nullable in the overall-direct builder.

**Found:** the full Network 2 data path reproduces the expected target, bridge, direct and overall-direct checkpoint counts. Open Targets does not publish per-file checksums for these bulk files, so the scripts recorded per-shard SHA-256 values in their manifests/audits.
**Changed vs plan:** no scientific scope change; two code fixes were required for Windows and the 26.09 null sentinel.
**Decisions:** keep source-specific and overall-direct association products separate; treat Open Targets scores as prioritisation signals, not probabilities or causal proof.
**Open / next:** the separate backup repo `ACCHU04/TDI` is configured as remote `backup`; at that time the push was blocked until the GitHub credential had `workflow` scope, later resolved via the SSH deploy key. Week 10 candidates, retrieval outputs, Streamlit app, Fusion V1 artifacts and `cases/sealed.json` remain unavailable locally.
**For the owner to understand:** the Network 2 numbers were not copied from the old machine; they were regenerated from the Open Targets release and matched the expected checkpoint counts, with the target/bridge files exactly identical after line-ending normalization.

---

## 2026-12-02 · Independent ChEMBL 37 rebuild on new workstation

**Where:** Windows 11 workstation `E:\Project\Trust_DTI`; commit `c226c81` · **Stage / project week:** reproducibility audit / Week 12
**Done:**
- Downloaded ChEMBL 37 from the versioned EBI release URL; verified `5,764,252,857` bytes and SHA-256 `33c203740555f96067710cdfc1c3c55d890660e5908ec5cbf5817492c290d281`.
- Extracted the `30,480,314,368`-byte SQLite database; confirmed `ChEMBL_37` and `24,527,044` activities.
- Ran `chembl_extract`, `standardize_compounds`, `build_network1` and `validate_network1` in a fresh Python 3.12.6 environment on different hardware/OS.
- All checkpoints matched the committed outputs: 5,869 targets; 8,299,186 activity rows; 1,559,417 compounds in; 1,557,250 standardized OK; 1,905,586 Network 1 rows; 748,430 ACTIVE / 1,157,156 INACTIVE; 1,006,840 compounds; 2,312 proteins.
- Network 1 validation passed 13/13; fast suite passed 94 tests with 1 deselected and 0 skipped.
- Replaced the `latest` ChEMBL URL with the versioned release URL in `data/MANIFEST.md` and `reports/week03_data_pipeline/references.md`.
- Added `reports/week03_data_pipeline/REPRODUCIBILITY_2026-12-02.md` and updated the Week 3 form entries.

**Found:** regenerated tracked result files had no substantive content differences; Git showed only Windows line-ending metadata. The cross-machine run strengthens the earlier same-machine rerun claim.
**Changed vs plan:** none.
**Decisions:** none.
**Open / next:** BindingDB, Network 2, Week 10 candidates, Streamlit app, Fusion V1 weights/calibration/conformal artifacts and `cases/sealed.json` remain unavailable/not rebuilt. Do not hash the sealed file until it exists.
**For the owner to understand:** the same ChEMBL source, checksum and pipeline reproduced every expected Network 1 number on a different machine. That is a stronger reproducibility result than rerunning on the original laptop.

---

## 2026-11-22 · Week 11 local Network 2 validation, candidate build and retrieval diagnostics

**Where:** Windows research workstation `C:\Users\91701\code\Trust_DTI`; documentation checkpoint captured to GitHub branch `docs/week11-actual-progress` · **Stage / project week:** Week 11 / final Network 2 + adaptive literature retrieval pilot

**Done:**
- Updated local `main` to merged repository commit `712f4a2`; backed up local Week 9 and Week 10 outputs outside the repository.
- Verified Python 3.12.6, pandas 3.0.6, PyArrow 25.0.1 and scikit-learn 1.9.1. Local pytest: 70 passed, 1 deselected.
- Reran the corrected Network 2 validator against the local bridge and both association Parquet tables. All 17 critical checks passed; warnings 0.
- Preserved the earlier failed audit and installed the passing rerun at the candidate builder's canonical audit path.
- Generated nine label-blind candidates (seed 42; 3 ACTIVE_ONLY, 3 INACTIVE_ONLY, 3 UNCERTAIN); the observed DTI label column was not used; all nine anchors were STRONG.
- Ran the first live four-policy Europe PMC retrieval with a five-document per-candidate cap. It returned 15 candidate–strategy–publication records across the four arms and recorded two 45-second ReadTimeout failures.
- Audited routing allocations (150 policy slots after intentional STOP allocations), record metadata, candidate coverage and returned intents. All 15 records were disease-context-only and remained UNANNOTATED.
- Performed PubChem/ChEMBL identity follow-up. Exact ChEMBL InChIKey matches were found for all nine candidates; queried ChEMBL preferred-name and synonym fields were empty.
- Tested 12 Europe PMC chemical-name/ChEMBL-ID queries across DRD2, PTH1R and IRAK4 with synonym expansion off/on. All 12 returned zero hits.
- Updated the Week 11 interim report, infographic, activity log, form entries, checklist, reproduction guide, aggregate evidence JSON and status snapshot.

**Found:**
- Network 2 local QA: 2,295 bridge rows; 1,739,224 source-specific rows; 1,633,220 overall-direct rows; 21,268 disease IDs; zero mapping mismatches, duplicate keys, missing source IDs or missing disease names; 100% disease-name coverage; all scores within [0, 1]; no non-empty overall `aggregationValue`; 17/17 critical checks true.
- Initial strategy counts: fixed 3; uncertainty-only 0; disease-only 8; combined 4. Candidate coverage: 3, 0, 3 and 2 respectively. The 15 strategy records represent eight distinct candidate–publication pairs across the arms.
- Two request failures were network read timeouts, not negative biological evidence.
- No retrieved record was mechanistic, counter-evidence or general-intent. Query quality remains the main blocker before annotation.

**Changed vs plan:** the live retrieval stage has been executed but is only partially complete because its coverage is low and returned evidence is restricted to disease context. The pilot remains at an interim 80% weighted project-management estimate (20% remains), with 5/10 points credited to candidate/live-retrieval execution, 0/10 to human annotation and 0/5 to final evaluation.

**Decisions:** preserve the initial retrieval JSONL, failures and metadata as the baseline. Do not change candidate selection or policy weights to inflate results. ChEMBL ID match verifies chemical identity, not a drug–target interaction. Zero query hits do not imply no literature or inactive biology. Keep UNKNOWN distinct from CONTRADICT and keep strategy key/manifest private until annotation is frozen.

**Open / next:** improve controlled query formulations; rerun the four arms into versioned outputs; prepare and manually complete blinded annotations; run the matched-budget evaluator; report measured metrics and denominators. Enter actual Week 11 development hours in the course form.

**For the owner to understand:** the Network 2 foundation and fixed candidate set are now supported by local evidence. The first retrieval run shows that API connectivity alone is not enough—the search terms must reliably find compound–target evidence before human review and policy comparison can answer the research question.

---

## 2026-11-18 · Week 11 final completion sprint established
**Where:** GitHub feature branch work/week11-final-completion · **Stage / project week:** Week 11 / final Network 2 + adaptive literature retrieval pilot

**Done:**
- Audited the merged Week 10 repository, local-data dependencies and outstanding empirical acceptance gates.
- Established a weighted baseline of 70% complete and 30% remaining across Network 2 validation, live candidate/retrieval execution, human annotation and matched-policy evaluation. The weighting is a transparent project-management estimate, not a scientific-performance metric.
- Added a Week 11 local execution runner that orchestrates pytest, corrected Network 2 validation, label-blind candidate generation, four matched-budget Europe PMC strategies, blinded annotation preparation and a separate evaluation gate.
- Added tests for candidate-audit guards, retrieval metadata, matched candidate pool, duplicate and over-budget retrieval records, annotation status and complete human evidence labels.
- Added Week 11 progress report, form entries, reproduction guide, final checklist, progress baseline JSON, SVG infographic and repository index updates.
- Kept raw Parquet, retrieved abstracts, candidate outputs, annotation worksheets and private strategy mappings local/ignored.

**Found:** the prior Week 10 extraction logs support 1,739,224 source-specific association rows and 1,633,220 overall-direct rows, both from 14 shards across 2,295 mapped targets. The corrected validator has not yet been rerun against the owner-local Parquet files. Candidate generation, live literature retrieval, manual annotation and measured policy comparison remain pending.

**Changed vs plan:** this sprint narrows the final deliverable to a small, reproducible nine-candidate pilot rather than adding new modelling scope. The broader fusion-model and formal-calibration research remains outside the immediate pilot completion gate.

**Decisions:** no fabricated scientific results. UNKNOWN remains separate from CONTRADICT; the strategy key stays private until blinded labels are frozen; pooled counter-evidence recall is limited to the retrieved candidate set.

**Open / next:** execute python scripts/week11/run_week11_pipeline.py --phase prepare on the Windows research workstation, complete the generated annotation worksheet, then run the evaluation phase and update final reports with observed counts/metrics.

**For the owner to understand:** code and CI establish that the workflow can be run; only the workstation's actual data validation, live retrieval and human evidence review can establish whether the pilot experiment was completed.

---

## 2026-11-15 · Week 10 pack merged and repository entry points reconciled
**Where:** GitHub repository `Itsabhirajurs/Trust_DTI`, branch `main` · **Stage / project week:** Week 10 / Network 2 and adaptive retrieval

**Done:**
- Confirmed PR #3 (`fix/network2-aggregation-null`) was merged into `main` as merge commit `efa115a`.
- Verified that `reports/week10/` contains the detailed Markdown report, scalable SVG infographic, form-ready entries, reproduction guide, source distribution, machine-readable extraction summary, references and local-artifact inventory.
- Verified Week 10 implementation and tests under `scripts/week10/`, with related router/retrieval modules and unit tests in `src/` and `tests/`.
- Verified the six Week 9 audit scripts are organized under `scripts/week09/`; the source-specific Network 2 extractor remains there for backward-compatible run instructions.
- Corrected the root README and Week 10 README/reproduction guide: current state points to merged `main`, PowerShell/Git Bash activation commands are distinguished, and uncommitted DOCX/PDF/PNG exports are no longer claimed to exist.
- Updated this status snapshot to distinguish merged CI success from owner-side data validation.

**Found:** main-branch GitHub Actions run `43714015650` on merge commit `efa115a` completed successfully. The detailed test output from the null-sentinel fix run reported 61 passed, 2 skipped and 1 deselected. This CI run does not execute against the owner's local Parquet files.

**Changed vs plan:** no scientific scope change. The report and infographic remain committed as Markdown and SVG source; optional DOCX/PDF/PNG exports are not stored in the repository.

**Decisions:** preserve the two Open Targets direct-association products separately. Do not claim retrieval benefit before live matched-budget runs and blinded human annotations.

**Open / next:** pull `main`; rerun the joint Network 2 validator on local Parquet files; only after it passes, build candidates, run the four Europe PMC arms, complete blinded annotation and evaluate the matched-budget results.

**For the owner to understand:** a green CI run verifies the code tests; it does not validate local research data or prove the literature-retrieval hypothesis.

---

## 2026-11-15 · Week 10 report pack and technical documentation
**Where:** GitHub feature branch `fix/network2-aggregation-null` · **Stage / project week:** Week 10 / Network 2 and adaptive retrieval

**Done:**
- Added the Week 10 detailed report, infographic, form entries, reproduction guide, references, extraction summary, datasource distribution and local-artifact inventory under `reports/week10/`.
- Added the Week 10 technical teaching note and indexed it in the stage catalogue.
- Updated the Network 2 teaching note with overall-direct results and the null-sentinel validation finding.
- Updated project status, README indexes, Week 10 plan and the Week 9 report README.

**Found:** the local execution logs record 1,739,224 source-specific rows and 1,633,220 overall-direct rows. Both cover 2,295 targets and 21,268 disease IDs. Disease metadata unmatched rows: zero. The local validator rerun and live literature experiment remain open.

**Changed vs plan:** no scientific scope change. Large Parquet files, shard downloads, abstracts and private annotation materials remain local.

**Decisions:** none. Source-specific and official overall-direct scores remain separate; both are prioritisation signals, not causal probabilities.

**Open / next:** rerun local Network 2 validation, build candidates, execute the four retrieval arms, complete blinded annotation and evaluate matched-budget outcomes.

**For the owner to understand:** a reproducible code path and passing unit tests do not equal a completed scientific experiment. Actual retrieved publications and human evidence-direction labels are still required.

---

## 2026-11-12 · Overall-direct Network 2 extraction completed; null-sentinel validation fix added
**Where:** Windows workstation + GitHub feature branch · **Stage / project week:** Network 2 / Week 10

**Done:**
- Ran `python scripts/week10/build_network2_overall_direct.py` against Open Targets 26.09. All 14 `association_overall_direct` Parquet shards completed.
- Built `data/processed/network2_overall_direct.parquet` and `outputs/week10/network2_overall_direct_audit.json`; disease metadata was joined from the Open Targets disease table.
- Ran `python scripts/week10/validate_network2.py` against the source-specific and overall-direct tables.
- Added a builder normalization for null-like aggregation values, validator support for serialized null sentinels, and regression tests for `None`, ` null `, blank and `<NULL>` values.

**Found (from the submitted terminal output):**
- 7,225,847 overall-direct input rows; 1,633,220 rows matched the 2,295-target bridge and were written.
- All 2,295 mapped targets and 21,268 disease IDs were represented; disease metadata unmatched rows: 0.
- The joint validation audit reported zero duplicate target–disease keys, zero mapping mismatches, zero missing disease names and all association scores within [0, 1].
- The only failed check was `overall_aggregation_value_empty`: every row contained the literal string `None`, not an actual association aggregation value. The small inspection script confirmed this representation across the table.

**Changed vs plan:** the first joint validation run did not pass because the extractor/validator had not accounted for this stringified null sentinel. The code now normalizes null-like values on rebuild and treats them as missing in validation; local rerun and pull-request CI remain pending.

**Decisions:** no change to the biological network or association-score interpretation. The overall-direct score remains a prioritisation score, not a probability or causal proof.

**Open / next:** re-run `python scripts/week10/validate_network2.py`; confirm all checks pass; then build the label-blind candidate set and run the small Europe PMC retrieval pilot.

**For the owner to understand:** `aggregationType=overall` identifies the aggregated direct-association record. Its `aggregationValue` is absent; the string `None` is just how the upstream data serialized that absence. It must not be treated as another datasource or a biological value.

---

## 2026-11-11 · Full 14-shard Network 2 source-specific extraction completed locally
**Where:** Windows workstation, `C:\\Users\\91701\\code\\Trust_DTI` · **Stage / project week:** Network 2 / Week 10

**Done:**
- Ran `python scripts/week09/build_network2_direct_associations.py` on branch `work/90-percent-prototype`.
- All 14 of 14 Open Targets 26.09 `association_by_datasource_direct` shards processed. The script reused the first two cached shards and downloaded/processed/cleaned the remaining 12.
- Wrote `data/processed/network2_direct_associations.parquet`, source counts, download manifest and extraction audit under `outputs/week09_network2/`.
- Downloaded and inspected the separate Open Targets disease metadata file (45,896 rows; 18 columns).

**Found (from the submitted terminal log):**
- 7,522,466 input rows; 1,739,224 rows matched and retained at datasource level.
- All 2,295 high-confidence bridge targets represented; 21,268 distinct disease IDs.
- 1,739,224 unique target–disease–source keys; zero duplicate key rows.
- Top sources: Europe PMC 752,854; IMPC 680,209; GWAS Credible Sets 165,102; Clinical Precedence 56,902; Cancer Gene Census 33,961.
- Disease metadata fields include IDs, codes, names, descriptions, database cross-references, ontology relations, synonyms, therapeutic areas and ontology metadata.

**Changed vs plan:** the complete extraction succeeded on the first full rerun after the explicit PyArrow close-before-cleanup change. The Windows file-lock blocker is resolved for this run.

**Still open:** build the separate `association_overall_direct` table; join disease labels to those edges; run the joint Network 2 validator; then build the fixed candidate set and run the four retrieval arms. The source-specific extraction alone is not yet a fully validated combined Network 2.

**For the owner to understand:** the same target–disease pair can appear once per supporting data source. Those records preserve provenance; they are not interchangeable scores and must not be averaged by hand.

## 2026-11-11 · 90% prototype implementation branch prepared
**Where:** GitHub feature branch `work/90-percent-prototype` · **Stage / project week:** Network 2, routing and literature retrieval

**Implemented on the feature branch (pending CI and local data execution):**
- A separate Open Targets 26.09 `association_overall_direct` builder, kept distinct from `association_by_datasource_direct`; disease labels are joined from the disease metadata dataset.
- Network 2 validation for UniProt↔Ensembl consistency, direct/source aggregation type, overall aggregation type, provenance, duplicate target–disease keys, disease-name coverage and score ranges.
- A deterministic seven-policy router. The uncertainty-only arm does not allocate disease-context queries; the disease-only arm does not depend on the conformal state.
- Europe PMC search client and retrieval runner with stable publication identifiers, query and timestamp provenance, API retries and explicit per-query failures. Every result begins UNANNOTATED.
- Four matched per-candidate retrieval policies: fixed, uncertainty-only, disease-only and combined.
- Human annotation worksheet and evaluator that retain UNKNOWN separately and clearly label the pooled counter-evidence recall denominator as within the retrieved candidate pool, not exhaustive literature recall.
- Unit tests for router policies, strategy isolation, article provenance, query failures, evaluator safeguards and Network 2 table validation.

**Research safeguards:** no LLM controls routing or assigns evidence direction; source-specific scores are not averaged into the official overall score; DTI observed labels are excluded from candidate selection; generated abstracts and annotations are ignored by Git.

**Pending gates:** pull-request CI, full local 14-shard datasource extraction, overall-direct extraction and disease join, joint Network 2 validation, small live Europe PMC run, human annotations and actual matched-policy metrics. This entry records code added, not validated end-to-end results.

## 2026-11-11 · Week 9 Network 2 mapping, baseline reconciliation and Parquet cleanup repair
**Where:** GitHub repository + GitHub Actions; local Windows extraction is the next owner action · **Stage / project week:** baseline evaluation and Network 2 build
**Done:**
- Reconciled the current repository with committed baseline JSON files. Four resource-capped split runs are present (random, drug-cold, target-cold, temporal), correcting the stale README/STATUS statements that baseline metrics were pending.
- Reviewed Week 9 Open Targets 26.09 work: 2,295 high-confidence UniProt-to-Ensembl/Open Targets target bridge rows from 2,312 Network 1 proteins; 17 unresolved accessions remain in a review queue.
- Reviewed the direct-association extraction failure: 248,834 target-matched datasource-level rows were processed from the first two shards, but a Windows file lock prevented temporary-shard deletion and the full output was not published.
- Added `src/network/parquet_io.py` to close a PyArrow Parquet reader before optional deletion, updated the extraction script to use it, and added two file-lifecycle regression tests.
- GitHub Actions on commit `36d4161` passed **19 passed, 2 skipped, 1 deselected**.
- Updated current status, project entry-point documentation and the Network 2 teaching note.
**Found:**
- Baseline ROC-AUC (row caps: 5k train / 1k calibration / 2k test): random 0.8103; drug-cold 0.7785; target-cold 0.8009; temporal 0.6117. The temporal gap and ECE deterioration are material limitations.
- Target mapping coverage: 2,301/2,312 (99.52%) have at least one Open Targets target; 2,295 have a unique supported bridge. The IG_V_gene record is flagged, not hidden.
**Changed vs plan:** the cleanup helper was split into its own module after CI showed that importing the downloader also required `requests`, which is not part of the fast CI dependency set. The test now verifies only the file lifecycle behavior.
**Decisions:** no new biological scoring/threshold decision yet. Overall-direct association availability and disease anchor thresholds remain to be checked.
**Commits:** `b7f1b91` initial cleanup helper/tests; `36d4161` isolated helper/test correction; both pushed to `main`.
**Open / next:** pull latest main on Windows, rerun all 14 association shards and inspect disease schema; then validate network, router, evidence retrieval, matched-budget comparison and demo.
**For the owner to understand:** an identifier bridge says which external target belongs to one of our proteins. It is not yet the disease network. The disease-association data must be filtered and validated separately, and a source-specific score must stay attached to its source.

---

## 2026-10-28 · Repository reorganization and reports consolidation
**Where:** Antigravity IDE (desktop) · **Stage / project week:** Repository hygiene & structure consolidation
**Done:**
- Consolidated all course submission packages (Weeks 2, 3, 4, 6, 7) directly into `reports/`.
- Moved root-level pilot output folder `TrustDTI_Week07_Pilot_Results/` into `reports/week07_embedding_pilot/pilot_results/`.
- Moved legacy planning document `CLAUDE_CODE_BRIEFING.md` into `docs/archive/` to keep the root directory clean and minimal.
- Created `reports/README.md` documenting the unified reports hierarchy (`stage0`, `week2`, `week02_*` through `week07_*`).
- Updated internal relative links in `README.md`, `docs/PROJECT_GUIDE.md`, `docs/STATUS.md`, `CLAUDE.md`, and report build scripts so no paths or links are broken.
**Found:** Zero files deleted; zero substantive content changed. Clean root containing only standard project configuration and entry points.
**Changed vs plan:** none; executed after owner confirmation on reorganization choices.
**Decisions:** none (structural cleanup).
**Open / next:** continue Stage 3 embedding scale-up planning and baseline model design.
**For the owner to understand:** All reports and experimental outputs now live in a single unified `reports/` directory, while `docs/` is reserved for documentation and teaching guides.

---

## 2026-10-28 · Week 8 sprint kickoff and classical DTI baseline scaffolding
**Where:** GitHub repository + GitHub Actions · **Stage / project week:** Stage 3/4 bridge; Week 8 core-pipeline sprint
**Done:**
- Read the project instructions, current status, recent log, guide, and decision policy before changing code. The sealed-case rule remains untouched.
- Added `docs/plans/week08_core_pipeline_sprint.md` with ordered work packages and measurable acceptance gates for the requested high-intensity sprint.
- Added `src/model/evaluate_dti_baseline.py`: resource-capped logistic regression over RDKit Morgan fingerprints plus `family_l1` one-hot features, using existing random, drug-cold, target-cold, or temporal split assignments; reports standard classification metrics, Brier/ECE diagnostics, and split-conformal-style set statistics.
- Added unit tests for deterministic stratified sampling, fingerprint output, split integrity guards, ECE, and prediction-set calculation. Added scikit-learn/scipy/joblib/threadpoolctl pins and a minimal cross-platform CI dependency file.
- Added the baseline explanation note and GitHub Actions test workflow.
**Found:** first CI attempt failed before tests because the full Windows-frozen dependency list tried compiling `pywinpty` on Linux. CI was changed to install `requirements-ci.txt`; run `40689615417` passed **17 tests**, with 2 data-dependent tests skipped and 1 slow test deselected.
**Changed vs plan:** the implementation is a conventional reference baseline, not the final ChemBERTa/ESM-2 fusion head. The runner has not yet been run against the user's local Network 1 data, so no predictive metrics are claimed.
**Decisions:** D-021 records the classical baseline as a provisional reference only.
**Commits:** baseline runner `ce8d2ed`; baseline tests `504e254`; passing CI setup `d7e0db4`; sprint plan `b20f182`. Additional dependency/workflow updates followed.
**Open / next:** sync the latest main branch to the local workstation; commit the seven previously validated Week 7 artifact files; run the random baseline locally; then proceed through the other split evaluations before Network 2 and the router.
**For the owner to understand:** an embedding vector is not a binding prediction. The baseline is a reference measurement; its output scores and diagnostics still need to be generated from the actual dataset before they can support a scientific claim.

---

## 2026-10-25 · Stage 3 smoke test: sequence retrieval and embeddings
**Where:** Windows working copy + Google Colab + GitHub · **Stage / project week:** preliminary Stage 3 pilot / course report Week 7
**Done:**
- Audited 2,312 unique Network 1 protein accessions; all mapped to human target metadata and passed the preliminary UniProt-format check.
- Retrieved 2,312 UniProt human protein sequences. The local summary showed zero unmatched accessions, all sequences passing the implemented amino-acid check, and all reported/actual lengths matching.
- Tested pretrained embedding generation on Google Colab / NVIDIA Tesla T4: 100 compound SMILES with ChemBERTa-77M-MLM (100 × 384) and 20 protein sequences with ESM-2 8M UR50D (20 × 320). No pilot inputs were truncated; all embedding values were finite.
- Verified local output shapes, identifier alignment, sequence alignment, and safe NumPy loading. Local tests: 9 passed, 1 deselected.
- Added the Week 7 progress documentation, form entries, references, infographic, reproduction notebook, and sequence retrieval scripts.
**Found:** Model load/inference times in the recorded pilot were 10.88 s / 1.39 s for ChemBERTa and 2.66 s / 0.54 s for ESM-2. These are small-sample pilot measurements, not full-dataset throughput estimates.
**Changed vs plan:** the laptop GPU environment was not established; the small pilot therefore ran on Colab. The result does not complete full-scale embedding generation.
**Decisions:** D-020 records the encoders/pooling as a provisional smoke-test configuration only.
**Commits:** see the Week 7 repository update.
**Open / next:** sync local NPZ and sample CSV artifacts into the repository; rerun the notebook after a clean runtime; then design and evaluate a labelled DTI baseline.
**For the owner to understand:** an embedding is a numerical representation, not a binding prediction. Passing shape and finite-value checks proves that the encoding pipeline ran, not that the vectors improve DTI accuracy.

---

# PROJECT LOG (the diary)

Newest entry at the **top**. One entry per working session. Facts only: what was done, what was found, what changed versus the plan, what is open. Never rewrite an old entry; if something turns out wrong, correct it in a new entry and say which one.

The older running log in `docs/archive/CLAUDE_CODE_BRIEFING.md` Part 8 stays as history. New entries go here.

### Entry template (copy to the top)
```
## YYYY-MM-DD · short title
**Where:** which tool/IDE · **Stage / project week:** …
**Done:** …
**Found:** … (numbers must come from a file or a query; name it)
**Changed vs plan:** …
**Decisions:** D-NNN … (or "none")
**Commits:** `abc1234` message …
**Open / next:** …
**For the owner to understand:** one or two lines of the key idea learned today
```

---

## 2026-10-04 · Week 2 scope locked; Network 1 (Stage 2) built
**Where:** Claude Code (desktop) · **Stage / project week:** Stage 2 / project Weeks 2–3
**Done:**
- Locked the Week 2 scope from evidence: `src/ingest/analyze_scope_week2.py` over all 8.3M rows → `reports/week2/`. Decisions D-011–D-019 in `DECISIONS.md` (endpoints, thresholds, inactive rule, compound identity, min-data, temporal cutoff, BindingDB, hygiene, splits).
- Standardised 1,559,417 compounds with RDKit (`src/network/standardize_compounds.py`): 1 unparseable, 50,339 salts/mixtures stripped, 478,250 distinct scaffolds.
- Built Network 1 (`src/network/build_network1.py` → `data/processed/network1_v1.parquet`): 1,905,586 labelled pairs (748,430 ACTIVE / 1,157,156 INACTIVE), 2,312 proteins, 1,006,840 compounds, 333,583 scaffold groups. Four splits (random, drug-cold, target-cold, temporal 2020) each with a calibration slice.
- **Leakage check PASSED** (all train/test/calib overlaps 0; temporal calib ≤2019, test ≥2020). Manifest: `reports/week2/network1_v1_manifest.json`.
- Prepared course report 4 (`docs/weekly_reports/week04_network1/`): PDF, 6 figures, form entries, references.
**Found:**
- Restricting labels to dose-response affinities (2.77M rows) nearly removes the PubChem distortion (median pChEMBL 6.85 → 6.91 without PubChem), so no per-family threshold correction was needed.
- Abundant real negatives (1.16M measured-inactive pairs, 762k from "not active" comments) → PU fallback not needed (D-013).
- 18,078 pairs have repeated measurements disagreeing by ≥1 log unit (flagged, not averaged away).
**Changed vs plan:** none in substance. Chose Kaggle over Colab for the Stage 3 GPU batch (more generous free quota, persistent datasets).
**Roadblocks (engineering):** first Network 1 build was OS-killed (OOM) — fixed by dropping the free-text column early, category dtypes, and vectorised joins instead of Python sets (2.3 GB → 1.6 GB). Also fixed a read-only-array shuffle and a non-serialisable NA manifest key.
**Decisions:** D-011 to D-019.
**Commits:** see this session's commit.
**Open / next:** owner sign-off on D-011–D-019; Stage 3 embeddings on Kaggle; classical baselines.
**For the owner to understand:** Network 1 is one clean row per drug–protein pair with a label and a leakage-safe split assignment. The labelling rule and the splits are what make every later result trustworthy.

## 2026-10-03 · Memory system for AI assistants; Stage 2 groundwork
**Where:** Claude Code (desktop) · **Stage / project week:** teaching Stage 2; calendar project Week 2
**Done:**
- Built the "resume from anywhere" system because the owner's IDE (Antigravity) sometimes loses conversation history: `AGENTS.md` (loaded automatically by Antigravity from the project root), `docs/STATUS.md`, this log, `docs/PROJECT_GUIDE.md`, `docs/stages/` teaching notes, copies of the two interactive pages in `docs/interactive/`, and a `README.md`.
- Explained Stage 1 (Data) and Stage 2 (Network 1) in detail; saved as `docs/stages/stage01_data.md` and `stage02_network1.md`.
- Ran a read-only probe of the real data to find what Network 1 construction must handle. Script `src/ingest/probe_stage2_issues.py`, output `reports/stage0/stage2_probe_output.txt`.
**Found:** (full numbers in the probe output)
- 28.0% of the 5,064,882 pairs have more than one record (max 1,934).
- Of 1,347,583 pairs with an exact potency, 22.9% have repeats; among those, 23.1% disagree by at least 1 log unit and 8.2% by at least 2.
- 53,559 InChIKey skeletons are shared by more than one ChEMBL compound ID (example: imatinib and a deuterated imatinib). If both land on different sides of a split, that is leakage.
- In a fixed 40,000-compound sample, 3.2% of SMILES are multi-component (salts or mixtures) and none failed to parse in RDKit. Sample-based, not full-universe.
**Changed vs plan:** none. Added open decision 6 (merge isotope/stereo variants) to `STATUS.md`.
**Decisions:** none recorded yet. Decision 6 is pending Week 2.
**Open / next:** Stage 3 explanation; owner review of Stage 0; teammate runs the pipeline; Week 2 decisions.
**For the owner to understand:** Network 1 is just a clean table with one row per drug–protein pair. The hard part is deciding, before splitting, which records describe "the same thing".

## 2026-09-28 → 2026-10-02 · Learning sessions (approximate dates)
**Where:** Claude Code (desktop) · **Stage / project week:** between project Weeks 1 and 2
**Done:**
- The owner asked to understand the whole project before continuing. Explained, in chat: the idea and research question, the two networks, the offline/online architecture, the router, the evidence categories, the 12-week roadmap, the data acquisition story, the three-state label and censoring rules, and a file-by-file walkthrough of every script and test in `src/ingest/` and `tests/`.
- Built and published two private interactive pages (claude.ai artifacts): **TrustDTI Explained** (concept and architecture, light theme) and **TrustDTI Pipeline** (all 13 stages with real numbers, dark theme). Sources now saved in `docs/interactive/`.
- Fixed an error found while verifying the Pipeline page: the "all other families" bar was wrong (should be 9 classes, 297,110 pairs, 521 proteins).
**Found:** nothing new in the data. Process lesson: the editor's file tool stores text literally, so JavaScript apostrophes were double-escaped; caught with a syntax check before publishing.
**Changed vs plan:** project Week 2 has not started; the owner is learning first (see `STATUS.md`).
**Commits:** none in this period.
**Open / next:** continue stage by stage (Stage 1 and 2 done, Stage 3 next).
**For the owner to understand:** the project's contribution is what happens after the prediction (calibrated confidence steering the evidence search), not the predictor itself.

## 2026-09-27 · Week 1 completed to the gate; weekly reports prepared
**Where:** Claude Code (desktop) · **Stage / project week:** Stage 1 (Data) / project Week 1, Days 1–5
**Done:**
- Resolved contradictions between the owner's documents (scope: kinome-only vs all human proteins → all; schedule: Briefing/Master Plan over the Working Protocol). Decisions D-001 to D-005.
- Moved the working repo out of OneDrive to `C:\Users\91701\code\Trust_DTI`; wrote a curated, pinned environment.
- Resumed the corrupt 265 MB ChEMBL download to the full 5,764,252,857 bytes; SHA-256 matched EBI's `checksums.txt`. Row count 24,527,044 matched the release notes. BindingDB 202609 MD5 matched.
- Wrote and ran `chembl_extract.py`, `bindingdb_extract.py`, `profile_chembl.py`, `profile_overlap.py`, `profile_source_confounding.py`, `families.py`, `relations.py`; 10 tests.
- Closed Day 1: imatinib check reproduced in the web client and in SQL (4,878 rows; 833 with pChEMBL; 1,335 censored, all without pChEMBL; example activity 884645, IC50 > 30,000 nM vs FLT3).
- Wrote the Stage 0 report and prepared the course Week 2 and Week 3 reports.
**Found:** (all in `docs/stage0_report.md` and `reports/stage0/`)
- 8,299,186 rows, 5,738 proteins, 1,559,417 compounds, 5,064,882 pairs; the busiest 10% of proteins hold 88% of pairs.
- ChEMBL and BindingDB copy each other: naive overlap 872,761 pairs vs 66,145 on independent records (~13×).
- PubChem screening data shifts median pChEMBL by more than 1 log unit in 5 families.
- `>>` and `<<` operators exist (70 rows); 40% of rows lack a year; ~1.04M pairs look measured-inactive.
**Changed vs plan:** EBI publishes SHA-256, not MD5. Kinetic and %-inhibition endpoints need an explicit policy. A count in the report was corrected from 7 to 5 families.
**Decisions:** D-001 to D-010.
**Commits:** `2430958` setup + decision log · `c7b1483` BindingDB extract + relation parser · `6918de8` imatinib notebook close-out · `c6fd155` verified ChEMBL, schema notes, manifest · `215d7ed` extraction/profiling scripts + tests · `9df4a36` Stage 0 report + decision/running logs · `8ee1855` weekly reports · `16fe9b5` count correction.
**Open / next:** owner review; teammate run; Week 2 decisions.
**For the owner to understand:** profile the data before deciding any threshold, so decisions rest on evidence. Verify downloads with the publisher's checksum, never by file size.

## 2026-09-22 · First ChEMBL download attempt (reconstructed from the Briefing log)
**Where:** earlier setup, outside this log system · **Stage / project week:** Week 1 Day 1
**Done:** direct FTP/HTTPS download failed repeatedly with `ConnectionRefusedError`; a `chembl_downloader` attempt left a 265 MB partial file. The ChEMBL web client was confirmed working (imatinib CHEMBL941, ABL1 CHEMBL1862).
**Found:** `pchembl_value__isnull=False` silently drops censored rows (see 2026-09-27).
**Open / next:** finish the download (done 2026-09-27).

## 2026-09-21 · Project skeleton
**Where:** GitHub · **Stage / project week:** Week 1 start
**Done:** folder structure committed (`84c2b23`). A local-only commit `c3fa1f0` (a Jupyter-only `pip freeze`) was never pushed and was deliberately not carried over (D-004).


## 2026-11-29 · Week 12 integration, evidence review and disease-first prototype

**Where:** local Windows research workstation; documentation branch `reports/week12-progress-update` · **Stage / project week:** Week 12 / V1 integration and progress reporting

**Done:**
- Integrated the V1 ChemBERTa + ESM-2 fusion inference package with four split-specific checkpoints and calibration/scaler artifacts.
- Ran the Fusion V1 predictor tests: 14 passed. A real-pair CPU parity smoke test reproduced the saved calibrated probability within the 0.005 tolerance (absolute difference approximately 0.00013); the conformal set matched.
- Ran the selected full TrustDTI regression suite: 99 passed, 1 deselected.
- Completed human review of eight unique candidate–publication pairs: seven SUPPORT, one UNKNOWN, zero CONTRADICT. All reviewed items were DISEASE_CONTEXT records.
- Consolidated the four-policy pilot results: fixed 3 exposures; uncertainty_only 0; disease_only 8; combined 4; 15 total strategy exposures and eight unique candidate–publication pairs. The observed precision values are descriptive only; no counter-evidence was retrieved and no adaptive-retrieval benefit is claimed.
- Built and locally demonstrated a disease-first Streamlit/Cytoscape prototype using DuckDB queries over five local Parquet datasets. Disease search, graph generation, protein/compound profiles and pair-level Fusion V1 prediction were demonstrated.
- Tested bilateral breast cancer (EFO_0022984): 5 protein nodes, 25 compound nodes, 22 measured ACTIVE and 3 measured INACTIVE links. Tested pheochromocytoma/paraganglioma syndrome 4 (MONDO_0007273): 15 protein nodes, 75 compound nodes, 50 measured ACTIVE and 25 measured INACTIVE links.
- Prepared the Week 12 progress report, form entries, activity log, execution evidence and infographic.

**Found:**
- Fusion V1 improved raw ROC-AUC over the selected Morgan + family baseline on all four row-capped pilot splits: random 0.8096→0.8663; drug-cold 0.7782→0.8698; target-cold 0.8002→0.8343; temporal 0.6108→0.7084.
- Temporal uncertainty remains a limitation: Fusion V1 empirical conformal coverage was 80.72% overall, with 95.19% ACTIVE and 67.98% INACTIVE classwise coverage.
- The evidence sample remains narrow and does not test counter-evidence retrieval: all eight reviewed unique pairs were disease-context records, with no CONTRADICT labels.
- The prototype is a view over local curated Parquet datasets; it does not yet ingest new API data or maintain a real-time graph.

**Changed vs plan:** the work shifted from model/algorithm construction to local inference integration, disease-first graph exploration and documentation. The central research question—whether uncertainty- and disease-guided retrieval improves evidence precision and counter-evidence recall—remains unresolved.

**Decisions:** preserve Network 1 measured labels, Network 2 curated associations and model-predicted edges as separate relationship types. Keep UNKNOWN distinct from CONTRADICT. Do not infer clinical utility, future conformal guarantees or adaptive retrieval benefit from the present pilot. LLM explanations and explainable-AI attribution remain future work.

**Open / next:** improve literature query coverage; retrieve and annotate a broader mechanistic/counter-evidence set; repeat matched-budget retrieval/evaluation; run multi-seed and ablation experiments; refine the graph UI and complete the end-to-end demonstration.

**For the owner to understand:** TrustDTI now connects the data, trained prediction model, disease association layer and a local interactive explorer. This is a meaningful engineering milestone, but the most important scientific question is not yet answered because the reviewed literature sample is small and contains no counter-evidence.
