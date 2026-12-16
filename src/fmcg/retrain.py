"""Fit a local challenger, replay matched orders and keep the published release immutable."""

import argparse
import hashlib
import json
from datetime import UTC, datetime

import joblib
import numpy as np
import pandas as pd
import yaml

from .inventory import COLUMNS, REVIEW, replay, warm_start
from .paths import CFG, OUT
from .selection import (
    KEY,
    ML,
    SERIES,
    as_of,
    fit_global,
    global_values,
    issue_rows,
    open_only,
)

DEFAULT_CUTOFF = "2015-06-26"
LABEL = [*SERIES, "date"]


def training_snapshot(features, actuals, training_end, cutoff):
    """Exclude unpublished targets and the 28 days of lags they could contaminate."""
    fit = as_of(features, cutoff)
    current = actuals.loc[
        actuals.target_observed & actuals.available_at.le(cutoff) & actuals.date.le(cutoff)
    ].set_index(LABEL, verify_integrity=True)
    recent = fit.date.gt(training_end)
    labels = pd.MultiIndex.from_frame(fit.loc[recent, LABEL])
    released = current.demand_units.reindex(labels).to_numpy()
    observed = fit.loc[recent, "demand_units"].to_numpy()
    if np.any(np.isfinite(released) & (released != observed)):
        raise ValueError("Rebuild point-in-time features after a label correction")
    # The monitoring register begins the day after the incumbent's training end.
    # Filter missing dates too, including closures omitted by as_of.
    known = current.index
    visible = pd.Series(True, index=fit.index)
    visible.loc[recent] = np.isfinite(released)
    history = fit.origin.gt(training_end)
    if history.any():
        keys = fit.loc[history, [*SERIES, "origin"]].drop_duplicates()
        valid = np.ones(len(keys), dtype=bool)
        for lag in range(28):
            date = keys.origin - pd.Timedelta(days=lag)
            past = pd.MultiIndex.from_arrays([keys.store, keys.category, date], names=LABEL)
            valid &= date.le(training_end).to_numpy() | past.isin(known)
        accepted = pd.MultiIndex.from_frame(keys.loc[valid])
        visible.loc[history] &= pd.MultiIndex.from_frame(fit.loc[history, [*SERIES, "origin"]]).isin(
            accepted
        )
    return fit.loc[visible].reset_index(drop=True)


def verdict(champion, challenger):
    """Enforce equal denominators. A pass is a recommendation for human review only."""
    if (
        champion["n"] != challenger["n"]
        or champion["cycles"] != challenger["cycles"]
        or not champion["n"]
        or not champion["cycles"]
        or any(
            arm[key] is None or not np.isfinite(arm[key])
            for arm in (champion, challenger)
            for key in ["mae", "wape", "cost", "service"]
        )
        or champion["mae"] <= 0
    ):
        return "insufficient_data", ["Missing or incomparable evidence."], None
    gain = 1 - challenger["mae"] / champion["mae"]
    reasons = []
    if challenger["mae"] > 0.95 * champion["mae"]:
        reasons.append("MAE improvement is below 5%.")
    if challenger["wape"] > champion["wape"]:
        reasons.append("WAPE increased.")
    if challenger["cost"] > champion["cost"]:
        reasons.append("Inventory cost increased.")
    if challenger["service"] < champion["service"]:
        reasons.append("Fewer complete cycles met all demand.")
    return ("retain" if reasons else "pending_approval"), reasons, gain


def inventory_comparison(panel, paired, buffers, cutoff, last_issue):
    """Use identical lots, pending deliveries and incumbent 1x buffers in both arms."""
    opts = yaml.safe_load((CFG / "inventory.yaml").read_text(encoding="utf-8"))
    stock = (
        buffers[buffers.model.eq(ML)]
        .set_index(["category", "protection_days"], verify_integrity=True)
        .buffer_units
    )
    reviews = pd.date_range(cutoff, last_issue, freq=f"{REVIEW}D")
    end = reviews[-1] + pd.Timedelta(days=REVIEW)
    paths = {
        key: g.sort_values("horizon")
        for key, g in paired[paired.origin.isin(reviews)].groupby(SERIES, observed=True)
    }
    rows = []
    for (store, category), history in panel.sort_values("date").groupby(SERIES, observed=True):
        state = warm_start(history[history.date.le(cutoff)], opts["warmup_weeks"])
        days = list(history[history.date.between(cutoff, end, inclusive="right")].itertuples())
        if len(days) != REVIEW * len(reviews):
            raise ValueError("Missing inventory dates")
        lead = int(days[0].lead_time_days)
        groups = paths[store, category].groupby("origin")
        for arm in ("champion", "challenger"):
            forecasts = groups[arm].agg(list).to_dict()
            ledger = pd.DataFrame(
                replay(
                    state,
                    days,
                    lead,
                    forecasts,
                    1.0,
                    stock[category, lead + REVIEW],
                    opts["scenarios"]["base"]["penalty"],
                    opts["holding"],
                ),
                columns=COLUMNS,
            )
            ledger["cost"] = ledger.holding_cost + ledger.expiry_cost + ledger.shortage_cost
            weeks = ledger.groupby("cycle").agg(
                cost=("cost", "sum"),
                lost=("lost", "sum"),
                expired=("expired", "sum"),
                complete=("observed", "all"),
                end=("date", "max"),
            )
            rows.append(weeks.reset_index().assign(arm=arm, store=store, category=category))
    return pd.concat(rows, ignore_index=True)


def summarize(paired, weeks, arm):
    selected = weeks[(weeks.arm == arm) & weeks.complete]
    error = (paired[arm] - paired.demand_units).abs()
    demand = paired.demand_units.sum()
    return {
        "n": len(paired),
        "mae": float(error.mean()),
        "wape": float(error.sum() / demand * 100) if demand else None,
        "cycles": len(selected),
        "service": float(selected.lost.eq(0).mean()) if len(selected) else None,
        "cost": round(float(selected.cost.sum()), 5),
    }


