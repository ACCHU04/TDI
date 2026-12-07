# DECISIONS.md

Every methodological or structural choice, dated, with the reason and the evidence behind it.
This file becomes the methods section. Newest entries at the bottom. Never rewrite an old entry —
if a decision is reversed, add a new entry that supersedes it and say which one.

Format: `## D-NNN · YYYY-MM-DD · short title` → Decision / Why / Evidence / Status.

---

## D-001 · 2026-09-27 · DTI universe scope: all human single-protein targets (universal), not kinome-only

**Decision.** The compound–protein universe is all ChEMBL targets with `target_type = 'SINGLE PROTEIN'`
and `organism = 'Homo sapiens'`, with every result reported stratified by target family. This supersedes the Project Bible's framing (human kinome only, oncology case study, GNN as core drug encoder).
ChemBERTa remains the primary drug encoder; the molecular GNN is an optional ablation (Briefing Part 4).

**Why.** Deliberate team decision, explicitly confirmed by the project owner on 2026-09-27 (asked twice,
once with the trade-offs spelled out). It also matches the Submission document, the Master Plan and the Claude Code Briefing, which all describe a large all-protein network stratified by family.

**Trade-offs knowingly accepted.**
- *Given up:* the kinome's data density, structural homology across the universe, a cleaner target-cold evaluation (proteins in one family are more comparable), and oncology-rich literature for sealed cases.
- *Taken on:* ~3–5k proteins to embed with ESM-2 (vs ~500), more compounds, and sparse/noisy families that will need an explicit minimum-data rule in Week 2.
- *Mitigation:* family-stratified evaluation (Week 6) and family-conditioned calibration (Week 7) are already planned; sparse-family handling is an open Week 2 question (see `docs/stage0_report.md`).

**Status.** LOCKED as intent. Week 2's inclusion rules (min interactions per protein, confidence floor, endpoints) still decide *which* proteins survive inside this universe; that is not a change of scope.

## D-002 · 2026-09-27 · Authoritative schedule: Briefing / Master Plan (10 build + 2 buffer weeks)

**Decision.** `CLAUDE_CODE_BRIEFING.md` Part 5 and the Master Plan are the schedule of record.
The *12-Week Working Protocol* week mapping (router W10, experiment W11, write-up W12, no buffer) is superseded.
Week 1 started 2026-09-21.

**Why.** Protects Weeks 11–12 as a real buffer; the briefing was written specifically as the operating plan.

## D-003 · 2026-09-27 · Compute and LLM hosting

**Decision.** No local GPU (laptop: Intel i5-1145G7, 4 cores, 16 GB RAM, CPU-only torch). Heavy one-off jobs
(ESM-2 / ChemBERTa batch embedding, Week 4) run on Colab/Kaggle GPU or university HPC. The Week 9 LLM will be a
free, pinned open-weight instruction model hosted on Colab/HPC — exact model deferred to Week 9 and recorded then.
No paid LLM API.

**Why.** A local 7–8B model on this CPU runs at a few tokens/s — too slow for a fixed-vs-adaptive ablation
with many candidates. A pinned open-weight checkpoint is also more reproducible than a hosted API whose model changes.

## D-004 · 2026-09-27 · Working copy moved out of OneDrive

**Decision.** Working repo is `C:\Users\91701\code\Trust_DTI` (fresh clone). The OneDrive clone at
`Documents\Trust_DTI` is left untouched as a backup and is no longer worked in.

**Why.** The unpacked ChEMBL SQLite is ~25–30 GB; a synced folder risks partial-sync corruption of multi-GB files.
The OneDrive copy's unpushed commit `c3fa1f0` (a Jupyter-only `pip freeze` as `requirements.txt`) was deliberately
not carried over — it is superseded by a curated `requirements.in` + pinned `requirements.txt`.

## D-005 · 2026-09-27 · Source data releases

**Decision.** ChEMBL **37** (SQLite dump, prepared 2026-05-01 per release notes) and BindingDB **202609**
(`BindingDB_All_202609_tsv.zip`). Files, URLs, sizes and checksums are recorded in `data/MANIFEST.md`.
Versions are pinned as constants in `src/config.py`.

**Why.** Latest releases available on 2026-09-27. EBI publishes SHA-256 (not MD5) checksums; BindingDB publishes MD5.
Each file is verified against its publisher's own checksum.

## D-006 · 2026-09-27 · Target-family assignment method (Week 1 profiling)

**Decision.** Family = ChEMBL `protein_classification` walked from each component's class links up to level 1
(15 classes, e.g. Enzyme, Membrane receptor) and level 2 (e.g. Kinase, Family A GPCR). If a component's links
disagree at a level it is labelled `Multiple` (42 components at L1), never an arbitrary pick. A component with an L1 but no L2 node gets `"<L1> (no L2)"`. Code: `src/ingest/families.py`, unit-tested.

**Why.** Deterministic and auditable. Stratified reporting (Weeks 6–7) needs one family per protein without hiding ambiguity.

