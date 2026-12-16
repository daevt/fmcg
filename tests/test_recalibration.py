import numpy as np
import pandas as pd
import pytest

from fmcg.inference import with_bands
from fmcg.recalibration import (
    CUT,
    calibrate_methods,
    choose_method,
    conformal_radius,
    diagnostics,
    split_calibration,
)


def calibration():
    origins = pd.date_range("2014-12-12", "2015-01-23")
    sample = pd.DataFrame(
        {
            "model": "sample",
            "category": "short_life",
            "store": 1,
            "horizon": 1,
            "origin": origins,
            "date": origins + pd.DateOffset(days=1),
            "prediction": 10.0,
            "target_observed": True,
            "open": 1,
            "demand_units": 10 + np.arange(len(origins)) % 3,
        }
    )
    return sample


def test_split_purges_straddling_targets_and_refits_full_period():
    data = calibration()
    fit, verify = split_calibration(data)
    assert fit.date.max() == verify.origin.min() == CUT
    assert fit.date.max() < verify.date.min()
    crossed = data.iloc[[0]].assign(
        origin=CUT - pd.DateOffset(days=1), date=CUT + pd.DateOffset(days=1), horizon=2
    )
    left, right = split_calibration(pd.concat([data, crossed], ignore_index=True))
    assert len(left) == len(fit) and len(right) == len(verify)
    _, selected, bands = calibrate_methods(data)
    assert len(selected) == len(bands) == 1 and bands.calibration_n.item() == len(data)
    with pytest.raises(ValueError, match="correctly dated"):
        split_calibration(data.assign(date=pd.Timestamp("2015-03-01")))


def test_finite_sample_rank_and_legacy_and_conformal_inference():
    assert conformal_radius(np.arange(1, 21)) == 19
    with pytest.raises(ValueError, match="Insufficient"):
        conformal_radius([1, 2])
    rows = calibration().head(3).copy()
    rows["prediction"] = [10.0, 0.0, 0.0]
    rows["open"] = [1, 1, 0]
    bands = rows[["model", "category", "horizon"]].head(1).assign(p05=-0.2, p95=0.2)
    old = with_bands(rows, bands)
    assert old.upper.tolist() == pytest.approx([10.2, 0.2, 0.0])
    new = with_bands(rows, bands.assign(method="conformal"))
    assert new.upper.tolist() == pytest.approx([12.0, 0.2, 0.0])
    assert new.lower.tolist() == pytest.approx([8.0, 0.0, 0.0])
    with pytest.raises(ValueError, match="Unknown"):
        with_bands(rows, bands.assign(method="typo"))


def test_choose_best_score_inside_range_and_nearest_coverage_outside():
    data = pd.DataFrame(
        {
            "model": "m",
            "category": "a",
            "horizon": [1, 1, 2, 2],
            "method": ["conformal", "original"] * 2,
            "interval_coverage": [0.92, 0.9, 0.95, 0.75],
            "interval_score": [8, 10, 130, 1],
            "mean_width": [4, 5, 6, 7],
        }
    )
    assert choose_method(data).method.tolist() == ["conformal", "conformal"]
    case = calibration().head(1).assign(lower=3.0, upper=7.0, demand_units=9.0)
    assert diagnostics(case, ["model"]).interval_score.item() == 44
    with pytest.raises(ValueError, match="Incomplete"):
        choose_method(data.iloc[:-1])
