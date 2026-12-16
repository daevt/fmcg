"""Audit the daily calendar, flag unreliable histories and replay the reference stock."""

from __future__ import annotations

import json
from collections import defaultdict, deque
from pathlib import Path
from statistics import median

import pandas as pd

from .paths import OUT
from .reference_stock import KEY, SERIES, STOCK_FIELDS, attach_stock
from .simulation import read_settings

STATIC = [
    *SERIES,
    "store_type",
    "assortment",
    "competition_distance",
    "region",
    "weather_sensitivity",
    "list_price",
    "shelf_life_days",
    "perishable",
    "lead_time_days",
    "initial_stock_units",
]
BINARY = ["promo_source", "promo_synthetic", "promo_plan", "school_holiday"]


def normalize(raw):
    """Canonicalize identity first, then remove duplicates only when records agree."""
    frame = raw.copy()
    normalized = {}
    for field, labels in {
        "category": ["short_life", "long_life"],
        "store_type": list("abcd"),
        "assortment": list("abc"),
    }.items():
        values = frame[field].astype("string").str.strip().str.lower()
        if field == "category":
            values = values.str.replace(r"[-\s]+", "_", regex=True)
            if not values.isin(labels).all():
                raise ValueError("Unsupported category label")
        else:
            values = values.where(values.isin(labels), "unknown")
        normalized[field] = int(values.ne(frame[field]).fillna(True).sum())
        frame[field] = values.astype(str)
    numbers = pd.to_numeric(frame.store, errors="raise")
    if not (numbers.gt(0) & numbers.mod(1).eq(0)).all():
        raise ValueError("Invalid store ID")
    frame["store"] = numbers.astype(int)
    frame["date"] = pd.to_datetime(frame.date, errors="raise")
    if frame.date.isna().any() or not frame.date.dt.normalize().eq(frame.date).all():
        raise ValueError("Missing or non-daily timestamp")
    frame = frame.drop_duplicates()
    if frame.duplicated(KEY).any():
        raise ValueError("Conflicting rows for store, category and date")
    return frame.sort_values(KEY).reset_index(drop=True), normalized


def _estimate_missing(frame, observed):
    """Only original open-day observations can enter the fallback histories."""
    by_day = defaultdict(lambda: deque(maxlen=8))
    recent = deque(maxlen=28)
    result = []
    for day, opened, usable, value in zip(frame.index, frame.open, observed, frame.demand_units):
        if not opened:
            result.append(0)
        elif usable:
            result.append(int(value))
            by_day[day.weekday()].append(int(value))
            recent.append(int(value))
        else:
            history = by_day[day.weekday()] or recent
            result.append(round(median(history)) if history else 0)
    return result


def complete_series(group, calendar=None):
    group = group.set_index("date").sort_index()
    if calendar is None:
        calendar = pd.date_range(group.index.min(), group.index.max(), name="date")
    frame = group.reindex(calendar.rename("date"))
    missing = ~frame.index.isin(group.index)
    frame["calendar_missing"] = missing
    for field in STATIC:
        # These are fixed store/category settings, available before any trading date.
        frame.loc[missing, field] = group[field].iloc[0]
    frame["open"] = frame.open.fillna(
        pd.Series((frame.index.weekday < 6).astype(int), index=frame.index)
    ).astype(int)
    if not frame.open.isin([0, 1]).all():
        raise ValueError("Trading status must be 0 or 1")
    for field in BINARY:
        frame[field] = frame[field].fillna(0).astype(int)
    frame["holiday"] = frame.holiday.fillna("0").astype(str)
    frame["discount_depth"] = frame.discount_depth.fillna(0.0)
    frame["unit_price"] = frame.unit_price.fillna(frame.list_price)
    # A neutral placeholder avoids carrying a stale weather value across a long gap.
    frame["weather_index"] = frame.weather_index.fillna(0.0)
    frame["closed_corrected"] = frame.open.eq(0) & frame.demand_units.fillna(0).gt(0)
    original = frame.target_observed.eq(True) if "target_observed" in frame else ~missing
    observed = (
        original
        & ~missing
        & frame.demand_units.ge(0)
        & frame.demand_units.mod(1).eq(0)
        & ~frame.closed_corrected
    ).fillna(False)
    frame["target_observed"] = observed.astype(bool)
    frame["demand_units"] = _estimate_missing(frame, observed)
    runs = frame.calendar_missing.ne(frame.calendar_missing.shift()).cumsum()
    frame["long_gap"] = frame.calendar_missing & frame.groupby(runs).calendar_missing.transform(
        "size"
    ).gt(7)
    # A missing issue day can never issue a forecast. After reopening, wait for
    # the full lag window to clear any long gap, including its first seven days.
    frame["history_valid"] = (
        frame.long_gap.rolling(28, min_periods=28).sum().eq(0) & frame.target_observed
    )
    for field in ["store", "shelf_life_days", "perishable", "lead_time_days", "initial_stock_units"]:
        frame[field] = frame[field].astype(int)
    return frame.reset_index()


def prepare(raw, settings):
    source, labels = normalize(raw)
    calendar = pd.date_range(source.date.min(), source.date.max(), name="date")
    groups = [
        complete_series(group, calendar)
        for _, group in source.drop(columns=STOCK_FIELDS, errors="ignore").groupby(SERIES)
    ]
    result = attach_stock(pd.concat(groups, ignore_index=True), settings)
    if len(result) != len(calendar) * len(groups) or result.duplicated(KEY).any():
        raise ValueError("Incomplete or duplicate calendar")
    if result.loc[result.calendar_missing, "target_observed"].any():
        raise ValueError("Inserted rows cannot become observed targets")
    censored = result.open.eq(1) & result.sales_units.eq(0) & result.demand_units.gt(0)
    log = {
        "rows_before": len(raw),
        "rows_after": len(result),
        "exact_duplicates_removed": len(raw) - len(source),
        "labels_normalized": labels,
        "missing_days_filled": int(result.calendar_missing.sum()),
        "long_gap_days": int(result.long_gap.sum()),
        "unobserved_targets": int((~result.target_observed).sum()),
        "invalid_history_origins": int((~result.history_valid).sum()),
        "closed_nonzero_corrected": int(result.closed_corrected.sum()),
        "simulated_stockout_days": int(result.stock_status.eq("stockout").sum()),
        "zero_sales_with_demand": int(censored.sum()),
    }
    return result, log


def clean(out=OUT):
    out = Path(out)
    raw = pd.read_parquet(out / "generated_panel.parquet")
    result, log = prepare(raw, read_settings())
    source, _ = normalize(raw)
    fields = KEY + [
        "open",
        "demand_units",
        "sales_units",
        "stock_status",
        "calendar_missing",
        "long_gap",
        "history_valid",
        "target_observed",
        "closed_corrected",
    ]
    examples = result.loc[~result.target_observed | result.lost_units.gt(0), fields]
    before = source[KEY + ["demand_units", "sales_units"]].rename(
        columns={
            "demand_units": "demand_before",
            "sales_units": "sales_before",
        }
    )
    examples.merge(before, on=KEY, how="left").to_csv(out / "cleaning_examples.csv", index=False)
    result.to_parquet(out / "cleaned_panel.parquet", index=False)
    (out / "cleaning.json").write_text(json.dumps(log, indent=2) + "\n", encoding="utf-8")
    return result


if __name__ == "__main__":
    clean()
