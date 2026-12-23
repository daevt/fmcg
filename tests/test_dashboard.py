"""Exercise all five Streamlit views against a small in-memory service contract."""

from pathlib import Path

from streamlit.testing.v1 import AppTest

from dashboard import monitor, planning

APP = Path(__file__).resolve().parents[1] / "dashboard" / "app.py"


def example(path, **params):
    key = {"store": 93, "category": "long_life", "origin": "2015-06-01"}
    metrics = {
        "cycles": 8,
        "served": 7,
        "service": 0.875,
        "fill_rate": 0.95,
        "demand": 100,
        "lost": 5,
        "expired": 2,
        "cost": 20,
        "holding_cost": 9,
        "shortage_cost": 10,
        "expiry_cost": 1,
    }
    policy = {**metrics, "category": "long_life", "model": "lightgbm", "multiplier": 1.0}
    if path == "health":
        return {"profile": "research"}
    if path == "catalog":
        return [key]
    if path == "analysis/summary":
        store = {**key, **metrics, "base_cost": 20, "action": "Review shortage"}
        return {
            "totals": metrics,
            "compare": metrics,
            "stores": [store],
            "choices": [policy],
            "evaluation": [policy],
            "champion": "lightgbm",
        }
    if path == "analysis/store":
        day = {
            "date": key["origin"],
            "open_days": 1,
            "stockouts": 1,
            "demand": 10,
            "sales": 7,
            "lost": 3,
        }
        profile = {"weekday": 0, "promo_plan": 1, "demand": 10, "observations": 1}
        return {"daily": [day], "profile": [profile], "excluded_rows": 0}
    if path == "analysis/policies":
        return [policy]
    if path == "forecast":
        plan = {
            "quantity": 42,
            "expected_demand": 40,
            "safety_stock": 4,
            "inventory_position": 2,
            "protection_days": 9,
            "limited_by_shelf": False,
            "limited_by_capacity": False,
        }
        return {
            **key,
            "order": plan,
            "policy": "standard",
            "plans": {"standard": {"lead": 2, "multiplier": 1, "order": plan}},
            "lead_time_days": 2,
            "stock": 2,
            "inbound": 0,
            "history": [{"date": key["origin"], "sales_units": 4}],
            "forecast": [{"date": "2015-06-02", "prediction": 3.0, "lower": 0.0, "upper": 5.0}],
            "model": "lightgbm",
            "model_version": "test",
        }
    if path == "monitoring":
        return {
            "daily": [
                {
                    **key,
                    "date": "2015-06-08",
                    "alert": False,
                    "prediction": 3.0,
                    "demand_units": 5,
                    "rolling_mae": None,
                    "rolling_bias": None,
                    "rolling_mape": None,
                    "sales_mae": None,
                    "rolling_rmse": None,
                    "rolling_coverage": None,
                    "observations": 1,
                    "mape_observations": 1,
                    "threshold": 10,
                    "sales_units": 5,
                }
            ]
        }
    raise AssertionError(path)


def test_planner_walkthrough(monkeypatch):
    from dashboard import display

    monkeypatch.setattr(display, "get", example)
    monkeypatch.setattr(planning, "get", example)
    monkeypatch.setattr(monitor, "get", example)
    app = AppTest.from_file(str(APP), default_timeout=30).run()
    assert not app.exception
    assert app.title[0].value == "Weekly replenishment"
    for view, heading in (
        ("Demand Analysis", "Demand and availability"),
        ("Demand Forecasting", "Plan a weekly order"),
        ("Inventory Optimization", "Inventory policy comparison"),
        ("Model Monitoring", "Forecast reliability"),
    ):
        app.segmented_control(key="navigation").set_value(view).run()
        assert not app.exception and not app.warning
        assert app.title[0].value == heading
        assert len(app.metric) == 4
        if view == "Demand Forecasting":
            assert app.metric[0].value == "42 units"
