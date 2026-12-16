from collections import deque

import pandas as pd
import pytest

from fmcg.inventory import COLUMNS, Book, reorder, replay
from fmcg.policy import choose, lock_pilot, score


def test_order_terms():
    args = {
        "forecast": [10] * 14,
        "lead": 3,
        "stock": 21,
        "inbound": 20,
        "buffer": 10,
        "shelf_life": 90,
        "pack": 12,
    }
    assert reorder(**args)["quantity"] == 72
    assert reorder(**args, capacity=90)["quantity"] == 48
    assert reorder(**{**args, "stock": 200})["quantity"] == 0
    assert reorder([10] * 14, 2, 0, 0, 999, 10)["quantity"] == 100
    with pytest.raises(ValueError):
        reorder([5] * 7, 2, 0, 0, 0, 10)


def test_fefo():
    b = Book(3, deque([(1, 10), (2, 20)]), {1: 3})
    assert b.sell(11) == (11, 0)
    assert b.receive(1) == (3, 0)
    assert b.receive(2) == (0, 19)
    assert b.sell(100) == (3, 97)


def test_replay_clock_and_penalty():
    state = Book(10, deque([(1, 8)]))
    days = pd.DataFrame(
        {
            "date": pd.date_range("2015-01-02", periods=7),
            "open": 1,
            "demand_units": 6,
            "target_observed": True,
            "unit_price": 4.5,
        }
    )

    def run(d, penalty):
        rows = replay(
            state, list(d.itertuples()), 2, {pd.Timestamp("2015-01-01"): [6] * 14}, 1, 0, penalty, 0.02
        )
        return pd.DataFrame(rows, columns=COLUMNS)

    a = run(days, 2)
    assert a.received.iloc[2] == 46 and a.expired.iloc[1] == 2
    assert state.stock == 8 and not state.orders
    b = run(days, 4)
    assert b.ordered.equals(a.ordered) and b.shortage_cost.sum() == 2 * a.shortage_cost.sum()
    days.loc[5, "demand_units"] += 111
    assert run(days, 2).iloc[:5].equals(a.iloc[:5])
    with pytest.raises(ValueError):
        score(a.assign(eligible=False), ["category"])


def test_selection_and_infeasibility():
    options = pd.DataFrame(
        {
            "category": "tea",
            "model": "m",
            "phase": ["selection"] * 3 + ["test"],
            "scenario": "base",
            "multiplier": [0, 1, 2, 3],
            "expired": 0,
            "cost": [1, 6, 5, 0],
            "service": [0.9, 0.99, 0.95, 1],
        }
    )
    assert choose(options).multiplier.iloc[0] == 2
    assert choose(options, 1).multiplier.iloc[0] == 1
    assert (
        lock_pilot(pd.DataFrame([{"delta_lost": -5, "delta_cost": 1, "delta_expired": 0, "cycles": 16}]))
        is None
    )


def test_delay_keeps_short_life_cap():
    for lead in [4, 5]:
        assert reorder([10] * 14, lead, 0, 0, 500, 10)["quantity"] == 100
