"""Forecast evaluation by release date, with a separate register of realized sales."""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from .paths import OUT

ITEM = ["store", "category"]
SERIES = [*ITEM, "horizon", "model_version"]
KEY = [*SERIES, "origin", "date"]
ISSUED = [*KEY, "prediction", "lower", "upper"]
OBSERVED = [*ITEM, "date", "open", "target_observed", "demand_units", "sales_units", "lost_units"]
MATCH = [*ITEM, "date"]
MIN_HISTORY = 7
WINDOW = "14D"


def stability(reference, current):
    """Population stability index with training deciles and half-count smoothing."""
    first = pd.Series(reference).dropna().to_numpy(dtype=float)
    later = pd.Series(current).dropna().to_numpy(dtype=float)
    if not len(first) or not len(later):
        raise ValueError("Both periods require nonmissing observations")
    cuts = np.unique(np.quantile(first, np.arange(1, 10) / 10))
    edges = np.r_[-np.inf, cuts, np.inf]

    def shares(values):
        counts = np.histogram(values, bins=edges)[0] + 0.5
        return counts / counts.sum()

    baseline, observed = shares(first), shares(later)
    components = (observed - baseline) * np.log(observed / baseline)
    return pd.DataFrame(
        {
            "lower_bound": edges[:-1],
            "upper_bound": edges[1:],
            "training": baseline,
            "recent": observed,
            "contribution": components,
        }
    )


def register(out=OUT):
    """Create the issued ledger once per version. Keep new actuals in a separate table."""
    spec = json.loads((out / "model_manifest.json").read_text(encoding="utf-8"))
    source = pd.read_parquet(out / "test_predictions.parquet", columns=[*ISSUED, "model"])
    source = source[source.model.eq(spec["champion"])]
    if set(source.model_version) != {spec["version"]}:
        raise ValueError("Model and test forecast versions disagree")
    issued = source[ISSUED].sort_values(KEY).reset_index(drop=True)
    if (
        issued.duplicated(KEY).any()
        or not (issued.date - issued.origin).dt.days.eq(issued.horizon).all()
    ):
        raise ValueError("Invalid issue key or target date")
    folder = out / "monitoring" / spec["version"]
    folder.mkdir(parents=True, exist_ok=True)
    ledger = folder / "issued.parquet"
    if ledger.exists():
        if not pd.read_parquet(ledger).equals(issued):
            raise ValueError("A published version cannot be overwritten with different forecasts")
    else:
        issued.to_parquet(ledger, index=False)
    if not (folder / "actuals.parquet").exists():
        panel = pd.read_parquet(out / "cleaned_panel.parquet", columns=OBSERVED)
        actuals = panel.loc[panel.date.between(issued.date.min(), issued.date.max())].copy()
        actuals["available_at"] = actuals.date
        actuals.to_parquet(folder / "actuals.parquet", index=False)
    calibration = pd.read_csv(out / "calibration_metrics.csv")
    reference = calibration.loc[calibration.model.eq(spec["champion"]), ["category", "horizon", "mae"]]
    reference.to_csv(folder / "reference.csv", index=False)
    return folder


def sources(folder: Path):
    return (
        pd.read_parquet(folder / "issued.parquet"),
        pd.read_parquet(folder / "actuals.parquet"),
        pd.read_csv(folder / "reference.csv"),
    )


