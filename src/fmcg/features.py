"""Build direct multi-step design rows using only information available at close."""

import json

import numpy as np
import pandas as pd

from .paths import CONFIG, OUT

SERIES = ["store", "category"]
CATEGORICAL = [*SERIES, "store_type", "assortment", "region", "holiday"]
STATIC = ["competition_distance", "lead_time_days", "shelf_life_days", "weather_sensitivity"]
CALENDAR = ["open", "promo_plan", "discount_depth", "weather_index", "school_holiday"]
HISTORY = [f"lag_{i}" for i in (1, 7, 14, 21, 28)] + ["mean_7", "mean_14", "mean_28", "std_7", "std_28"]
NUMERIC = STATIC + CALENDAR + ["weekday", "week", "month", "weekend", "horizon"] + HISTORY
LABELS = ["demand_units", "sales_units", "target_observed"]
HORIZON = CONFIG["horizon"]


def make_features(panel, history_col="demand_units"):
    """Lag one denotes the last completed day, irrespective of forecast horizon."""
    df = panel.sort_values(SERIES + ["date"]).reset_index(drop=True)
    grouped = df.groupby(SERIES, sort=False, observed=True)
    if not grouped.date.diff().dropna().eq(pd.Timedelta(days=1)).all():
        raise ValueError("Complete daily calendars are required")
    origin = df[CATEGORICAL[:-1] + STATIC + ["date"]].rename(columns={"date": "origin"}).copy()
    g = grouped[history_col]
    for i in [1, 7, 14, 21, 28]:
        origin[f"lag_{i}"] = g.shift(i - 1)
    for i in [7, 14, 28]:
        rolling = g.rolling(i)
        origin[f"mean_{i}"] = rolling.mean().to_numpy()
        if i != 14:
            origin[f"std_{i}"] = rolling.std(ddof=0).to_numpy()
    valid = origin[HISTORY].notna().all(axis=1)
    if "history_valid" in df:
        valid &= df.history_valid.astype(bool)
    if "long_gap" in df:
        valid &= grouped.long_gap.rolling(28, min_periods=1).max().to_numpy() == 0
    targets = df[["date", "holiday"] + CALENDAR + LABELS].copy()
    targets["weekday"] = df.date.dt.dayofweek
    targets["week"] = df.date.dt.isocalendar().week.astype(int)
    targets["month"] = df.date.dt.month
    targets["weekend"] = targets.weekday.ge(5).astype(int)
    rows = []
    remaining = grouped.cumcount(ascending=False)
    for h in range(1, HORIZON + 1):
        ix = np.flatnonzero(valid & remaining.ge(h))
        future = targets.iloc[ix + h].reset_index(drop=True)
        past = origin.iloc[ix].reset_index(drop=True)
        rows.append(pd.concat([past, future], axis=1).assign(horizon=h))
    result = pd.concat(rows, ignore_index=True)
    if not (result.date - result.origin).dt.days.eq(result.horizon).all():
        raise ValueError("Target day does not match horizon")
    return result


class Encoder:
    """Fit a fresh transformer per chronological training cut."""

    def fit(self, df):
        if df.empty:
            raise ValueError("Empty training set")
        self.codes = {
            c: {v: i for i, v in enumerate(sorted(df[c].dropna().astype(str).unique()))}
            for c in CATEGORICAL
        }
        self.medians = df[NUMERIC].astype(float).median().fillna(0)
        X = df[NUMERIC].astype(float).fillna(self.medians)
        self.means = X.mean()
        self.scales = X.std(ddof=0).replace(0, 1)
        return self

    def transform(self, df):
        X = df[NUMERIC].astype(float).fillna(self.medians)
        out = ((X - self.means) / self.scales).astype("float32")
        for c in CATEGORICAL:
            out[c] = df[c].astype(str).map(self.codes[c]).fillna(-1).astype("int32")
        return out


def windows():
    start = pd.Timestamp(CONFIG["train_end"])
    stages = []
    for name, setting in zip(
        [
            "Model selection",
            "Interval calibration",
            "Policy selection",
            "Inventory test",
            "Forecast tail",
        ],
        ["selection_end", "calibration_end", "policy_end", "test_end", "tail_end"],
        strict=True,
    ):
        end = pd.Timestamp(CONFIG[setting])
        stages.append(
            {
                "stage": name,
                "start": start + pd.Timedelta(days=1),
                "end": end,
                "days": (end - start).days,
            }
        )
        start = end
    return pd.DataFrame(stages)


def build():
    data = pd.read_parquet(OUT / "cleaned_panel.parquet")
    panel = make_features(data)
    panel.to_parquet(OUT / "features.parquet", index=False)
    feature_info = pd.DataFrame(
        [
            {
                "name": c,
                "type": "category" if c in CATEGORICAL else "numeric",
                "available": "close of origin"
                if c in HISTORY
                else "known planning calendar"
                if c in CALENDAR + ["weekday", "week", "month", "weekend", "holiday", "horizon"]
                else "store profile",
            }
            for c in NUMERIC + CATEGORICAL
        ]
    )
    feature_info.to_csv(OUT / "feature_dictionary.csv", index=False)
    spec = {
        "horizon": HORIZON,
        "labels": LABELS,
        "features": feature_info.to_dict("records"),
        "folds": [str(d.date()) for d in pd.date_range(CONFIG["train_end"], periods=4, freq="14D")],
        "windows": windows().astype(str).to_dict("records"),
    }
    (OUT / "splits.json").write_text(json.dumps(spec, indent=2), encoding="utf8")
    return panel
