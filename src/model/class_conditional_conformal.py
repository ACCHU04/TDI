from __future__ import annotations

"""Class-conditional (Mondrian) split conformal prediction.

Provenance: D-024. Initial implementation by Acchutha KS; integrated and tested
in this repository.

Why this exists
---------------
``src/model/evaluate_dti_baseline.py::split_conformal_prediction_sets`` computes one
nonconformity quantile over the whole calibration set. That gives *marginal*
coverage: correct on average across all pairs, with no promise for either class
separately.

The Week 12 run shows what that costs. On the temporal split, Fusion V1 reached
80.72% overall coverage, but split 95.19% for ACTIVE and 67.98% for INACTIVE. The
average hides a class that is badly under-covered, and INACTIVE under-coverage is
exactly what matters for the router: a pair wrongly placed in a confident INACTIVE
set is routed to STOP and never retrieves any evidence at all.

Mondrian conformal prediction fixes this by computing a separate quantile per class.
Coverage then holds within each class rather than only on average.

Reference
---------
Class-conditional and cluster-conditional conformal prediction for DTI is published
work - see Rakhshaninejad et al., "Conformal Prediction for Uncertainty Estimation in
Drug-Target Interaction Prediction" (2025), which is already in the Week 1 reading
folder. Cite it; do not present this as novel.

Integration
-----------
In ``src/model/evaluate_dti_baseline.py``, keep the existing marginal version and add
this one alongside, so the report can compare them::

    from src.model.class_conditional_conformal import (
        mondrian_conformal_prediction_sets, coverage_by_class,
    )

    marginal_sets, q_marginal = split_conformal_prediction_sets(
        calib_proba, calib_y, test_proba, alpha=args.alpha
    )
    mondrian_sets, q_by_class = mondrian_conformal_prediction_sets(
        calib_proba, calib_y, test_proba, alpha=args.alpha
    )

    metrics["conformal_diagnostic"]["mondrian"] = {
        "alpha": args.alpha,
        "quantile_inactive": q_by_class[0],
        "quantile_active": q_by_class[1],
        **coverage_by_class(mondrian_sets, test_y),
    }

Report both. The honest claim is "marginal coverage held but class coverage did not,
so we also evaluated a class-conditional variant", not "we fixed it".
"""

import math

import numpy as np

# Class column order matches evaluate_dti_baseline: [INACTIVE, ACTIVE].
INACTIVE, ACTIVE = 0, 1


