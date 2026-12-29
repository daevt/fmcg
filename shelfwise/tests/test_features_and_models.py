import numpy as np
import pandas as pd
import pytest

from fmcg.common.metrics import score
from fmcg.common.settings import DATES
from fmcg.part3_cleaning.clean_export import clean_export
from fmcg.part3_cleaning.recover_demand import recover_demand
from fmcg.part3_cleaning.run import add_promotion_plan
from fmcg.part4_features.build_features import FEATURES, build_features
from fmcg.part4_features.splits import split_table, window_origins
from fmcg.part5a_forecasting.data import ForecastData
from fmcg.part5a_forecasting.uncertainty import matured_errors


@pytest.fixture
def panel(small):
    calendar, info, pos = small
    clean, _ = clean_export(pos, calendar, info)
    return recover_demand(add_promotion_plan(clean, calendar)), calendar, info


def test_metrics_match_hand_calculation():
    result = score([100, 200], [90, 230])
    assert result["MAE"] == 20 and result["Bias"] == pytest.approx(-20 / 3)
    assert result["WAPE"] == pytest.approx(40 / 3) and result["MAPE"] == pytest.approx(12.5)


def test_features_do_not_change_when_the_future_changes(panel):
    data, calendar, info = panel
    origin = pd.Timestamp("2014-04-04")
    before = build_features(data, calendar, info, [origin])
    changed = data.assign(demand=data.demand.where(data.date <= origin, 12345))
    after = build_features(changed, calendar, info, [origin])
    pd.testing.assert_frame_equal(before[FEATURES], after[FEATURES])
    assert not before.demand.equals(after.demand)         # the label does change


def test_training_rows_end_at_the_cutoff(panel):
    data, calendar, info = panel
    origins = pd.date_range("2014-03-01", "2014-04-30", freq="3D")
    features = build_features(data, calendar, info, origins)
    cutoff = pd.Timestamp("2014-04-04")
    assert ForecastData(data, features).training_rows(cutoff).date.max() <= cutoff


def test_windows_follow_each_other_without_overlap():
    table = split_table()
    assert (table["from"].iloc[1:].to_numpy() == table["to"].iloc[:-1].to_numpy()).all()
    assert window_origins("selection").max() + pd.Timedelta(days=14) <= DATES["policy_start"]
    assert window_origins("test").min() == DATES["test_start"]


def test_interval_calibration_uses_only_matured_forecasts():
    origins = pd.date_range("2015-01-02", periods=6, freq="7D")
    rows = pd.DataFrame([(o, o + pd.Timedelta(days=h), h) for o in origins for h in range(1, 15)],
                        columns=["origin", "date", "horizon"])
    rows = rows.assign(open=1, forecast=10.0, demand=np.arange(len(rows)), demand_source="observed")
    known = matured_errors(rows, origins[4])
    assert known.date.max() <= origins[4]
