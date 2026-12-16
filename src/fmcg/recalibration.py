"""Choose daily intervals on a past-only split and publish a versioned forecast bundle."""

import json
import math

import numpy as np
import pandas as pd

from . import monitoring
from .evaluation import CAL_END, CAL_START, coverage, release, uncertainty
from .inference import BAND_KEYS, with_bands
from .paths import OUT
from .selection import KEY, score

CUT = pd.Timestamp("2015-01-09")
ALPHA = 0.10
METHODS = ("original", "conformal")


def split_calibration(rows):
    """Origins on or after the cutoff are disjoint from the first block's dates."""
    if (
        rows.duplicated(["model", *KEY]).any()
        or not rows.date.between(CAL_START, CAL_END, inclusive="right").all()
        or not rows.origin.ge(CAL_START).all()
        or not rows.horizon.between(1, 14).all()
        or not (rows.date - rows.origin).dt.days.eq(rows.horizon).all()
    ):
        raise ValueError("Expected unique, correctly dated calibration forecasts")
    fit = rows[rows.date.le(CUT)]
    verify = rows[rows.origin.ge(CUT)]
    if fit.empty or verify.empty or fit.date.max() >= verify.date.min():
        raise ValueError("Need separate fit and verification targets")
    return fit, verify


def conformal_radius(errors):
    """Finite-sample order statistic for the normalized conformity score."""
    sample = np.asarray(errors, dtype=float)
    rank = math.ceil((1 - ALPHA) * (len(sample) + 1))
    if rank > len(sample) or not np.isfinite(sample).all():
        raise ValueError("Insufficient finite calibration observations")
    return np.partition(sample, rank - 1)[rank - 1]


def fit_methods(rows):
    valid = rows.loc[rows.target_observed & rows.open.eq(1)].copy()
    valid["error"] = valid.demand_units - valid.prediction
    valid["relative"] = valid.error.abs() / valid.prediction.clip(lower=1.0)
    groups = valid.groupby(BAND_KEYS, observed=True)
    original = groups.error.quantile([0.05, 0.95]).unstack()
    original.columns = ["p05", "p95"]
    radius = groups.relative.agg(conformal_radius)
    normalized = pd.DataFrame({"p05": -radius, "p95": radius})
    tables = []
    for method, table in zip(METHODS, [original, normalized], strict=True):
        tables.append(table.assign(method=method, calibration_n=groups.size()).reset_index())
    return pd.concat(tables, ignore_index=True)


def diagnostics(labeled, keys):
    """Mean interval score penalizes uncovered units by twice the inverse error rate."""
    data = labeled[labeled.target_observed & labeled.open.eq(1)].copy()
    data["width"] = data.upper - data.lower
    data["below"] = data.demand_units.lt(data.lower)
    data["above"] = data.demand_units.gt(data.upper)
    data["covered"] = ~(data.below | data.above)
    miss = (data.lower - data.demand_units).clip(lower=0) + (data.demand_units - data.upper).clip(
        lower=0
    )
    data["interval_score"] = data.width + 2 / ALPHA * miss
    return data.groupby(keys, observed=True, as_index=False).agg(
        open_n=("covered", "size"),
        interval_coverage=("covered", "mean"),
        mean_width=("width", "mean"),
        interval_score=("interval_score", "mean"),
        lower_miss=("below", "mean"),
        upper_miss=("above", "mean"),
    )


def choose_method(metrics):
    candidates = metrics.copy()
    if candidates.duplicated([*BAND_KEYS, "method"]).any():
        raise ValueError("Duplicate method in interval comparison")
    if not candidates.groupby(BAND_KEYS).method.agg(set).map(lambda x: x == set(METHODS)).all():
        raise ValueError("Incomplete comparison across methods")
    candidates["within_target"] = candidates.interval_coverage.between(0.88, 0.92)
    candidates["distance"] = (candidates.interval_coverage - 0.90).abs().round(12)
    candidates["priority"] = candidates.distance.where(~candidates.within_target, 0.0)
    ordered = candidates.sort_values([*BAND_KEYS, "priority", "interval_score", "mean_width", "method"])
    return ordered.drop_duplicates(BAND_KEYS).drop(columns="priority").reset_index(drop=True)


