"""Paired forecast comparisons for the released holdout and development-period EDA."""

import json

import numpy as np
import pandas as pd
from statsmodels.tsa.seasonal import STL
from statsmodels.tsa.stattools import acf

from .collection import DEV_END, DEV_START
from .selection import KEY, ML, WEEKLY, baseline_values, open_only, score

MODELS = [ML, "ets", WEEKLY]


def comparison_points(source, version):
    """Add a rolling Holt-Winters benchmark without modifying the published forecasts."""
    predictions = pd.read_parquet(source / "test_predictions.parquet")
    if set(predictions.model_version) != {version}:
        raise ValueError("Performance results belong to another release")
    truth = ["demand_units", "open", "target_observed"]
    columns = [*KEY, *truth, "model", "prediction"]
    original = predictions.loc[predictions.model.isin(MODELS), columns]
    anchor = original[original.model.eq(ML)].sort_values(KEY).reset_index(drop=True)
    if anchor.empty or anchor.duplicated(KEY).any():
        raise ValueError("Missing or duplicate LightGBM forecasts")
    parts = [anchor]
    missing = []
    for name in MODELS[1:]:
        block = original[original.model.eq(name)].sort_values(KEY).reset_index(drop=True)
        if block.empty:
            missing.append(name)
        elif block[KEY + truth].equals(anchor[KEY + truth]):
            parts.append(block)
        else:
            raise ValueError("Forecast keys or actuals do not match across models")
    if missing:
        history = pd.read_parquet(source / "cleaned_panel.parquet")
        for name, values in baseline_values(history, anchor, missing).items():
            parts.append(anchor.assign(model=name, prediction=open_only(anchor, values)))
    table = pd.concat(parts, ignore_index=True)
    if not np.isfinite(table.prediction).all():
        raise ValueError("Invalid performance predictions")
    return table.loc[table.target_observed].reset_index(drop=True)


def performance_data(source):
    compact = source / "performance.parquet"
    if compact.is_file():
        return pd.read_parquet(compact)
    version = json.loads((source / "model_manifest.json").read_text())["version"]
    return comparison_points(source, version)


def diagnostics(rows):
    metrics = score(rows, ["model"]).sort_values("mae")
    by_day = score(rows, ["model", "horizon"])
    # Average repeated forecasts for one target first, then total stores and groups.
    per_series = rows.groupby(["model", "date", "store", "category"], observed=True).agg(
        actual=("demand_units", "first"), prediction=("prediction", "mean")
    )
    daily = per_series.groupby(["model", "date"]).sum().reset_index()
    daily["date"] = daily.date.dt.strftime("%Y-%m-%d")
    error = rows.demand_units - rows.prediction
    bins = np.histogram_bin_edges(error, bins=35)
    histogram = pd.DataFrame({"left": bins[:-1], "right": bins[1:]})
    for name, values in error.groupby(rows.model, observed=True):
        histogram[name] = np.histogram(values, bins=bins)[0]
    return metrics, by_day, daily, histogram


def decompose(history):
    """Use only complete network days and the longest consecutive development segment."""
    sample = history[history.date.between(DEV_START, DEV_END)]
    if sample.empty:
        return None
    expected = sample.groupby(["store", "category"]).ngroups
    daily = sample[sample.target_observed].groupby("date").demand_units.agg(["sum", "size"])
    values = daily.loc[daily["size"].eq(expected), "sum"]
    if len(values) < 60:
        return None
    segments = values.index.to_series().diff().ne(pd.Timedelta(days=1)).cumsum()
    values = max((part for _, part in values.groupby(segments)), key=len)
    if len(values) < 60:
        return None
    fit = STL(values, period=7, robust=True).fit()
    data = pd.DataFrame(
        {
            "date": values.index.strftime("%Y-%m-%d"),
            "observed": values.to_numpy(),
            "trend": fit.trend.to_numpy(),
            "seasonal": fit.seasonal.to_numpy(),
            "residual": fit.resid.to_numpy(),
        }
    )
    correlations = acf(values, nlags=28, fft=True)[1:].tolist() if values.nunique() > 1 else []
    return data, correlations
