"""Chronological use of the data. Time never runs backwards and nothing is shuffled."""

import pandas as pd

from ..common.settings import DATES, HORIZON, weekly_origins

ORIGIN_STRIDE = 3   # training origins every 3 days: 3 and 7 share no factor, so all weekdays appear


def training_origins() -> pd.DatetimeIndex:
    """Origins that may supply training rows. The first 8 weeks only fill the lags."""
    first = DATES["history_start"] + pd.Timedelta(days=56)
    return pd.date_range(first, DATES["data_end"] - pd.Timedelta(days=1), freq=f"{ORIGIN_STRIDE}D")


def forecast_origins() -> pd.DatetimeIndex:
    """Every Friday from the tuning window to the last one with a full 14-day horizon."""
    last = DATES["data_end"] - pd.Timedelta(days=HORIZON)
    return pd.date_range(DATES["tuning_start"], last, freq="7D")


def window_origins(window: str) -> pd.DatetimeIndex:
    """Origins whose complete 14-day horizon lies inside a window."""
    start, end = {
        "tuning": ("tuning_start", "selection_start"),
        "selection": ("selection_start", "policy_start"),
        "policy": ("policy_start", "test_start"),
        "test": ("test_start", "data_end"),
    }[window]
    origins = weekly_origins(start, end)
    return origins[origins + pd.Timedelta(days=HORIZON) <= DATES[end]]


def split_table() -> pd.DataFrame:
    """Readable summary of who uses which period."""
    rows = [("Train", "history_start", "tuning_start", "Fit the first models"),
            ("Tune", "tuning_start", "selection_start", "Choose LightGBM settings"),
            ("Select", "selection_start", "policy_start", "Choose the forecasting model"),
            ("Policy", "policy_start", "test_start", "Choose the safety-stock level"),
            ("Test", "test_start", "data_end", "Report results, choose nothing")]
    table = pd.DataFrame(rows, columns=["window", "from", "to", "purpose"])
    table["from"], table["to"] = table["from"].map(DATES), table["to"].map(DATES)
    table["days"] = (table["to"] - table["from"]).dt.days
    return table
