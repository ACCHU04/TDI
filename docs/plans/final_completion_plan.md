# TrustDTI final-completion plan

**Status date:** 4 December 2026  
**Goal:** finish the human evidence review, matched-budget comparison and final report without breaking the blinded annotation protocol.

## Where we are now

- Data, Network 1, Network 2, baseline, router, retrieval run and the local Fusion V1 reproduction are complete.
- The Next.js + FastAPI dashboard has seven research pages; Streamlit has been retired. The full fast suite passes: **157 passed, 1 deselected**.
- The independent annotation handoff passed read-only preflight: **48 owner rows, 48 annotator rows, 20-row fallback, 47 distinct works, 0 errors**.
- Both blinded annotation sheets are still **PENDING**. There is no final gold sheet and no matched-budget result yet.
- The existing Week 12 report is a report pack, but its human-evidence and matched-policy result sections cannot be finalised until the labels are frozen.

## The four remaining work packages

### WP1 — Human annotation (owner + Abhishek)

This is the blocking step. It cannot be done by an AI assistant.

**Rules**
- Annotate independently. Do not discuss any pair, label or general impression until both sheets are frozen.
- Do not open the strategy key or strategy manifest during annotation.
- Judge the publication, not the model score.
- Do not convert UNKNOWN into CONTRADICT.
- If the abstract is insufficient, open `source_url`; if full text is unavailable, record `NO` and a short access note.
- `PMID:37031222` and `DOI:10.1101/2022.06.03.22275600` are the same work. Read once and label both rows consistently.

**Owner file**
`outputs\week11\retrieval_runs\20261202T064516Z\retrieval_annotation_owner.csv`

**Abhishek file**
`outputs\week11\retrieval_runs\20261202T064516Z\retrieval_annotation_abhishek.csv`

**Fallback**
If Abhishek cannot complete all 48 rows, he uses the pre-drawn 20-row subset:
`outputs\week11\retrieval_runs\20261202T064516Z\retrieval_annotation_abhishek_20.csv`

**Columns to fill for every row**
| Column | Allowed values |
|---|---|
| `direction_label` | `SUPPORT`, `CONTRADICT`, `UNKNOWN` |
| `evidence_category` | `MECHANISTIC`, `DISEASE_CONTEXT`, `COUNTER`, `SAFETY`, `OTHER` |
| `full_text_accessible` | `YES`, `NO` |
| `annotation_rationale` | One short content-based sentence |
| `full_text_access_note` | Short note when full text is unavailable |

**Do not edit** pair IDs, titles, abstracts, candidate IDs or source metadata.

**Acceptance**
- Every row in each active sheet has a valid direction label, category, full-text flag and rationale.
- The two annotators have not compared labels.
- Both sheets are saved and frozen.

### WP2 — Freeze and compute agreement

After both annotators finish, save both files, then run:

```powershell
python -m scripts.week11.preflight_annotations --stage handoff --run-dir outputs/week11/retrieval_runs/20261202T064516Z
python -m scripts.week11.compute_annotation_agreement --run-dir outputs/week11/retrieval_runs/20261202T064516Z
```

The agreement script uses all 48 pairs if both sheets are complete; otherwise it uses the 20-pair fallback.

**Acceptance**
- Preflight reports no errors.
- Agreement output contains direction and category Cohen's kappa, observed agreement, confusion matrices and label counts.
- The sheets are hashed and frozen before adjudication begins.

### WP3 — Adjudicate disagreements and build the final gold sheet

1. Open `annotation_disagreements.csv`.
2. For every disagreement row, fill `final_direction_label`, `final_evidence_category` and `final_annotation_rationale`.
3. Save the file.
4. Run:

```powershell
python -m scripts.week11.preflight_annotations --stage adjudication --run-dir outputs/week11/retrieval_runs/20261202T064516Z
python -m scripts.week11.finalize_annotations --run-dir outputs/week11/retrieval_runs/20261202T064516Z
python -m scripts.week11.preflight_annotations --stage final --run-dir outputs/week11/retrieval_runs/20261202T064516Z
```

