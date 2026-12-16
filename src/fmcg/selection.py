"""Time-ordered selection of a pooled direct forecast and calendar baselines."""

from __future__ import annotations

import json
from itertools import product

import lightgbm as lgb
import numpy as np
import pandas as pd
from statsmodels.tsa.holtwinters import ExponentialSmoothing

from .features import CATEGORICAL, Encoder
from .paths import CONFIG, OUT

FOLDS = pd.date_range("2014-10-17", periods=4, freq="14D")
SERIES = ["store", "category"]
KEY = [*SERIES, "origin", "date", "horizon"]
TRUTH = ["demand_units", "sales_units", "target_observed", "open", "promo_plan"]
WEEKLY = "seasonal_naive"
ML = "lightgbm"
BENCHMARKS = (WEEKLY, "ma7", "ma28", "ets", "ets_damped")
GRID = tuple(product((0.03, 0.07), (15, 31), (20, 50)))
ROUNDS = (150, 300)


def score(rows, by):
    """Use a common label mask. MAPE counts strictly positive labels only."""
    y = rows.loc[rows.target_observed.astype(bool)].copy()
    err = y.demand_units - y.prediction
    y["ae"] = err.abs()
    y["se"] = err**2
    y["ape"] = 100 * err.abs() / y.demand_units.where(y.demand_units > 0)
    y["error"] = err
    y["open_error"] = err.abs().where(y.open.eq(1))
    result = (
        y.groupby(by, observed=True)
        .agg(
            n=("ae", "size"),
            mae=("ae", "mean"),
            rmse=("se", "mean"),
            mape=("ape", "mean"),
            mape_n=("ape", "count"),
            bias=("error", "mean"),
            open_mae=("open_error", "mean"),
            absolute_total=("ae", "sum"),
            units=("demand_units", "sum"),
        )
        .reset_index()
    )
    result["rmse"] = np.sqrt(result.rmse)
    absolute = result.pop("absolute_total")
    actual = result.pop("units")
    result["wape"] = 100 * absolute / actual.where(actual.gt(0))
    return result


def as_of(features, origin, stride=1):
    """Choose by label date. An 8-day stride during search rotates over weekdays."""
    eligible = features.date.le(origin) & features.open.eq(1) & features.target_observed
    if stride > 1:
        eligible &= (origin - features.origin).dt.days.mod(stride).eq(0)
    fit = features.loc[eligible].copy()
    if fit.empty or (fit.origin >= fit.date).any():
        raise ValueError("Expected dated training labels strictly after their issue times")
    return fit


def issue_rows(features, origins):
    """A complete block of 14 horizons is required for every series and origin."""
    origins = pd.DatetimeIndex(origins)
    block = features[features.origin.isin(origins)].sort_values(KEY).reset_index(drop=True)
    counts = block.groupby([*SERIES, "origin"], observed=True).size()
    n_series = features.groupby(SERIES, observed=True).ngroups
    if (
        len(counts) != len(origins) * n_series
        or not counts.eq(14).all()
        or not np.array_equal(block.horizon, np.tile(np.arange(1, 15), len(counts)))
        or not (block.date - block.origin).dt.days.eq(block.horizon).all()
    ):
        raise ValueError("Missing or inconsistent 14-day forecast horizon")
    return block


def open_only(block, predictions):
    return np.where(block.open.eq(1), np.maximum(np.asarray(predictions), 0.0), 0.0)


def results(block, prediction, name, variant=None):
    output = block[KEY + TRUTH].copy()
    output["model"] = name
    output["candidate"] = variant or name
    output["prediction"] = open_only(block, prediction)
    if not np.isfinite(output.prediction).all():
        raise ValueError(f"Non-finite forecasts from {name}")
    return output


def seasonal_path(history, damped):
    """Additive weekly Holt-Winters with fixed coefficients, optionally damping trend."""
    model = ExponentialSmoothing(
        history,
        trend="add",
        seasonal="add",
        seasonal_periods=7,
        damped_trend=damped,
        initialization_method="heuristic",
    )
    fit = model.fit(
        smoothing_level=0.25,
        smoothing_trend=0.03,
        smoothing_seasonal=0.15,
        damping_trend=0.95 if damped else None,
        optimized=False,
    )
    return fit.forecast(14)


def baseline_values(history, block, names):
    """Rows in block may have arbitrary indices. Closed days keep calendar spacing.

    The two moving averages use open days in the preceding 7 or 28 calendar
    days. For weekly repetition and ETS, unavailable calendar entries use a
    previous open value for that weekday, then the previous open observation.
    """
    if set(names) - set(BENCHMARKS):
        raise ValueError("Unknown benchmark")
    paths = {name: np.empty(len(block)) for name in names}
    histories = {}
    for key, part in history.sort_values("date").groupby(SERIES, observed=True):
        values = part.set_index("date")
        observed = values.demand_units.where(values.target_observed & values.open.eq(1))
        spaced = observed.groupby(observed.index.dayofweek).ffill().ffill().fillna(0.0)
        histories[key] = (observed.to_numpy(float), spaced.to_numpy(float), observed.index)
    for (store, category, origin), positions in block.groupby(
        [*SERIES, "origin"], observed=True
    ).indices.items():
        seen, filled, dates = histories[store, category]
        n = dates.searchsorted(origin, side="right")
        if n < 28 or dates[n - 1] != origin or (origin - dates[n - 28]).days != 27:
            raise ValueError("Incomplete or too short calendar history")
        indices = block.horizon.to_numpy()[positions] - 1
        for name in names:
            if name == WEEKLY:
                estimate = filled[n - 7 : n][indices % 7]
            elif name.startswith("ma"):
                window = seen[n - int(name[2:]) : n]
                estimate = np.nanmean(window) if np.isfinite(window).any() else filled[n - 1]
            else:
                estimate = seasonal_path(filled[:n], name == "ets_damped")[indices]
            paths[name][positions] = estimate
    return paths


