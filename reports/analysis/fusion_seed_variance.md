# Fusion V1 Multi-Seed Variance Analysis

Generated UTC: `2026-12-06T21:21:57+00:00`

> [!NOTE]
> With finite seed counts (`n = 5` for Experiment A, `n = 20` for Experiment B), the sample standard deviation (`ddof=1`) is an estimate of spread, not a formal confidence interval. All statistics below report the **observed spread (mean, SD, min, max) across seeds**.

## Experiment A — Full Dataset (Seeds 1–5)

Trained on all valid Network 1 pairs reusing cached embeddings in `outputs/fusion_v1_full/`. Measures **model + calibration seed variance** on fixed full test partitions. Existing seed-42 run `fusion-v1-full-20261204T184537Z` is preserved untouched, excluded from the `n = 5` statistics, and reported alongside the 5-seed mean below.

### Observed spread across seeds (mean / SD [min, max], `ddof=1`)

| Split | Test ROC-AUC | Accuracy | Balanced accuracy | Mondrian coverage (%) |
|---|---|---|---|---|
| `random` | 0.9848 / 0.0001 [0.9846, 0.9849] | 94.04% / 0.08% [93.95%, 94.14%] | 94.29% / 0.05% [94.24%, 94.36%] | 90.05 / 0.05 [90.00, 90.11] |
| `drugcold` | 0.9613 / 0.0012 [0.9599, 0.9629] | 88.83% / 0.25% [88.52%, 89.16%] | 89.62% / 0.21% [89.38%, 89.89%] | 89.31 / 0.16 [89.12, 89.47] |
| `targetcold` | 0.9024 / 0.0030 [0.8983, 0.9052] | 84.00% / 0.40% [83.73%, 84.71%] | 80.82% / 0.69% [80.30%, 82.03%] | 93.34 / 0.13 [93.20, 93.53] |
| `temporal` | 0.8026 / 0.0098 [0.7900, 0.8125] | 71.56% / 0.89% [70.43%, 72.45%] | 72.11% / 0.86% [71.02%, 72.99%] | 69.27 / 0.79 [68.25, 70.26] |

### Per-seed runs

| Seed | Model ID | Split | Test ROC-AUC | Accuracy | Balanced acc. | Mondrian cov. |
|---:|---|---|---:|---:|---:|---:|
| 1 | `fusion-v1-full-seed1-20261206T204552Z` | `random` | 0.9849 | 94.14% | 94.36% | 90.05% |
| 1 | `fusion-v1-full-seed1-20261206T204552Z` | `drugcold` | 0.9622 | 88.98% | 89.76% | 89.47% |
| 1 | `fusion-v1-full-seed1-20261206T204552Z` | `targetcold` | 0.9052 | 84.71% | 82.03% | 93.25% |
| 1 | `fusion-v1-full-seed1-20261206T204552Z` | `temporal` | 0.8125 | 72.45% | 72.99% | 69.75% |
| 2 | `fusion-v1-full-seed2-20261206T204917Z` | `random` | 0.9849 | 94.09% | 94.33% | 90.01% |
| 2 | `fusion-v1-full-seed2-20261206T204917Z` | `drugcold` | 0.9599 | 88.52% | 89.38% | 89.43% |
| 2 | `fusion-v1-full-seed2-20261206T204917Z` | `targetcold` | 0.9030 | 83.78% | 80.68% | 93.20% |
| 2 | `fusion-v1-full-seed2-20261206T204917Z` | `temporal` | 0.7900 | 70.43% | 71.02% | 68.77% |
| 3 | `fusion-v1-full-seed3-20261206T205216Z` | `random` | 0.9848 | 94.00% | 94.27% | 90.00% |
| 3 | `fusion-v1-full-seed3-20261206T205216Z` | `drugcold` | 0.9607 | 88.85% | 89.63% | 89.12% |
| 3 | `fusion-v1-full-seed3-20261206T205216Z` | `targetcold` | 0.9051 | 83.95% | 80.68% | 93.39% |
| 3 | `fusion-v1-full-seed3-20261206T205216Z` | `temporal` | 0.7951 | 70.79% | 71.37% | 68.25% |
| 4 | `fusion-v1-full-seed4-20261206T205540Z` | `random` | 0.9846 | 93.95% | 94.24% | 90.08% |
| 4 | `fusion-v1-full-seed4-20261206T205540Z` | `drugcold` | 0.9629 | 89.16% | 89.89% | 89.37% |
| 4 | `fusion-v1-full-seed4-20261206T205540Z` | `targetcold` | 0.9006 | 83.86% | 80.43% | 93.53% |
| 4 | `fusion-v1-full-seed4-20261206T205540Z` | `temporal` | 0.8111 | 72.10% | 72.69% | 70.26% |
| 5 | `fusion-v1-full-seed5-20261206T205903Z` | `random` | 0.9847 | 94.03% | 94.26% | 90.11% |
| 5 | `fusion-v1-full-seed5-20261206T205903Z` | `drugcold` | 0.9608 | 88.66% | 89.45% | 89.17% |
| 5 | `fusion-v1-full-seed5-20261206T205903Z` | `targetcold` | 0.8983 | 83.73% | 80.30% | 93.35% |
| 5 | `fusion-v1-full-seed5-20261206T205903Z` | `temporal` | 0.8041 | 72.00% | 72.46% | 69.34% |

