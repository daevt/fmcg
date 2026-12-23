"""Validate a session's sales updates without modifying release files."""

import csv
import io

import pandas as pd

from .monitoring import ITEM, MATCH

REQUIRED = [*MATCH, "sales_units"]
OPTIONAL = ["demand_units", "available_at"]
MAX_BYTES = 384 * 1024


def parse_csv(text):
    if len(text.encode("utf-8")) > MAX_BYTES:
        raise ValueError("CSV exceeds the 384 KiB limit.")
    reader = csv.reader(io.StringIO(text.removeprefix("\ufeff")), strict=True)
    try:
        fields = [field.strip() for field in next(reader, [])]
        if (
            len(fields) != len(set(fields))
            or not set(REQUIRED).issubset(fields)
            or set(fields).difference(REQUIRED + OPTIONAL)
        ):
            raise ValueError(
                "Use store, category, date, sales_units and optional demand_units, available_at."
            )
        rows = []
        for row in reader:
            if not row:
                continue
            if len(row) != len(fields):
                raise ValueError(f"Line {reader.line_num} has the wrong number of columns.")
            rows.append([value.strip() for value in row])
            if len(rows) > 3000:
                raise ValueError("Upload at most 3,000 rows.")
    except csv.Error as exc:
        raise ValueError(f"Malformed CSV near line {reader.line_num}.") from exc
    if not rows:
        raise ValueError("The CSV has no sales rows.")
    frame = pd.DataFrame(rows, columns=fields)
    for field in ["store", "sales_units", "demand_units"]:
        if field in frame:
            if not frame[field].str.fullmatch(r"[0-9]{1,9}").all():
                raise ValueError(f"{field} must contain nonnegative whole numbers up to nine digits.")
            frame[field] = frame[field].astype("int64")
    if "demand_units" in frame and (frame.sales_units > frame.demand_units).any():
        raise ValueError("Sales cannot exceed reported demand.")
    if "available_at" not in frame:
        frame["available_at"] = frame.date
    for field in ["date", "available_at"]:
        if not frame[field].str.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}").all():
            raise ValueError(f"Use YYYY-MM-DD for {field}.")
        frame[field] = pd.to_datetime(frame[field], format="%Y-%m-%d", errors="coerce")
        if frame[field].isna().any():
            raise ValueError(f"Invalid calendar day in {field}.")
    if (frame.available_at < frame.date).any():
        raise ValueError("available_at must be on or after the sales date.")
    if frame.duplicated(MATCH).any():
        raise ValueError("Duplicate store, category and date in this file.")
    return frame


def validate(text, issued, previous=None):
    frame = parse_csv(text)
    if previous:
        old = parse_csv(previous)
        if set(old.columns) != set(frame.columns):
            raise ValueError("Use the same demand columns as the earlier upload.")
        frame = pd.concat([old, frame], ignore_index=True).drop_duplicates()
        if frame.duplicated(MATCH).any():
            raise ValueError(
                "This upload conflicts with previously imported sales. Replace the session to correct them."
            )
    dates = issued[MATCH].drop_duplicates()
    checked = frame.merge(dates, on=MATCH, how="left", indicator=True, validate="one_to_one")
    invalid = checked[checked._merge.eq("left_only")]
    if not invalid.empty:
        raise ValueError(
            f"{len(invalid)} rows have no issued forecasts. Check the store, group and dates "
            f"({dates.date.min().date()} through {dates.date.max().date()})."
        )
    return frame.sort_values(MATCH).reset_index(drop=True)


def describe(frame):
    groups = []
    for (store, category), block in frame.groupby(ITEM):
        calendar = pd.date_range(block.date.min(), block.date.max())
        missing = calendar.difference(block.date).strftime("%Y-%m-%d").tolist()
        groups.append(
            {
                "store": int(store),
                "category": category,
                "rows": len(block),
                "first": block.date.min().date(),
                "last": block.date.max().date(),
                "latest_release": block.available_at.max().date(),
                "missing": missing,
            }
        )
    return {
        "csv_text": frame.to_csv(index=False, date_format="%Y-%m-%d"),
        "rows": len(frame),
        "groups": groups,
        "basis": "demand" if "demand_units" in frame else "sales",
    }
