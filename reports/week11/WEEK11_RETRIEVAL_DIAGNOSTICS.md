# Week 11 retrieval diagnostics — 22 November 2026

## Purpose

This note records why the first live Europe PMC run is being treated as an interim baseline rather than a completed evidence-retrieval experiment. It uses the local command outputs supplied from the Windows workstation.

## Headline finding (2 December 2026)

The Week 11 unblock was **not** better drug naming alone. After ChEMBL 37 names and approved-drug filtering, the pre-registered title/abstract diagnostic **still failed**: 0/9 `MECHANISTIC`, 0/9 `COUNTER` and 0/9 `GENERAL`. The change that produced usable retrieval was **D-022, switching those intents to unfielded full-text search**.

This is a substantive methodological change. A full-text hit means the compound may appear anywhere in the article, including methods, tables or a reference list. Relevance is therefore weaker than a title/abstract hit. Full-text retrieval buys recall at the cost of precision. A high `UNKNOWN` rate is expected and is a valid result, not an annotation mistake. `UNKNOWN` must never be forced into `SUPPORT` or `CONTRADICT`. The counts below are search coverage, not accepted evidence.

## 1. Initial four-policy run

| Strategy | Allocated slots | Returned candidate–strategy–publication records | Candidate coverage |
|---|---:|---:|---:|
| fixed | 45 | 3 | 3 |
| uncertainty_only | 30 | 0 | 0 |
| disease_only | 45 | 8 | 3 |
| combined | 30 | 4 | 2 |
| **Total** | **150** | **15** | — |

The raw maximum from 9 candidates × 4 strategies × 5 documents is 180. The router allocated 150 because INACTIVE_ONLY candidates receive zero slots under uncertainty_only and combined. This is intended STOP behaviour; it must not be counted as an API failure.

All 15 returned records carried DISEASE_CONTEXT as their returned intent. None were returned for MECHANISTIC, COUNTER or GENERAL. There were eight distinct candidate–publication pairs across the four policy arms; the 15 records are policy exposures and can include the same candidate/publication in multiple strategies.

## 2. Publication metadata and annotation status

- Missing titles: 0
- Missing abstracts: 0
- Missing publication IDs: 0
- Records not marked UNANNOTATED: 0
- Human direction labels: none

The retrieval pipeline correctly kept the records unannotated. Query intent is not an evidence-direction label.

## 3. API failures

Two requests failed with ReadTimeout after the 45-second read timeout:

1. PTH1R candidate `f894b1679dbcb915`, combined policy, DISEASE_CONTEXT:
   `TITLE_ABS:("PTH1R" AND "metaphyseal chondrodysplasia, Jansen type")`
2. IRAK4 candidate `0830087a069c8cad`, uncertainty_only policy, COUNTER:
   `TITLE_ABS:("compound KZQFVVXWGJWYKK-JOCQHMNTSA-N" AND "IRAK4" AND (resistan* OR ineffective OR "no effect" OR "failed to inhibit" OR "does not bind" OR "lack of activity"))`

These are technical network failures. They are not biological evidence and must not be recoded as inactive, CONTRADICT or UNKNOWN annotations.

## 4. Compound identity follow-up

The candidate builder resolved 8 PubChem compound titles and left one candidate on a key-based fallback. A PubChem synonym lookup returned eight HTTP 200 responses and one HTTP 404. The corrected ChEMBL lookup then queried the nine ChEMBL molecule IDs and compared each returned standard InChIKey to the candidate InChIKey.

All 9/9 comparisons were exact matches. ChEMBL's returned preferred-name field was empty for all nine; the inspected molecule-synonym lists were also empty. The exact ChEMBL identifiers are preserved in the progress report. This verifies compound identity, not a drug's clinical status or interaction with the selected protein.

## 5. Europe PMC synonym probe

Three representatives were selected: DRD2, PTH1R and IRAK4. For each, the probe queried:
- chemical name + target gene, synonym=false
- chemical name + target gene, synonym=true
- ChEMBL molecule ID + target gene, synonym=false
- ChEMBL molecule ID + target gene, synonym=true

All 12 hit counts were zero.

### Interpretation