### Target-Cold Discrepancy Audit (`0.8920` Reference vs. `0.9024` 5-Seed Mean)

- **Reference run (`fusion-v1-full-20261204T184537Z`, seed 42):** test ROC-AUC `0.8920`, accuracy `83.25%` (`best_epoch=38`).
- **Five-seed summary (seeds 1–5):** test ROC-AUC mean `0.9024`, SD `0.0030`, range `[0.8983, 0.9052]`.
- **Config, scaler, and partition parity:** `config_and_counts_identical=True`, `scaler_max_abs_mean_diff=0.00e+00`, `scaler_max_abs_scale_diff=0.00e+00`, `sampled_pairs_sha256=e6fbfdff4bd2b34f...`.
- **Why `targetcold` varies more across seeds:** `targetcold` test (`357,980` rows) spans only **347 unique unseen proteins** (`train` has `1,618`, `calib` has `347`), and checkpoint selection monitors a random in-distribution 90/10 validation split (`val_auc` ~0.986–0.987) rather than a protein-disjoint validation set.

### Cheap Diagnostic Check: Protein-Disjoint Validation Fold on `targetcold` (Seed 42)

- **Validation split:** `162` held-out proteins (`84,545` rows) disjoint from `1456` training proteins (`1,213,032` rows, overlap = `0`).
- **Early stopping & generalization:** stopped at epoch `6` (of `14` ran) with `best_disjoint_val_auc=0.8034` (vs. ~0.9868 in-distribution val AUC).
- **Held-out test metrics:** ROC-AUC `0.8988`, accuracy `83.09%`, balanced accuracy `80.15%`, Mondrian coverage `93.95%`.

## Experiment B — 5k Row-Capped Pilot (Seeds 1–20)

Trained with fresh stratified `5,000 / 1,000 / 2,000` samples per seed (matching the original pilot caps) using precomputed embeddings. Measures **row-sampling + model + calibration variance** across `20` seeds.

### Observed spread across seeds (mean / SD [min, max], `ddof=1`)

| Split | Test ROC-AUC | Accuracy | Balanced accuracy | Mondrian coverage (%) |
|---|---|---|---|---|
| `random` | 0.8790 / 0.0101 [0.8629, 0.9001] | 79.69% / 1.11% [77.30%, 81.35%] | 79.86% / 0.88% [78.00%, 81.74%] | 90.04 / 1.31 [86.75, 92.60] |
| `drugcold` | 0.8759 / 0.0083 [0.8631, 0.8933] | 79.44% / 0.85% [77.75%, 81.35%] | 79.57% / 0.91% [77.45%, 81.43%] | 90.36 / 1.29 [88.30, 92.60] |
| `targetcold` | 0.8641 / 0.0219 [0.8029, 0.8883] | 79.75% / 1.75% [74.95%, 82.00%] | 77.65% / 2.13% [72.12%, 80.82%] | 93.80 / 1.31 [90.95, 96.80] |
| `temporal` | 0.6763 / 0.0169 [0.6380, 0.7045] | 61.38% / 1.66% [57.60%, 64.10%] | 62.21% / 1.59% [58.55%, 64.69%] | 83.68 / 2.28 [79.70, 87.50] |

### Per-seed runs

