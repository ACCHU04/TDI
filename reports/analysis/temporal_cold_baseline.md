# Temporal-Cold Cheap Baseline

Generated: `2026-12-09T03:27:37+00:00`

> Pre-2019 train, 2019 validation. No 2020+ test rows. No primary artifact changed.

## Protocol

- Train rows: `668,830` (temporal train, year < 2019).
- Validation rows: `56,080` (2019).
- Compound-cold rows: `53,841`.
- Validation prevalence: `0.7368`; compound-cold prevalence: `0.7413`.
- ECFP bits: `2,048`.
- Invalid-SMILES rows dropped: train `9`, validation `0`.

## Probability/classification results

| Model | All AUC | All acc | All floor | All lift | Cold AUC | Cold acc | Cold floor | Cold lift |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| ecfp_logreg | 0.6884 | 0.7320 | 0.7368 | -0.0047 | 0.6887 | 0.7335 | 0.7413 | -0.0077 |
| ecfp_target_context_logreg | 0.7839 | 0.7764 | 0.7368 | +0.0397 | 0.7799 | 0.7759 | 0.7413 | +0.0346 |
| target_tanimoto_rule_prob | 0.8546 | 0.7936 | 0.7368 | +0.0569 | 0.8498 | 0.7918 | 0.7413 | +0.0506 |
| frozen_transformer | 0.8413 | 0.7867 | 0.7368 | +0.0500 | 0.8399 | 0.7853 | 0.7413 | +0.0441 |

## Ranking-only results

| Model | All AUC | Cold AUC |
|---|---:|---:|
| target_tanimoto_rule | 0.8546 | 0.8498 |
| ecfp_plus_rule_rank | 0.8404 | 0.8381 |
| target_context_plus_rule_rank | 0.8590 | 0.8549 |

## Rule feature summary

- Mean max active Tanimoto: `0.4221`.
- Mean max inactive Tanimoto: `0.3022`.
- Mean rule score: `0.1199`.

## Notes

- No transformer embeddings are used by the ECFP or rule baselines.
- The target Tanimoto rule uses pre-2019 training labels only.
- No 2020+ test rows are loaded or scored.
- The compound-cold split is the deployment-shaped subset.
- Ranking-only rows are not calibrated probabilities; ignore their 0.5-threshold accuracy.
