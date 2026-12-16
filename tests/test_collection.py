import pandas as pd
import pytest

from fmcg.collection import DEV_END, DEV_START, select_stores


def test_selection_is_stratified_reproducible_and_time_bounded():
    meta = pd.DataFrame({"store": range(24), "store_type": list("abcd") * 6})
    dates = pd.DataFrame({"date": pd.date_range(DEV_START, DEV_END)})
    days = meta[["store"]].merge(dates, how="cross").assign(revenue_source=10, open=1)
    days.loc[days.store.ge(20), "date"] += pd.Timedelta(days=1)
    first = select_stores(days, meta)
    second = select_stores(days.sample(frac=1, random_state=12), meta.iloc[::-1])
    pd.testing.assert_frame_equal(first, second)
    assert first.store_type.value_counts().eq(5).all()
    assert set(first.store) == set(range(20))
    with pytest.raises(ValueError, match="positive multiple"):
        select_stores(days, meta, count=7)
    with pytest.raises(ValueError, match="eligible"):
        select_stores(days.iloc[1:], meta)