This result is specific to the tested TITLE_ABS query formulations. It does not prove that no publications exist. The current query terms may be too restrictive, particularly where long systematic chemical names are quoted exactly or the ChEMBL ID is not written in article titles/abstracts.

## 6. Next controlled experiment

1. Keep the nine-candidate table and initial JSONL/failure/metadata files frozen.
2. Test a small number of clearly documented query forms for the same representative candidates: validated alternate compound terms if found, target gene/protein names and carefully controlled broader combinations.
3. Record the exact query string, search parameters, hit count, returned identifiers and timestamps for every test.
4. Screen for false-positive disease-only articles; more hits are not automatically better.
5. Once query forms are defensible, rerun all four strategies on the same nine candidates with the same cap, writing to new versioned outputs.
6. Only then prepare the blind worksheet and perform human evidence review.

Do not silently increase the document budget, alter the candidate set or change the policy weights to make a strategy look stronger. A query improvement should be applied consistently and documented as a protocol revision.

## 7. 2 December 2026 — 36-query rerun after ChEMBL name integration

### Change under test

The compound-name resolver was replaced. PubChem titles and `compound <InChIKey>` fallbacks were removed; identity now comes from the local ChEMBL 37 database (`molecule_dictionary.pref_name`, `molecule_synonyms`, `max_phase`). Candidate selection keeps only literature-searchable compounds and filters to approved drugs (`max_phase = 4`) before per-state sampling. A guard stops the build if any conformal state cannot fill its three-candidate quota.

Regenerated candidate set: 9 candidates, 3 per conformal state, all 9 ChEMBL EXACT matches, all `max_phase = 4`, mean 3.11 search terms per candidate. Post-filter survival: ACTIVE_ONLY 7, UNCERTAIN 58, INACTIVE_ONLY 28.

### Method

- 9 candidates × 4 intents (`MECHANISTIC`, `COUNTER`, `GENERAL`, `DISEASE_CONTEXT`) = 36 Europe PMC `TITLE_ABS` queries.
- Each query recorded the exact string, total `hitCount`, up to three returned identifiers and a UTC timestamp.
- `ReadTimeout` is now retried by the client; the run completed with 0 query errors.
- Local artifact: `outputs/week11/retrieval_diagnostics/diagnostics_latest.json` (kept local/ignored; no abstracts stored).

### Result

| Intent | Queries | Total hits | Candidates with hits | Hit rate | Errors |
|---|---:|---:|---:|---:|---:|
| MECHANISTIC | 9 | 0 | 0 | 0.00 | 0 |
| COUNTER | 9 | 0 | 0 | 0.00 | 0 |
| GENERAL | 9 | 0 | 0 | 0.00 | 0 |
| DISEASE_CONTEXT | 9 | 430 | 7 | 0.78 | 0 |

| Drug | Gene | State | MECH | COUNTER | GENERAL | DISEASE |
|---|---|---|---:|---:|---:|---:|
| Taurolidine | HTR2B | ACTIVE_ONLY | 0 | 0 | 0 | 3 |
| Atorvastatin | NPY1R | ACTIVE_ONLY | 0 | 0 | 0 | 0 |
| Daunorubicin | OPRK1 | ACTIVE_ONLY | 0 | 0 | 0 | 16 |
| Ponatinib | ACVRL1 | INACTIVE_ONLY | 0 | 0 | 0 | 305 |
| Dexketoprofen | KCNH2 | INACTIVE_ONLY | 0 | 0 | 0 | 7 |
| Valganciclovir | AGTR1 | INACTIVE_ONLY | 0 | 0 | 0 | 9 |
| Aminosalicylic acid | HTR2A | UNCERTAIN | 0 | 0 | 0 | 85 |
| Alprazolam | ADRA1A | UNCERTAIN | 0 | 0 | 0 | 5 |
| Midazolam | MC3R | UNCERTAIN | 0 | 0 | 0 | 0 |

The pre-registered success gate (`MECHANISTIC > 0` and `COUNTER > 0`) **failed**. The four retrieval strategies were therefore not run and no records were annotated. This is a negative query-coverage result, not biological counter-evidence.

### Sanity checks

