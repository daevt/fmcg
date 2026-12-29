"""Compare models and test whether the winner is really better."""

import numpy as np
import pandas as pd
from scipy import stats

from ..common.metrics import score_by
from ..common.settings import KEY, SEED, SERIES
from ..part4_features.splits import window_origins


def scored_rows(forecasts: pd.DataFrame, truth: pd.DataFrame, window: str) -> pd.DataFrame:
    """Open days of one window, matched with the simulated true demand."""
    rows = forecasts[forecasts.origin.isin(window_origins(window)) & (forecasts.open == 1)]
    rows = rows.merge(truth[[*KEY, "demand_true"]], on=KEY)
    return rows.rename(columns={"demand_true": "actual"})


def wape_interval(rows: pd.DataFrame, repeats=5000) -> dict:
    """95% interval of the WAPE: resample whole stores, because days of one store are related."""
    volume = pd.DataFrame({"error": (rows.actual - rows.forecast).abs(), "actual": rows.actual, "store": rows.store})
    by_store = volume.groupby("store")[["error", "actual"]].sum().to_numpy()
    draws = np.random.default_rng(SEED).integers(len(by_store), size=(repeats, len(by_store)))
    error, actual = by_store[draws].sum(axis=1).T
    low, high = np.quantile(100 * error / actual, [0.025, 0.975])
    return {"WAPE_low": low, "WAPE_high": high}


def leaderboard(rows: pd.DataFrame) -> pd.DataFrame:
    """All metrics per model, best WAPE first."""
    intervals = pd.DataFrame({model: wape_interval(group) for model, group in rows.groupby("model")}).T
    table = score_by(rows, "model").join(intervals, on="model")
    return table.sort_values("WAPE").reset_index(drop=True)


def paired_test(rows: pd.DataFrame, champion: str, rival: str, repeats=5000) -> dict:
    """Is the champion's error lower than the rival's on the same store-category series?

    H0: the mean difference in WAPE is zero. Each of the 40 series gives one paired
    difference. We report a paired t-test and a bootstrap interval that resamples stores.
    """
    table = score_by(rows[rows.model.isin([champion, rival])], ["model", *SERIES])
    wide = table.pivot(index=SERIES, columns="model", values="WAPE")
    difference = wide[rival] - wide[champion]
    by_store = difference.groupby("store").mean().to_numpy()
    rng = np.random.default_rng(SEED)
    means = rng.choice(by_store, size=(repeats, len(by_store))).mean(axis=1)
    low, high = np.quantile(means, [0.025, 0.975])
    return {
        "champion": champion, "rival": rival, "WAPE_gain": difference.mean(),
        "ci_low": low, "ci_high": high,
        "p_value": stats.ttest_1samp(by_store, 0).pvalue,
        "series_won": int((difference > 0).sum()), "series": len(difference),
    }
