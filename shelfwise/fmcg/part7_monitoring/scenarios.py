"""Replay the test period with the frozen champion under three scenarios.

    normal        history as it happened
    demand shift  fresh demand rises by 40% from 13 June (a nearby competitor closes)
    promo feed    from 13 June the promotion calendar arrives empty (an upstream failure)

Each scenario rebuilds the features and reissues the weekly forecasts, so the model reacts
exactly as it would in production.
"""

import pandas as pd

from ..common.settings import KEY
from ..part4_features.build_features import build_features
from ..part4_features.splits import window_origins
from ..part5a_forecasting.backtest import issue_forecast
from ..part5a_forecasting.data import ForecastData
from ..part5a_forecasting.uncertainty import add_intervals

EVENT = pd.Timestamp("2015-06-13")
SHIFT = 1.40
SCENARIOS = ["normal", "demand shift", "promo feed"]


def scenario_data(name, panel, calendar, info, origins) -> ForecastData:
    """What the forecasting system would see if the scenario happened."""
    after = panel.date >= EVENT
    if name == "demand shift":
        affected = after & (panel.category == "fresh")
        panel = panel.assign(demand=panel.demand.where(~affected, (panel.demand * SHIFT).round()))
    features = build_features(panel, calendar, info, origins)
    if name == "promo feed":
        # Only forecasts issued after the failure miss the promotion plan.
        broken = features.origin >= EVENT
        features.loc[broken, ["promo", "discount_depth"]] = 0
    return ForecastData(panel, features)


def with_ratios(rows, features) -> pd.DataFrame:
    """Add the scale-free columns used by PSI."""
    context = features[["origin", *KEY, "level_28", "discount_depth"]]
    rows = rows.merge(context, on=["origin", *KEY])
    return rows.assign(demand_ratio=rows.demand / rows.level_28, forecast_ratio=rows.forecast / rows.level_28)


def latest_forecast(rows) -> pd.DataFrame:
    """Keep the most recent forecast of each day, on open days with reported sales."""
    return rows[(rows.horizon <= 7) & (rows.open == 1) & (rows.demand_source == "observed")]


def replay(name, champion, past, panel, calendar, info) -> tuple[pd.DataFrame, ForecastData]:
    """Forecasts and actual demand of the test period under one scenario."""
    origins = window_origins("test")
    data = scenario_data(name, panel, calendar, info, origins)
    issued = pd.concat([issue_forecast(champion, data, origin) for origin in origins])
    # Intervals use the errors of the forecasts issued before the test period as well.
    banded = add_intervals(pd.concat([past[past.origin < origins[0]], issued], ignore_index=True))
    live = banded[banded.origin.isin(origins)]
    return with_ratios(latest_forecast(live), data.features), data
