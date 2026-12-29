"""Turn the daily panel into a supervised table: one row per origin, series and horizon.

Rule against leakage: a forecast issued at the close of `origin` may use
    * demand up to and including the origin,
    * the calendar of the target day (promotion, holiday, opening) because it is planned,
    * fixed store and product attributes.

Demand history is divided by `level_28`, the average open-day demand of the last four
weeks. Large and small stores then share one scale and one model can learn from all.
"""

import numpy as np
import pandas as pd

from ..common.settings import HORIZON, KEY, SERIES

RECENT = ["level_7_ratio", "level_14_ratio", "volatility_28", "promo_uplift_56"]
COMPARABLE = ["lag_14_ratio", "lag_21_ratio", "lag_28_ratio", "promo_lag_21", "comparable_4_ratio"]
CALENDAR = ["horizon", "weekday", "day_of_month", "week_of_year", "month", "promo", "discount_depth",
            "is_holiday", "school_holiday", "closed_yesterday", "closed_tomorrow", "weather_index"]
PROFILE = ["competition_distance", "weather_sensitivity"]
CATEGORICAL = ["store", "category", "store_type", "assortment", "region"]
FEATURES = [*RECENT, *COMPARABLE, *CALENDAR, *PROFILE, *CATEGORICAL]

FEATURE_GROUPS = {
    "Recent demand": (RECENT, "Known at the close of the origin day"),
    "Comparable days": (COMPARABLE, "At least 14 days before the target day"),
    "Planned calendar": (CALENDAR, "Published before the forecast is issued"),
    "Store profile": (PROFILE + CATEGORICAL, "Fixed attributes"),
}


def recent_demand(panel: pd.DataFrame) -> pd.DataFrame:
    """Features measured at the origin."""
    demand = panel.demand.where(panel.open == 1)          # closed days are not zero demand
    groups = [panel[c] for c in SERIES]

    def rolling(values, days, how):
        return values.groupby(groups).transform(
            lambda s: getattr(s.rolling(days, min_periods=days // 4), how)()
        )

    level = rolling(demand, 28, "mean")
    promo_level = rolling(demand.where(panel.promo == 1), 56, "mean")
    regular_level = rolling(demand.where(panel.promo == 0), 56, "mean")
    return panel[SERIES].assign(
        origin=panel.date,
        level_28=level,
        level_7_ratio=rolling(demand, 7, "mean") / level,
        level_14_ratio=rolling(demand, 14, "mean") / level,
        volatility_28=rolling(demand, 28, "std") / level,
        promo_uplift_56=promo_level / regular_level,
    )


def comparable_mean(panel: pd.DataFrame) -> pd.Series:
    """Mean of the last 4 days with the same weekday and promotion status, 14+ days old."""
    demand = panel.demand.where(panel.open == 1)
    result = pd.Series(np.nan, index=panel.index)
    by_weekday = [panel.store, panel.category, panel.date.dt.dayofweek]
    for status in (0, 1):
        matching = demand.where(panel.promo == status)
        average = matching.groupby(by_weekday).transform(
            lambda s: s.dropna().rolling(4, min_periods=1).mean().reindex(s.index).ffill().shift(2)
        )
        result = result.where(panel.promo != status, average)
    return result


def target_day(panel: pd.DataFrame, calendar: pd.DataFrame, info: pd.DataFrame) -> pd.DataFrame:
    """Features and labels attached to the day being forecast."""
    days = calendar.sort_values(["store", "date"]).copy()
    by_store = days.groupby("store").open
    days["closed_yesterday"] = 1 - by_store.shift(1, fill_value=1)
    days["closed_tomorrow"] = 1 - by_store.shift(-1, fill_value=1)
    days["is_holiday"] = days.state_holiday.ne("0").astype(int)

    planned = ["is_holiday", "school_holiday", "closed_yesterday", "closed_tomorrow", "weather_index"]
    profile = ["competition_distance", "weather_sensitivity", "store_type", "assortment", "region"]
    rows = (
        panel[[*KEY, "open", "promo", "discount_depth", "demand", "demand_source"]]
        .merge(days[["store", "date", *planned]], on=["store", "date"])
        .merge(info[[*SERIES, *profile]], on=SERIES)
        .sort_values(KEY).reset_index(drop=True)
    )
    rows["weekday"] = rows.date.dt.dayofweek
    rows["day_of_month"] = rows.date.dt.day
    rows["week_of_year"] = rows.date.dt.isocalendar().week.astype(int)
    rows["month"] = rows.date.dt.month

    demand = rows.demand.where(rows.open == 1)
    groups = [rows[c] for c in SERIES]
    for lag in (14, 21, 28):
        rows[f"lag_{lag}"] = demand.groupby(groups).shift(lag)
    rows["promo_lag_21"] = rows.promo.groupby(groups).shift(21)
    rows["comparable_4"] = comparable_mean(rows)
    return rows


def build_features(panel, calendar, info, origins) -> pd.DataFrame:
    """Join origin and target features for every requested origin and all horizons."""
    panel = panel.sort_values(KEY).reset_index(drop=True)
    at_origin = recent_demand(panel)
    at_origin = at_origin[at_origin.origin.isin(origins)]
    at_target = target_day(panel, calendar, info)

    blocks = []
    for horizon in range(1, HORIZON + 1):
        block = at_origin.assign(horizon=horizon, date=at_origin.origin + pd.Timedelta(days=horizon))
        blocks.append(block.merge(at_target, on=KEY))
    table = pd.concat(blocks, ignore_index=True)
    for name in ("lag_14", "lag_21", "lag_28", "comparable_4"):
        table[f"{name}_ratio"] = table.pop(name) / table.level_28
    return table.sort_values(["origin", *SERIES, "horizon"]).reset_index(drop=True)