| Seed | Model ID | Split | Test ROC-AUC | Accuracy | Balanced acc. | Mondrian cov. |
|---:|---|---|---:|---:|---:|---:|
| 1 | `fusion-v1-pilot-seed1-20261206T204354Z` | `random` | 0.8647 | 78.90% | 79.19% | 88.40% |
| 1 | `fusion-v1-pilot-seed1-20261206T204354Z` | `drugcold` | 0.8672 | 78.40% | 78.45% | 90.50% |
| 1 | `fusion-v1-pilot-seed1-20261206T204354Z` | `targetcold` | 0.8686 | 80.80% | 78.97% | 93.85% |
| 1 | `fusion-v1-pilot-seed1-20261206T204354Z` | `temporal` | 0.7038 | 63.95% | 64.54% | 87.50% |
| 2 | `fusion-v1-pilot-seed2-20261206T204421Z` | `random` | 0.8833 | 80.20% | 80.06% | 89.80% |
| 2 | `fusion-v1-pilot-seed2-20261206T204421Z` | `drugcold` | 0.8750 | 79.90% | 80.41% | 90.85% |
| 2 | `fusion-v1-pilot-seed2-20261206T204421Z` | `targetcold` | 0.8800 | 79.75% | 77.65% | 96.80% |
| 2 | `fusion-v1-pilot-seed2-20261206T204421Z` | `temporal` | 0.6820 | 62.40% | 63.33% | 87.00% |
| 3 | `fusion-v1-pilot-seed3-20261206T204444Z` | `random` | 0.8705 | 78.75% | 79.00% | 91.10% |
| 3 | `fusion-v1-pilot-seed3-20261206T204444Z` | `drugcold` | 0.8640 | 78.30% | 78.25% | 88.30% |
| 3 | `fusion-v1-pilot-seed3-20261206T204444Z` | `targetcold` | 0.8278 | 77.20% | 74.79% | 92.70% |
| 3 | `fusion-v1-pilot-seed3-20261206T204444Z` | `temporal` | 0.6780 | 61.50% | 62.30% | 80.80% |
| 4 | `fusion-v1-pilot-seed4-20261206T204507Z` | `random` | 0.9001 | 81.35% | 81.74% | 88.60% |
| 4 | `fusion-v1-pilot-seed4-20261206T204507Z` | `drugcold` | 0.8727 | 79.65% | 80.06% | 91.60% |
| 4 | `fusion-v1-pilot-seed4-20261206T204507Z` | `targetcold` | 0.8261 | 76.40% | 74.16% | 90.95% |
| 4 | `fusion-v1-pilot-seed4-20261206T204507Z` | `temporal` | 0.6627 | 60.55% | 61.23% | 83.60% |
| 5 | `fusion-v1-pilot-seed5-20261206T204530Z` | `random` | 0.8785 | 78.95% | 79.63% | 92.60% |
| 5 | `fusion-v1-pilot-seed5-20261206T204530Z` | `drugcold` | 0.8810 | 79.40% | 79.51% | 91.25% |
| 5 | `fusion-v1-pilot-seed5-20261206T204530Z` | `targetcold` | 0.8694 | 79.85% | 77.69% | 92.80% |
| 5 | `fusion-v1-pilot-seed5-20261206T204530Z` | `temporal` | 0.6560 | 60.20% | 61.05% | 83.25% |
| 6 | `fusion-v1-pilot-seed6-20261206T211415Z` | `random` | 0.8949 | 81.35% | 81.00% | 89.90% |
| 6 | `fusion-v1-pilot-seed6-20261206T211415Z` | `drugcold` | 0.8805 | 80.55% | 80.48% | 91.50% |
| 6 | `fusion-v1-pilot-seed6-20261206T211415Z` | `targetcold` | 0.8883 | 82.00% | 80.82% | 93.85% |
| 6 | `fusion-v1-pilot-seed6-20261206T211415Z` | `temporal` | 0.6807 | 62.15% | 63.00% | 84.90% |
| 7 | `fusion-v1-pilot-seed7-20261206T211438Z` | `random` | 0.8836 | 80.35% | 80.14% | 90.95% |
| 7 | `fusion-v1-pilot-seed7-20261206T211438Z` | `drugcold` | 0.8687 | 79.40% | 79.47% | 90.20% |
| 7 | `fusion-v1-pilot-seed7-20261206T211438Z` | `targetcold` | 0.8029 | 74.95% | 72.12% | 93.35% |
| 7 | `fusion-v1-pilot-seed7-20261206T211438Z` | `temporal` | 0.6761 | 61.55% | 62.64% | 83.40% |
| 8 | `fusion-v1-pilot-seed8-20261206T211501Z` | `random` | 0.8834 | 79.65% | 80.23% | 90.05% |
| 8 | `fusion-v1-pilot-seed8-20261206T211501Z` | `drugcold` | 0.8820 | 79.30% | 79.11% | 92.55% |
| 8 | `fusion-v1-pilot-seed8-20261206T211501Z` | `targetcold` | 0.8727 | 81.30% | 79.38% | 94.50% |
| 8 | `fusion-v1-pilot-seed8-20261206T211501Z` | `temporal` | 0.6931 | 64.10% | 64.56% | 81.35% |
| 9 | `fusion-v1-pilot-seed9-20261206T211523Z` | `random` | 0.8634 | 78.00% | 79.05% | 86.75% |
| 9 | `fusion-v1-pilot-seed9-20261206T211523Z` | `drugcold` | 0.8822 | 79.90% | 79.89% | 89.25% |
| 9 | `fusion-v1-pilot-seed9-20261206T211523Z` | `targetcold` | 0.8569 | 80.30% | 78.18% | 92.60% |
| 9 | `fusion-v1-pilot-seed9-20261206T211523Z` | `temporal` | 0.6711 | 60.30% | 61.09% | 84.10% |
| 10 | `fusion-v1-pilot-seed10-20261206T211546Z` | `random` | 0.8824 | 80.45% | 79.97% | 91.05% |
| 10 | `fusion-v1-pilot-seed10-20261206T211546Z` | `drugcold` | 0.8793 | 79.90% | 80.17% | 90.55% |
| 10 | `fusion-v1-pilot-seed10-20261206T211546Z` | `targetcold` | 0.8703 | 80.20% | 78.10% | 94.85% |
| 10 | `fusion-v1-pilot-seed10-20261206T211546Z` | `temporal` | 0.6793 | 61.05% | 61.91% | 83.35% |
| 11 | `fusion-v1-pilot-seed11-20261206T211608Z` | `random` | 0.8808 | 80.35% | 80.34% | 91.05% |
| 11 | `fusion-v1-pilot-seed11-20261206T211608Z` | `drugcold` | 0.8702 | 77.75% | 77.45% | 91.15% |
| 11 | `fusion-v1-pilot-seed11-20261206T211608Z` | `targetcold` | 0.8747 | 79.90% | 78.68% | 94.45% |
| 11 | `fusion-v1-pilot-seed11-20261206T211608Z` | `temporal` | 0.6684 | 62.35% | 63.09% | 82.80% |
| 12 | `fusion-v1-pilot-seed12-20261206T211631Z` | `random` | 0.8806 | 80.55% | 80.14% | 89.45% |
| 12 | `fusion-v1-pilot-seed12-20261206T211631Z` | `drugcold` | 0.8795 | 79.95% | 79.76% | 89.50% |
| 12 | `fusion-v1-pilot-seed12-20261206T211631Z` | `targetcold` | 0.8807 | 81.60% | 80.37% | 93.70% |
| 12 | `fusion-v1-pilot-seed12-20261206T211631Z` | `temporal` | 0.6963 | 61.90% | 62.75% | 86.35% |
| 13 | `fusion-v1-pilot-seed13-20261206T211653Z` | `random` | 0.8741 | 79.90% | 80.17% | 90.30% |
| 13 | `fusion-v1-pilot-seed13-20261206T211653Z` | `drugcold` | 0.8711 | 79.35% | 79.93% | 88.45% |
| 13 | `fusion-v1-pilot-seed13-20261206T211653Z` | `targetcold` | 0.8461 | 78.75% | 76.18% | 92.25% |
| 13 | `fusion-v1-pilot-seed13-20261206T211653Z` | `temporal` | 0.6580 | 59.15% | 60.11% | 81.15% |
| 14 | `fusion-v1-pilot-seed14-20261206T211716Z` | `random` | 0.8689 | 78.70% | 78.93% | 89.70% |
| 14 | `fusion-v1-pilot-seed14-20261206T211716Z` | `drugcold` | 0.8845 | 80.00% | 80.27% | 92.60% |
| 14 | `fusion-v1-pilot-seed14-20261206T211716Z` | `targetcold` | 0.8701 | 79.85% | 76.51% | 96.05% |
| 14 | `fusion-v1-pilot-seed14-20261206T211716Z` | `temporal` | 0.6772 | 61.60% | 62.45% | 82.20% |
| 15 | `fusion-v1-pilot-seed15-20261206T211739Z` | `random` | 0.8919 | 80.90% | 80.43% | 90.90% |
| 15 | `fusion-v1-pilot-seed15-20261206T211739Z` | `drugcold` | 0.8839 | 80.05% | 80.06% | 89.90% |
| 15 | `fusion-v1-pilot-seed15-20261206T211739Z` | `targetcold` | 0.8728 | 79.30% | 76.63% | 93.80% |
| 15 | `fusion-v1-pilot-seed15-20261206T211739Z` | `temporal` | 0.6545 | 60.00% | 60.85% | 81.35% |
| 16 | `fusion-v1-pilot-seed16-20261206T211803Z` | `random` | 0.8714 | 78.45% | 78.88% | 88.55% |
| 16 | `fusion-v1-pilot-seed16-20261206T211803Z` | `drugcold` | 0.8631 | 78.90% | 79.53% | 89.45% |
| 16 | `fusion-v1-pilot-seed16-20261206T211803Z` | `targetcold` | 0.8812 | 80.50% | 77.34% | 94.25% |
| 16 | `fusion-v1-pilot-seed16-20261206T211803Z` | `temporal` | 0.6380 | 57.60% | 58.55% | 79.70% |
| 17 | `fusion-v1-pilot-seed17-20261206T211826Z` | `random` | 0.8789 | 79.30% | 79.23% | 89.60% |
| 17 | `fusion-v1-pilot-seed17-20261206T211826Z` | `drugcold` | 0.8842 | 79.40% | 79.45% | 91.15% |
| 17 | `fusion-v1-pilot-seed17-20261206T211826Z` | `targetcold` | 0.8701 | 81.05% | 78.74% | 93.90% |
| 17 | `fusion-v1-pilot-seed17-20261206T211826Z` | `temporal` | 0.7045 | 63.85% | 64.69% | 82.80% |
| 18 | `fusion-v1-pilot-seed18-20261206T211850Z` | `random` | 0.8816 | 80.40% | 81.05% | 91.60% |
| 18 | `fusion-v1-pilot-seed18-20261206T211850Z` | `drugcold` | 0.8640 | 78.15% | 78.34% | 88.65% |
| 18 | `fusion-v1-pilot-seed18-20261206T211850Z` | `targetcold` | 0.8733 | 80.10% | 79.78% | 93.00% |
| 18 | `fusion-v1-pilot-seed18-20261206T211850Z` | `temporal` | 0.6752 | 59.55% | 60.49% | 86.10% |
| 19 | `fusion-v1-pilot-seed19-20261206T211913Z` | `random` | 0.8841 | 80.05% | 79.91% | 90.15% |
| 19 | `fusion-v1-pilot-seed19-20261206T211913Z` | `drugcold` | 0.8708 | 79.15% | 79.28% | 88.85% |
| 19 | `fusion-v1-pilot-seed19-20261206T211913Z` | `targetcold` | 0.8795 | 80.90% | 78.78% | 94.80% |
| 19 | `fusion-v1-pilot-seed19-20261206T211913Z` | `temporal` | 0.6840 | 62.45% | 63.42% | 84.70% |
| 20 | `fusion-v1-pilot-seed20-20261206T211937Z` | `random` | 0.8629 | 77.30% | 78.00% | 90.25% |
| 20 | `fusion-v1-pilot-seed20-20261206T211937Z` | `drugcold` | 0.8933 | 81.35% | 81.43% | 90.95% |
| 20 | `fusion-v1-pilot-seed20-20261206T211937Z` | `targetcold` | 0.8706 | 80.25% | 78.07% | 93.60% |
| 20 | `fusion-v1-pilot-seed20-20261206T211937Z` | `temporal` | 0.6876 | 61.45% | 62.08% | 87.15% |

### Temporal Pilot Discrepancy Check (`0.6465` vs. `0.7084`, `n = 20`)

- Observed 20-seed `temporal` test ROC-AUC range: `[0.6380, 0.7045]` (mean `0.6763`, SD `0.0169`).
- Seed-42 local 5k reproduction (`0.6465`): inside the observed 20-seed pilot range.
- Original recorded Week 12 pilot (`0.7084`): outside the observed 20-seed pilot range.
