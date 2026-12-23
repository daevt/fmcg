"""Isolated HTTP and decision tests that need no Rossmann data or pre-trained model."""

import json

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from api import analysis, main

KEY = {"store": 11, "category": "long_life", "origin": "2015-05-29"}


@pytest.fixture
def client(tmp_path, monkeypatch):
    for module in (main, analysis):
        monkeypatch.setattr(module, "OUT", tmp_path)
    caches = [main.release, main.ready_version, analysis.tables, analysis.history]
    for fn in caches:
        fn.cache_clear()
    spec = {"champion": "lightgbm", "version": "fixture", "baseline": "weekly"}
    pd.DataFrame(
        [
            {
                "store": 11,
                "category": "long_life",
                "model": "lightgbm",
                "phase": "selection",
                "lead": 2,
                "regular_lead": 2,
                "multiplier": 1.5,
            }
        ]
    ).to_csv(tmp_path / "store_choices.csv", index=False)
    (tmp_path / "model_manifest.json").write_text(json.dumps(spec), encoding="utf-8")
    (tmp_path / "best_model").mkdir()
    pd.DataFrame({**KEY, "horizon": range(1, 15)}).to_parquet(tmp_path / "best_model" / "inputs.parquet")
    pd.DataFrame(
        {
            **KEY,
            "date": pd.date_range("2015-05-28", periods=3),
            "order_units": [8, 0, 1000],
            "closing_stock": [40, 20, 1000],
            "sales_units": 5,
            "demand_units": 6,
            "lost_units": 1,
            "lead_time_days": 2,
            "shelf_life_days": 90,
            "open": 1,
            "promo_plan": 0,
            "target_observed": [True, True, False],
        }
    ).to_parquet(tmp_path / "cleaned_panel.parquet")
    pd.DataFrame(
        [{"model": "lightgbm", "category": "long_life", "buffer_units": 5, "protection_days": 9}]
    ).to_csv(tmp_path / "safety_stock.csv", index=False)

    def predict(store, category, origin):
        assert (store, category, origin) == (11, "long_life", pd.Timestamp(KEY["origin"]))
        return pd.DataFrame(
            {
                "date": pd.date_range(origin + pd.Timedelta(days=1), periods=14),
                "horizon": range(1, 15),
                "prediction": 10.0,
                "lower": 8.0,
                "upper": 12.0,
            }
        )

    monkeypatch.setattr(main, "forecast", predict)
    with TestClient(main.app) as instance:
        yield instance
    for fn in caches:
        fn.cache_clear()


def test_display_window_keeps_order_and_locks_history(client):
    assert client.get("/api/health").json()["version"] == "fixture"
    assert client.get("/api/catalog").json() == [KEY]
    one, full = [client.post("/api/forecast", json={**KEY, "days": n}).json() for n in (1, 14)]
    assert len(full["forecast"]) == 14 and full["forecast"][:1] == one["forecast"]
    assert one["order"] == full["order"]
    assert full["order"]["protection_days"] == 9
    assert full["order"]["quantity"] == 67  # 9 × 10 + 5 − 20 − 8
    assert full["forecast"][0]["date"] == "2015-05-30"
    assert max(row["date"] for row in full["history"]) == KEY["origin"]
    assert "demand_units" not in full["forecast"][0]
    assert client.get("/api/analysis/store?store=11").json()["excluded_rows"] == 1


def test_order_modes_share_inventory_and_keep_the_display_window_independent(client):
    def plan(**options):
        reply = client.post("/api/forecast", json={**KEY, **options})
        assert reply.status_code == 200
        return reply.json()

    standard = plan()
    optimized = plan(policy="optimized", days=1)
    assert optimized["plans"] == standard["plans"]
    assert optimized["order"]["quantity"] == 70
    assert optimized["delta_quantity"] == 3
    custom = plan(policy="custom", multiplier=0, stock=0, inbound=0, pack=4, capacity=80)
    assert custom["order"]["quantity"] == 80 and custom["order"]["limited_by_capacity"]
    assert custom["order"]["safety_stock"] == 0
    assert custom["plans"]["standard"]["order"]["quantity"] == 80
    assert (
        client.post("/api/forecast", json={**KEY, "policy": "optimized", "lead": 3}).status_code == 422
    )
    assert client.post("/api/analysis/budget", json={"target": 1.1}).status_code == 422


def test_weekly_list_matches_selected_constraints_and_release(client):
    request = {
        "model_version": "fixture",
        "selected": {**KEY, "policy": "optimized", "pack": 12, "capacity": 40},
    }
    path = "/api/orders/weekly"
    reply = client.post(path, json=request)
    assert reply.status_code == 200
    (row,) = reply.json()
    assert row["quantity"] == 12 and row["arrival"] == "2015-06-01"
    assert row["next_review"] == "2015-06-05" and row["policy"] == "optimized"
    assert client.post(path, json={**request, "model_version": "old"}).status_code == 409
    assert client.post(path, json={**request, "selected": {**KEY, "store": 999}}).status_code == 404