def _validate(
    calibration_probabilities: np.ndarray,
    calibration_labels: np.ndarray,
    evaluation_probabilities: np.ndarray,
    alpha: float,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    p_cal = np.asarray(calibration_probabilities, dtype=float)
    y_cal = np.asarray(calibration_labels, dtype=int).reshape(-1)
    p_eval = np.asarray(evaluation_probabilities, dtype=float)

    if not 0.0 < alpha < 1.0:
        raise ValueError("alpha must be strictly between 0 and 1.")
    if p_cal.ndim != 2 or p_cal.shape[1] != 2:
        raise ValueError("Calibration probabilities must have shape (n, 2).")
    if p_eval.ndim != 2 or p_eval.shape[1] != 2:
        raise ValueError("Evaluation probabilities must have shape (n, 2).")
    if len(p_cal) != len(y_cal) or not len(y_cal):
        raise ValueError("Calibration labels must match a non-empty calibration set.")
    if not np.isfinite(p_cal).all() or not np.isfinite(p_eval).all():
        raise ValueError("Probabilities must be finite.")
    if np.any((y_cal < 0) | (y_cal > 1)):
        raise ValueError("Labels must be 0 (INACTIVE) or 1 (ACTIVE).")
    if np.any((p_cal < 0) | (p_cal > 1)) or np.any((p_eval < 0) | (p_eval > 1)):
        raise ValueError("Probabilities must lie in [0, 1].")
    return p_cal, y_cal, p_eval


def _quantile(scores: np.ndarray, alpha: float) -> float:
    """Finite-sample conformal quantile, same convention as the marginal version."""
    n = len(scores)
    if n == 0:
        # No calibration data for this class: include it everywhere rather than
        # silently excluding it. A wider set is honest; a missing class is not.
        return 1.0
    rank = int(math.ceil((n + 1) * (1.0 - alpha)))
    if rank > n:
        return 1.0
    return float(np.partition(scores, rank - 1)[rank - 1])


def mondrian_conformal_prediction_sets(
    calibration_probabilities: np.ndarray,
    calibration_labels: np.ndarray,
    evaluation_probabilities: np.ndarray,
    alpha: float = 0.1,
) -> tuple[np.ndarray, dict[int, float]]:
    """Return class-inclusion sets using one nonconformity quantile per class.

    A class is included in a pair's prediction set when that class's own
    nonconformity score falls below that class's own calibration quantile.

    Returns ``(included, quantiles)`` where ``included`` has shape (n_eval, 2) in
    column order [INACTIVE, ACTIVE], and ``quantiles`` maps class index to q-hat.

    Coverage guarantees rely on exchangeability within each class. Grouped and
    temporal splits may violate that, exactly as for the marginal version. This
    function does not establish those assumptions.
    """
    p_cal, y_cal, p_eval = _validate(
        calibration_probabilities, calibration_labels, evaluation_probabilities, alpha
    )

    quantiles: dict[int, float] = {}
    included = np.zeros_like(p_eval, dtype=bool)

    for klass in (INACTIVE, ACTIVE):
        mask = y_cal == klass
        # Nonconformity for a calibration point of this class: 1 - p(true class).
        scores = 1.0 - p_cal[mask, klass]
        q_hat = _quantile(scores, alpha)
        quantiles[klass] = q_hat
        included[:, klass] = (1.0 - p_eval[:, klass]) <= q_hat + 1e-12

    return included, quantiles


def coverage_by_class(included: np.ndarray, labels: np.ndarray) -> dict[str, float]:
    """Empirical coverage overall and per class, plus set-size diagnostics."""
    inc = np.asarray(included, dtype=bool)
    y = np.asarray(labels, dtype=int).reshape(-1)
    if inc.ndim != 2 or inc.shape[1] != 2:
        raise ValueError("included must have shape (n, 2).")
    if len(inc) != len(y):
        raise ValueError("included and labels must have the same length.")

    covered = inc[np.arange(len(y)), y]
    sizes = inc.sum(axis=1)

    def _pct(mask: np.ndarray) -> float:
        return float(covered[mask].mean() * 100) if mask.any() else float("nan")

    return {
        "empirical_coverage_percent": float(covered.mean() * 100),
        "active_coverage_percent": _pct(y == ACTIVE),
        "inactive_coverage_percent": _pct(y == INACTIVE),
        "mean_prediction_set_size": float(sizes.mean()),
        "empty_set_count": int((sizes == 0).sum()),
        "singleton_set_count": int((sizes == 1).sum()),
        "two_label_set_count": int((sizes == 2).sum()),
    }


def set_labels(included: np.ndarray) -> list[str]:
    """Render sets in the same string form the pipeline already uses.

    Produces "ACTIVE", "INACTIVE", "INACTIVE|ACTIVE", or "EMPTY".
    ``src/network/router.py::parse_conformal_state`` accepts the first three.
    """
    out = []
    for row in np.asarray(included, dtype=bool):
        if row[INACTIVE] and row[ACTIVE]:
            out.append("INACTIVE|ACTIVE")
        elif row[ACTIVE]:
            out.append("ACTIVE")
        elif row[INACTIVE]:
            out.append("INACTIVE")
        else:
            # Mondrian sets can be empty where marginal sets cannot. An empty set
            # means neither class is plausible at this alpha - report it, never
            # silently coerce it to a label.
            out.append("EMPTY")
    return out
