# Deterministic retrieval router and literature evidence prototype

## Purpose

The router is an explicit policy layer between a Network 1 prediction and literature retrieval. It uses two inputs only:

1. The saved DTI prediction set: `ACTIVE`, `INACTIVE`, or `ACTIVE|INACTIVE`.
2. A curated Network 2 disease-anchor tier: `STRONG`, `MODERATE`, `WEAK`, or `NONE`.

No LLM chooses the policy. No article's truth is inferred from query wording.

## Seven policies

| Prediction set | Disease anchor | Policy | Retrieval priority |
|---|---|---|---|
| ACTIVE | STRONG | CONFIRM | Mechanistic evidence, then disease context |
| ACTIVE | MODERATE | CONTEXTUALISE | Disease linkage, mechanism secondary |
| ACTIVE | WEAK/NONE | INVESTIGATE | General background and target mechanism |
| ACTIVE+INACTIVE | STRONG | CHALLENGE | Counter-evidence and safety first |
| ACTIVE+INACTIVE | MODERATE | CHALLENGE_CONTEXT | Counter-evidence, then disease linkage |
| ACTIVE+INACTIVE | WEAK/NONE | LOW_PRIORITY | Small, low-priority search |
| INACTIVE | Any | STOP | No adaptive retrieval |

`UNKNOWN` is an evidence-direction label, not a prediction-set state. A missing result or missing annotation is never converted into `CONTRADICT`.

## Anchor score source

Use Open Targets 26.09 `association_overall_direct` as the overall target–disease score. This is kept separate from `association_by_datasource_direct`, whose source-specific scores remain provenance records. Open Targets' overall score aggregates evidence across data sources and is still a prioritisation/association score, not a causal probability. The prototype uses the 25th and 75th percentiles of observed overall-direct association scores to define weak/moderate/strong tiers. Those cutoffs are a transparent engineering convention, not biological truths; they must be frozen before policy evaluation.

## Literature retrieval

The first retrieval backend is the Europe PMC REST search API. Four query intents are generated:

- `MECHANISTIC`: drug + gene + interaction terms
- `COUNTER`: drug + gene + resistance/failure/no-effect terms
- `DISEASE_CONTEXT`: gene + disease
- `GENERAL`: drug + gene

Each result stores a stable source identifier, PMID/PMCID/DOI where available, title, abstract, publication metadata, source URL, exact query and retrieval timestamp. The initial direction is always `UNANNOTATED`; retrieval intent is not biological evidence direction.

## Comparison design

The same fixed candidate table is evaluated under:

- `fixed`
- `uncertainty_only`
- `disease_only`
- `combined`

Each has the same maximum per-candidate document budget. STOP can intentionally use zero of that budget. Publications are deduplicated within candidate × strategy, while multiple query intents are retained.

## Human annotation protocol

Annotate the paper's content, not the search query.

### Direction labels

- `SUPPORT`: relevant content that supports the stated drug–protein/disease hypothesis.
- `CONTRADICT`: relevant content that directly weakens or challenges the stated hypothesis. Absence of a negative result is not `CONTRADICT`.
- `UNKNOWN`: after checking title, abstract and full text via `source_url`, the article does not permit a defensible directional decision. Typical cases are a passing mention, a methods/table/reagent/reference-list appearance, discussion of the target or disease without testing the compound, or an inaccessible full text whose abstract is insufficient.

Every row needs a one-line rationale, including every `UNKNOWN`.

### Evidence categories

- `MECHANISTIC`: direct compound–target binding, inhibition, activation or target engagement.
- `DISEASE_CONTEXT`: target–disease association, genetics, pathway or expression evidence without direct compound–target testing.
- `COUNTER`: negative or failed assay, resistance, lack of effect or a directly contradictory compound–target finding.
- `SAFETY`: toxicity, adverse effects, off-target liability or terminated-trial evidence.
- `OTHER`: incidental, passing, methods/table/reference-list mention or otherwise unclassifiable content.

Category and direction are independent. An incidental mention can be `OTHER` + `UNKNOWN`.

### Full-text access

Full-text retrieval can surface a compound in methods, tables or a reference list. Annotators must open `source_url` when the abstract lacks the relevant mention. Record `full_text_accessible` as `YES` or `NO` with a short access note. Report the number of pairs whose full text was not accessible; do not silently treat access failure as a negative finding.

### Independence and sheet handling

