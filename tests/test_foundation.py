import pandas as pd
import pytest

from fmcg.paths import CONFIG


@pytest.fixture
def calendar():
    return pd.MultiIndex.from_product(
        [[1, 2], ["short_life", "long_life"], pd.date_range("2014-01-01", periods=70)],
        names=["store", "category", "date"],
    ).to_frame(index=False)


def test_fixture(calendar):
    assert not calendar.duplicated().any()
    assert calendar.groupby(["store", "category"]).size().eq(70).all()


def test_clock():
    end = pd.to_datetime([v for k, v in CONFIG.items() if k.endswith("_end")])
    assert end.is_monotonic_increasing
    assert (end[-2] - end[-3]).days == 8 * CONFIG["review"]
    assert (end[-1] - end[-2]).days == CONFIG["horizon"] - CONFIG["review"]
