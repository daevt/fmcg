"""Verify the retraining gate with isolated, deterministic inputs."""

import joblib
import numpy as np
import pandas as pd
import pytest

from fmcg import retrain

ARM = {"mae": 20.0, "wape": 9.0, "n": 500, "cycles": 20, "cost": 2300.0, "service": 0.95}


def test_governance_requires_human_approval_even_at_threshold():
    status, reasons, gain = retrain.verdict(ARM, dict(ARM, mae=19))
    assert status == "pending_approval" and not reasons
    assert gain == pytest.approx(0.05)
    for key, value in {"mae": 19.1, "wape": 9.1, "cost": 2301.0, "service": 0.9}.items():
        status, reasons, _ = retrain.verdict(ARM, {**ARM, "mae": 18, key: value})
        assert status == "retain" and len(reasons) == 1
    for key, value in {"wape": None, "cycles": 19, "n": 501}.items():
        assert retrain.verdict(ARM, {**ARM, key: value})[0] == "insufficient_data"


def test_hidden_labels_and_their_history_do_not_enter_training():
    dates = pd.date_range("2015-06-01", periods=7)
    panel = pd.DataFrame(
        {
            "date": dates,
            "origin": dates - pd.Timedelta(days=1),
            "demand_units": np.arange(7),
            "target_observed": True,
            "open": 1,
            "store": 1,
            "category": "short_life",
        }
    )
    panel["lag_1"] = panel.demand_units.shift(1)
    actuals = panel[["date", "store", "category", "demand_units", "target_observed"]].copy()
    actuals["available_at"] = actuals.date
    actuals.loc[3, "available_at"] = dates[-1]
    expected = retrain.training_snapshot(panel, actuals, dates[1], dates[5])
    assert expected.date.to_list() == list(dates[:3])
    panel.loc[[3, 6], "demand_units"] = 999
    panel.loc[4:, "lag_1"] = 999
    pd.testing.assert_frame_equal(
        retrain.training_snapshot(panel, actuals, dates[1], dates[5]), expected
    )
    with pytest.raises(ValueError, match="label correction"):
        retrain.training_snapshot(panel, actuals, dates[1], dates[6])


def test_rollback_reloads_original_bundle_without_modifying_files(monkeypatch, tmp_path):
    active, trial = tmp_path / "current.joblib", tmp_path / "trial.joblib"
    joblib.dump({"fitted": 10, "version": "v1"}, active)
    joblib.dump({"fitted": 12, "version": "v2", "parent": "v1"}, trial)
    immutable = active.read_bytes()
    monkeypatch.setattr(retrain, "global_values", lambda data, model: np.repeat(model, len(data)))
    assert retrain.rollback_check(active, trial, range(14))
    assert active.read_bytes() == immutable
    joblib.dump({"fitted": 12, "version": "v2", "parent": "unrelated"}, trial)
    with pytest.raises(ValueError, match="switch"):
        retrain.rollback_check(active, trial, range(14))


def test_identical_forecasts_preserve_cost_and_inventory_service():
    cutoff = pd.Timestamp("2015-06-26")
    daily = pd.DataFrame(
        {
            "date": pd.date_range(end=cutoff + pd.Timedelta(days=14), periods=125),
            "store": 93,
            "category": "short_life",
            "lead_time_days": 2,
            "shelf_life_days": 10,
            "initial_stock_units": 150,
            "demand_units": 15,
            "unit_price": 6,
            "open": 1,
            "target_observed": True,
        }
    )
    pair = pd.DataFrame(
        {
            "origin": [cutoff] * 14 + [cutoff + pd.Timedelta(days=7)] * 14,
            "horizon": list(range(1, 15)) * 2,
            "champion": 15,
            "challenger": 15,
            "store": 93,
            "category": "short_life",
        }
    )
    stock = pd.DataFrame(
        [{"category": "short_life", "protection_days": 9, "model": "lightgbm", "buffer_units": 7}]
    )
    cycles = retrain.inventory_comparison(daily, pair, stock, cutoff, cutoff + pd.Timedelta(days=7))
    assert cycles.complete.all() and len(cycles) == 4
    np.testing.assert_array_equal(cycles.cost[:2], cycles.cost[2:])
    np.testing.assert_array_equal(cycles.lost[:2], cycles.lost[2:])