Two annotators label identical blinded copies. Neither may discuss any pair, label or general impression until both sheets are frozen; offhand remarks count as communication. Parallel annotation is allowed. The worksheet hides strategy, search query, retrieval intent, prediction confidence and anchor tier. Keep `retrieval_strategy_manifest.csv` and `retrieval_strategy_key.csv` away from annotators until labels are complete.

The 48 pair rows cover 47 distinct publications. `PMID:37031222` and `DOI:10.1101/2022.06.03.22275600` are the published and preprint versions of one taurolidine/HTR2B/schizophrenia work; read it once and apply the same assessment to both rows. Before annotation, draw a deterministic random 20-pair subset (seed 42) and hash it. If the second annotator cannot complete all 48 pair rows (47 works), they label that pre-drawn 20 and agreement is reported on the 20 only.

### Agreement and final file

Freeze both sheets and their hashes before opening the other annotator's labels. Compute Cohen's κ with explicit label lists for direction and category, plus observed agreement, a confusion matrix and label distributions. Adjudicate disagreements into one canonical sheet. The final file carries `label_provenance`: `ADJUDICATED` when both annotators labelled and the pair was agreed or resolved, `SINGLE_ANNOTATOR` when only the owner labelled it. Keep the strategy key sealed until the final adjudicated sheet is frozen.

### Annotation commands

```powershell
# Already run: creates the two blinded sheets, the 20-pair fallback and hashes.
python -m scripts.week11.prepare_independent_annotations --run-dir outputs/week11/retrieval_runs/20261202T064516Z

# Read-only handoff check before either annotator starts:
python -m scripts.week11.preflight_annotations --stage handoff --run-dir outputs/week11/retrieval_runs/20261202T064516Z

# After both sheets are frozen and filled:
python -m scripts.week11.compute_annotation_agreement --run-dir outputs/week11/retrieval_runs/20261202T064516Z

# Fill final_* columns in annotation_disagreements.csv, then check the resolved file:
python -m scripts.week11.preflight_annotations --stage adjudication --run-dir outputs/week11/retrieval_runs/20261202T064516Z
python -m scripts.week11.finalize_annotations --run-dir outputs/week11/retrieval_runs/20261202T064516Z

# Read-only final check before unblinding the strategy key:
python -m scripts.week11.preflight_annotations --stage final --run-dir outputs/week11/retrieval_runs/20261202T064516Z

# After the final gold sheet is frozen and the final preflight passes,
# run the four-arm matched-budget comparison:
python -m scripts.week10.evaluate_retrieval `
  --input outputs/week11/retrieval_runs/20261202T064516Z/retrieval_annotation_final.csv `
  --output outputs/week11/retrieval_policy_comparison.json `
  --budget-per-candidate 5 `
  --candidates data/processed/week10_candidates.csv `
  --strategy-key outputs/week11/retrieval_runs/20261202T064516Z/retrieval_strategy_key.csv `
  --strategy-manifest outputs/week11/retrieval_runs/20261202T064516Z/retrieval_strategy_manifest.csv
```

The agreement script chooses all 48 pair rows (47 works) if both annotators completed them, otherwise the pre-drawn 20. The finalization script refuses to run if any disagreement lacks `final_direction_label`, `final_evidence_category` and `final_annotation_rationale`. The preflight validator never writes to the package; it fails on hash drift, leaked strategy columns, duplicate or missing pair IDs, partial/invalid labels, missing provenance or an incomplete adjudication file.

## Metrics and limitations

- Relevant-evidence precision = (SUPPORT + CONTRADICT) / all retrieved records.
- Annotation coverage = direction-labelled records / all retrieved records.
- Counter-evidence share = CONTRADICT / (SUPPORT + CONTRADICT).
- Pooled candidate-set counter-evidence recall = the share of all distinct CONTRADICT-labelled publications found by each strategy, where the denominator is the union of counter-labelled publications retrieved by the four policies for the same fixed candidates.
- Per-work versions of these metrics collapse the duplicate published/preprint record only inside the evaluator; annotation sheets keep all 48 pair rows. The evaluator reports both record-level and work-level denominators so the 47-publication workload is visible without changing sheet provenance.

The pooled recall denominator is **not the whole literature corpus**. It is a within-experiment comparative diagnostic and must not be called exhaustive literature recall. A later, externally adjudicated candidate/evidence set is needed for stronger recall claims. The policies must never be described as improving retrieval until measured results support that conclusion.