def calibrate_methods(calibration):
    """Take no test data here. Lock the method before re-estimating its parameters."""
    fit, verify = split_calibration(calibration)
    partial = fit_methods(fit)
    comparisons = []
    for method, bands in partial.groupby("method"):
        metrics = diagnostics(with_bands(verify, bands), BAND_KEYS)
        comparisons.append(metrics.assign(method=method))
    candidates = pd.concat(comparisons, ignore_index=True)
    selected = choose_method(candidates)
    all_bands = fit_methods(calibration)
    refitted = selected[[*BAND_KEYS, "method"]].merge(
        all_bands, on=[*BAND_KEYS, "method"], validate="one_to_one"
    )
    if len(refitted) != len(selected) or len(refitted) * len(METHODS) != len(all_bands):
        raise ValueError("An interval cell is missing on the verification block")
    return candidates, selected, refitted


def audit(points, original, chosen):
    tables, weekly, overall = [], [], []
    for label, bands in (("original", original), ("selected", chosen)):
        labeled = with_bands(points, bands)
        labeled["week"] = (labeled.date - points.date.min()).dt.days // 7 + 1
        tables.append(diagnostics(labeled, BAND_KEYS).assign(variant=label))
        weekly.append(diagnostics(labeled, ["model", "category", "week"]).assign(variant=label))
        overall.append(diagnostics(labeled, ["model"]).assign(variant=label))
    for filename, frames in (
        ("interval_audit", tables),
        ("interval_stability", weekly),
        ("interval_comparison", overall),
    ):
        pd.concat(frames, ignore_index=True).to_csv(OUT / f"{filename}.csv", index=False)


def run():
    calibration = pd.read_parquet(OUT / "calibration_predictions.parquet")
    candidates, selected, refitted = calibrate_methods(calibration)
    candidates.to_csv(OUT / "interval_candidates.csv", index=False)
    selected.to_csv(OUT / "interval_selection.csv", index=False)
    refitted.to_csv(OUT / "interval_quantiles.csv", index=False)
    original, safety = uncertainty(calibration)
    # The operating buffer is calibrated independently from the daily intervals.
    saved = pd.read_csv(OUT / "safety_stock.csv")
    pd.testing.assert_frame_equal(saved, safety, check_dtype=False, rtol=1e-10, atol=1e-10)
    points = pd.read_parquet(OUT / "test_points.parquet")
    audit(points, original, refitted)
    labeled = with_bands(points, refitted)
    settings = json.loads((OUT / "selection.json").read_text(encoding="utf-8"))
    source = json.loads((OUT / "source_manifest.json").read_text(encoding="utf-8"))
    settings.update(profile=source.get("profile", "research"), interval_split=str(CUT.date()))
    version = release(settings, refitted, safety, points)
    manifest_path = OUT / "model_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["interval"] = (
        "P05/P95 or normalized absolute-error conformal by model, category and horizon"
    )
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    labeled["model_version"] = version
    labeled.to_parquet(OUT / "test_predictions.parquet", index=False)
    metrics = score(labeled, ["model"]).merge(coverage(labeled, ["model"]), on="model")
    metrics.to_csv(OUT / "test_metrics.csv", index=False)
    coverage(labeled, BAND_KEYS).to_csv(OUT / "test_interval_coverage.csv", index=False)
    monitoring.run()
    if (OUT / "arrival_calendar.csv").exists():
        from . import replay_data

        replay_data.run()
    if (OUT / "model_comparison.json").exists():
        from . import retrain

        retrain.run()
    return metrics


if __name__ == "__main__":
    print(run().to_string(index=False))
