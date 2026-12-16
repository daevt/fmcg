"""Materialize a release calendar without mutating observations or forecasts."""

import json

import pandas as pd

from .paths import OUT


def available(actuals, cutoff, late_days=0):
    if late_days < 0:
        raise ValueError("Negative release delay")
    a = actuals.copy()
    a["available_at"] = a.available_at + pd.Timedelta(days=late_days)
    return a[a.target_observed & a.date.le(cutoff) & a.available_at.le(cutoff)]


def run(out=OUT):
    version = json.loads((out / "model_manifest.json").read_text())["version"]
    folder = out / "monitoring" / version
    issued = pd.read_parquet(folder / "issued.parquet")
    actuals = pd.read_parquet(folder / "actuals.parquet")
    if issued.duplicated(["origin", "store", "category", "horizon"]).any() or set(
        issued.model_version
    ) != {version}:
        raise ValueError("Invalid issued keys")
    if (
        actuals.duplicated(["store", "category", "date"]).any()
        or (actuals.available_at < actuals.date).any()
    ):
        raise ValueError("Invalid arrival keys")
    rows = []
    for day in pd.date_range(issued.date.min(), issued.date.max()):
        rows.append(
            (
                day,
                int((issued.origin <= day).sum()),
                len(available(actuals, day)),
                len(available(actuals, day, 2)),
            )
        )
    schedule = pd.DataFrame(rows, columns=["cutoff", "issued", "released", "two_days_late"])
    schedule["model_version"] = version
    schedule.to_csv(out / "arrival_calendar.csv", index=False)
    return schedule
