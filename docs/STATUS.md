# STATUS: current TrustDTI project state

*Last updated: 2026-12-02. Detailed history is maintained in `PROJECT_LOG.md`.*

## One-line state

**TrustDTI has a validated measured DTI network, a curated protein–disease association network, a classical baseline, a row-capped ChemBERTa + ESM-2 Fusion V1 pilot, an integrated local fusion inference path, a small human-reviewed literature pilot, and a working disease-first local Streamlit graph prototype.** The retrieval pipeline now returns mechanistic and counter-intent candidates under a documented full-text revision, but the 48 blinded pair rows across 47 publications from the 2 December run are not yet human-annotated, so the main adaptive-retrieval hypothesis is still not established. The application operates on local curated Parquet data and is not a continuously updating knowledge graph.

## Current verified checkpoint — 2 December 2026

- Independent ChEMBL 37 rebuild on different hardware/OS and a fresh Python 3.12.6 environment matched all Network 1 checkpoints; validation 13/13; fast suite 94 passed, 1 deselected. See `reports/week03_data_pipeline/REPRODUCIBILITY_2026-12-02.md`.
- Full five-script Open Targets 26.09 Network 2 rebuild reproduced 78,733 target-index rows, a 2,295-target bridge, 1,739,224 source-specific rows, 1,633,220 overall-direct rows and 21,268 disease IDs; validation 17/17; Network 2 tests 12/12; regenerated bridge/target CSVs identical after LF normalization.
- Fusion V1: 14/14 predictor tests passed; real-pair CPU parity smoke test passed within the 0.005 tolerance (absolute probability difference approximately 0.00013).
- Selected full regression suite: 99 passed, 1 deselected.
- Retrieval revision (2 December): ChEMBL 37 compound names, approved-drug filter, OR-joined terms and full-text MECHANISTIC/COUNTER/GENERAL queries. The 36-query gate passed (MECHANISTIC 8/9, 145 hits; COUNTER 8/9, 133 hits); four strategies produced 108 records with 0 failures and 48 candidate-publication pairs across 47 publications; the 48-row/47-publication blinded worksheet is PENDING. Fast suite: 128 passed, 1 deselected.
- Annotation setup (2 December): two identical blinded 48-pair/47-publication copies, a pre-drawn deterministic 20-pair fallback subset (seed 42, SHA-256 `3a6b7e55…`), setup manifest and sealed strategy-file hashes generated. Agreement/finalization scripts enforce explicit label sets, strict UNKNOWN, full-text access notes and `label_provenance`.
- Preflight validator (2 December): `scripts/week11/preflight_annotations.py` passes the handoff package read-only (48/48/20 rows, 47 works, hashes intact) and fails closed on hash drift, leaked strategy columns, partial labels, invalid labels, missing provenance or incomplete adjudication.
- Human evidence review: 8 unique candidate–publication pairs; 7 SUPPORT, 1 UNKNOWN, 0 CONTRADICT; all reviewed records were DISEASE_CONTEXT.
- Four-policy pilot: 15 strategy exposures across fixed (3), uncertainty_only (0), disease_only (8) and combined (4); 8 unique candidate–publication pairs. These are exposures, not 15 independent publications.
- Disease-first prototype: five local datasets detected; disease search, three-layer graph, protein/compound profiles and pair-level Fusion V1 prediction demonstrated locally.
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
- Benchmark is row-capped and single-run. No repeat-seed confidence intervals or external validation. Conformal coverage is empirical; no distribution-free future guarantee is claimed.

## Evidence retrieval pilot

