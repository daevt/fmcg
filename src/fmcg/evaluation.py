"""Frozen forecast evaluation, weekly decision replays, and inventory buffers."""

from __future__ import annotations

import hashlib
import json

import joblib
import pandas as pd

from .features import CATEGORICAL, NUMERIC, make_features
from .inference import BAND_KEYS, with_bands
from .paths import CONFIG, OUT
from .selection import (
    KEY,
    ML,
    SERIES,
    baseline_values,
    fit_global,
    global_values,
    issue_rows,
    results,
    score,
)

CAL_START = pd.Timestamp(CONFIG["selection_end"])
CAL_END = pd.Timestamp(CONFIG["calibration_end"])
TEST_START = pd.Timestamp(CONFIG["policy_end"])
LAST_ORIGIN = pd.Timestamp(CONFIG["tail_end"]) - pd.DateOffset(days=14)
CAL_ISSUES = pd.date_range(CAL_START, CAL_END - pd.DateOffset(days=14))
TEST_ISSUES = pd.date_range(TEST_START, LAST_ORIGIN)
WEEKLY_ISSUES = pd.date_range(CAL_END, LAST_ORIGIN, freq="7D")


def point_pair(panel, block, names, fitted):
    simple = [name for name in names if name != ML]
    forecasts = baseline_values(panel, block, simple)
    if ML in names:
        forecasts[ML] = global_values(block, fitted)
    return pd.concat([results(block, forecasts[name], name) for name in names], ignore_index=True)


def sales_comparison(panel, test, primary, config):
    """Replace both demand history and the training label, keeping the scoring target fixed."""
    proxy = make_features(panel, history_col="sales_units")
    proxy["demand_units"] = proxy.sales_units
    subset = issue_rows(proxy, TEST_ISSUES)
    if not subset[KEY].equals(test[KEY]):
        raise ValueError("Sales and demand experiments have different test records")
    fitted = fit_global(proxy, TEST_START, config)
    proxy_values = global_values(subset, fitted)
    paired = pd.concat(
        [results(test, primary, ML, "demand"), results(test, proxy_values, ML, "sales")],
        ignore_index=True,
    )
    paired["censored"] = paired.sales_units.lt(paired.demand_units)
    paired.to_parquet(OUT / "sales_proxy_predictions.parquet", index=False)
    score(paired, ["candidate", "censored"]).to_csv(OUT / "sales_proxy_segments.csv", index=False)
    score(paired, ["candidate"]).to_csv(OUT / "sales_proxy_metrics.csv", index=False)


def weekly_replay(panel, features, names, config, final_model):
    """Refit on each Friday's completed labels. Hyperparameters stay frozen."""
    blocks = issue_rows(features, WEEKLY_ISSUES)
    forecasts = []
    for origin, block in blocks.groupby("origin", sort=True):
        print(f"Weekly inventory forecast | {origin.date()}", flush=True)
        fitted = None
        if ML in names:
            fitted = final_model if origin == TEST_START else fit_global(features, origin, config)
        rows = point_pair(panel, block, names, fitted)
        forecasts.append(rows[KEY + ["prediction", "model"]])
    panel_forecasts = pd.concat(forecasts, ignore_index=True)
    panel_forecasts.to_parquet(OUT / "weekly_forecasts.parquet", index=False)
    return panel_forecasts


def evaluate():
    """Notebook 11. No test rows participate in model or buffer selection."""
    settings = json.loads((OUT / "selection.json").read_text(encoding="utf-8"))
    panel = pd.read_parquet(OUT / "cleaned_panel.parquet")
    features = pd.read_parquet(OUT / "features.parquet")
    names = [settings["champion"], settings["baseline"]]
    config = settings["lightgbm"]
    print("Calibrating against the separate eight-week period", flush=True)
    calibration = issue_rows(features, CAL_ISSUES)
    initial = fit_global(features, CAL_START, config) if ML in names else None
    cal_points = point_pair(panel, calibration, names, initial)
    cal_points.to_parquet(OUT / "calibration_predictions.parquet", index=False)
    score(cal_points, BAND_KEYS).to_csv(OUT / "calibration_metrics.csv", index=False)

    print("Refitting for the final forecast comparison", flush=True)
    test = issue_rows(features, TEST_ISSUES)
    fitted = fit_global(features, TEST_START, config)
    points = point_pair(panel, test, names, fitted)
    points.to_parquet(OUT / "test_points.parquet", index=False)
    point_scores = score(points, ["model"])
    point_scores.to_csv(OUT / "test_point_metrics.csv", index=False)
    for level, fields in {
        "horizon": ["horizon"],
        "category": ["category"],
        "store": ["store"],
        "promo": ["promo_plan"],
        "series": SERIES,
    }.items():
        score(points, ["model", *fields]).to_csv(OUT / f"test_by_{level}.csv", index=False)
    joblib.dump(fitted, OUT / "trained_lightgbm.joblib", compress=3)
    print("Checking sales censoring on the same demand targets", flush=True)
    sales_comparison(panel, test, global_values(test, fitted), config)
    weekly_replay(panel, features, names, config, fitted)
    return point_scores


