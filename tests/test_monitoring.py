"""Test release-time joins and the intervention rule without business data."""

import json

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from api import main, monitoring
from fmcg.monitoring import evaluate, register, run, stability


@pytest.fixture
def series():
    dates = pd.date_range("2015-05-30", periods=21)
    common = {"store": 7, "category": "long_life", "date": dates}
    issued = pd.DataFrame(
        {
            **common,
            "origin": dates - pd.Timedelta(days=1),
            "horizon": 1,
            "model_version": "demo",
            "prediction": 20.0,
            "lower": 10.0,
            "upper": 30.0,
        }
    )
    actual = pd.DataFrame(
        {
            **common,
            "open": 1,
            "target_observed": True,
            "demand_units": 20,
            "lost_units": 1,
            "sales_units": 19,
            "available_at": dates,
        }
    )
    reference = pd.DataFrame([{"category": "long_life", "horizon": 1, "mae": 4}])
    return issued, actual, reference


def test_release_cutoff_and_integrity(series):
    issued, actual, ref = series
    assert evaluate(*series, "2015-05-29").empty
    actual.loc[0, "available_at"] = actual.date.iloc[5]
    actual.loc[3, "target_observed"] = False
    assert len(evaluate(*series, actual.date.iloc[4])) == 3
    assert len(evaluate(*series, actual.date.iloc[5])) == 5
    with pytest.raises(ValueError, match="Duplicate"):
        evaluate(issued, pd.concat([actual, actual]), ref, actual.date.max())


def test_shock_recomputes_coverage_and_alert_episodes(series):
    anchor, truth, _ = series
    regular = evaluate(*series, anchor.date.max())
    stress = evaluate(*series, anchor.date.max(), shock=True)
    assert regular.covered.all() and not regular.alert.any()
    assert regular.sales_mae.iloc[-1] == 1 and regular.rolling_mae.iloc[-1] == 0
    assert regular.rolling_rmse.iloc[-1] == 0 and regular.rolling_coverage.iloc[-1] == 1
    assert stress.rolling_rmse.iloc[-1] == 1000 and stress.rolling_coverage.iloc[-1] == 0
    assert regular.observations.iloc[-1] == 14
    assert regular.threshold.eq(10).all()
    assert not stress.covered.iloc[7] and stress.covered.iloc[6]
    assert stress.rolling_mae.iloc[:6].isna().all()
    assert stress.alert.idxmax() == 8 and stress.episode.sum() == 1
    assert truth.demand_units.eq(20).all()


def test_zero_demand_denominator_and_gap(series):
    _, actual, _ = series
    actual.loc[0, ["open", "sales_units", "demand_units", "lost_units"]] = 0
    actual.loc[8, "target_observed"] = False
    result = evaluate(*series, actual.date.max(), shock=True).set_index("date")
    assert result.loc[actual.date.iloc[6], "mape_observations"] == 6
    assert not result.loc[actual.date.iloc[9], "alert"]
    assert result.loc[actual.date.iloc[10], "alert"]


def test_feature_stability_keeps_original_training_bins():
    same = stability(range(100), range(100))
    shifted = stability(range(100), range(100, 200))
    assert same.upper_bound.equals(shifted.upper_bound)
    assert same.contribution.sum() == 0 and shifted.contribution.sum() > 0
    with pytest.raises(ValueError, match="Both periods"):
        stability([], [1])


def test_multiple_series_calculated_independently(series):
    issued, actual, reference = series
    preds = pd.concat([issued.assign(store=8, prediction=45.0), issued], ignore_index=True)
    labels = pd.concat([actual, actual.assign(store=8)], ignore_index=True)
    result = evaluate(preds, labels, reference, issued.date.max())
    assert result.groupby("store").alert.sum().to_dict() == {7: 0, 8: 14}
    assert result.loc[result.store.eq(8), "rolling_bias"].iloc[-1] == -25


