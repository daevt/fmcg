"""Zero sales is not zero demand: estimate demand on stockout and unreported days.

A stockout day is an open day that ends with an empty shelf. Sales are then only a
LOWER BOUND of demand. We replace them with the typical demand of comparable days:

    estimate = median of the last 6 uncensored open days of the same series
               with the same weekday and the same promotion status
    demand   = max(units sold, estimate)

Only earlier days are used, so the same rule can run every night in production.
"""

import numpy as np
import pandas as pd

from ..common.settings import SERIES

COMPARABLE_DAYS = 6


def typical_demand(panel: pd.DataFrame, by: list[str]) -> pd.Series:
    """Past-only median of trustworthy open days within each group."""
    trusted = panel.units_sold.where(panel.trusted)
    past = trusted.groupby([panel[c] for c in by]).shift()
    rolling = past.groupby([panel[c] for c in by]).transform(
        lambda s: s.dropna().rolling(COMPARABLE_DAYS, min_periods=1).median().reindex(s.index).ffill()
    )
    return rolling


def recover_demand(panel: pd.DataFrame) -> pd.DataFrame:
    """Add `demand`, the best estimate of what customers wanted, and its origin."""
    panel = panel.copy()
    is_open = panel.open == 1
    panel["stockout"] = is_open & panel.reported & panel.closing_stock.eq(0)
    panel["trusted"] = is_open & panel.reported & ~panel.stockout
    panel["weekday"] = panel.date.dt.dayofweek

    estimate = typical_demand(panel, [*SERIES, "weekday", "promo"])
    estimate = estimate.fillna(typical_demand(panel, [*SERIES, "promo"]))
    estimate = estimate.fillna(typical_demand(panel, SERIES))

    sold = panel.units_sold.fillna(0)
    corrected = np.maximum(sold, estimate.fillna(0))
    panel["demand"] = np.where(panel.trusted, sold, np.where(is_open, corrected, 0)).round()
    panel["demand_source"] = np.select(
        [~is_open, panel.trusted, panel.stockout], ["closed", "observed", "stockout"], "unreported"
    )
    return panel.drop(columns=["trusted", "weekday"])
