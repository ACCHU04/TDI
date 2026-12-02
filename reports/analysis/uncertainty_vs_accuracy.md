# Does the conformal state predict accuracy?

Computed from the committed baseline prediction files. `point_accuracy` is how often the point prediction matched the true label; `set_coverage` is how often the true label was inside the prediction set (trivially 100% for two-label sets).

Provenance: D-024. The analysis script and its initial implementation were supplied by Acchutha KS; the script and results were integrated and documented in this repository.

## random split  (n = 2,000)

| Conformal set | n | Share of test | Point accuracy | Set coverage |
|---|---:|---:|---:|---:|
| {INACTIVE} | 692 | 34.6% | 87.4% | 87.4% |
| {ACTIVE} | 466 | 23.3% | 76.0% | 76.0% |
| {both} - uncertain | 842 | 42.1% | 62.9% | 100.0% |

Signal gap (best singleton minus uncertain): **24.5 percentage points**

## drugcold split  (n = 2,000)

| Conformal set | n | Share of test | Point accuracy | Set coverage |
|---|---:|---:|---:|---:|
| {INACTIVE} | 694 | 34.7% | 86.2% | 86.2% |
| {ACTIVE} | 419 | 20.9% | 73.0% | 73.0% |
| {both} - uncertain | 887 | 44.4% | 57.4% | 100.0% |

Signal gap (best singleton minus uncertain): **28.8 percentage points**

## targetcold split  (n = 2,000)

| Conformal set | n | Share of test | Point accuracy | Set coverage |
|---|---:|---:|---:|---:|
| {INACTIVE} | 712 | 35.6% | 90.2% | 90.2% |
| {ACTIVE} | 259 | 12.9% | 74.1% | 74.1% |
| {both} - uncertain | 1,029 | 51.5% | 65.4% | 100.0% |

Signal gap (best singleton minus uncertain): **24.8 percentage points**

## temporal split  (n = 2,000)

| Conformal set | n | Share of test | Point accuracy | Set coverage |
|---|---:|---:|---:|---:|
| {INACTIVE} | 252 | 12.6% | 60.3% | 60.3% |
| {ACTIVE} | 595 | 29.8% | 60.8% | 60.8% |
| {both} - uncertain | 1,153 | 57.6% | 54.7% | 100.0% |

Signal gap (best singleton minus uncertain): **6.1 percentage points**