def evaluate(issued, actuals, reference, as_of, shock=False, *, first_target=None):
    """Evaluate only valid actuals known by cutoff. Calendar gaps break an alert streak."""
    cutoff = pd.Timestamp(as_of)
    origin_day = issued.date.min() if first_target is None else pd.Timestamp(first_target)
    arrived = actuals.loc[
        actuals.target_observed & actuals.date.le(cutoff) & actuals.available_at.le(cutoff),
        [*OBSERVED, "available_at"],
    ].copy()
    if arrived.duplicated(MATCH).any():
        raise ValueError("Duplicate actuals for a store, group and day")
    if shock:
        affected = arrived.date.ge(origin_day + pd.Timedelta(days=7)) & arrived.open.eq(1)
        arrived.loc[affected, "demand_units"] += 1000
    issued_now = issued.loc[issued.origin.lt(cutoff), ISSUED]
    data = issued_now.merge(arrived, on=MATCH, validate="many_to_one")
    data = data.merge(reference, on=["category", "horizon"], how="left", validate="many_to_one")
    if data.mae.isna().any() or data.mae.lt(0).any():
        raise ValueError("No valid reference error for this series")
    data = data.sort_values([*SERIES, "date"]).reset_index(drop=True)
    if data.empty:
        return data.assign(
            rolling_mae=np.nan,
            rolling_mape=np.nan,
            rolling_bias=np.nan,
            sales_mae=np.nan,
            rolling_rmse=np.nan,
            rolling_coverage=np.nan,
            observations=0,
            mape_observations=0,
            threshold=np.nan,
            alert=False,
            episode=False,
        )
    data["covered"] = data.demand_units.between(data.lower, data.upper)
    data["error"] = data.demand_units - data.prediction
    data["absolute_error"] = data.error.abs()
    data["squared_error"] = data.error.pow(2)
    data["open_coverage"] = data.covered.astype(float).where(data.open.eq(1))
    data["percentage_error"] = (
        data.absolute_error * 100 / data.demand_units.where(data.demand_units.gt(0))
    )
    data["sales_error"] = (data.sales_units - data.prediction).abs()
    data["stockout"] = data.lost_units.gt(0)
    fields = [
        "error",
        "absolute_error",
        "percentage_error",
        "sales_error",
        "squared_error",
        "open_coverage",
    ]
    window = data.groupby(SERIES, observed=True).rolling(WINDOW, on="date", min_periods=1)[fields]
    # Align on explicit dimensions so a different grouping order cannot mix forecasts.
    keys = pd.MultiIndex.from_frame(data[[*SERIES, "date"]])
    rolled = window.mean().reindex(keys).reset_index(drop=True)
    counts = window.count().reindex(keys).reset_index(drop=True)
    data["observations"] = counts.absolute_error.astype(int)
    data["mape_observations"] = counts.percentage_error.astype(int)
    enough = data.observations.ge(MIN_HISTORY)
    for field, metric in zip(fields[:4], ["rolling_bias", "rolling_mae", "rolling_mape", "sales_mae"]):
        data[metric] = rolled[field].where(enough)
    data["rolling_rmse"] = np.sqrt(rolled.squared_error).where(enough)
    data["rolling_coverage"] = rolled.open_coverage.where(enough)
    data["threshold"] = (data.mae * 1.25).clip(lower=10)
    data["above"] = data.rolling_mae.gt(data.threshold)
    groups = data.groupby(SERIES, observed=True)
    linked = groups.date.diff().eq(pd.Timedelta(days=1))
    data["alert"] = data.above & linked & groups.above.shift(fill_value=False)
    data["episode"] = data.alert & ~groups.alert.shift(fill_value=False)
    return data


def run(as_of=None, out=OUT):
    folder = register(out)
    issued, actuals, reference = sources(folder)
    cutoff = issued.date.max() if as_of is None else pd.Timestamp(as_of)
    summary = {"model_version": folder.name, "as_of": str(cutoff.date())}
    for mode in ("normal", "shock"):
        results = evaluate(issued, actuals, reference, cutoff, shock=mode == "shock")
        results.to_parquet(folder / f"{mode}.parquet", index=False)
        results.loc[results.alert].to_csv(folder / f"{mode}_alerts.csv", index=False)
        summary[mode] = {
            "matched": len(results),
            "alert_rows": int(results.alert.sum()),
            "episodes": int(results.episode.sum()),
        }
    (out / "monitoring_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--as-of", help="Replay cutoff in YYYY-MM-DD")
    print(json.dumps(run(parser.parse_args().as_of), indent=2))
