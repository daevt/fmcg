import numpy as np
import pandas as pd
import pytest

from fmcg.part5b_replenishment.safety_stock import cumulative_errors, order_quantity, safety_factors
from fmcg.part7_monitoring.alerts import add_alerts
from fmcg.part7_monitoring.drift_metrics import psi


def test_order_covers_review_plus_lead_time():
    order = order_quantity([10] * 14, lead_time=3, shelf_life=90, safety_factor=0.2, on_hand=30, on_order=20)
    assert order["protection_days"] == 10 and order["order_up_to"] == 120
    assert order["order_quantity"] == 70


def test_fresh_order_never_exceeds_what_can_sell_before_expiry():
    order = order_quantity([10] * 14, lead_time=2, shelf_life=5, safety_factor=1.0, on_hand=0, on_order=0)
    assert order["order_quantity"] == 50


def test_safety_factor_ignores_errors_that_are_not_known_yet():
    origins = pd.date_range("2015-01-02", periods=5, freq="7D")
    rows = pd.DataFrame([(o, 1, "fresh", h, 100.0, 110.0) for o in origins for h in range(1, 15)],
                        columns=["origin", "store", "category", "horizon", "forecast", "demand"])
    rows.loc[rows.origin >= origins[3], "demand"] = 900.0   # not finished at origins[4]
    factors = safety_factors(cumulative_errors(rows), [origins[4]])
    assert np.allclose(factors.safety_factor, 0.10)


def test_psi_is_zero_for_equal_samples_and_large_for_a_shift():
    values = np.random.default_rng(0).normal(size=2000)
    assert psi(values, values) == pytest.approx(0)
    assert psi(values, values + 1) > 0.25


def signals(**changes):
    base = {"wape_ratio": 1.0, "bias": 0.0, "coverage": 0.9, "psi_input": 0.0, "psi_forecast": 0.0,
            "psi_demand": 0.0}
    return pd.DataFrame({"date": pd.date_range("2015-06-01", periods=5), **{**base, **changes}})


def test_performance_alert_needs_three_consecutive_days():
    status = add_alerts(signals(wape_ratio=[1.0, 2.0, 2.0, 2.0, 1.0])).status.tolist()
    assert status == ["ok", "ok", "ok", "model", "ok"]


def test_broken_input_has_priority_over_retraining():
    assert set(add_alerts(signals(wape_ratio=2.0, psi_input=1.0)).status) == {"data"}
