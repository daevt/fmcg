"""Unit checks for rolling chronology, operating buffers and release consistency."""

import json

import joblib
import numpy as np
import pandas as pd
import pytest

from fmcg import inference
from fmcg.evaluation import (
    CAL_END,
    CAL_ISSUES,
    TEST_ISSUES,
    WEEKLY_ISSUES,
    coverage,
    uncertainty,
)
from fmcg.inference import with_bands


def residual_fixture():
    h = np.arange(1, 15)
    return pd.DataFrame(
        {
            "store": 1,
            "category": "short_life",
            "model": "fixture",
            "origin": CAL_ISSUES[0],
            "date": pd.date_range("2014-12-13", periods=14),
            "horizon": h,
            "open": 1,
            "target_observed": True,
            "prediction": 10.0,
            "demand_units": np.where(h % 2, 14.0, 6.0),
        }
    )


def test_comparison_windows():
    assert len(CAL_ISSUES) == 43 and len(TEST_ISSUES) == 50
    assert len(WEEKLY_ISSUES) == 24 and WEEKLY_ISSUES.min() == CAL_END
    assert TEST_ISSUES.min() == pd.Timestamp("2015-05-29")
    assert TEST_ISSUES.max() == WEEKLY_ISSUES.max() == pd.Timestamp("2015-07-17")


def test_stock_buffer_uses_summed_residuals():
    sample = residual_fixture()
    bands, safety = uncertainty(sample)
    # Alternating daily errors cancel over even protection windows.
    assert safety.buffer_units.tolist() == [0, 4, 0, 4, 0, 4, 0]
    sample.loc[0, ["open", "prediction", "demand_units"]] = 0
    points = with_bands(sample, bands)
    assert points.loc[0, "lower"] == points.loc[0, "upper"] == 0.0
    assert (points.lower <= points.prediction).all() and (points.prediction <= points.upper).all()
    scored = coverage(points, ["model"]).iloc[0]
    assert scored.open_n == 13 and scored.interval_coverage == pytest.approx(1.0)


def test_bad_calibration_period_and_partial_windows():
    sample = residual_fixture()
    later = sample.assign(date=pd.Timestamp("2015-02-07"))
    with pytest.raises(ValueError, match="outside"):
        uncertainty(later)
    with pytest.raises(ValueError, match="Duplicate"):
        uncertainty(pd.concat([sample, sample]))
    sample.loc[12, "target_observed"] = False
    with pytest.raises(ValueError, match="Insufficient"):
        uncertainty(sample)


def test_reject_stale_pack(tmp_path, monkeypatch):
    folder = tmp_path / "best_model"
    folder.mkdir()
    monkeypatch.setattr(inference, "OUT", tmp_path)
    joblib.dump({"champion": "fixture", "version": "stale"}, folder / "model.joblib")
    residual_fixture().to_parquet(folder / "inputs.parquet")
    manifest = {"champion": "fixture", "version": "new"}
    (tmp_path / "model_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match="different releases"):
        inference.forecast(1, "short_life", TEST_ISSUES[0])