def test_stock_and_constraints(client):
    def order(**overrides):
        return client.post("/api/forecast", json={**KEY, **overrides}).json()["order"]["quantity"]

    assert order(stock=0) > order(stock=40) > order(stock=200) == 0
    assert order(pack=12) % 12 == 0
    assert order(capacity=40, pack=12) == 12
    assert order(committed=5) == order() + 5


@pytest.mark.parametrize(
    "override,code",
    [
        ({"days": 15}, 422),
        ({"days": 0}, 422),
        ({"stock": -1}, 422),
        ({"pack": 0}, 422),
        ({"store": 999}, 404),
        ({"category": "other"}, 404),
        ({"origin": "2015-01-01"}, 404),
    ],
)
def test_invalid_request(client, override, code):
    assert client.post("/api/forecast", json={**KEY, **override}).status_code == code


def test_pack_failure_is_not_zero_demand(client, monkeypatch):
    def broken(*args):
        raise FileNotFoundError("private location")

    monkeypatch.setattr(main, "forecast", broken)
    failure = client.post("/api/forecast", json=KEY)
    assert failure.status_code == client.get("/api/health").status_code == 503
    assert "private location" not in failure.text


def test_evaluation_and_reference_are_different_policies(client, tmp_path):
    choice = {"category": "long_life", "model": "lightgbm", "multiplier": 1.5}
    pd.DataFrame([choice]).to_csv(tmp_path / "choices.csv", index=False)
    pd.DataFrame([{**choice, "store": 11, "lost": 2}]).to_csv(
        tmp_path / "recommendations.csv", index=False
    )
    row = dict(
        **choice,
        phase="test",
        scenario="base",
        cycles=8,
        served=7,
        demand=10,
        sold=8,
        lost=2,
        expired=0,
        cost=15,
        holding_cost=5,
        shortage_cost=10,
        expiry_cost=0,
    )
    pd.DataFrame([row, {**row, "multiplier": 1.0, "cost": 20}, {**row, "phase": "selection"}]).to_csv(
        tmp_path / "policies.csv", index=False
    )
    result = client.get("/api/analysis/summary").json()
    assert result["totals"]["service"] == 7 / 8
    assert result["totals"]["cost"] == 15 and result["compare"]["cost"] == 20
    assert len(client.get("/api/analysis/policies").json()) == 2
    assert client.get("/api/analysis/policies?phase=future").status_code == 422


def test_performance_counts_each_issue_once_and_excludes_zero_mape(client, tmp_path):
    rows = []
    for name, forecast in [("lightgbm", 8), ("ets", 6), ("seasonal_naive", 4)]:
        for horizon, demand in [(1, 10), (2, 0)]:
            rows.append(
                {
                    **KEY,
                    "model": name,
                    "date": pd.Timestamp(KEY["origin"]) + pd.Timedelta(days=horizon),
                    "horizon": horizon,
                    "prediction": forecast,
                    "target_observed": True,
                    "demand_units": demand,
                    "open": 1,
                }
            )
    pd.DataFrame(rows).to_parquet(tmp_path / "performance.parquet")
    pd.DataFrame([{"feature": "lag_1", "mae_increase": 10}]).to_csv(
        tmp_path / "importance.csv", index=False
    )
    url = "/api/analysis/performance"
    result = client.get(url).json()
    scores = {r["model"]: r for r in result["scores"]}
    assert len(scores) == 3 and scores["lightgbm"]["n"] == 2
    assert scores["lightgbm"]["mape_n"] == 1 and scores["lightgbm"]["mape"] == 20
    assert scores["lightgbm"]["mae"] == 5
    assert sum(row["ets"] for row in result["histogram"]) == 2
    positive = client.get(url, params={"store": 11, "category": "long_life", "horizon": 1}).json()
    assert positive["scores"][0]["mae"] == 2 and len(positive["daily"]) == 3
    assert client.get(url, params={"horizon": 2}).json()["scores"][0]["mape"] is None
    assert client.get(url, params={"store": 2}).status_code == 404


def test_what_if_order_is_read_only(client):
    request = {**KEY, "mode": "order", "stock": 0, "inbound": 0, "pack": 5}
    original = client.post("/api/what-if", json=request)
    assert original.status_code == 200
    baseline = original.json()
    assert baseline["reference"] == baseline["alternative"]
    assert baseline["stock"] == baseline["inbound"] == 0
    larger = client.post("/api/what-if", json={**request, "multiplier": 2}).json()
    assert larger["delta_quantity"] == 5
    assert client.post("/api/what-if", json={**request, "lead": 8}).status_code == 422
    assert client.post("/api/what-if", json=request).json() == baseline