**Acceptance**
- Every disagreement has a final label and rationale.
- `retrieval_annotation_final.csv` has 48 rows and complete `label_provenance`.
- Final preflight passes before the strategy key is unblinded.

### WP4 — Matched-budget evaluation

Only run this after WP3 passes.

```powershell
python -m scripts.week10.evaluate_retrieval `
  --input outputs/week11/retrieval_runs/20261202T064516Z/retrieval_annotation_final.csv `
  --output outputs/week11/retrieval_policy_comparison.json `
  --budget-per-candidate 5 `
  --candidates data/processed/week10_candidates.csv `
  --strategy-key outputs/week11/retrieval_runs/20261202T064516Z/retrieval_strategy_key.csv `
  --strategy-manifest outputs/week11/retrieval_runs/20261202T064516Z/retrieval_strategy_manifest.csv
```

**Acceptance**
- Output has all four strategies: `fixed`, `uncertainty_only`, `disease_only`, `combined`.
- Every strategy uses the same candidate pool and budget of 5.
- Results report actual denominators, annotation coverage and pooled candidate-set counter-evidence recall.
- The wording keeps the recall denominator scoped to the pooled retrieved corpus, not all literature.
- A null or negative result is reported as found.

### WP5 — Final report update

Only after WP2 and WP4 produce measured outputs:

- Update `reports/week12/Week_12_Progress_Report.md` human-evidence and policy sections with actual agreement and matched-budget results.
- Update `reports/week12/WEEK12_EXECUTION_EVIDENCE.json` with the final artifact paths and measured numbers.
- Update `docs/STATUS.md` and the top of `docs/PROJECT_LOG.md`.
- Check every number against a generated file; do not copy numbers from memory.
- Keep the original Week 12 Fusion V1 record separate from the local reproduction metrics.

**Acceptance**
- Report contains only measured results.
- Limitations state the small evidence set, the 20-pair fallback if used, the pooled-recall scope and the absence of clinical or adaptive-retrieval benefit claims.
- The app, tests and report agree.

### WP6 — Owner review and sign-off

The owner (not the AI assistant) must:

- Read the final report and check the claims.
- Confirm the annotation was independent and frozen properly.
- Confirm the matched-budget interpretation is fair.
- Check the app pages and the local Fusion scoring caveat.
- Approve or request specific corrections.

**Acceptance**
- Owner signs off the report.
- Any requested corrections are made and re-tested.
- Only then commit/push, when explicitly asked.

## Who does what

| Task | Owner | Abhishek | AI assistant |
|---|---|---|---|
| Annotate owner sheet | Yes | No | No |
| Annotate second sheet | No | Yes | No |
| Freeze sheets independently | Yes | Yes | No |
| Run agreement/finalization/evaluation | Approve | Optional | Yes |
| Write measured report results | Review | No | Yes |
| Owner sign-off | Yes | No | No |

## Definition of done

The remaining work is done only when:

1. Both annotation sheets are complete and frozen.
2. Agreement metrics are computed.
3. Disagreements are adjudicated and the final gold sheet passes preflight.
4. The four-arm matched-budget evaluation exists with all denominators and caveats.
5. The final report uses only measured results.
6. The owner has reviewed and approved the report.
7. The final tests pass and the changes are committed/pushed only when requested.

## Do not do

- Do not run `scripts/week11/run_week11_pipeline.py --phase prepare`; it can invalidate the hashed annotation package.
- Do not let the AI assistant label or adjudicate pairs.
- Do not open the strategy key before the final gold sheet is frozen.
- Do not invent or reuse old numbers for the new evaluation.
- Do not call the pooled candidate-set recall "literature recall".
- Do not claim adaptive-retrieval benefit, clinical utility or original Week 12 checkpoint parity without evidence.
