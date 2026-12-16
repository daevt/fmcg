import pandas as pd
import pytest

from fmcg.cleaning import normalize, prepare
from fmcg.simulation import read_settings, simulate


def sample(n):
    frame = pd.DataFrame(
        {
            "store": 5,
            "date": pd.date_range("2013-01-01", periods=n),
            "revenue_source": 4300,
            "open": 1,
            "promo_source": 0,
            "store_type": "a",
            "assortment": "b",
            "competition_distance": 520,
            "holiday": "0",
            "school_holiday": 0,
        }
    )
    return simulate(frame, read_settings()).query("category == 'short_life'").reset_index(drop=True)


def test_184_day_gap_is_never_learned_as_zero():
    raw = sample(280)
    raw = raw.drop(index=range(60, 244))
    clean, log = prepare(raw, read_settings())
    block = clean.iloc[60:244]
    assert log["long_gap_days"] == log["missing_days_filled"] == 184
    assert not block.target_observed.any()
    assert not clean.iloc[60:271].history_valid.any()
    assert clean.iloc[271].history_valid
    assert block.loc[block.open.eq(1), "demand_units"].gt(0).all()
    assert block.revenue_allocated.isna().all()


def test_short_gap_imputes_from_the_past_only():
    raw = sample(80).drop(index=range(40, 47))
    first, _ = prepare(raw, read_settings())
    raw.loc[47:, "demand_units"] += 10000
    other, _ = prepare(raw, read_settings())
    pd.testing.assert_frame_equal(first.iloc[:47], other.iloc[:47])
    assert first.calendar_missing.sum() == 7
    assert not first.long_gap.any()
    assert first.iloc[47].history_valid


def test_normalization_conflicts_and_closed_day_correction():
    raw = sample(50)
    duplicate = raw.iloc[[0]].assign(store_type=" A ", category="Short-Life")
    deduped, labels = normalize(pd.concat([raw, duplicate]))
    assert len(deduped) == 50
    assert labels["store_type"] == labels["category"] == 1
    with pytest.raises(ValueError, match="Conflicting rows"):
        normalize(pd.concat([raw, duplicate.assign(demand_units=7)]))
    raw.loc[0, "open"] = 0
    clean, log = prepare(raw, read_settings())
    assert log["closed_nonzero_corrected"] == 1
    assert clean.loc[0, "demand_units"] == 0
    assert not clean.loc[0, "target_observed"]
