"""Forecast error metrics. Closed days are always excluded by the caller.

    error = actual - forecast        (positive = we under-forecast)

    MAE   = mean(|error|)                       units per day
    RMSE  = sqrt(mean(error^2))                 units, punishes large misses
    MAPE  = 100 * mean(|error| / actual)        percent, only where actual > 0
    WAPE  = 100 * sum(|error|) / sum(actual)    percent of volume, our main metric
    Bias  = 100 * sum(error) / sum(actual)      percent, sign shows the direction
"""

import numpy as np
import pandas as pd


def score(actual, forecast) -> dict:
    """Compute the five metrics for one set of matched observations."""
    actual = np.asarray(actual, dtype=float)
    error = actual - np.asarray(forecast, dtype=float)
    positive = actual > 0
    volume = actual.sum()
    return {
        "n": len(actual),
        "MAE": np.abs(error).mean(),
        "RMSE": np.sqrt((error**2).mean()),
        "MAPE": 100 * np.mean(np.abs(error[positive]) / actual[positive]),
        "WAPE": 100 * np.abs(error).sum() / volume,
        "Bias": 100 * error.sum() / volume,
    }


def score_by(rows: pd.DataFrame, by, actual="actual", forecast="forecast") -> pd.DataFrame:
    """Compute the metrics separately for every group in `by`."""
    by = [by] if isinstance(by, str) else list(by)
    records = []
    for key, group in rows.groupby(by, observed=True):
        records.append({**dict(zip(by, key)), **score(group[actual], group[forecast])})
    return pd.DataFrame(records)
