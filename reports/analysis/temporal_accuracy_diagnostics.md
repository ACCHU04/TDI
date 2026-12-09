# Temporal Accuracy Diagnostics

Generated: `2026-12-09T03:02:56+00:00`

> Read-only diagnostics on the frozen tuned temporal model. No training or selection.

## Overall

| Set | n | Prevalence | Accuracy | Majority floor | Lift | ROC-AUC |
|---|---:|---:|---:|---:|---:|---:|
| Calibration | 127,926 | 0.6482 | 0.9057 | 0.6482 | +0.2575 | 0.9622 |
| Test | 392,879 | 0.4690 | 0.7193 | 0.5310 | +0.1882 | 0.8022 |

Calibration AUC: overall `0.9622`, 2018 `0.9601` (n=9,901), 2019 `0.9600` (n=9,693), 2015+ `0.9741` (n=60,153).

Test AUC: `0.8022`. AUC drop: `0.1600`.

## Per-year test

| Year | n | Prevalence | Accuracy | Floor | Lift | AUC | New compounds |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2020 | 63,313 | 0.7584 | 0.8120 | 0.7584 | +0.0536 | 0.8477 | 0.9698 |
| 2021 | 112,772 | 0.4081 | 0.6739 | 0.5919 | +0.0820 | 0.7780 | 0.7751 |
| 2022 | 57,195 | 0.7390 | 0.7244 | 0.7390 | -0.0146 | 0.7434 | 0.9760 |
| 2023 | 117,231 | 0.2047 | 0.7236 | 0.7953 | -0.0717 | 0.8237 | 0.5228 |
| 2024 | 30,950 | 0.5411 | 0.6700 | 0.5411 | +0.1289 | 0.7367 | 0.8188 |
| 2025 | 11,418 | 0.6293 | 0.7179 | 0.6293 | +0.0886 | 0.7752 | 0.9841 |

## 2020 boundary

- Temporal cutoff: `2020`.
- Minimum test year: `2020`.
- 2020 is in test: `True`.
- 2020 rows: `63,313`; prevalence `0.7584`; new-compound fraction `0.9698`.
- The 2020 accuracy is a prevalence/boundary effect, not evidence of smooth temporal decay.

## Notes

- Accuracy is not comparable across sets with different prevalence; use the majority floor and AUC.
- Calibration AUC is in-distribution and prevalence-free; test AUC is temporal and prevalence-free.
- No model was trained, selected, or changed by this script.
