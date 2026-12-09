# Walk-Forward Temporal Calibration

Generated UTC: `2026-12-09T02:33:36+00:00`

> [!NOTE]
> Each year is calibrated on 2019 plus earlier test years only. The
> tuned model is fixed; only calibration is updated. These results are
> a deployment simulation, not a clean single-shot held-out estimate.

## Coverage by year

| Year | N | Current Mondrian | WF APS-Mondrian (fixed T) | WF APS-Mondrian (refit T) | WF 1p-Mondrian (refit T) |
|---:|---:|---:|---:|---:|---:|
| 2020 | 63,313 | 77.56% | 81.59% | 81.59% | 77.58% |
| 2021 | 112,772 | 69.47% | 85.17% | 85.17% | 85.17% |
| 2022 | 57,195 | 68.33% | 84.37% | 84.37% | 84.37% |
| 2023 | 117,231 | 76.93% | 94.22% | 94.22% | 94.22% |
| 2024 | 30,950 | 66.07% | 86.79% | 86.79% | 86.79% |
| 2025 | 11,418 | 68.27% | 87.86% | 87.86% | 87.86% |

## Overall

| Method | Coverage | Mean set size | Empty | Two-label |
|---|---:|---:|---:|---:|
| `current_mondrian_1p` | 72.53% | 0.984 | 6,357 | 0 |
| `wf_aps_mondrian_fixedT` | 87.38% | 1.348 | 1,022 | 137,850 |
| `wf_aps_mondrian_refitT` | 87.38% | 1.348 | 1,022 | 137,850 |
| `wf_mondrian_1p_refitT` | 86.74% | 1.338 | 881 | 133,737 |

## Set size by year

| Year | Current set size | WF APS-Mondrian (fixed T) | WF APS-Mondrian (refit T) | WF empty (refit T) | WF two-label (refit T) |
|---:|---:|---:|---:|---:|---:|
| 2020 | 0.985 | 1.049 | 1.049 | 1,022 | 4,113 |
| 2021 | 0.983 | 1.338 | 1.338 | 0 | 38,081 |
| 2022 | 0.985 | 1.416 | 1.416 | 0 | 23,785 |
| 2023 | 0.984 | 1.449 | 1.449 | 0 | 52,678 |
| 2024 | 0.981 | 1.457 | 1.457 | 0 | 14,131 |
| 2025 | 0.983 | 1.443 | 1.443 | 0 | 5,062 |

## Calibration pools

| Year | Pool rows | Refit temperature | APS quantiles | 1p quantiles |
|---:|---:|---:|---|---|
| 2020 | 9,693 | 1.0488 | `[0.8294898278545654, 0.49976965507149756]` | `[0.6589796557091308, 0.3132946551603455]` |
| 2021 | 73,006 | 1.6690 | `[0.9011233650579636, 0.7870560151395785]` | `[0.8022467301159273, 0.574112030279157]` |
| 2022 | 185,778 | 2.4964 | `[0.8827666491823969, 0.7903473578842711]` | `[0.7655332983647937, 0.5806947157685423]` |
| 2023 | 242,973 | 2.6203 | `[0.880101730926379, 0.8048719558260249]` | `[0.7602034618527581, 0.6097439116520498]` |
| 2024 | 360,204 | 2.5287 | `[0.8659398300038326, 0.8075557788728311]` | `[0.7318796600076651, 0.6151115577456623]` |
| 2025 | 391,154 | 2.5754 | `[0.8653862386068873, 0.8094006552607085]` | `[0.7307724772137747, 0.618801310521417]` |

## Files

- Artifact: `E:\Project\Trust_DTI\models\fusion_v1_full_tuned_20261208T223122Z`
