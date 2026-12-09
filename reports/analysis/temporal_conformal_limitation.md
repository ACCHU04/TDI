# Temporal Conformal Coverage Limitation

Generated: 2026-12-09

## Statement

Split conformal prediction assumes the calibration and test pairs are exchangeable. The temporal split violates that assumption by construction: calibration is drawn from pre-2020 pairs, while test pairs are from 2020 onward. The nominal 90% marginal coverage guarantee is therefore **void on the temporal split**, not merely weakened. The measured realised coverage is an empirical result, not a guarantee.

This is not a bug in the implementation. It is a substantive limitation of applying split conformal prediction to prospective drug discovery, and it should be reported next to the nominal target rather than omitted.

## Measured realised coverage

| Policy | Nominal | Realised coverage | Mean set size | Empty sets |
|---|---:|---:|---:|---:|
| Fixed tuned Mondrian | 90.00% | 72.53% | 0.984 | 6,357 |
| Walk-forward APS-Mondrian | 90.00% | 87.38% | 1.348 | 1,022 |

Walk-forward coverage by year: `81.59%` (2020), `85.17%` (2021), `84.37%` (2022), `94.22%` (2023), `86.79%` (2024), `87.86%` (2025). The walk-forward policy uses prior-year labels and is a deployment simulation, not a single-shot held-out guarantee.

## Interpretation

- The fixed temporal calibration is badly miscalibrated in realised coverage, so a nominal 90% claim would be misleading.
- APS-Mondrian narrows the gap but does not restore exchangeability; `87.38%` is still below nominal and relies on rolling labels.
- Coverage is not the same as accuracy. The temporal point model remains `71.93%` accurate on test; widening sets does not improve the argmax prediction.
- The correct reporting language is: "On the temporal split, the split-conformal coverage guarantee is not applicable because calibration and test are not exchangeable. We report empirical coverage of X% against a nominal 90% target."

## Evidence

- `reports/analysis/temporal_coverage_by_year.{json,md}`
- `reports/analysis/temporal_walkforward_calibration.{json,md}`
- `reports/analysis/temporal_accuracy_diagnostics.{json,md}`
- `models/fusion_v1_full_tuned_20261208T223122Z`
- `models/fusion_v1_full_walkforward_20261209T023454Z`