def test_release_replay_and_http(series, tmp_path, monkeypatch):
    issued, actuals, reference = series
    manifest = {"version": "demo", "champion": "sample"}
    (tmp_path / "model_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    predictions = tmp_path / "test_predictions.parquet"
    issued.assign(model="sample").to_parquet(predictions, index=False)
    actuals.to_parquet(tmp_path / "cleaned_panel.parquet", index=False)
    reference.assign(model="sample").to_csv(tmp_path / "calibration_metrics.csv", index=False)
    output = run(out=tmp_path)
    assert output["normal"]["matched"] == 21 and output["shock"]["episodes"] == 1
    monkeypatch.setattr(monitoring, "OUT", tmp_path)
    params = {"store": 7, "category": "long_life", "horizon": 1, "mode": "shock"}
    with TestClient(main.app) as client:
        path = "/api/monitoring"
        result = client.get(path, params=params).json()
        assert len(result["daily"]) == 21 and result["episodes"] == 1
        early = client.get(path, params={**params, "as_of": "2015-05-29"}).json()
        assert early["daily"] == []
        late = client.get(path, params={**params, "mode": "late", "as_of": "2015-06-02"}).json()
        assert len(late["daily"]) == 2 and late["pending"] == 2
        assert late["last_matched"] == "2015-05-31" and late["status"] == "waiting"
        assert late["daily"][-1]["available_at"] == "2015-06-02"
        assert client.get(path, params={**params, "mode": "normal"}).json()["status"] == "stable"
        assert client.get(path, params={**params, "mode": "late"}).json()["pending"] == 0
        assert result["status"] == "alert" and result["review"]
        assert client.get(path, params={**params, "horizon": 15}).status_code == 422
        assert client.get(path, params={**params, "store": 1}).status_code == 404
    issued.assign(model="sample", prediction=0).to_parquet(predictions, index=False)
    with pytest.raises(ValueError, match="cannot be overwritten"):
        register(tmp_path)


def test_model_review_requires_released_dates_and_matching_version(tmp_path, monkeypatch):
    monkeypatch.setattr(monitoring, "OUT", tmp_path)
    (tmp_path / "model_manifest.json").write_text(json.dumps({"version": "abc"}))
    path = "/api/models/comparison"
    report = {
        "model_version": "abc",
        "status": "retain",
        "evaluation_end": "2015-07-31",
        "candidate_version": "new",
    }
    with TestClient(main.app) as client:
        assert client.get(path).status_code == 503
        (tmp_path / "model_comparison.json").write_text(json.dumps(report))
        incomplete = client.get(path, params={"as_of": "2015-07-30"}).json()
        assert "candidate_version" not in incomplete and incomplete["status"] == "insufficient_data"
        assert client.get(path, params={"as_of": "2015-07-31"}).json() == report
        assert client.post(path).status_code == 405
        (tmp_path / "model_manifest.json").write_text(json.dumps({"version": "new"}))
        assert client.get(path).status_code == 503


def test_replay_buttons_advance_and_reset_in_session(monkeypatch):
    from streamlit.testing.v1 import AppTest

    from dashboard import monitor

    events = []

    def replay(path, **params):
        if path == "catalog":
            return [{"store": 7, "category": "long_life", "origin": "2015-05-29"}]
        events.append(params["as_of"])
        return {"daily": []}

    monkeypatch.setattr(monitor, "get", replay)
    app = AppTest.from_string(
        "from dashboard.monitor import monitor\nmonitor()", default_timeout=20
    ).run()
    assert not app.exception and events[-1] == "2015-06-12"
    app.button(key="monitor_reset").click().run()
    assert events[-1] == "2015-06-05"
    app.button(key="monitor_next").click().run()
    assert events[-1] == "2015-06-06"
    app.button(key="monitor_play").click().run()
    assert app.session_state["review_play"]
    app.button(key="monitor_pause").click().run()
    assert not app.exception and not app.session_state["review_play"]
