"""Selection checks based on artificial time series independent of the run artifacts."""

import numpy as np
import pandas as pd
import pytest

from fmcg.selection import (
    BENCHMARKS,
    FOLDS,
    WEEKLY,
    as_of,
    baseline_values,
    issue_rows,
    open_only,
    parameter_grid,
    score,
)


def toy_panel():
    dates = pd.date_range("2014-08-01", "2014-11-30")
    return pd.DataFrame(
        {
            "store": 1,
            "category": "a",
            "date": dates,
            "target_observed": True,
            "open": 1,
            "demand_units": np.arange(len(dates)) + 1.0,
        }
    )


def toy_block():
    return pd.DataFrame(
        {
            "store": 1,
            "category": "a",
            "origin": FOLDS[0],
            "horizon": np.arange(1, 15),
            "date": pd.date_range(FOLDS[0], periods=15)[1:],
            "target_observed": True,
            "open": 1,
        }
    )


def test_point_in_time_baselines():
    panel, block = toy_panel(), toy_block()
    left = baseline_values(panel, block, BENCHMARKS)
    past = panel.loc[panel.date.le(FOLDS[0]), "demand_units"]
    np.testing.assert_allclose(left[WEEKLY], np.tile(past.tail(7), 2))
    np.testing.assert_allclose(left["ma28"], past.tail(28).mean())
    panel.loc[panel.date.gt(FOLDS[0]), "demand_units"] = 1234567
    right = baseline_values(panel, block, BENCHMARKS)
    for name in BENCHMARKS:
        np.testing.assert_allclose(right[name], left[name])


def test_rolling_windows():
    block = toy_block()
    hold = issue_rows(block, [FOLDS[0]])
    assert len(hold) == 14
    with pytest.raises(ValueError):
        issue_rows(block.iloc[:13], [FOLDS[0]])
    block.loc[0, "target_observed"] = False
    block.loc[1, "open"] = 0
    assert as_of(block, FOLDS[0] + pd.DateOffset(days=4)).horizon.tolist() == [3, 4]
    assert open_only(block, np.ones(len(block)))[1] == 0
    assert len(dict(parameter_grid())) == 16


def test_zero_and_missing_mask():
    rows = pd.DataFrame(
        {
            "model": "example",
            "prediction": [7.0, 3.0, 1e6],
            "demand_units": [5.0, 0.0, 12.0],
            "target_observed": [True, True, False],
            "open": [1, 1, 1],
        }
    )
    row = score(rows, ["model"]).iloc[0]
    assert row.n == 2 and row.mape_n == 1
    assert row.mape == pytest.approx(40)
    assert row.bias == pytest.approx(-2.5) and row.wape == pytest.approx(100)
    assert row.mae == pytest.approx(2.5)
    assert row.rmse == pytest.approx(np.sqrt(6.5))