def uncertainty(calibration):
    """Two distinct distributions for daily intervals and protection-period shortages."""
    if not calibration.date.between(CAL_START, CAL_END, inclusive="right").all():
        raise ValueError("Forecast residuals fall outside the calibration period")
    if calibration.duplicated(["model", *KEY]).any():
        raise ValueError("Duplicate forecasts cannot calibrate an interval")
    errors = calibration.assign(residual=calibration.demand_units - calibration.prediction)
    valid = errors.loc[errors.target_observed & errors.open.eq(1)]
    quantiles = valid.groupby(BAND_KEYS, observed=True).residual.quantile([0.05, 0.95]).unstack()
    bands = quantiles.rename(columns={0.05: "p05", 0.95: "p95"}).reset_index()
    buffers = []
    for length in range(8, 15):
        window = errors[errors.horizon.le(length)]
        grouped = window.groupby(["model", *SERIES, "origin"], observed=True)
        sums = grouped.agg(n=("target_observed", "sum"), residual=("residual", "sum")).reset_index()
        pool = sums.loc[sums.n.eq(length)].groupby(["model", "category"], observed=True)
        safety = pool.residual.quantile(0.95).clip(lower=0).rename("buffer_units")
        table = pd.concat([safety, pool.size().rename("samples")], axis=1).reset_index()
        buffers.append(table.assign(protection_days=length))
    stock = pd.concat(buffers, ignore_index=True)
    pairs = errors[["model", "category"]].drop_duplicates()
    if len(stock) != len(pairs) * 7 or len(bands) != len(pairs) * 14:
        raise ValueError("Insufficient calibration coverage for one or more model/category pairs")
    return bands, stock


def coverage(points, by):
    observed = points.loc[points.target_observed & points.open.eq(1)].copy()
    observed["covered"] = observed.demand_units.between(observed.lower, observed.upper)
    observed["width"] = observed.upper - observed.lower
    return (
        observed.groupby(by, observed=True)
        .agg(
            open_n=("covered", "size"),
            interval_coverage=("covered", "mean"),
            mean_width=("width", "mean"),
        )
        .reset_index()
    )


def release(settings, bands, stock, points):
    folder = OUT / "best_model"
    folder.mkdir(exist_ok=True, parents=True)
    name = settings["champion"]
    pack = {"champion": name, "bands": bands[bands.model.eq(name)]}
    if name == ML:
        pack["fitted"] = joblib.load(OUT / "trained_lightgbm.joblib")
    else:
        history = pd.read_parquet(
            OUT / "cleaned_panel.parquet",
            columns=[*SERIES, "date", "open", "demand_units", "target_observed"],
        )
        pack["past"] = history.loc[history.date <= LAST_ORIGIN]
    columns = list(dict.fromkeys([*KEY, *CATEGORICAL, *NUMERIC]))
    features = pd.read_parquet(OUT / "features.parquet", columns=columns)
    inputs = issue_rows(features, TEST_ISSUES)
    expected = points.loc[points.model.eq(name), KEY].reset_index(drop=True)
    if not inputs[KEY].equals(expected):
        raise ValueError("The test series no longer match the inputs to be released")
    inputs.to_parquet(folder / "inputs.parquet", index=False)
    fingerprint = hashlib.sha256()
    fingerprint.update(joblib.hash(pack).encode())
    fingerprint.update(stock.to_csv(index=False).encode())
    fingerprint.update(pd.util.hash_pandas_object(inputs, index=False).values.tobytes())
    version = fingerprint.hexdigest()[:16]
    pack["version"] = version
    joblib.dump(pack, folder / "model.joblib", compress=3)
    source = OUT / "source_manifest.json"
    manifest = {
        **settings,
        "profile": json.loads(source.read_text()).get("profile", "research")
        if source.exists()
        else "research",
        "version": version,
        "training_end": str(TEST_START.date()),
        "first_origin": str(TEST_ISSUES.min().date()),
        "last_origin": str(LAST_ORIGIN.date()),
        "calibration_end": str(CAL_END.date()),
        "forecast_horizon": 14,
        "residual": "actual minus predicted",
        "interval": "P05 and P95 by model, category and horizon",
        "safety_stock": "Nonnegative P95 of total residual over 7 + lead time days",
    }
    (OUT / "model_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return version


def calibrate():
    """Notebook 12. Fit daily bands and buffers, measure open-day coverage and export."""
    settings = json.loads((OUT / "selection.json").read_text(encoding="utf-8"))
    calibration = pd.read_parquet(OUT / "calibration_predictions.parquet")
    bands, stock = uncertainty(calibration)
    bands.to_csv(OUT / "interval_quantiles.csv", index=False)
    stock.to_csv(OUT / "safety_stock.csv", index=False)
    points = pd.read_parquet(OUT / "test_points.parquet")
    labeled = with_bands(points, bands)
    version = release(settings, bands, stock, points)
    labeled["model_version"] = version
    labeled.to_parquet(OUT / "test_predictions.parquet", index=False)
    scores = score(labeled, ["model"]).merge(coverage(labeled, ["model"]), on="model")
    scores.to_csv(OUT / "test_metrics.csv", index=False)
    coverage(labeled, BAND_KEYS).to_csv(OUT / "test_interval_coverage.csv", index=False)
    return scores


if __name__ == "__main__":
    print(evaluate().to_string(index=False))
    print(calibrate().to_string(index=False))
