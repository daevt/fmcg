import pandas as pd
import pytest

from fmcg.finance import Terms, compare, ranked, summary


def example():
    return pd.DataFrame(
        [
            {
                "store": 1,
                "category": cat,
                "model": "lightgbm",
                "multiplier": 1.0,
                "lead": 2,
                "holding_cost": 100,
                "expiry_cost": 30,
                "lost": 25,
                "expired": 2,
                "served": 6,
                "cycles": 8,
                "demand": 400,
                "service": 0.75,
                "express_orders": 0,
            }
            for cat in ["short_life", "long_life"]
        ]
    )


def test_fee_applies_once():
    a = example()
    b = a.assign(lead=1, multiplier=2.0, lost=5, express_orders=4, holding_cost=110)
    r = compare(a, b, Terms(investment=50))
    s = summary(r)
    assert s["changed_stores"] == 1 and s["gross"] == 60 and s["net"] == 10 and s["roi"] == 0.2
    assert (
        s["break_even_shortage"] == 0.5
        and s["max_express_fee"] == 7.5
        and s["max_express_after_investment"] == 1.25
    )
    assert summary(compare(a, b, Terms(express_fee=7.5)))["gross"] == 0
    assert ranked(r).eligible.all()
    assert summary(compare(a, b, Terms(penalty=0.5)))["gross"] == 0


def test_identity_and_infeasible_fee():
    a = example()
    s = summary(compare(a, a, Terms()))
    assert s["roi"] is None and s["break_even_shortage"] is None and s["max_express_fee"] is None
    assert s["invested"] == s["net"] == 0
    b = a.assign(lead=1, holding_cost=300, express_orders=4)
    assert summary(compare(a, b, Terms()))["max_express_fee"] is None
    with pytest.raises(ValueError):
        compare(a, b.iloc[:1], Terms())
    with pytest.raises(ValueError):
        Terms(holding=-1)
    with pytest.raises(ValueError):
        Terms(waste_factor=float("inf"))


def test_finance_endpoint(monkeypatch):
    from fastapi.testclient import TestClient

    from api import main, scenarios

    rows = example().assign(phase="test", stress="base", scenario="base", policy="reference")
    store = rows.assign(
        policy="store", lead=1, multiplier=2.0, lost=5, express_orders=4, holding_cost=110
    )
    grid = pd.concat([rows, store.assign(scenario="express")])
    monkeypatch.setattr(
        scenarios, "files", lambda: (pd.concat([rows, store]), grid, store.assign(pilot=True))
    )
    with TestClient(main.app) as c:
        result = c.post("/api/analysis/financial", json={"investment": 50})
        assert result.status_code == 200 and result.json()["summary"]["net"] == 10
        assert c.post("/api/analysis/financial", json={"investment": -5}).status_code == 422
        q = {"mode": "policy", "store": 1, "category": "short_life", "scenario": "base", "multiplier": 1}
        assert c.post("/api/what-if", json=q).json()["summary"]["net"] == 0
        assert c.post("/api/what-if", json={**q, "multiplier": 3}).status_code == 422
        assert c.post("/api/what-if", json={**q, "store": 50}).status_code == 404
        assert len(c.get("/api/analysis/store-policies").json()["test"]) == 2
