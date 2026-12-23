"""Network setup fees, selection cutoffs and binding limits."""

import pandas as pd
import pytest

from fmcg.budget import optimize
from fmcg.finance import Terms


def grid():
    rows = []
    for phase, weeks in [("selection", 16), ("test", 8)]:
        for store in [1, 2]:
            for category in ["short_life", "long_life"]:
                for change in [False, True]:
                    express = change and category == "short_life"
                    lost = 0 if change else (10 if store == 1 else 5) * weeks
                    rows.append(
                        {
                            "phase": phase,
                            "store": store,
                            "category": category,
                            "model": "lightgbm",
                            "lead": 2 if express else 3,
                            "regular_lead": 3,
                            "scenario": "express" if express else "base",
                            "multiplier": 2 if change else 1,
                            "cycles": weeks,
                            "served": weeks if change else weeks // 2,
                            "service": 1.0 if change else 0.5,
                            "express_orders": weeks if express else 0,
                            "lost": lost,
                            "expired": weeks,
                            "demand": 100 * weeks,
                            "holding_cost": 0,
                            "expiry_cost": 0,
                        }
                    )
    return pd.DataFrame(rows)


def plan(frame, *, investment=200, express_fee=0, budget=500, stores=2, target=0.5, expiry=1):
    terms = Terms(investment=investment, express_fee=express_fee)
    return optimize(frame, "lightgbm", terms, budget, stores, target, expiry)


def test_one_setup_per_store_and_eight_week_objective():
    data = grid()
    result = plan(data)
    assert result["status"] == "optimal"
    assert result["test"]["changed_stores"] == 1
    assert result["test"]["invested"] == 200
    assert result["expected_net"] == result["test"]["net"] == 120
    assert [r["store"] for r in result["rules"] if r["changed"]] == [1, 1]
    assert plan(data, express_fee=30)["test"]["changed_stores"] == 0
    assert plan(data, budget=199)["test"]["changed_stores"] == 0
    assert plan(data, stores=1, investment=0)["test"]["changed_stores"] == 1


def test_target_shortfall_and_hard_expiry_limit():
    data = grid()
    result = plan(data, budget=0, target=0.95)
    assert result["status"] == "below_target"
    assert result["selection"]["service"] == 0.5
    assert result["test"]["roi"] is None
    assert plan(data, expiry=0)["status"] == "infeasible"
    forced = plan(data, target=1)
    assert forced["selection"]["service"] == 1
    assert forced["test"]["changed_stores"] == 2


def test_future_outcomes_cannot_change_rules():
    data = grid()
    original = plan(data)
    data.loc[data.phase.eq("test") & data.multiplier.eq(2), "lost"] = 400
    changed = plan(data)
    assert changed["test"]["net"] < 0
    assert changed["expected_net"] == original["expected_net"]
    assert [r["changed"] for r in changed["rules"]] == [r["changed"] for r in original["rules"]]
    with pytest.raises(ValueError, match="Missing evaluation"):
        plan(data[data.phase == "selection"])
