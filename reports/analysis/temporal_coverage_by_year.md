# Temporal Fusion V1 Coverage Diagnostics

Generated UTC: `2026-12-09T02:22:29+00:00`

> [!NOTE]
> Read-only diagnostics on the fixed temporal test partition. No model
> selection or refitting uses these results.

## Test performance by year

| Year | N | Active | Tuned ROC-AUC | Baseline ROC-AUC | Tuned acc. | Baseline acc. | Tuned Mondrian | Baseline Mondrian | Tuned empty | Baseline empty |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2020 | 63,313 | 75.8% | 0.8477 | 0.8600 | 81.20% | 81.37% | 77.56% | 79.24% | 939 | 2,125 |
| 2021 | 112,772 | 40.8% | 0.7780 | 0.7815 | 67.39% | 67.87% | 69.47% | 66.33% | 1,891 | 4,778 |
| 2022 | 57,195 | 73.9% | 0.7434 | 0.7617 | 72.44% | 73.73% | 68.33% | 71.07% | 883 | 2,314 |
| 2023 | 117,231 | 20.5% | 0.8237 | 0.8095 | 72.36% | 70.56% | 76.93% | 69.26% | 1,874 | 5,398 |
| 2024 | 30,950 | 54.1% | 0.7367 | 0.7478 | 67.00% | 67.77% | 66.07% | 65.52% | 576 | 1,400 |
| 2025 | 11,418 | 62.9% | 0.7752 | 0.7909 | 71.79% | 72.81% | 68.27% | 70.06% | 194 | 489 |

## Tuned confidence bins

| Confidence | N | Accuracy | Active rate | Mondrian coverage | Mean set size | Empty |
|---|---:|---:|---:|---:|---:|---:|
| 0.50-0.60 | 38,820 | 52.51% | 37.2% | 62.78% | 1.000 | 0 |
| 0.60-0.70 | 40,866 | 57.32% | 38.4% | 53.35% | 0.844 | 6,357 |
| 0.70-0.80 | 48,649 | 62.27% | 40.0% | 62.27% | 1.000 | 0 |
| 0.80-0.90 | 66,904 | 68.62% | 43.5% | 68.62% | 1.000 | 0 |
| 0.90-0.95 | 53,594 | 74.73% | 48.8% | 74.73% | 1.000 | 0 |
| 0.95-0.99 | 83,556 | 81.50% | 54.6% | 81.50% | 1.000 | 0 |
| >=0.99 | 60,490 | 89.98% | 55.9% | 89.98% | 1.000 | 0 |

## Headline

- Tuned overall: ROC-AUC `0.8022`, accuracy `71.93%`, Mondrian coverage `72.53%`.
- Baseline overall: ROC-AUC `0.8030`, accuracy `71.84%`, Mondrian coverage `70.02%`.
- Coverage is below nominal `90%`; the by-year table shows whether the
  failure is concentrated after a particular year or spread across all years.

## Files

- Tuned artifact: `E:\Project\Trust_DTI\models\fusion_v1_full_tuned_20261208T223122Z`
- Baseline artifact: `E:\Project\Trust_DTI\models\fusion_v1_full`
