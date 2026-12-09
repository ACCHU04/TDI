# Temporal-Cold Trained Hybrid

Generated: `2026-12-09T03:32:28+00:00`

> Pre-2019 train, 2019 validation. No 2020+ test rows. No primary artifact changed.

## Protocol

- Train rows: `668,830` (temporal train, year < 2019).
- Validation rows: `56,080` (2019).
- Compound-cold rows: `53,841`.
- Validation prevalence: `0.7368`; compound-cold prevalence: `0.7413`.
- ECFP bits: `2,048`.
- Rule training features: `5-fold GroupKFold by pik; reference is other folds only`.
- Rule validation features: `all pre-2019 training labels`.
- Invalid-SMILES rows dropped: train `9`, validation `0`.

## Probability/classification results

| Model | All AUC | All acc | All floor | All lift | Cold AUC | Cold acc | Cold floor | Cold lift |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| ecfp_logreg | 0.6884 | 0.7320 | 0.7368 | -0.0047 | 0.6887 | 0.7335 | 0.7413 | -0.0077 |
| ecfp_context_logreg | 0.7839 | 0.7764 | 0.7368 | +0.0397 | 0.7799 | 0.7759 | 0.7413 | +0.0346 |
| ecfp_rule_logreg | 0.8559 | 0.7395 | 0.7368 | +0.0027 | 0.8516 | 0.7348 | 0.7413 | -0.0065 |
| hybrid_logreg | 0.8613 | 0.7561 | 0.7368 | +0.0194 | 0.8569 | 0.7520 | 0.7413 | +0.0108 |
| target_tanimoto_rule_prob | 0.8546 | 0.7936 | 0.7368 | +0.0569 | 0.8498 | 0.7918 | 0.7413 | +0.0506 |
| frozen_transformer | 0.8413 | 0.7867 | 0.7368 | +0.0500 | 0.8399 | 0.7853 | 0.7413 | +0.0441 |

## Ranking-only results

| Model | All AUC | Cold AUC |
|---|---:|---:|
| target_tanimoto_rule | 0.8546 | 0.8498 |

## Rule feature summary

- OOF train mean max active Tanimoto: `0.6149`.
- OOF train mean max inactive Tanimoto: `0.4547`.
- OOF train mean rule score: `0.1603`.
- Validation mean max active Tanimoto: `0.4221`.
- Validation mean max inactive Tanimoto: `0.3022`.
- Validation mean rule score: `0.1199`.

## Notes

- No transformer embeddings are used by the hybrid.
- The target Tanimoto rule uses pre-2019 training labels only.
- Training rule features are out-of-fold by compound; validation uses all pre-2019 labels.
- No 2020+ test rows are loaded or scored.
- The compound-cold split is the deployment-shaped subset.
- target_tanimoto_rule is a ranking score; ignore its 0.5-threshold accuracy.
