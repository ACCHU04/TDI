# Temporal Forward Cheap Baseline

Generated: `2026-12-09T03:52:41+00:00`

> Pre-2019 train, 2020-2025 test. No primary artifact changed.

## Protocol

- Train rows: `668,830` (temporal train, year < 2019).
- Test rows: `392,879` (2020-2025).
- Compound-cold rows: `308,762`.
- Test prevalence: `0.4690`; compound-cold prevalence: `0.5872`.
- ECFP bits: `2,048`.
- Rule training features: `5-fold GroupKFold by pik; reference is other folds only`.
- Rule test features: `all pre-2019 training labels`.
- Invalid-SMILES rows dropped: train `9`, test `0`.

## Probability/classification results

| Model | All AUC | All acc | All floor | All lift | Cold AUC | Cold acc | Cold floor | Cold lift |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| ecfp_logreg | 0.6781 | 0.6014 | 0.5310 | +0.0704 | 0.6418 | 0.6313 | 0.5872 | +0.0441 |
| ecfp_context_logreg | 0.7248 | 0.6274 | 0.5310 | +0.0964 | 0.7326 | 0.6856 | 0.5872 | +0.0984 |
| ecfp_rule_logreg | 0.8201 | 0.7589 | 0.5310 | +0.2278 | 0.8149 | 0.7150 | 0.5872 | +0.1278 |
| hybrid_logreg | 0.8210 | 0.7598 | 0.5310 | +0.2287 | 0.8204 | 0.7254 | 0.5872 | +0.1382 |
| target_tanimoto_rule_prob | 0.8001 | 0.6862 | 0.5310 | +0.1551 | 0.8068 | 0.7291 | 0.5872 | +0.1419 |
| frozen_transformer | 0.8022 | 0.7193 | 0.5310 | +0.1882 | 0.7864 | 0.7265 | 0.5872 | +0.1393 |

## Ranking-only results

| Model | All AUC | Cold AUC |
|---|---:|---:|
| target_tanimoto_rule | 0.8001 | 0.8068 |

## AUC by year

| Year | n | prevalence | rule | ECFP+context | hybrid | frozen |
|---:|---:|---:|---:|---:|---:|---:|
| 2020 | 63,313 | 0.7584 | 0.8214 | 0.7982 | 0.8370 | 0.8477 |
| 2021 | 112,772 | 0.4081 | 0.8385 | 0.7559 | 0.8482 | 0.7780 |
| 2022 | 57,195 | 0.7390 | 0.7967 | 0.7169 | 0.7985 | 0.7434 |
| 2023 | 117,231 | 0.2047 | 0.7496 | 0.6450 | 0.7726 | 0.8237 |
| 2024 | 30,950 | 0.5411 | 0.7520 | 0.6772 | 0.7705 | 0.7367 |
| 2025 | 11,418 | 0.6293 | 0.7474 | 0.7172 | 0.7576 | 0.7752 |

## Target-cluster bootstrap AUC

| Subset | Model | Mean | 95% lower | 95% upper | Valid draws |
|---|---|---:|---:|---:|---:|
| all test | hybrid_logreg | 0.8209 | 0.8025 | 0.8367 | 300 |
| all test | target_tanimoto_rule | 0.8005 | 0.7814 | 0.8197 | 300 |
| all test | frozen_transformer | 0.8019 | 0.7834 | 0.8196 | 300 |
| compound-cold | hybrid_logreg | 0.8196 | 0.8031 | 0.8362 | 300 |
| compound-cold | target_tanimoto_rule | 0.8061 | 0.7869 | 0.8227 | 300 |
| compound-cold | frozen_transformer | 0.7857 | 0.7628 | 0.8034 | 300 |

## Paired target-cluster AUC gaps

| Subset | Gap | Mean | 95% lower | 95% upper | Valid draws |
|---|---|---:|---:|---:|---:|
| all test | hybrid_minus_frozen | +0.0190 | +0.0018 | +0.0379 | 300 |
| all test | rule_minus_frozen | -0.0014 | -0.0196 | +0.0162 | 300 |
| all test | hybrid_minus_rule | +0.0205 | +0.0142 | +0.0277 | 300 |
| compound-cold | hybrid_minus_frozen | +0.0339 | +0.0183 | +0.0505 | 300 |
| compound-cold | rule_minus_frozen | +0.0203 | +0.0024 | +0.0387 | 300 |
| compound-cold | hybrid_minus_rule | +0.0136 | +0.0080 | +0.0194 | 300 |

## Notes

- No transformer embeddings are used by the cheap baselines.
- The rule uses pre-2019 training labels only; 2020+ labels are evaluation-only.
- Training rule features are out-of-fold by compound; test uses all pre-2019 labels.
- Bootstrap resamples targets, not pairs, to respect target clustering.
- The compound-cold subset is the deployment-shaped result.
- target_tanimoto_rule is a ranking score; ignore its 0.5-threshold accuracy.
