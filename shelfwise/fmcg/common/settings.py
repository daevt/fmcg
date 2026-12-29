"""Read config.yaml once and expose paths, dates and column names."""

from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[2]
CONFIG = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))

RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
TABLES = ROOT / "outputs" / "tables"
FIGURES = ROOT / "outputs" / "figures"
MODELS = ROOT / "outputs" / "models"
for folder in (PROCESSED, TABLES, FIGURES, MODELS):
    folder.mkdir(parents=True, exist_ok=True)

DATES = {name: pd.Timestamp(day) for name, day in CONFIG["timeline"].items()}
HORIZON = CONFIG["horizon_days"]
REVIEW = CONFIG["review_days"]
SEED = CONFIG["seed"]

SERIES = ["store", "category"]      # one time series
KEY = [*SERIES, "date"]             # one row of the daily panel


def weekly_origins(start: str, end: str) -> pd.DatetimeIndex:
    """Fridays at which a forecast is issued, from `start` up to but excluding `end`."""
    return pd.date_range(DATES[start], DATES[end], freq="7D", inclusive="left")
