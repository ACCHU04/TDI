from __future__ import annotations

"""A random-allocation control arm for the retrieval experiment.

Provenance: D-024. Initial implementation by Acchutha KS; integrated and tested
in this repository.

Why this exists
---------------
``src/network/router.py`` defines four strategies: fixed, uncertainty_only,
disease_only and combined. None of them is a random control.

Without one, a result showing "combined beats fixed" has an obvious alternative
explanation: that *any* non-uniform split of the document budget would beat the
fixed split, and the uncertainty signal contributed nothing. A random arm that
spends the same budget across the same intents separates "allocating differently"
from "allocating better". If combined beats random, the uncertainty signal is doing
work. If it does not, that is a real and reportable finding.

This is cheap to add and closes the most obvious methodological objection to the
central experiment.

Design constraints, kept deliberately
-------------------------------------
* Same total budget per candidate as every other arm, so the comparison stays
  matched. This is the property the whole evaluation rests on.
* INACTIVE_ONLY still routes to STOP and receives zero documents. Giving the random
  arm budget where the other arms get none would make it an unfair comparison in the
  opposite direction.
* Deterministic given a seed and a candidate id, so a rerun reproduces the same
  allocation. A control arm that cannot be reproduced is not a control.

Integration
-----------
In ``src/network/router.py`` add "random" to STRATEGIES::

    STRATEGIES = ("fixed", "uncertainty_only", "disease_only", "combined", "random")

Then in the retrieval runner, dispatch on the strategy name::

    from src.network.random_policy_arm import allocate_random_budget

    if strategy == "random":
        budget = allocate_random_budget(
            conformal_set, anchor_tier, budget=cap,
            seed=args.seed, candidate_id=candidate["candidate_id"],
        )
    else:
        budget = allocate_intent_budget(strategy, conformal_set, anchor_tier, cap)

Report it alongside the other four arms in the evaluation table.
"""

import hashlib

import numpy as np

from src.network.router import INTENTS, parse_conformal_state, validate_anchor_tier


def _candidate_rng(seed: int, candidate_id: str) -> np.random.Generator:
    """Stable per-candidate generator: same seed and id give the same allocation."""
    digest = hashlib.sha256(f"{seed}|{candidate_id}".encode()).digest()
    return np.random.default_rng(int.from_bytes(digest[:8], "big"))


def random_intent_weights(
    conformal_set: str,
    anchor_tier: str,
    seed: int,
    candidate_id: str,
) -> dict[str, int]:
    """Random non-negative weights over the four intents, or all zero for STOP.

    Weights are drawn once per candidate and are reproducible from the seed.
    """
    state = parse_conformal_state(conformal_set)
    validate_anchor_tier(anchor_tier)

    if state == "INACTIVE_ONLY":
        return {intent: 0 for intent in INTENTS}

    rng = _candidate_rng(seed, candidate_id)
    # Dirichlet gives a random split that still sums to the same total, which keeps
    # the arm comparable to the hand-designed weight vectors in router.py.
    draw = rng.dirichlet(np.ones(len(INTENTS)))
    weights = {intent: int(round(float(w) * 100)) for intent, w in zip(INTENTS, draw)}
    if sum(weights.values()) == 0:
        weights[INTENTS[0]] = 1
    return weights


def allocate_random_budget(
    conformal_set: str,
    anchor_tier: str,
    budget: int,
    seed: int,
    candidate_id: str,
) -> dict[str, int]:
    """Allocate an integer document budget at random across intents.

    Mirrors the largest-remainder method in
    ``src/network/router.py::allocate_intent_budget`` so the two arms differ only in
    where the weights come from, never in how a weight becomes a document count.
    """
    if not isinstance(budget, int) or budget < 0:
        raise ValueError("budget must be a non-negative integer.")

    weights = random_intent_weights(conformal_set, anchor_tier, seed, candidate_id)
    total = sum(weights.values())
    if total == 0 or budget == 0:
        return {intent: 0 for intent in INTENTS}

    raw = {intent: budget * weight / total for intent, weight in weights.items()}
    allocated = {intent: int(raw[intent]) for intent in INTENTS}
    remaining = budget - sum(allocated.values())

    order = sorted(
        INTENTS,
        key=lambda intent: (
            raw[intent] - allocated[intent],
            weights[intent],
            -INTENTS.index(intent),
        ),
        reverse=True,
    )
    for intent in order[:remaining]:
        allocated[intent] += 1

    return allocated
