"""A small artificial data set, so the tests need neither Kaggle files nor a pipeline run."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@pytest.fixture
def small():
    dates = pd.date_range("2014-01-01", periods=140)
    week = np.arange(140) // 7
    calendar = pd.DataFrame({
        "store": 1, "date": dates, "open": (dates.dayofweek < 6).astype(int),
        "promo": ((week % 2 == 0) & (dates.dayofweek < 5)).astype(int),
        "state_holiday": "0", "school_holiday": 0, "weather_index": 0.0,
    })
    calendar["discount_fresh"] = calendar["discount_packaged"] = 0.1 * calendar.promo
    info = pd.DataFrame({
        "store": 1, "category": ["fresh", "packaged"], "store_type": "a", "assortment": "a",
        "competition_distance": 100.0, "region": "north", "weather_sensitivity": 0.2,
        "list_price": [4.5, 8.0], "shelf_life_days": [10, 90], "perishable": [1, 0],
        "lead_time_days": [2, 5],
    })
    base = (100 + 50 * calendar.promo) * calendar.open
    pos = pd.concat([
        pd.DataFrame({"store": 1, "category": category, "date": dates, "units_sold": base,
                      "stock_available": 500, "closing_stock": 500 - base, "on_order": 0, "received": 0, "expired": 0})
        for category in ("fresh", "packaged")
    ], ignore_index=True)
    return calendar, info, pos
