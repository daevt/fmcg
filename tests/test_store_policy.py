from itertools import product

import pandas as pd
import pytest

from fmcg.store_policy import apply_rules, bootstrap, solve_category


def fixture():
    data = []
    for store, values in [
        (1, [(1, 9, 3, 30), (2, 10, 5, 34), (0.5, 7, 1, 24)]),
        (2, [(1, 9, 2, 36), (2, 10, 4, 42), (0.5, 8, 0, 26)]),
    ]:
        for multiplier, served, expired, cost in values:
            data.append(
                {
                    "phase": "selection",
                    "category": "short_life",
                    "store": store,
                    "lead": 3,
                    "regular_lead": 3,
                    "model": "lightgbm",
                    "scenario": "base",
                    "multiplier": multiplier,
                    "served": served,
                    "cycles": 10,
                    "expired": expired,
                    "cost": cost,
                }
            )
    return pd.DataFrame(data)


@pytest.mark.parametrize("target", [0.80, 0.95])
def test_milp_matches_exhaustive_search_and_hard_waste_budget(target):
    grid = fixture()
    pairs = list(product(grid.iloc[:3].itertuples(), grid.iloc[3:].itertuples()))
    allowed = [(a.served + b.served, a.cost + b.cost) for a, b in pairs if a.expired + b.expired <= 5]
    threshold = min(target * 20, max(served for served, _ in allowed))
    best = min(cost for served, cost in allowed if served >= threshold)
    result, report = solve_category(grid.sample(frac=1, random_state=8), target)
    assert result.cost.sum() == best and result.expired.sum() <= 5
    assert report["target_feasible"] == (target == 0.80)
    assert result.store.nunique() == len(result) == 2
    with pytest.raises(ValueError, match="selection"):
        solve_category(grid.assign(phase="test"))


def test_frozen_express_stress_and_paired_week_resampling():
    raw = []
    for cycle in (0, 1):
        for scenario, lead in (("base", 3), ("express", 2), ("penalty", 3), ("delay", 4)):
            raw.append(
                {
                    "phase": "test",
                    "store": 1,
                    "category": "short_life",
                    "model": "lightgbm",
                    "scenario": scenario,
                    "multiplier": 1,
                    "regular_lead": 3,
                    "lead": lead,
                    "start": cycle,
                    "cycle": cycle,
                    "demand": 20,
                    "sold": 19,
                    "lost": 1,
                    "expired": 0,
                    "open": 7,
                    "orders": 1,
                    "stockout": 1,
                    "cycles": 1,
                    "served": 0,
                    "holding_cost": lead + cycle,
                    "expiry_cost": 0,
                    "shortage_cost": 4 if scenario == "penalty" else 2,
                }
            )
    weekly = pd.DataFrame(raw)
    rules = weekly.iloc[[0, 0, 1]].assign(policy=["reference", "category", "store"])
    results = apply_rules(weekly, rules)
    faster = results[results.policy.eq("store")]
    assert faster[faster.stress.eq("delay")].lead.eq(3).all()
    assert faster[faster.stress.eq("penalty")].shortage_cost.eq(4).all()
    assert faster[faster.stress.eq("base")].express_orders.eq(1).all()
    interval = bootstrap(results, draws=100)
    costs = interval[interval.metric.eq("cost")]
    assert costs[["delta", "p025", "p975"]].eq(-2).all().all()
    pd.testing.assert_frame_equal(interval, bootstrap(results, draws=100))