- Query builder control: the known pair imatinib/ABL1 returns 959 MECHANISTIC hits and 1,216 GENERAL hits. The builder and API call are working.
- Target-alias probe: substituting wider protein names (for example `neuropeptide Y receptor Y1`, `kappa opioid receptor`, `melanocortin 3 receptor`, `hERG`) still returned 0 `TITLE_ABS` hits.
- Full-text co-mention probe: removing the `TITLE_ABS` restriction returned 11 hits for atorvastatin/NPY1R and 22 for ponatinib/ACVRL1. The pairs appear somewhere in article full text, but not in titles or abstracts.

### Interpretation

ChEMBL name integration fixed the drug-name defect: every candidate now has real, literature-searchable names. It was necessary but not sufficient. Under the pre-registered title/abstract formulation, these predicted drug–target pairs have no co-mention. That is expected for novel predictions and does not prove the interaction is absent or inactive. The next controlled step is a documented protocol decision on whether to broaden the search field (for example full text or abstract-only) or to select candidate pairs that already have retrievable title/abstract literature. Until that decision is recorded, do not run the four strategies or relabel zero hits as evidence.

## 8. 2 December 2026 — Full-text protocol revision and four-strategy rerun

### Decision and implementation

Decision D-022 changed `MECHANISTIC`, `COUNTER` and `GENERAL` to unfielded full-text search. `DISEASE_CONTEXT` kept `TITLE_ABS`. The query builder, pipeline and demo now accept an explicit field; the diagnostic records the field used per query. The query intent still does not assign evidence direction.

### Rerun of the same 36-query gate

| Intent | Queries OK | Candidates with hits | Total hits | Max hits | Gate |
|---|---:|---:|---:|---:|---|
| MECHANISTIC | 9/9 | 8/9 | 145 | 70 | pass |
| COUNTER | 9/9 | 8/9 | 133 | 60 | pass |
| GENERAL | 8/9 | 7/9 | 136 | 72 | not part of gate |
| DISEASE_CONTEXT | 9/9 | 7/9 | 430 | 305 | - |

One `GENERAL` query for atorvastatin/NPY1R returned a transient HTTP 503 after client retries. The gate still passed because it uses only MECHANISTIC and COUNTER.

| Drug | Gene | State | MECH | COUNTER | GENERAL | DISEASE |
|---|---|---|---|---|---:|---:|
| Taurolidine | HTR2B | ACTIVE_ONLY | 1 | 1 | 1 | 3 |
| Atorvastatin | NPY1R | ACTIVE_ONLY | 11 | 11 | 503 error | 0 |
| Daunorubicin | OPRK1 | ACTIVE_ONLY | 7 | 7 | 7 | 16 |
| Ponatinib | ACVRL1 | INACTIVE_ONLY | 22 | 22 | 22 | 305 |
| Dexketoprofen | KCNH2 | INACTIVE_ONLY | 0 | 0 | 0 | 7 |
| Valganciclovir | AGTR1 | INACTIVE_ONLY | 70 | 60 | 72 | 9 |
| Aminosalicylic acid | HTR2A | UNCERTAIN | 4 | 3 | 4 | 85 |
| Alprazolam | ADRA1A | UNCERTAIN | 9 | 9 | 9 | 5 |
| Midazolam | MC3R | UNCERTAIN | 21 | 20 | 21 | 0 |

### Four-strategy run

- Versioned local output: `outputs/week11/retrieval_runs/20261202T064516Z/` (gitignored).
- Same 9 fixed candidates; matched cap 5 documents per candidate per strategy.
- 108 candidate-strategy-publication records; 0 retrieval failures; maximum 5 records for any candidate-strategy cell.
- Strategy records: fixed 26, uncertainty_only 22, disease_only 36, combined 24.
- Retrieval intents represented: MECHANISTIC 49, COUNTER 37, DISEASE_CONTEXT 34, GENERAL 3.
- All 9 candidates have at least one retrieved publication.
- 48 candidate-publication pairs across 47 distinct publications after cross-strategy deduplication.
- The duplicate work is `PMID:37031222` and `DOI:10.1101/2022.06.03.22275600`, the published article and medRxiv preprint of the same taurolidine/HTR2B/schizophrenia work. Read it once and apply the same assessment to both pair rows.
- The blinded worksheet has 48 rows across those 47 works, every row `PENDING`; it exposes neither strategy nor intent. The private strategy manifest (108 rows) and four-code key remain local and must not be shown to annotators before the sheet is frozen.

