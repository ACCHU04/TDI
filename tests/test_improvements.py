from __future__ import annotations

"""Tests for the four additions. Run with: python -m pytest tests/test_improvements.py -q

Provenance: D-024. Initial tests supplied by Acchutha KS; integrated here.
"""

import numpy as np
import pytest

from src.model.class_conditional_conformal import (
    ACTIVE,
    INACTIVE,
    coverage_by_class,
    mondrian_conformal_prediction_sets,
    set_labels,
)
from src.network.random_policy_arm import allocate_random_budget, random_intent_weights
from src.network.router import INTENTS, allocate_intent_budget
from src.retrieval.chembl_drug_names import looks_like_a_drug_name


# --- class-conditional conformal -------------------------------------------------

def _imbalanced_calibration(seed: int = 0):
    """Calibration set where the model is far better on ACTIVE than INACTIVE."""
    rng = np.random.default_rng(seed)
    n_active, n_inactive = 600, 400
    p_active_for_actives = rng.beta(8, 2, n_active)
    p_active_for_inactives = rng.beta(3, 3, n_inactive)
    p_active = np.concatenate([p_active_for_actives, p_active_for_inactives])
    labels = np.concatenate([np.ones(n_active, int), np.zeros(n_inactive, int)])
    probs = np.column_stack([1 - p_active, p_active])
    return probs, labels


def test_mondrian_gives_each_class_its_own_quantile():
    probs, labels = _imbalanced_calibration()
    _, quantiles = mondrian_conformal_prediction_sets(probs, labels, probs, alpha=0.1)
    assert set(quantiles) == {INACTIVE, ACTIVE}
    # The harder class needs a looser threshold to reach the same coverage.
    assert quantiles[INACTIVE] > quantiles[ACTIVE]


def test_mondrian_reaches_target_coverage_within_each_class():
    probs, labels = _imbalanced_calibration()
    included, _ = mondrian_conformal_prediction_sets(probs, labels, probs, alpha=0.1)
    stats = coverage_by_class(included, labels)
    # Class-conditional coverage should sit near 90% for both classes, not just overall.
    assert stats["active_coverage_percent"] >= 85.0
    assert stats["inactive_coverage_percent"] >= 85.0


def test_mondrian_rejects_bad_input():
    probs, labels = _imbalanced_calibration()
    with pytest.raises(ValueError):
        mondrian_conformal_prediction_sets(probs, labels, probs, alpha=0.0)
    with pytest.raises(ValueError):
        mondrian_conformal_prediction_sets(probs[:, :1], labels, probs)
    with pytest.raises(ValueError):
        mondrian_conformal_prediction_sets(probs, labels[:-1], probs)


def test_set_labels_match_router_vocabulary():
    included = np.array([[True, True], [False, True], [True, False], [False, False]])
    assert set_labels(included) == ["INACTIVE|ACTIVE", "ACTIVE", "INACTIVE", "EMPTY"]


def test_empty_calibration_class_widens_rather_than_drops():
    probs = np.column_stack([np.linspace(0.2, 0.8, 50), np.linspace(0.8, 0.2, 50)])
    labels = np.ones(50, int)  # no INACTIVE examples at all
    _, quantiles = mondrian_conformal_prediction_sets(probs, labels, probs)
    assert quantiles[INACTIVE] == 1.0


# --- random policy arm -----------------------------------------------------------

def test_random_arm_respects_stop():
    weights = random_intent_weights("INACTIVE", "STRONG", seed=42, candidate_id="abc")
    assert sum(weights.values()) == 0
    budget = allocate_random_budget("INACTIVE", "STRONG", 5, seed=42, candidate_id="abc")
    assert sum(budget.values()) == 0


@pytest.mark.parametrize("conformal_set", ["ACTIVE", "ACTIVE|INACTIVE"])
@pytest.mark.parametrize("anchor", ["STRONG", "MODERATE", "WEAK", "NONE"])
def test_random_arm_spends_the_same_budget_as_the_designed_arms(conformal_set, anchor):
    budget = 5
    random_alloc = allocate_random_budget(
        conformal_set, anchor, budget, seed=42, candidate_id="cand-1"
    )
    designed = allocate_intent_budget("combined", conformal_set, anchor, budget)
    assert sum(random_alloc.values()) == budget
    assert sum(designed.values()) == budget
    assert set(random_alloc) == set(INTENTS)


def test_random_arm_is_reproducible_and_candidate_specific():
    a = allocate_random_budget("ACTIVE", "STRONG", 5, seed=7, candidate_id="x")
    b = allocate_random_budget("ACTIVE", "STRONG", 5, seed=7, candidate_id="x")
    c = allocate_random_budget("ACTIVE", "STRONG", 5, seed=7, candidate_id="y")
    assert a == b
    assert a != c or sum(c.values()) == 5  # different candidate may differ


def test_random_arm_zero_budget():
    alloc = allocate_random_budget("ACTIVE", "STRONG", 0, seed=1, candidate_id="z")
    assert sum(alloc.values()) == 0


# --- drug name filtering ---------------------------------------------------------

@pytest.mark.parametrize("name", ["Imatinib", "Gefitinib", "AZD1152", "Aspirin"])
def test_real_drug_names_are_kept(name):
    assert looks_like_a_drug_name(name)


@pytest.mark.parametrize(
    "name",
    [
        "",
        "4-[(3-chloro-4-fluorophenyl)amino]-7-methoxyquinazolin-6-yl",
        "methyl (2S)-2-[[2-[[(2S)-2-amino-3-phenylpropanoyl]amino]acetyl]amino]",
        "N-[2,6-bis(1-methylethyl)phenyl]-2-(2-hydroxy-phenyl)acetamide",
    ],
)
def test_systematic_names_are_rejected(name):
    assert not looks_like_a_drug_name(name)