def write_json(path, value):
    partial = path.with_suffix(".tmp")
    partial.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    partial.replace(path)


def rollback_check(active, trial, block):
    """Swap in process only. Reload the active package and verify identical forecasts."""
    original = joblib.load(active)
    expected = global_values(block, original["fitted"])
    slot = joblib.load(trial)
    if (
        slot["parent"] != original["version"]
        or not np.isfinite(global_values(block, slot["fitted"])).all()
    ):
        raise ValueError("Candidate failed the local switch check")
    slot = joblib.load(active)
    if slot["version"] != original["version"] or not np.array_equal(
        expected, global_values(block, slot["fitted"])
    ):
        raise RuntimeError("Rollback did not reproduce the released forecasts")
    return True


def run(cutoff=DEFAULT_CUTOFF, *, out=OUT):
    """Run a retrospective comparison as soon as a complete holdout is available."""
    spec = json.loads((out / "model_manifest.json").read_text(encoding="utf-8"))
    cutoff = pd.Timestamp(cutoff)
    previous = pd.Timestamp(spec["training_end"])
    last_issue = pd.Timestamp(spec["last_origin"])
    if cutoff != cutoff.normalize() or cutoff <= previous or cutoff > last_issue:
        raise ValueError("Choose a later training date within the issue register")
    if spec["champion"] != ML:
        raise ValueError("This retraining trial requires the released LightGBM model")
    version = spec["version"]
    folder = out / "monitoring" / version
    actuals = pd.read_parquet(folder / "actuals.parquet")
    issued = pd.read_parquet(folder / "issued.parquet")
    if set(issued.model_version) != {version}:
        raise ValueError("Mixed forecast versions")
    active = out / "best_model/model.joblib"
    original = joblib.load(active)
    if original["version"] != version:
        raise ValueError("Release version mismatch")
    features = pd.read_parquet(out / "features.parquet")
    origins = pd.date_range(cutoff, last_issue)
    block = issue_rows(features, origins)
    fit = training_snapshot(features, actuals, previous, cutoff)
    del features
    estimate = fit_global(fit, cutoff, spec["lightgbm"])
    fingerprint = joblib.hash(fit[KEY + ["demand_units"]])
    candidate = hashlib.sha256(
        joblib.hash((version, cutoff, estimate, fingerprint)).encode()
    ).hexdigest()[:16]
    run_dir = out / "challengers" / candidate
    run_dir.mkdir(exist_ok=True, parents=True)
    trial = run_dir / "model.joblib"
    joblib.dump(
        {
            "fitted": estimate,
            "version": candidate,
            "parent": version,
            "champion": ML,
            "bands": original["bands"],
        },
        trial,
        compress=3,
    )
    saved = {
        "trained_at": datetime.now(UTC).isoformat(),
        "training_rows": len(fit),
        "training_labels_hash": fingerprint,
        "last_training_label": fit.date.max().date().isoformat(),
        "parameters": spec["lightgbm"],
        "training_start": fit.date.min().date().isoformat(),
    }
    del fit
    predictions = open_only(block, global_values(block, estimate))
    paired = (
        block[KEY + ["demand_units"]]
        .assign(challenger=predictions)
        .merge(
            issued[KEY + ["prediction"]].rename(columns={"prediction": "champion"}),
            on=KEY,
            how="left",
            validate="one_to_one",
        )
    )
    if not np.isfinite(paired[["champion", "challenger"]].to_numpy()).all():
        raise ValueError("Incomplete paired forecasts")
    if not np.allclose(
        paired.champion,
        open_only(block, global_values(block, original["fitted"])),
        rtol=1e-8,
        atol=1e-6,
    ):
        raise ValueError("Issued forecasts do not match the release inputs")
    end = paired.date.max()
    result = {
        "model_version": version,
        "candidate_version": candidate,
        "cutoff": str(cutoff.date()),
        "evaluation_start": str(paired.date.min().date()),
        "evaluation_end": str(end.date()),
        "rollback_verified": rollback_check(active, trial, block.head(14)),
    }
    released = actuals[actuals.target_observed & actuals.available_at.le(end)]
    labels = released.set_index(LABEL, verify_integrity=True).demand_units.reindex(
        pd.MultiIndex.from_frame(paired[LABEL])
    )
    panel = pd.read_parquet(out / "cleaned_panel.parquet")
    complete = len(origins) >= 8 and np.array_equal(labels.to_numpy(), paired.demand_units.to_numpy())
    if complete:
        buffers = pd.read_csv(out / "safety_stock.csv")
        weeks = inventory_comparison(panel, paired, buffers, cutoff, last_issue)
        result["inventory_end"] = str(weeks.end.max().date())
        for arm in ("champion", "challenger"):
            result[arm] = summarize(paired, weeks, arm)
        weeks.to_parquet(run_dir / "cycles.parquet", index=False)
        paired.to_parquet(run_dir / "forecasts.parquet", index=False)
    else:
        for arm in ("champion", "challenger"):
            result[arm] = {
                "mae": None,
                "wape": None,
                "n": 0,
                "service": None,
                "cost": None,
                "cycles": 0,
            }
    status, reasons, gain = verdict(result["champion"], result["challenger"])
    result.update(status=status, reasons=reasons, mae_gain=gain)
    write_json(run_dir / "metadata.json", {**saved, **result})
    write_json(out / "model_comparison.json", result)
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cutoff", default=DEFAULT_CUTOFF)
    args = cli.parse_args()
    print(json.dumps(run(args.cutoff), indent=2))
