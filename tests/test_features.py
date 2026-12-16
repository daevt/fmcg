import numpy as np
import pandas as pd
import pytest

from fmcg.features import CATEGORICAL, NUMERIC, Encoder, make_features, windows


def sample():
    n = 80
    return pd.DataFrame(
        {
            "store": 1,
            "category": "short_life",
            "date": pd.date_range("2014-01-01", periods=n),
            "open": 1,
            "promo_plan": 0,
            "discount_depth": 0.0,
            "weather_index": 0.0,
            "school_holiday": 0,
            "holiday": "0",
            "competition_distance": 450,
            "lead_time_days": 3,
            "shelf_life_days": 10,
            "weather_sensitivity": 0.2,
            "region": "R1",
            "store_type": "a",
            "assortment": "b",
            "demand_units": np.arange(n),
            "sales_units": np.arange(n),
            "target_observed": True,
            "long_gap": False,
        }
    )


def test_closed_origin_and_leakage():
    raw = sample()
    origin = raw.date.iloc[45]
    a = make_features(raw).query("origin == @origin")
    raw.loc[raw.date > origin, ["demand_units", "sales_units"]] = 10000
    b = make_features(raw).query("origin == @origin")
    assert len(a) == 14 and a.lag_1.eq(45).all() and a.lag_7.eq(39).all() and a.mean_7.eq(42).all()
    pd.testing.assert_frame_equal(a[NUMERIC + CATEGORICAL], b[NUMERIC + CATEGORICAL])
    assert (a.date - a.origin).dt.days.eq(a.horizon).all()


def test_gap_and_unknowns():
    raw = sample()
    raw.loc[30:32, "long_gap"] = True
    x = make_features(raw)
    assert not x.origin.between(raw.date.iloc[30], raw.date.iloc[59]).any()
    train = x[x.date <= raw.date.iloc[65]]
    enc = Encoder().fit(train)
    y = enc.transform(x.assign(store=900, competition_distance=np.nan))
    assert y.store.eq(-1).all() and y.competition_distance.eq(0).all()
    assert not {"demand_units", "sales_units", "revenue_source"} & set(y)
    with pytest.raises(ValueError):
        make_features(raw.drop(10))


def test_non_overlapping_windows():
    w = windows()
    assert list(w.days) == [56, 56, 112, 56, 7]
    assert (w.start.iloc[1:].to_numpy() - w.end.iloc[:-1].to_numpy() == np.timedelta64(1, "D")).all()