- Nine fixed label-blind candidates; maximum budget five documents per candidate per policy.
- 2 December 2026 coverage run: 108 candidate-strategy-publication records, 0 failures, 48 candidate-publication pairs across 47 publications, all 9 candidates covered; all records UNANNOTATED and the 48-row/47-publication worksheet PENDING. This is search coverage, not accepted evidence.
- 2 December annotation setup: independent Abhishek/owner 48-pair/47-publication copies, pre-drawn 20-pair fallback subset, `annotation_setup_manifest.json`, and hashes of the private strategy key/manifest are ready. The key stays sealed until the final adjudicated sheet is frozen.
- Evaluation will report metrics per retrieved record and per distinct work; `PMID:37031222` and `DOI:10.1101/2022.06.03.22275600` are collapsed only inside the evaluator. The annotation sheets remain unchanged.
- Initial pilot (22 November) human-reviewed accepted set: eight unique candidate-publication pairs (7 SUPPORT, 1 UNKNOWN, 0 CONTRADICT).
- Initial pilot: every reviewed item was disease-context evidence. No mechanistic or counter-evidence record was present.
- Initial pilot descriptive strategy precision: fixed 0.6667 (3 exposures); disease_only 0.875 (8); combined 0.75 (4); uncertainty_only returned zero records, so precision is undefined.
- These small, evidence-type-limited results do **not** establish that adaptive retrieval improves evidence precision or counter-evidence recall. UNKNOWN is not CONTRADICT; empty retrieval is not biological counter-evidence.

## Local prototype

The local Streamlit application uses DuckDB queries over curated Parquet files and a Cytoscape graph view. It demonstrates disease → protein → measured compound exploration, node profiles and on-demand pair prediction. Measured Network 1 edges are kept distinct from model-predicted overlays. The app is a local prototype, not a live API ingestion service or continuously updating graph database.

Demonstrated examples:
- Bilateral breast cancer (EFO_0022984): 5 protein nodes, 25 compound nodes, 22 measured ACTIVE links and 3 measured INACTIVE links.
- Pheochromocytoma/paraganglioma syndrome 4 (MONDO_0007273): 15 protein nodes, 75 compound nodes, 50 measured ACTIVE links and 25 measured INACTIVE links.

These are graph neighbourhood counts under the selected UI filters/limits, not the complete disease network.

## Next work

1. Hand off the two blinded sheets. Annotators must not discuss any pair or impression until both sheets are frozen; if Abhishek cannot do all 48 pair rows (47 works), use the pre-drawn 20-pair subset. Record full-text access and a rationale for every pair.
2. Freeze both sheets, compute Cohen's kappa on the 20 or 48, adjudicate disagreements into `retrieval_annotation_final.csv` with `label_provenance`, then run the matched-budget comparison with transparent denominators; report null or negative findings if that is what the data support.
3. Broaden and balance the human-reviewed evidence set, especially mechanistic and counter-evidence records.
4. Repeat fusion experiments with multiple seeds and evaluate modality ablations and temporal calibration.
5. Improve graph labels/layout and verify the complete disease → protein → compound → prediction → evidence journey.
6. Keep LLM synthesis, explainable-AI attribution and live network expansion as future work until implemented and evaluated.

## Repository backup

- `origin` remains `https://github.com/Itsabhirajurs/Trust_DTI`.
- `backup` is configured as `https://github.com/ACCHU04/TDI.git`; pushes use the repo-scoped SSH deploy key at `C:\Users\Acchutha KS\.ssh\trustdti_backup_ed25519` over `ssh.github.com:443`.
- `main` was pushed to `backup` on 2 December 2026; remote `refs/heads/main` was verified at `e352237`. The earlier HTTPS PAT was rejected because it lacked `workflow` scope; no workflow file was removed.
- No raw/interim/processed data or `.venv` is pushed.

## Research safeguards

- Keep measured DTI, predicted DTI and curated disease associations separate with provenance.
- Do not convert untested pairs, absent papers or technical failures into INACTIVE or CONTRADICT.
- Do not interpret Open Targets association scores as probabilities or causality.
- Do not claim prospective performance, clinical efficacy, adaptive retrieval benefit or guaranteed conformal coverage.
- Do not commit raw local Parquet datasets, local model checkpoints/caches, private annotation sheets or retrieval strategy keys.
- Weekly progress documentation is under `reports/week12/`.
