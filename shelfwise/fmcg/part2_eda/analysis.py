"""Four questions about demand, answered on the development period only.

    Q1  Which regular patterns repeat?          -> autocorrelation, STL decomposition
    Q2  What do promotions do?                  -> paired comparison and t-test
    Q3  When does demand behave unusually?      -> outliers and the events behind them
    Q4  Which store-category series matter most, and which are hard to plan? -> ABC-XYZ
"""

import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.tsa.seasonal import STL
from statsmodels.tsa.stattools import acf

from ..common.settings import SERIES


def network_series(panel, category=None) -> pd.Series:
    """Average open-day demand per store: comparable across days."""
    rows = panel[panel.open == 1]
    if category:
        rows = rows[rows.category == category]
    return rows.groupby("date").demand.mean()


def autocorrelation(panel, lags=28) -> pd.DataFrame:
    """Mean autocorrelation over the 40 series. Closed days are skipped, not set to zero."""
    demand = panel.assign(demand=panel.demand.where(panel.open == 1))
    curves = [acf(days.demand, nlags=lags, missing="conservative")
              for _, days in demand.groupby(SERIES)]
    return pd.DataFrame({"lag": range(lags + 1), "acf": np.mean(curves, axis=0)})


def decompose(panel, category) -> pd.DataFrame:
    """STL with a 14-day season and a slow trend (about one quarter).

    Sundays and holidays are closed. They are interpolated so that the season stays regular.
    """
    daily = network_series(panel[panel.date.dt.dayofweek < 6], category)
    daily = daily.asfreq("D").interpolate()
    fit = STL(daily, period=14, trend=91, robust=True).fit()
    return pd.DataFrame({"observed": daily, "trend": fit.trend, "seasonal": fit.seasonal,
                         "residual": fit.resid})


def seasonal_strength(parts: pd.DataFrame) -> dict:
    """1 = the component explains everything, 0 = nothing (Hyndman and Athanasopoulos)."""
    noise = parts.residual.var()
    return {name: max(0, 1 - noise / (parts[name] + parts.residual).var())
            for name in ("trend", "seasonal")}


def promotion_effect(panel) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Compare promotion and regular days of the SAME series and the SAME weekday.

    H0: promotions do not change demand. Each store contributes one paired difference.
    Promotions are not randomised, so this is an association, not a proven cause.
    """
    rows = panel[(panel.open == 1) & panel.date.dt.dayofweek.lt(5)]
    means = rows.groupby([*SERIES, rows.date.dt.dayofweek.rename("weekday"), "promo"]).demand.mean().unstack()
    uplift = (means[1] / means[0] - 1).groupby(SERIES).mean().rename("uplift").reset_index()
    tests = []
    for category, group in uplift.groupby("category"):
        test = stats.ttest_1samp(group.uplift, 0)
        low, high = test.confidence_interval()
        tests.append({"category": category, "stores": len(group), "uplift": group.uplift.mean(),
                      "ci_low": low, "ci_high": high, "t": test.statistic, "p_value": test.pvalue})
    return uplift, pd.DataFrame(tests)


def outliers(panel, calendar) -> tuple[pd.DataFrame, pd.DataFrame]:
    """IQR rule within series and weekday, then look for the business event behind each flag."""
    rows = panel[panel.open == 1].copy()
    groups = rows.groupby([*SERIES, rows.date.dt.dayofweek]).demand
    q1, q3 = groups.transform("quantile", 0.25), groups.transform("quantile", 0.75)
    rows["high"] = rows.demand > q3 + 1.5 * (q3 - q1)
    rows["low"] = rows.demand < q1 - 1.5 * (q3 - q1)

    days = calendar.sort_values(["store", "date"])
    opening = days.groupby("store").open
    weekday = days.date.dt.dayofweek
    near_closure = (opening.shift(-1).eq(0) & weekday.ne(5)) | (opening.shift(1).eq(0) & weekday.ne(0))
    rows = rows.merge(days.assign(near_closure=near_closure)[["store", "date", "near_closure"]],
                      on=["store", "date"])
    christmas = (rows.date.dt.month == 12) & (rows.date.dt.day >= 10)
    rows["event"] = np.select(
        [christmas, rows.near_closure, rows.promo == 1],
        ["Christmas season", "Next to a holiday closure", "Promotion"], "Unexplained")
    flagged = rows[rows.high | rows.low]
    summary = flagged.groupby("event").agg(peaks=("high", "sum"), troughs=("low", "sum"))
    summary["share"] = (summary.peaks + summary.troughs) / len(flagged)
    return flagged, summary.sort_values("share", ascending=False).reset_index()


def abc_xyz(panel, info) -> pd.DataFrame:
    """ABC: share of revenue (80/15/5). XYZ: variability of weekly demand (CV)."""
    rows = panel.merge(info[[*SERIES, "list_price"]], on=SERIES)
    rows["value"] = rows.demand * rows.list_price * (1 - rows.discount_depth)
    weekly = rows.groupby([*SERIES, pd.Grouper(key="date", freq="W-FRI")]).demand.sum()
    weekly = weekly.groupby(SERIES).apply(lambda s: s.iloc[1:-1])      # drop incomplete weeks
    weekly.index = weekly.index.droplevel([0, 1])
    table = rows.groupby(SERIES).value.sum().sort_values(ascending=False).to_frame()
    table["share"] = table.value / table.value.sum()
    before = table.share.cumsum() - table.share
    table["abc"] = np.select([before < 0.80, before < 0.95], ["A", "B"], "C")
    table["cv"] = weekly.groupby(SERIES).std() / weekly.groupby(SERIES).mean()
    table["xyz"] = np.select([table.cv < 0.20, table.cv < 0.30], ["X", "Y"], "Z")
    return table.reset_index()
