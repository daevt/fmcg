"""Champion versus challenger: retrain only when it demonstrably helps."""

import copy

import pandas as pd

from ..common.metrics import score
from ..common.settings import CONFIG
from ..part4_features.build_features import build_features
from ..part4_features.splits import training_origins, window_origins
from ..part5a_forecasting.backtest import issue_forecast
from ..part5a_forecasting.data import ForecastData
from .scenarios import latest_forecast


def compare_challenger(champion, data, calendar, info, alert_date) -> dict:
    """Retrain on the first Friday after the alert, then score both on later weeks."""
    origins = window_origins("test")
    retrain_on = origins[origins >= alert_date][0]
    training = build_features(data.panel, calendar, info, training_origins().union(origins))
    challenger = copy.deepcopy(champion).fit(ForecastData(data.panel, training), retrain_on)

    later = origins[origins >= retrain_on]
    errors = {}
    for label, model in {"champion": champion, "challenger": challenger}.items():
        rows = latest_forecast(pd.concat([issue_forecast(model, data, origin) for origin in later]))
        errors[label] = score(rows.demand, rows.forecast)["WAPE"]
    gain = 1 - errors["challenger"] / errors["champion"]
    return {
        "alert_date": alert_date, "retrained_on": retrain_on, "weeks_compared": len(later),
        "champion_WAPE": errors["champion"], "challenger_WAPE": errors["challenger"], "gain": gain,
        "decision": "Promote challenger" if gain >= CONFIG["monitoring"]["challenger_gain"]
        else "Keep champion",
    }