def dataset(fit):
    encoder = Encoder().fit(fit)
    train = lgb.Dataset(
        encoder.transform(fit),
        label=fit.demand_units,
        categorical_feature=list(CATEGORICAL),
        params={"max_bin": 127, "feature_pre_filter": False, "num_threads": 4},
    )
    return encoder, train


def boost(train, config):
    params = {
        "objective": "regression",
        "learning_rate": float(config["learning_rate"]),
        "num_leaves": int(config["num_leaves"]),
        "min_data_in_leaf": int(config["min_child_samples"]),
        "max_bin": 127,
        "feature_pre_filter": False,
        "verbosity": -1,
        "num_threads": 4,
        "force_col_wise": True,
        "deterministic": True,
        "seed": int(CONFIG["seed"]),
    }
    return lgb.train(params, train, num_boost_round=int(config["n_estimators"]))


def fit_global(features, cutoff, config):
    encoder, train = dataset(as_of(features, cutoff))
    return encoder, boost(train, config)


def global_values(block, fitted):
    encoder, model = fitted
    return model.predict(encoder.transform(block), num_threads=2)


def write_scores(predictions, prefix):
    predictions.to_parquet(OUT / f"{prefix}_predictions.parquet", index=False)
    groups = ["model", "candidate"]
    pooled = score(predictions, groups).sort_values(["mae", "rmse", "candidate"]).reset_index(drop=True)
    pooled.to_csv(OUT / f"{prefix}_metrics.csv", index=False)
    score(predictions, [*groups, "origin"]).to_csv(OUT / f"{prefix}_folds.csv", index=False)
    return pooled


def run_baselines():
    panel = pd.read_parquet(OUT / "cleaned_panel.parquet")
    features = pd.read_parquet(OUT / "features.parquet", columns=KEY + TRUTH)
    block = issue_rows(features, FOLDS)
    values = baseline_values(panel, block, BENCHMARKS)
    predictions = pd.concat(
        [results(block, path, name) for name, path in values.items()], ignore_index=True
    )
    return write_scores(predictions, "baseline")


def parameter_grid():
    for rate, leaves, child in GRID:
        for rounds in ROUNDS:
            name = f"lgb_{rate:.2f}_{leaves}_{child}_{rounds}"
            yield (
                name,
                {
                    "learning_rate": rate,
                    "num_leaves": leaves,
                    "min_child_samples": child,
                    "n_estimators": rounds,
                },
            )


def select(features, benchmarks):
    """Eight 300-tree fits per fold also yield the matching 150-tree checkpoints."""
    block = issue_rows(features, FOLDS)
    expected = block[KEY + TRUTH]
    for name in BENCHMARKS:
        old = benchmarks[benchmarks.model.eq(name)][KEY + TRUTH].reset_index(drop=True)
        if not old.equals(expected):
            raise ValueError("Rerun the baseline comparison on the current feature panel")
    paths = []
    configurations = dict(parameter_grid())
    training = []
    for origin in FOLDS:
        sample = as_of(features, origin, stride=8)
        encoder, train = dataset(sample)
        hold = block.loc[block.origin.eq(origin)]
        x = encoder.transform(hold)
        training.append(
            {
                "origin": origin,
                "train_rows": len(sample),
                "first_label": sample.date.min(),
                "last_label": sample.date.max(),
                "stride_days": 8,
                "forecast_rows": len(hold),
            }
        )
        print(
            f"{origin.date()} | {len(sample):,} training rows | {len(hold):,} forecasts per candidate",
            flush=True,
        )
        for rate, leaves, child in GRID:
            key = f"lgb_{rate:.2f}_{leaves}_{child}"
            model = boost(train, configurations[f"{key}_{max(ROUNDS)}"])
            for rounds in ROUNDS:
                estimates = model.predict(x, num_iteration=rounds, num_threads=2)
                paths.append(results(hold, estimates, ML, f"{key}_{rounds}"))
    pd.DataFrame(training).to_csv(OUT / "selection_windows.csv", index=False)
    return pd.concat([benchmarks, *paths], ignore_index=True)


def run_selection():
    features = pd.read_parquet(OUT / "features.parquet")
    baselines = pd.read_parquet(OUT / "baseline_predictions.parquet")
    combined = select(features, baselines)
    ranking = write_scores(combined, "validation")
    grid = pd.DataFrame([{"candidate": name, **params} for name, params in parameter_grid()])
    grid.merge(ranking, on="candidate", validate="one_to_one").to_csv(
        OUT / "grid_search.csv", index=False
    )
    best = ranking.iloc[0]
    best_ml = ranking.loc[ranking.model.eq(ML)].iloc[0]
    decision = {
        "champion": best.model,
        "candidate": best.candidate,
        "baseline": WEEKLY if best.model != WEEKLY else ML,
        "lightgbm": dict(parameter_grid())[best_ml.candidate],
        "rule": "Lowest pooled MAE, then RMSE, then candidate ID on four 14-day windows.",
        "selection_origins": FOLDS.strftime("%Y-%m-%d").tolist(),
        "search_stride_days": 8,
        "refit_stride_days": 1,
    }
    (OUT / "selection.json").write_text(json.dumps(decision, indent=2), encoding="utf-8")
    return ranking


if __name__ == "__main__":
    print(run_baselines().to_string(index=False))
    print(run_selection().head().to_string(index=False))
