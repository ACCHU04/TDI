# Fusion V1 Target-Cold and Temporal Tuning

Generated UTC: `2026-12-08T22:40:27+00:00`

> [!NOTE]
> Test partitions were not used for configuration or checkpoint selection.
> `targetcold` uses protein-disjoint validation; `temporal` uses chronological
> validation. Final heads are refit on 100% of each split's train partition.

## Final comparison

| Split | Baseline ROC-AUC | Tuned ROC-AUC | Baseline accuracy | Tuned accuracy | Baseline coverage | Tuned coverage |
|---|---:|---:|---:|---:|---:|---:|
| `targetcold` | 0.8920 | 0.9043 | 83.25% | 84.16% | 93.36% | 93.42% |
| `temporal` | 0.8030 | 0.8022 | 71.84% | 71.93% | 70.02% | 72.53% |

> [!IMPORTANT]
> Reporting correction (`D-039`): the deployed baseline column is a single seed-42 run.
> The same full-dataset configuration varies across five seeds: `targetcold`
> `0.9024 ± 0.0030` (range `[0.8983, 0.9052]`) and `temporal` `0.8026 ± 0.0098`.
> The tuned `targetcold` `0.9043` is inside that observed range and only `+0.0019`
> over the 5-seed mean; tuned `temporal` `0.8022` is flat/slightly lower. These are
> observed seed spreads, not confidence intervals. The tuned artifact remains
> exploratory and is not the default deployed model.

## Selected configurations

| Split | Hidden | Dropout | LR | Weight decay | Validation |
|---|---:|---:|---:|---:|---|
| `targetcold` | 512 | 0.3 | 0.0005 | 0.001 | protein_disjoint_10pct |
| `temporal` | 512 | 0.2 | 0.001 | 0.0001 | chronological_2019 |

## Validation results

| Split | Seed | Validation | ROC-AUC | Log loss | Balanced accuracy |
|---|---:|---|---:|---:|---:|
| `targetcold` | 42 | targetcold | 0.7981 | 0.6973 | 0.7328 |
| `targetcold` | 42 | targetcold | 0.7971 | 0.6532 | 0.7273 |
| `targetcold` | 42 | targetcold | 0.8045 | 0.6661 | 0.7343 |
| `targetcold` | 42 | targetcold | 0.7966 | 0.6701 | 0.7303 |
| `targetcold` | 42 | targetcold | 0.7968 | 0.7483 | 0.7272 |
| `targetcold` | 42 | targetcold | 0.8058 | 0.6866 | 0.7369 |
| `targetcold` | 42 | targetcold | 0.8000 | 0.6667 | 0.7368 |
| `targetcold` | 42 | targetcold | 0.7958 | 0.7402 | 0.7214 |
| `temporal` | 42 | temporal | 0.8351 | 0.5613 | 0.7579 |
| `temporal` | 42 | temporal | 0.8365 | 0.5416 | 0.7574 |
| `temporal` | 42 | temporal | 0.8410 | 0.5308 | 0.7584 |
| `temporal` | 42 | temporal | 0.8386 | 0.5181 | 0.7592 |
| `temporal` | 42 | temporal | 0.8414 | 0.5312 | 0.7612 |
| `temporal` | 42 | temporal | 0.8383 | 0.5229 | 0.7570 |
| `temporal` | 42 | temporal | 0.8372 | 0.4963 | 0.7502 |
| `temporal` | 42 | temporal | 0.8457 | 0.5455 | 0.7591 |
| `targetcold` | 1 | targetcold | 0.8011 | 0.5911 | 0.7403 |
| `targetcold` | 2 | targetcold | 0.8585 | 0.6187 | 0.7622 |
| `targetcold` | 1 | targetcold | 0.7993 | 0.6895 | 0.7347 |
| `targetcold` | 2 | targetcold | 0.8494 | 0.5876 | 0.7533 |
| `targetcold` | 1 | targetcold | 0.7937 | 0.5883 | 0.7382 |
| `targetcold` | 2 | targetcold | 0.8410 | 0.5208 | 0.7574 |
| `temporal` | 1 | temporal | 0.8393 | 0.5281 | 0.7569 |
| `temporal` | 2 | temporal | 0.8411 | 0.5378 | 0.7550 |
| `temporal` | 1 | temporal | 0.8413 | 0.5382 | 0.7537 |
| `temporal` | 2 | temporal | 0.8443 | 0.5744 | 0.7623 |
| `temporal` | 1 | temporal | 0.8421 | 0.5298 | 0.7596 |
| `temporal` | 2 | temporal | 0.8350 | 0.5365 | 0.7572 |

## Temporal calibration policy

Selected policy: `recent_1y` (internal validation year `2019`).

| Policy | Internal coverage | Internal set size | Test coverage (exploratory) | Test set size |
|---|---:|---:|---:|---:|
| `full` | 91.64% | 0.997 | 72.26% | 0.996 |
| `recent_2y` | 87.88% | 0.929 | 72.95% | 0.992 |
| `recent_1y` | 90.74% | 1.000 | 72.53% | 0.984 |

## Artifact

- Directory: `E:\Project\Trust_DTI\models\fusion_v1_full_tuned_20261208T223122Z`
- Model ID: `fusion-v1-tuned-20261208T223122Z`
- `random` and `drugcold` are copied from the baseline model and unchanged.
- `targetcold` and `temporal` are refit on 100% of their train partitions.
- Per-run checkpoints, scalers, JSON, and prediction arrays are under `E:\Project\Trust_DTI\outputs\fusion_v1_tuning\runs`.
- Final test/calibration prediction arrays are also copied into the artifact.
