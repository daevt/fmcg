import numpy as np
import pandas as pd
import pytest

from fmcg.reference_stock import attach_stock, check_balance
from fmcg.simulation import read_settings, simulate, validate_scenario


def _source(n):
    dates = pd.date_range("2013-01-01", periods=n)
    return pd.DataFrame(
        {
            "store": 2,
            "date": dates,
            "revenue_source": 5500,
            "open": 1,
            "promo_source": (dates.dayofweek == 1).astype(int),
        }
    )


def test_seeded_scenario_is_stable_under_calendar_extension():
    settings = read_settings()
    before = simulate(_source(70), settings)
    after = simulate(_source(100).sample(frac=1, random_state=10), settings)
    pd.testing.assert_frame_equal(before, after[after.date.le(before.date.max())].reset_index(drop=True))
    assert validate_scenario(after)["max_store_day_allocation_error"] < 1e-7
    assert (after.promo_plan >= after.promo_source).all()
    assert (after.promo_synthetic > after.promo_source).any()
    for category, group in after.groupby("category"):
        spec = settings["categories"][category]
        assert group[group.promo_plan.eq(1)].discount_depth.between(*spec["discount"]).all()
        assert group.lead_time_days.between(*spec["lead_days"]).all()
        assert group[group.promo_plan.eq(0)].discount_depth.eq(0).all()
    after.loc[0, "revenue_allocated"] += 10
    with pytest.raises(ValueError, match="turnover"):
        validate_scenario(after)


def test_reference_first_expiring_lot_is_consumed_first():
    frame = pd.DataFrame(
        {
            "store": 1,
            "category": "short_life",
            "date": pd.date_range("2013-01-01", periods=4),
            "initial_stock_units": 10,
            "lead_time_days": 1,
            "shelf_life_days": 2,
            "open": 1,
            "demand_units": [4, 2, 0, 50],
        }
    )
    policy = {"review_days": 7, "reference_coverage": 1}
    stock = attach_stock(frame, policy)
    assert stock.received_units.tolist() == [0, 26, 0, 0]
    assert stock.expired_units.tolist() == [0, 0, 4, 26]
    assert stock.lost_units.tolist() == [0, 0, 0, 50]
    stock.loc[0, "closing_stock"] = np.nan
    with pytest.raises(ValueError, match="inventory"):
        check_balance(stock)
