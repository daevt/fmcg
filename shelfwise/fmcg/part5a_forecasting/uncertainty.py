"""Prediction intervals from recent forecast errors (rolling split-conformal).

For every origin, take the forecasts issued in the previous weeks whose target days are
already over, and look at how wrong they were in relative terms:

    relative error = (actual - forecast) / forecast

The 5% and 95% quantiles of these errors, by category and forecast week, give the band

    lower = forecast * (1 + q05)       upper = forecast * (1 + q95)

The window moves forward every week, so the band widens after a difficult period and
narrows again afterwards. No distribution is assumed.
"""

import numpy as np
import pandas as pd

from ..common.settings import CONFIG

GROUP = ["category", "horizon_week"]


def matured_errors(rows: pd.DataFrame, origin, weeks=CONFIG["calibration_weeks"]) -> pd.DataFrame:
    """Errors already known at the origin, from the most recent weekly forecasts."""
    earliest = origin - pd.Timedelta(weeks=weeks)
    known = rows[(rows.origin >= earliest) & (rows.date <= origin) & (rows.open == 1) & (rows.forecast > 0)]
    known = known[known.demand_source == "observed"]
    return known.assign(relative_error=(known.demand - known.forecast) / known.forecast)


def add_intervals(rows: pd.DataFrame, coverage=CONFIG["interval_coverage"]) -> pd.DataFrame:
    """Attach `lower` and `upper` to the forecasts of ONE model."""
    rows = rows.assign(horizon_week=np.where(rows.horizon <= 7, 1, 2))
    tail = (1 - coverage) / 2
    issued = []
    for origin, block in rows.groupby("origin"):
        errors = matured_errors(rows, origin)
        if errors.groupby(GROUP).size().reindex(pd.MultiIndex.from_product(
                [["fresh", "packaged"], [1, 2]]), fill_value=0).min() < 100:
            continue    # not enough evidence yet: publish no interval
        bands = errors.groupby(GROUP).relative_error.quantile([tail, 1 - tail]).unstack()
        bands.columns = ["q_low", "q_high"]
        block = block.merge(bands.reset_index(), on=GROUP)
        block["lower"] = (block.forecast * (1 + block.q_low)).clip(lower=0)
        block["upper"] = block.forecast * (1 + block.q_high)
        issued.append(block.drop(columns=["q_low", "q_high"]))
    return pd.concat(issued, ignore_index=True)


def interval_quality(rows: pd.DataFrame, by) -> pd.DataFrame:
    """Coverage: share of actual values inside the band. Width: relative to demand."""
    rows = rows.assign(inside=rows.actual.between(rows.lower, rows.upper), width=rows.upper - rows.lower)
    table = rows.groupby(by).agg(n=("inside", "size"), coverage=("inside", "mean"),
                                 width=("width", "mean"), demand=("actual", "mean")).reset_index()
    table["relative_width"] = table.width / table.pop("demand")
    return table