## D-007 · 2026-09-27 · Censored relation operators

**Decision.** Censored = `standard_relation ∈ {>, <, >=, <=, >>, <<}`. `~` (approximate) and NULL are not censored.
No pipeline step filters on `pchembl_value IS NOT NULL`. Enforced by `tests/test_chembl_extract_data.py`.

**Evidence.** ChEMBL 37 human single-protein data has 810,994 censored rows, **all** with null pChEMBL.
`>>` (69 rows) and `<<` (1) exist and were initially missed. For imatinib the pChEMBL filter keeps 833 of 4,878 rows.

## D-008 · 2026-09-27 · Overlap methodology for ChEMBL ↔ BindingDB

**Decision.** Overlap is keyed on (InChIKey, UniProt accession), never SMILES, and reported three ways. The decision-relevant figure is *independent vs independent*: ChEMBL minus src_id 37 (BindingDB patents) versus BindingDB minus rows curated from ChEMBL.

**Evidence.** Naive shared pairs 872,761 vs independent 66,145 (≈13× inflation). 52% of BindingDB human single-chain rows are ChEMBL-sourced.

**Status of the integration question itself:** *recommendation only* (ChEMBL-only for Network 1 v1; revisit BindingDB's ~353k recent patent pairs for the temporal split). Pending owner review at the W1 gate; not locked.

## D-009 · 2026-09-27 · Working rule: "inconclusive" is not "inactive"

**Decision.** In all Week 1 estimates, `activity_comment` values "inconclusive" (1.73M rows), "not determined", "nd" and "na" are **not** counted as measured-inactive. The final three-state label rules are a Week 2 decision; this entry only prevents the most damaging conflation (Briefing §3.3) from creeping in beforehand.

## D-010 · 2026-09-27 · Slow full-database test excluded by default

**Decision.** `pytest` runs fast unit and data tests by default (~2 s). The full 24.5M-row count check is marked `slow` (~1 h on the laptop) and runs with `pytest -m slow` before any data-release bump.

## D-011 · 2026-10-03 · Endpoints used for labelling (Week 2)

**Decision.** The ACTIVE/INACTIVE call is made only from **affinity dose-response** endpoints: IC50, Ki, Kd, EC50
(2.77M rows). qHTS endpoints (Potency, AC50; 2.90M rows) are used **only as inactive evidence** (a compound
screened at ≥10 µM with no activity), never to call ACTIVE. Kinetics (kon/koff, 1.37M) and single-point
%-inhibition (1.02M) are excluded from labelling.

**Why.** Dose-response affinities are the comparable, interpretable potencies. Restricting to them nearly
eliminates the PubChem confounding found in Week 1: median pChEMBL for dose-response exact values is 6.85 and
only moves to 6.91 when PubChem is excluded (vs. >1 log-unit shifts across all endpoints). qHTS "hits" are too noisy to call active but a high-concentration no-activity screen is legitimate negative evidence. Kinetics and %-inhibition are not affinities. Evidence: `reports/week2/A_endpoint_buckets.csv`, `week2_scope_summary.json`.

## D-012 · 2026-10-03 · Activity thresholds (Week 2)

**Decision.** From a pair's affinity dose-response measurements (exact `=`, nM), take the median pChEMBL.
- **ACTIVE** if median pChEMBL **≥ 6.5** (≈300 nM or stronger).
- **INACTIVE** if median pChEMBL **≤ 5.0** (≈10 µM or weaker), OR the pair has no exact value but has a censored `>`/`>=`/`>>` affinity ≥10 µM, or a "not active"-type comment, or a qHTS ≥10 µM no-activity screen.
- **GRAY** (median strictly between 5.0 and 6.5) is **excluded from training labels** but recorded with a flag.
- **UNTESTED** = everything else (not materialised).

**Why.** A 1.5-log gray buffer gives cleaner labels than a single cut, which matters for the Week 7 calibration honesty, and we are not data-starved: this yields 754,401 ACTIVE and 1,163,256 INACTIVE pairs (1.92M labelled).
Sensitivity: a ≥6.0 cut would give 937,896 ACTIVE with a smaller gray zone; recorded as the alternative.
Evidence: `reports/week2/C_threshold_grid.csv`.

## D-013 · 2026-10-03 · Negatives are abundant; PU fallback not needed

**Decision.** The positive-unlabelled fallback (Briefing Week 2 risk) is **not** invoked. We have 1,163,256 measured-inactive pairs: 762k from "not active" comments, 273k censored-only, 141k exact-weak, 80k qHTS-only.
"inconclusive"/"not determined"/"nd"/"na" remain UNTESTED (D-009 stands). Evidence: `week2_scope_summary.json`.

## D-014 · 2026-10-03 · Compound identity and stereo/isotope variants

**Decision.** A compound is identified by its **salt-stripped parent InChIKey** (largest organic fragment,
neutralised; RDKit). Stereoisomers and isotope variants (e.g. imatinib vs deuterated imatinib) are **not merged**
— the InChIKey distinguishes them. Structural-analog leakage is prevented instead by the drug-cold split grouping
on the **Bemis–Murcko scaffold**, which such variants share, so they cannot land on opposite sides.

**Why.** Merging would conflate molecules that can have genuinely different activity. Scaffold grouping is the
correct, standard mechanism for leakage control. Supersedes open decision 6 in `STATUS.md`.

## D-015 · 2026-10-03 · Minimum data per protein

**Decision.** The modelling universe keeps proteins with **≥10 labelled (ACTIVE or INACTIVE) pairs**: 2,313
proteins (2,008 with both classes), 1,912,923 labelled pairs. Sparser proteins are dropped.

**Why.** Near-free (loses ~2k pairs of 1.91M) while removing proteins too sparse to evaluate or to support a target-cold split. Evidence: `reports/week2/E_min_data_per_protein.csv`.

## D-016 · 2026-10-03 · Temporal split cutoff

**Decision.** Temporal split = train on pairs dated **before 2020**, test on **2020 onward** (by the minimum
doc_year of a pair's records): 860,525 train / 396,203 test (31.5% test). Pairs with no year (660,929) are
excluded from the temporal split only; they remain in the other three splits.

**Why.** A clean decade boundary leaving a healthy recent test set. Evidence: `reports/week2/F_temporal_cutoff.csv`.

## D-017 · 2026-10-03 · BindingDB: ChEMBL-only for Network 1 v1 (confirms D-008)

**Decision.** Network 1 v1 is built from **ChEMBL only**. BindingDB's independent patent pairs (~its newer records) are reconsidered for the temporal test in a later iteration, not now. This confirms the recommendation left pending in D-008.

## D-018 · 2026-10-03 · Measurement hygiene for aggregation

**Decision.** Keep confidence_score ≥ 8 (all in-scope rows are 8 or 9). When aggregating repeated measurements per pair, use the **median** pChEMBL and retain the spread (IQR) and count; flag pairs whose IQR ≥ 1 log unit.
Drop rows flagged `data_validity_comment` = "Potential transcription error" or "Potential author error" from the exact-value aggregation. Repeated-measurement disagreement is real: of pairs with >1 exact value, 23.1% differ by ≥1 log unit (`reports/stage0/stage2_probe_output.txt`).

## D-019 · 2026-10-03 · Four splits + calibration carve-out

**Decision.** Build four splits with fixed seed 42: **random** (stratified by label), **drug-cold** (hold out
whole Murcko scaffolds), **target-cold** (hold out whole proteins — the primary generalisation test),
**temporal** (D-016). For each split a **calibration slice** is carved from its training partition only, provably
disjoint from that split's test set (needed by Week 7 conformal prediction). A leakage check must pass for all four.

## D-020 · 2026-10-25 · Provisional encoder configuration for Stage 3 smoke test

**Decision.** For the Stage 3 pilot only, use `DeepChem/ChemBERTa-77M-MLM` for compound SMILES and `facebook/esm2_t6_8M_UR50D` for protein sequences, producing one vector per input by mean-pooling the model's last hidden states while excluding padding and special boundary tokens. Pilot size is 100 compounds and 20 proteins. This does **not** lock the final encoder checkpoint, pooling strategy, or full-dataset processing method.

**Why.** The purpose was to verify the end-to-end software path and output integrity on a modest Colab Tesla T4, before allocating resources to more than one million compounds. The chosen models are small enough for an initial smoke test and let us verify output dimensions, truncation, finite values, and input/output alignment.

**Evidence.** `docs/weekly_reports/week07_embedding_pilot/WEEK07_PROGRESS_REPORT.md` and the recorded model summaries from the pilot. Inference times (1.39 s and 0.54 s) are small-sample measurements only, not full-dataset throughput estimates.

**Status.** PROVISIONAL. Benchmark on leakage-aware validation and estimate compute/storage before deciding the final Stage 3 embedding approach.

## D-021 · 2026-10-28 · Provisional classical DTI baseline before the fusion model

**Decision.** Add a reproducible reference model using RDKit Morgan fingerprints (radius 2, 2,048 bits) for compounds, one-hot `family_l1` features for target family, and logistic regression with balanced class weights. The runner uses Network 1's existing random, drug-cold, target-cold, or temporal split column and the separate train/calibration/test partitions. Default row caps are 50,000 / 10,000 / 20,000; caps are saved with the metrics and must be reported.

**Why.** A simple baseline gives a measurable reference before the planned ChemBERTa/ESM-2 fusion head and catches evaluation-path problems while limiting local CPU and memory use.

**Evidence.** Code: `src/model/evaluate_dti_baseline.py`; unit tests: `tests/test_dti_baseline.py`; instructions: `docs/stages/baseline_before_fusion.md`. GitHub Actions validates the helper/test path, but actual local-data model metrics have not yet been generated.

**Status.** PROVISIONAL. This is not the final architecture. The protein feature is family-level only. The split-conformal-style diagnostic reports empirical coverage, not a formal guarantee, since exchangeability and distribution-shift assumptions have not been established.

## D-022 � 2026-12-02 � Full-text search field for mechanistic, counter and general retrieval

**Decision.** `MECHANISTIC`, `COUNTER` and `GENERAL` Europe PMC queries use unfielded full-text search. `DISEASE_CONTEXT` keeps the `TITLE_ABS` field. The query intent remains a search instruction, never an evidence label; retrieved records still start `UNANNOTATED`. This supersedes the `TITLE_ABS`-only field used in the initial Week 11 diagnostic. It does not change D-020 or D-021.

**Why.** After ChEMBL drug-name integration, the 36-query `TITLE_ABS` diagnostic returned 0 hits for all 9 candidates on `MECHANISTIC`, `COUNTER` and `GENERAL`, while `DISEASE_CONTEXT` returned 430 hits across 7 candidates. A field probe on the first four candidates showed the same zeros for `TITLE_ABS`, `ABSTRACT` and `TITLE`, but non-zero full-text hits: taurolidine 1/1/1, atorvastatin 11/11/11, daunorubicin 7/7/7, and ponatinib 22 for `MECHANISTIC`. The blocker was therefore the search field, not drug naming. Title/abstract-only retrieval is too restrictive for novel predicted drug�target pairs; full text recovers co-mention without asserting that the interaction is supported.

**Evidence.** Code: `src/retrieval/europe_pmc.py`, `src/retrieval/pipeline.py`, `scripts/week11/diagnose_retrieval_queries.py`. Results: `outputs/week11/retrieval_diagnostics/diagnostics_latest.json` (36-query `TITLE_ABS` run) and the partial field probe log (`field_probe.log`, 42/108 queries, four candidates). Interpretation: `reports/week11/WEEK11_RETRIEVAL_DIAGNOSTICS.md` section 7 and following.

**Status.** LOCKED for the Week 11 retrieval experiment. The 36-query gate must be rerun with the new field and reported before the four strategies run. If full-text also fails, do not loosen the query further without a new decision.

## D-023 - 2026-12-02 - Independent annotation, strict UNKNOWN and provenance for Week 11

**Decision.** Week 11 uses two independent annotators on identical blinded sheets, with no discussion of any pair, label or general impression until both sheets are frozen. A deterministic random 20-pair subset (seed 42) is drawn before annotation. If the second annotator cannot complete all 48 pair rows (47 works), they label that pre-drawn subset; Cohen's kappa is reported on the 20 and the remaining 28 are retained as `SINGLE_ANNOTATOR`. Every pair needs `full_text_accessible` (`YES`/`NO`) plus an access note, because retrieval now uses full text and a methods/table/reference-list mention can be incidental. Direction is `SUPPORT`, `CONTRADICT` or `UNKNOWN`; `UNKNOWN` is mandatory when the title, abstract and accessible full text do not permit a defensible directional decision. It is never forced into `SUPPORT` or `CONTRADICT`, and access failure is reported separately rather than silently treated as a negative finding. Evidence categories are `MECHANISTIC`, `DISEASE_CONTEXT`, `COUNTER`, `SAFETY` and `OTHER`. Every row needs a one-line rationale. Final adjudication records `label_provenance` as `ADJUDICATED` for pairs both annotators labelled and resolved, or `SINGLE_ANNOTATOR` otherwise. Kappa and confusion matrices use explicit label lists, and undefined kappa is reported as null with a note, not as zero.

**Why.** Full-text retrieval has lower precision than title/abstract retrieval, so the annotation must separate a real mechanistic/contradictory result from an incidental co-mention. Independent labels and a preserved provenance split let the evaluation report both the gold-standard strength and the full-text access limitation. Parallel annotation is allowed; pre-drawing the fallback subset prevents selection based on impressions.

**Evidence.** Code: `scripts/week11/prepare_independent_annotations.py`, `scripts/week11/compute_annotation_agreement.py`, `scripts/week11/finalize_annotations.py`, `scripts/week11/preflight_annotations.py`; tests: `tests/test_annotation_agreement.py`, `tests/test_annotation_preflight.py` and `tests/test_retrieval_evaluation.py` (128 tests pass); protocol: `docs/stages/retrieval_router.md` and `reports/week11/WEEK11_RETRIEVAL_DIAGNOSTICS.md` section 9; generated setup: `outputs/week11/retrieval_runs/20261202T064516Z/annotation_setup_manifest.json`.

**Status.** LOCKED for the Week 11 annotation. The strategy key remains sealed until the final adjudicated sheet is frozen.


## D-024 - 2026-12-02 - Provenance for contributed analysis and retrieval modules

**Decision.** Record the contribution boundary for the four modules supplied for this project and their tests, both here and in the module headers:

- `src/retrieval/chembl_drug_names.py` — initial implementation by Acchutha KS; ChEMBL 37 integration and retrieval changes added in this repository.
- `src/model/class_conditional_conformal.py` — initial implementation by Acchutha KS; integrated and tested here.
- `src/network/random_policy_arm.py` — initial implementation by Acchutha KS; integrated and tested here.
- `scripts/analysis/uncertainty_accuracy_table.py` — initial implementation by Acchutha KS; used to generate the analysis report.
- `tests/test_improvements.py` — initial tests supplied by Acchutha KS; integrated here.

The contributed state is committed as `3d71055` with author Acchutha KS. The ChEMBL module was extended beyond the initial implementation; those changes are covered by the Week 11 retrieval tests. This decision is the disclosure of record; it is not replaced by the commit message.

**Why.** A commit message is not visible in the report or viva. File headers and a decision-log entry make the contribution boundary auditable and prevent later edits from obscuring it.

**Evidence.** `DECISIONS.md`; module headers; `tests/test_improvements.py`; commit `3d71055`; `reports/analysis/uncertainty_vs_accuracy.md`.

**Status.** LOCKED. If any contributed file is materially rewritten, update this entry and the file header in the same change.

## D-025 - 2026-12-02 - Collapse the published/preprint duplicate only in the evaluator

**Decision.** The 48 annotation pair rows are frozen as-is and are not regrouped or regenerated. The evaluator maps `PMID:37031222` and `DOI:10.1101/2022.06.03.22275600` to one work id at evaluation time, reports record-level and work-level metrics side by side, and rejects conflicting direction labels within the same candidate/work. All other record IDs are their own work.

**Why.** The two records are the published article and medRxiv preprint of the same taurolidine/HTR2B/schizophrenia study. Collapsing them in the sheet would invalidate the hashes and force annotation to restart; keeping both rows preserves provenance but would double-count one work in work-level denominators.

**Evidence.** Code: `scripts/week10/evaluate_retrieval.py`; tests: `tests/test_retrieval_evaluation.py`; protocol: `docs/stages/retrieval_router.md` metrics section; report: `reports/week11/WEEK11_RETRIEVAL_DIAGNOSTICS.md` sections 8 and 9. Fast suite: 128 passed, 1 deselected.

**Status.** LOCKED for the Week 11 evaluation. Revisit only if a second duplicate work is confirmed.

## D-026 - 2026-12-04 - Rebuild the dashboard as Next.js + FastAPI, keep Streamlit as fallback

**Decision.** Build a new `frontend/` application with Next.js 15 App Router, React 19, TypeScript, Tailwind CSS v4, shadcn-style Radix primitives, TanStack Query/Table, Recharts and Cytoscape.js. Back it with a local FastAPI service that reuses `src/ui/app_data.py` and `src/model/fusion_v1.py`; do not duplicate data logic in TypeScript. Keep the existing Streamlit dashboard untouched as the working fallback until the new app reaches seven-page parity and passes accessibility, visual and content QA. Lock the UX to a refined clinical light theme, balanced motion, a first-visit tour plus glossary, Storybook-first component review, and keyboard-first core journeys. Start with a design-foundation milestone that uses labelled placeholders and no live data wiring.

**Why.** Streamlit constrains layout, responsive behaviour, component state and accessibility, which makes a reviewer-facing professional interface hard to sustain. A typed frontend/backend split gives testable components, a documented API contract and a cleaner path to a local demo while preserving the existing Python analysis, data access and scientific guardrails. Storybook and explicit provenance labels let the owner review look, feel and wording before data is connected.

**Evidence.** `frontend/` scaffold and design system; `frontend/src/app/globals.css`, `frontend/src/content/copy.ts`, `frontend/src/lib/design-tokens.ts`; UI primitives, `app-shell.tsx`, page wireframes, `src/lib/router-policy.ts` and its tests; `.storybook/main.ts` and preview; `frontend/README.md`; plan in `docs/plans/frontend_rebuild.md`. Verified: `npm run typecheck`, `npm run lint`, `npm run test` (6 passed), `npm run build`, `npm run build-storybook`; route health returned `/` 307 and all eight pages 200.

**Status.** LOCKED for the rebuild direction. Milestone 0 (design foundation) is complete. FastAPI, typed client and data wiring are next. Streamlit remains the operational fallback and must not be modified or removed during the transition.

## D-027 - 2026-12-05 - Train full-dataset Fusion V1 separately from the 5k pilot reproduction

**Decision.** Extend `src/model/train_fusion_v1_reproduction.py` with configurable partition caps (`--train-cap`, `--calib-cap`, `--test-cap`, where `0` selects full partitions), incremental embedding caching (`--seed-cache-dir`, `--reuse-pairs`), and low-memory GPU-gather training, and train a full-dataset Fusion V1 model into a separate gitignored directory (`models/fusion_v1_full/` and `outputs/fusion_v1_full/`). Keep `models/fusion_v1_reproduction/` untouched as the 5k/1k/2k pilot comparator, and expose both via `variant="reproduction" | "full"` in the local FastAPI service (`/api/fusion/*`) and the Next.js `/models` and `/scoring` views.

**Why.** The 5k/1k/2k pilot used 0.26% of Network 1 per training split and left full-partition generalization unmeasured. Training on all valid pairs tests the full Network 1 distribution while preserving the row-capped pilot separately so comparisons remain honest and transparent, including the temporal Mondrian coverage drop (70.02%) under pre-2020 vs. post-2020 distribution shift.

**Evidence.** Code: `src/model/train_fusion_v1_reproduction.py`, `src/model/fusion_v1.py`, `api/main.py`, `api/schemas.py`, `api/services.py`, `frontend/src/app/(app)/models/`, `frontend/src/app/(app)/scoring/`. Artifacts: `models/fusion_v1_full/manifest.json` (`1,006,838` valid compounds, `2,312` proteins, `6,962,443` split rows; 2 invalid-valence SMILES / 10 rows excluded). Test metrics: `random` acc 0.9397 / ROC-AUC 0.9851 / Mondrian 90.07%; `drugcold` acc 0.8847 / ROC-AUC 0.9617 / Mondrian 89.13%; `targetcold` acc 0.8325 / ROC-AUC 0.8920 / Mondrian 93.36%; `temporal` acc 0.7184 / ROC-AUC 0.8030 / Mondrian 70.02%.

**Status.** LOCKED. Both `reproduction` (5k pilot) and `full` (~1.9M) checkpoints remain labelled as local models, distinct from the missing original Week 12 checkpoint and without external validation.

## D-028 - 2026-12-06 - Retire Streamlit and make Next.js + FastAPI the sole dashboard

**Decision.** Remove the Streamlit application, page package, Streamlit-only tests, `.streamlit` configuration, logo asset and `requirements-app.txt`. Move the shared read-only data helpers from `src/ui/app_data.py` to `src/data_access.py`, update the FastAPI service and tests to import that neutral module, and make the Next.js frontend backed by FastAPI the only supported dashboard. This supersedes only the Streamlit-fallback clause of D-026; the rebuild direction and the historical record in D-026 remain unchanged.

**Why.** All seven research pages, the guided experience and the typed API client are live, and the owner has approved retiring the fallback. Keeping a second UI would maintain duplicate presentation code, an obsolete dependency set and two run paths with no scientific benefit. Relocating the data layer prevents the API from depending on a UI-named package after Streamlit is gone.

**Evidence.** `frontend/` has seven live pages and the guided experience; frontend `49` tests passed with `npm run typecheck`, `npm run lint`, `npm run build` and `npm run build-storybook` passing; the Python suite passed `157` tests with `1` deselected after removal (`165` before removal, including the eight retired Streamlit tests). Streamlit was reachable at `127.0.0.1:8501`; it is stopped and removed in this change. The API imports `src/data_access.py`; no data, model, annotation or retrieval artifact is changed. Ten dashboard screenshots are saved under `reports/week12/screenshots/`.

**Status.** LOCKED. Streamlit is retired. Next.js + FastAPI is the sole operational dashboard; remaining accessibility/visual QA is a frontend task, not a Streamlit fallback task.

## D-029 - 2026-12-06 - Separate the narrative website from the result-only prototype

**Decision.** Make the showcase the front door at `/` and keep `/showcase` as an alias. The working prototype is the five result views only: `/disease`, `/candidates`, `/router`, `/models` and `/scoring`. `/candidates` is the default entry. Remove Overview and About from the prototype navigation; `/overview` redirects to the website's `#overview` section and `/about` redirects to `#about`. Remove the global scientific-boundaries dialog and sidebar item from the app shell. Keep one footer disclaimer and a link to the website's About and scientific-boundaries sections. Keep result-specific caveats and page notes, renamed as "Evidence notes". Move the narrative About content, release context, and detailed scientific rules to the website. Drop the live API/artifact/model status page with About. This supersedes the seven-page-parity clause of D-026 and the current seven-live-page scope statement in D-028; the Streamlit retirement in D-028 remains in force.

**Why.** The showcase is the place for narrative, provenance and boundaries; the prototype should be an instrument for working results. Duplicating release metrics, About and global boundaries inside the app made the working surface read like a second report and added navigation that did not help a reviewer inspect a disease, candidate, route, model or score. A single footer guardrail plus the website keeps the scientific limits visible without turning every app header into a boundary control.

**Evidence.** `frontend/next.config.ts` (root showcase rewrite and `/showcase` alias); `frontend/src/components/app-shell.tsx` (five-item navigation, footer guardrail); `frontend/src/content/copy.ts` (result-view navigation and six-step tour); `frontend/src/app/(app)/overview/page.tsx` and `about/page.tsx` (website redirects); `frontend/public/showcase/index.html` and `styles.css` (About section, scientific rules, result-app preview and links). Verification: `npm run typecheck`, `npm run lint`, `npm run test` (49 passed, 10 files), `npm run build`; `/` returns the showcase, `/candidates` and the other four result views return `200`, `/overview` redirects to `/#overview`, and `/about` redirects to `/#about`.

**Status.** LOCKED. No data, model, annotation or retrieval artifact changed. The website owns the explanatory surface; the prototype owns the result views. The footer disclaimer and website link remain mandatory.

## D-030 - 2026-12-06 - Report the full-dataset Fusion V1 as primary and keep the pilot as provenance

**Decision.** Make `fusion-v1-full-20261204T184537Z` the default model on `/models` and `/scoring`. The full model's identity, random and temporal metrics, split cards and CSV export come first. The 5k/1k/2k reproduction and the recorded original research checkpoint remain visible under an explicitly labelled context section. The scoring page switches its metric cards, scorer call, provenance banner and amber model warning together with the selected variant; it must never mix full metrics with pilot scores or the reverse. `scoringModelAgreement` and its tests assert that the selected variant agrees with the displayed metrics and warning.

**Why.** The full model is trained on all valid Network 1 pairs and is the strongest locally evaluated model, so reporting a 0.26% pilot as the headline understated the work and invited a provenance mismatch between metrics and live scores. Keeping the pilot and original checkpoint in context preserves the honest comparison and the temporal ROC-AUC limitation (full 0.8030 vs pilot 0.6465 and recorded 0.7084).

**Evidence.** Full random split train/calib/test `1,333,906 / 285,834 / 285,836`; ROC-AUC `0.9850844521021458`; accuracy `0.9397451685581942`; average precision `0.9746007417445252`; balanced accuracy `0.9432240832790526`; Brier `0.04555318562212617`; Mondrian coverage `90.07157950712997%`; empty sets `19,201`. Full temporal accuracy `71.84%` and ROC-AUC `0.8030`. Code: `frontend/src/app/(app)/models/models-view.tsx`, `frontend/src/app/(app)/scoring/scoring-format.ts`, `frontend/src/app/(app)/scoring/scoring-content.tsx`, `frontend/src/app/(app)/scoring/scoring-view.tsx`, `api/services.py`; tests: `models-format.test.ts`, `scoring-format.test.ts`, `tests/test_api.py`; manifest: `models/fusion_v1_full/manifest.json`.

**Status.** LOCKED. The public report leads with the full-dataset local model. The 5k pilot and original research checkpoint are provenance, not the headline, and no external, clinical, prospective or adaptive-retrieval claim is made.

## D-031 - 2026-12-06 - Disclose AI-assisted dashboard code with file-header pointers

**Decision.** Disclose the AI-assisted implementation boundary for the Next.js + FastAPI dashboard and its QA tooling under this entry. The boundary covers `api/`, `frontend/`, `scripts/qa/check_public_text.py`, and dashboard tests added after `D-026`, except files whose existing `D-024` headers identify contributed human-authored modules. File headers point here from the four implementation entrypoints: `api/main.py`, `frontend/src/app/(app)/layout.tsx`, `frontend/src/lib/api/client.ts` and `scripts/qa/check_public_text.py`. The decision records the directory-level boundary so page modules do not repeat the notice in every file.

**Why.** The viva and report need an auditable distinction between the owner's scientific work, the contributed modules recorded in `D-024`, and the dashboard implementation produced with AI assistance. A commit message alone is not visible in the report or the code review; a decision entry plus entrypoint headers makes the boundary discoverable without claiming that AI generated the data, models, annotations or conclusions.

**Evidence.** `DECISIONS.md`; `D-024` contributed-module headers; `api/main.py`; `frontend/src/app/(app)/layout.tsx`; `frontend/src/lib/api/client.ts`; `scripts/qa/check_public_text.py`; dashboard commit `2175c8f`. No data, model, annotation or retrieval artifact is claimed as AI-generated.

**Status.** LOCKED. If the AI-assisted boundary materially changes, update this entry and the entrypoint headers in the same change. Human-authored scientific modules remain governed by `D-024`.

## D-032 - 2026-12-07 - Deploy the backend to Azure Container Apps with baked runtime data

**Decision.** Add an Azure Container Apps deployment path alongside the existing Hugging Face Spaces guide. Build `ghcr.io/acchu04/trustdti-api` in GitHub Actions from a clean staged context, bake the allowlisted ~513 MB runtime bundle and frozen ChemBERTa/ESM-2 caches into the image, publish the GHCR package publicly, and run it with external ingress on port `7860`, `2.0 vCPU / 4 GiB`, `min-replicas 0` and `max-replicas 1`. The Vercel frontend points at the Container Apps FQDN through `NEXT_PUBLIC_API_BASE_URL`, and the exact Vercel production origin is set in `TRUSTDTI_WEB_ORIGINS`. Azure needs no Hugging Face token at runtime; GitHub Actions uses a fresh read token only to stage the private dataset.

**Why.** The owner wants a public backend with controlled deployment and no local server. Baking the allowlisted runtime data removes the 513 MB per-replica download and the runtime HF secret, while the existing allowlist still excludes raw data, sealed cases, embeddings, multi-seed checkpoints and blinded Week 11 outputs. Scale-to-zero keeps idle cost at zero. The trade-off is explicit: at `2 vCPU / 4 GiB` the monthly free grant covers about 25 active hours, not 24/7, and cold starts can approach the 240-second ingress limit.

**Evidence.** `deploy/aca/Dockerfile`; `scripts/deploy/hf_bundle.py` `stage-image`; `.github/workflows/build-aca-image.yml`; `docs/DEPLOY_AZURE.md`; `frontend/.env.example`; `tests/test_hf_bundle.py`. Azure documents `180,000` vCPU-seconds and `360,000` GiB-seconds per subscription per month, which is `90,000` seconds at `2 vCPU / 4 GiB`. Azure documents a 240-second default ingress timeout and configurable startup/readiness/liveness probes. `/api/health` reads Parquet row counts, so the ACA startup probe targets `/` instead; readiness/liveness use TCP on `7860` so they do not keep a replica warm.

**Status.** LOCKED for the deployment design and LIVE as of 7 December 2026. The first image (`sha-09adfb5`), Azure app, CORS and Vercel project are deployed and smoke-tested. Cold start is measured; the cost budget guard remains open. No claim of free 24/7 operation is made.

**Deployment update (2026-12-07).** The Azure for Students policy allows only `uaenorth`, `indonesiacentral`, `indiasouthcentral`, `koreacentral` and `malaysiawest`, so the environment runs in `uaenorth`, not the originally planned `centralus`; the resource group stays in `centralus`. The environment is Express mode with `--logs-destination none`, which means container log streaming may be unavailable. Public GHCR pulls anonymously, so no registry secret was needed. Live URLs: `https://trustdti.vercel.app` and `https://trustdti-api.nicedune-ca0946fc.uaenorth.azurecontainerapps.io`. Vercel Authentication was disabled because the default protection would have made the `*.vercel.app` URL require a login. Readiness and liveness probes use TCP on `7860`; HTTP probes counted as requests and kept one replica warm, preventing scale-to-zero. After 10 idle minutes at `0` replicas, the first `/api/health` request took `16.475 s`; the next warm request took `372 ms`.

## D-033 - 2026-12-07 - Use a shared mechanical term-location index for blinded Week 11 annotation

**Decision.** Build one shared, mechanical term-location index from the blinded `retrieval_annotation_sheet.csv` and give the identical artifact to both annotators. The index searches drug names plus the Week 10 candidate search terms, and gene symbols plus UniProt gene names/synonyms, UniProt protein names and a small transparent manual alias list (for example `5-HT2B`, `hERG`, `KOR`). It reports only where terms occur: hit counts by section, matched terms, same-section co-occurrence sections, and a section-parse confidence label. It does not produce direction labels, evidence categories, rationales, verdicts or suggestions, and it does not read `retrieval_strategy_key.csv`, `retrieval_strategy_manifest.csv` or `retrieval_records.jsonl`. Add a local one-row-at-a-time annotation tool that highlights drug/gene terms, shows the mechanical locations, accepts labels by button/keyboard, writes to a new annotator-specific label file, and never edits the frozen owner/Abhishek sheets. Commit the index with SHA-256 hashes in its manifest.

**Why.** Both annotators need the same retrieval of where terms appear without sharing labels or anchoring each other. Gene-symbol-only search is unsafe for receptors with common aliases such as `5-HT2B`, `hERG` and `kappa opioid receptor`. Abstract-only records cannot support a full-text section verdict, so parse confidence must be explicit rather than hidden. The index is a location aid, not an annotation; keeping it label-free preserves the independence of the owner and Abhishek labels. The user-requested rows 12/16 same-work flag is retained in the index while the factual `record_id` values remain separate, because the inspected rows currently name different records.

**Evidence.** `scripts/week11/build_term_location_index.py`; `scripts/week11/annotate_week11.py`; `reports/week11/term_location_index.csv`; `reports/week11/term_location_index.json`; `reports/week11/term_location_index_manifest.json`; `reports/week11/term_location_index_methods_note.md`; `reports/week11/term_location_uniprot_aliases.json`. The index covers 48 rows: 32 with full-text JATS XML, 15 abstract-only and 1 sheet-title/abstract-only. Content hashes are recorded in the manifest. Targeted tests `tests/test_week11_pipeline.py`, `tests/test_annotation_agreement.py`, `tests/test_annotation_preflight.py` and `tests/test_retrieval_pipeline.py` pass `29` tests.

**Status.** LOCKED for annotation support. The index and tool do not settle any annotation; all 48 labels remain PENDING until the owner and Abhishek complete their independent sheets.
