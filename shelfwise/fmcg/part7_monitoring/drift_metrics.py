"""The monitoring metrics and how they are computed.

All of them use the last 14 days of matured forecasts (issued 1 to 7 days ahead).

    Rolling WAPE   100 * sum|actual - forecast| / sum(actual)
    WAPE ratio     rolling WAPE / validation WAPE          1.0 = as good as expected
    Rolling bias   sum(actual - forecast) / sum(actual)    + = under-forecast
    Coverage       share of actual values inside the 90% interval
    PSI            sum over bins of (p_now - p_ref) * ln(p_now / p_ref)

PSI (Population Stability Index) compares two distributions. Cut the reference values into
10 bins of equal size, count which share of the recent values falls into each bin and add
up the differences. 0 = identical, below 0.10 stable, above 0.25 a clear shift.
"""

import numpy as np
import pandas as pd

from ..common.metrics import score
from ..common.settings import CONFIG

LIMITS = CONFIG["monitoring"]

# What is compared with the reference period. Demand is divided by the store's own level.
PSI_SIGNALS = {
    "psi_input": "discount_depth",       # did the planning feed change?
    "psi_forecast": "forecast_ratio",    # does the model answer differently?
    "psi_demand": "demand_ratio",        # do customers behave differently?
}


def psi_table(reference, recent, bins=10) -> pd.DataFrame:
    """Contribution of every bin, so the number can be explained."""
    reference, recent = np.asarray(reference, float), np.asarray(recent, float)
    inner = np.unique(np.quantile(reference, np.linspace(0, 1, bins + 1)[1:-1]))
    edges = np.concatenate([[-np.inf], inner, [np.inf]])

    def shares(values):
        counts = np.histogram(values, edges)[0] + 0.5     # avoids log(0) in empty bins
        return counts / counts.sum()

    p_ref, p_now = shares(reference), shares(recent)
    return pd.DataFrame({"from": edges[:-1], "to": edges[1:], "p_ref": p_ref, "p_now": p_now,
                         "contribution": (p_now - p_ref) * np.log(p_now / p_ref)})


def psi(reference, recent, bins=10) -> float:
    return float(psi_table(reference, recent, bins).contribution.sum())


def daily_signals(live: pd.DataFrame, reference: pd.DataFrame) -> pd.DataFrame:
    """One row per day with every metric over the trailing 14-day window."""
    expected = score(reference.demand, reference.forecast)["WAPE"]
    window = pd.Timedelta(days=LIMITS["window_days"])
    records = []
    for today in sorted(live.date.unique()):
        recent = live[(live.date > today - window) & (live.date <= today)]
        if recent.date.max() - live.date.min() < window - pd.Timedelta(days=1):
            continue                                       # wait for a full window
        now = score(recent.demand, recent.forecast)
        records.append({
            "date": today, "n": now["n"], "wape": now["WAPE"], "wape_ratio": now["WAPE"] / expected,
            "bias": now["Bias"] / 100,
            "coverage": recent.demand.between(recent.lower, recent.upper).mean(),
            **{name: psi(reference[column], recent[column]) for name, column in PSI_SIGNALS.items()},
        })
    return pd.DataFrame(records)
