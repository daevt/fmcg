import numpy as np
import pandas as pd

from fmcg.collection import DEV_END
from fmcg.eda import abc_xyz, aggregate_trend, anomaly_flags, development, promo_pairs


def test_match_only_open_days_in_development_window():
    dates = pd.date_range(end=DEV_END + pd.Timedelta(days=7), periods=4, freq="7D")
    raw = pd.DataFrame(
        {
            "store": 4,
            "category": "long_life",
            "date": dates,
            "open": [1, 1, 0, 1],
            "holiday": ["0", "0", "a", "0"],
            "target_observed": True,
            "promo_plan": [0, 1, 0, 1],
            "demand_units": [100, 150, 0, 10000],
        }
    )
    dev = development(raw)
    assert len(dev) == 3
    assert promo_pairs(dev).gap_units.tolist() == [50]
    assert anomaly_flags(dev).event.tolist() == ["ordinary", "ordinary", "closed"]


def test_outlier_direction_and_complete_weeks():
    dates = pd.date_range("2013-01-07", periods=142)
    raw = pd.DataFrame(
        {
            "store": 5,
            "category": "short_life",
            "date": dates,
            "open": 1,
            "holiday": "0",
            "promo_plan": 0,
            "revenue_allocated": 500,
            "target_observed": True,
            "demand_units": 100 + np.arange(len(dates)) % 11,
        }
    )
    raw.loc[0, "demand_units"] = 3500
    raw.loc[7, "demand_units"] = 10
    dev = development(raw)
    flags = anomaly_flags(dev)
    assert flags.loc[0, "event"] == "peak" and flags.loc[7, "event"] == "trough"
    assert abc_xyz(dev).weeks.item() == 20
    assert aggregate_trend(dev).period.eq("week").sum() == 20