### Interpretation

The retrieval-coverage gate now passes: full-text search returns mechanistic and counter-intent candidates for 8 of 9 fixed pairs. This is not evidence that the adaptive policy is better, that the pairs are supported, or that counter-evidence exists. Full-text hits can be incidental co-mentions, and every retrieved publication is still `UNANNOTATED`. The next gate is human review of the 48 blinded pair rows across 47 publications, assigning `SUPPORT` / `CONTRADICT` / `UNKNOWN` and an evidence category from the article content. Do not unblind the strategy key before annotation is frozen, and do not describe candidate-set pooled counter-evidence recall as exhaustive literature recall.

## 9. Frozen annotation protocol (2 December 2026)

### Direction labels

- `SUPPORT`: the article provides defensible content supporting the stated compound–target/disease hypothesis.
- `CONTRADICT`: the article provides defensible content that directly weakens or challenges that hypothesis. Absence of a negative result is not `CONTRADICT`.
- `UNKNOWN`: after checking the title, abstract and full text via `source_url`, the article does not permit a defensible directional decision. Typical cases are a passing mention, a methods/table/reagent/reference-list appearance, discussion of the target or disease without testing the compound, or an inaccessible full text whose abstract is insufficient.

Query intent never determines the label. Every row needs a one-line rationale, including every `UNKNOWN`.

### Evidence categories

- `MECHANISTIC`: direct compound–target binding, inhibition, activation or target engagement.
- `DISEASE_CONTEXT`: target–disease association, genetics, pathway or expression evidence without direct compound–target testing.
- `COUNTER`: negative or failed assay, resistance, lack of effect or a directly contradictory compound–target finding.
- `SAFETY`: toxicity, adverse effects, off-target liability or terminated-trial evidence.
- `OTHER`: incidental, passing, methods/table/reference-list mention or otherwise unclassifiable content.

Category and direction are independent. An incidental mention can be `OTHER` + `UNKNOWN`.

### Full-text access

Because retrieval uses full text, annotators must check `source_url` when the abstract does not contain the relevant mention. Record `full_text_accessible` as `YES` or `NO` and add a short access note. Report the number of pairs whose full text was not accessible; do not fold that limitation silently into `UNKNOWN`.

### Annotation workload

The 48 pair rows represent 47 distinct publications. `PMID:37031222` and `DOI:10.1101/2022.06.03.22275600` are the published and preprint versions of one work; read it once and apply the same assessment to both rows, with a note on the duplicate. Report the workload as "48 pairs across 47 publications" and report evaluation metrics per record and per distinct work. The duplicate is collapsed only in the evaluator, never in the annotation sheets.

### Independent annotation

Two annotators label identical blinded copies. Neither may discuss any pair, label or general impression until both sheets are frozen; this includes offhand remarks. Parallel annotation is allowed. The sheets exclude strategy, intent, manifest and key. Before annotation starts, a deterministic random 20-pair subset is drawn (seed 42) and hashed. If the second annotator cannot complete all 48 pair rows (47 works), they label that pre-drawn 20; agreement is reported on the 20 only.

### Final adjudication and provenance

Both sheets and their hashes are frozen before either is opened by the other annotator. Agreement is computed with explicit label lists for direction and category, with a confusion matrix and observed agreement. Disagreements are adjudicated into one canonical sheet. The final file carries `label_provenance`:

- `ADJUDICATED`: both annotators labelled the pair and the final label was agreed or resolved.
- `SINGLE_ANNOTATOR`: only the owner labelled the pair (fallback subset case).

This lets later analysis split the gold standard by evidence quality. Do not unblind the strategy key until the final adjudicated sheet is frozen.

Setup for the 2 December run is in `outputs/week11/retrieval_runs/20261202T064516Z/`: `retrieval_annotation_abhishek.csv`, `retrieval_annotation_owner.csv`, `retrieval_annotation_abhishek_20.csv`, `annotation_kappa_subset_20_ids.csv`, and `annotation_setup_manifest.json`. The manifest records the subset hash and hashes of the private strategy key and manifest. Scripts and commands are documented in `docs/stages/retrieval_router.md`.
