"""Rule-based cleaning of the point-of-sale export, with an audit log.

Each rule is one small function that returns the cleaned table and the rows it touched.
The raw export is never modified.
"""

import pandas as pd

from ..common.settings import CONFIG, KEY


def standardise_labels(pos):
    clean = pos.category.str.strip().str.lower()
    unknown = set(clean) - set(CONFIG["categories"])
    if unknown:
        raise ValueError(f"Unknown category labels: {unknown}")
    return pos.assign(category=clean), int(clean.ne(pos.category).sum())


def drop_duplicates(pos):
    unique = pos.drop_duplicates()
    if unique.duplicated(KEY).any():
        raise ValueError("Two different records share the same store, category and date")
    return unique, len(pos) - len(unique)


def void_negative_units(pos):
    """A negative sale is a posting error, not demand. Treat the day as unreported."""
    bad = pos.units_sold < 0
    return pos[~bad], int(bad.sum())


def restore_missing_days(pos, calendar, info):
    """The trading calendar says which days should exist. Add them back, flagged."""
    grid = calendar[["store", "date", "open"]].merge(info[["store", "category"]], on="store")
    full = grid.merge(pos, on=KEY, how="left").sort_values(KEY).reset_index(drop=True)
    full["reported"] = full.units_sold.notna()
    return full, int((~full.reported).sum())


def clean_export(pos: pd.DataFrame, calendar: pd.DataFrame, info: pd.DataFrame):
    """Apply all rules in order. Labels come first because duplicates depend on them."""
    log = []

    def record(issue, rule, rows, before, after):
        log.append({"issue": issue, "rule": rule, "rows_affected": rows,
                    "rows_before": before, "rows_after": after})

    before = len(pos)
    pos, rows = standardise_labels(pos)
    record("Inconsistent category labels", "Trim spaces, lower case, check against master list",
           rows, before, len(pos))
    before = len(pos)
    pos, rows = drop_duplicates(pos)
    record("Duplicate records", "Keep one copy of identical rows, stop if rows conflict",
           rows, before, len(pos))
    before = len(pos)
    pos, rows = void_negative_units(pos)
    record("Negative units", "Treat as unreported, estimate later", rows, before, len(pos))
    before = len(pos)
    pos, rows = restore_missing_days(pos, calendar, info)
    record("Missing dates", "Rebuild from trading calendar, flag, estimate later",
           rows, before, len(pos))
    return pos, log
