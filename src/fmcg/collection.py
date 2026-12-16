"""Select the development cohort before attaching any later observations."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from .paths import CONFIG, OUT, RAW

DEV_START = pd.Timestamp("2013-01-01")
DEV_END = pd.Timestamp("2014-10-17")
STORE_TYPES = ("a", "b", "c", "d")
DAILY = {
    "Store": "store",
    "Date": "date",
    "Sales": "revenue_source",
    "Open": "open",
    "Promo": "promo_source",
    "SchoolHoliday": "school_holiday",
    "StateHoliday": "holiday",
}
META = {
    "Store": "store",
    "StoreType": "store_type",
    "Assortment": "assortment",
    "CompetitionDistance": "competition_distance",
}


def select_stores(daily, metadata, count=20, seed=42, end=DEV_END):
    """Draw equally within store type, independent of row order and future history."""
    if count <= 0 or count % len(STORE_TYPES):
        raise ValueError("Store count must be a positive multiple of four")
    dev = daily.loc[daily.date.between(DEV_START, end) & daily.revenue_source.notna()]
    exposure = dev.groupby("store", as_index=False).agg(
        observed_days=("date", "nunique"), open_days=("open", "sum")
    )
    candidates = metadata.merge(exposure, on="store", validate="one_to_one")
    full = candidates.observed_days.eq((end - DEV_START).days + 1)
    candidates = candidates[full & candidates.open_days.gt(0)].sort_values(["store_type", "store"])
    rng = np.random.default_rng(seed)
    per_type = count // len(STORE_TYPES)
    selected = []
    for kind in STORE_TYPES:
        pool = candidates.loc[candidates.store_type.eq(kind), "store"].to_numpy()
        if len(pool) < per_type:
            raise ValueError(f"Need {per_type} eligible stores of type {kind}, found {len(pool)}")
        selected.extend(rng.choice(pool, size=per_type, replace=False))
    return candidates[candidates.store.isin(selected)].reset_index(drop=True)


def _profile(frame, filename):
    return pd.DataFrame(
        {
            "input": filename,
            "field": frame.columns,
            "dtype": frame.dtypes.astype(str).values,
            "rows": len(frame),
            "missing": frame.isna().sum().values,
            "distinct": frame.nunique().values,
        }
    )


def _sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def collect(raw=RAW, out=OUT, count=None, seed=None):
    """Profile the Rossmann inputs, freeze the cohort and save the source panel."""
    seed = int(CONFIG["seed"] if seed is None else seed)
    count = int(CONFIG["stores"] if count is None else count)
    raw, out = Path(raw), Path(out)
    train_path, stores_path = raw / "train.csv", raw / "store.csv"
    daily = pd.read_csv(
        train_path, usecols=list(DAILY), dtype={"StateHoliday": str}, parse_dates=["Date"]
    ).rename(columns=DAILY)
    meta = pd.read_csv(stores_path, usecols=list(META)).rename(columns=META)
    if daily[["store", "date"]].isna().any().any() or meta.store.isna().any():
        raise ValueError("Source keys must be present")
    if daily.revenue_source.lt(0).any():
        raise ValueError("Negative store turnover requires investigation")
    for column in ("open", "promo_source", "school_holiday"):
        if not daily[column].isin((0, 1)).all():
            raise ValueError(f"Invalid binary field {column}")
    if not daily.holiday.isin(["0", "a", "b", "c"]).all():
        raise ValueError("Unexpected StateHoliday code")
    profile = pd.concat([_profile(daily, train_path.name), _profile(meta, stores_path.name)])
    for column in ("store_type", "assortment"):
        meta[column] = meta[column].str.strip().str.lower()
    distinct = daily.drop_duplicates()
    if distinct.duplicated(["store", "date"]).any():
        raise ValueError("Conflicting Rossmann store-day rows")
    cohort = select_stores(distinct, meta, count, seed)
    panel = distinct.merge(cohort[list(META.values())], on="store", validate="many_to_one")
    panel = panel.sort_values(["store", "date"]).reset_index(drop=True)
    manifest = {
        "source": "Kaggle Rossmann Store Sales",
        "url": "https://www.kaggle.com/c/rossmann-store-sales/data",
        "sha256": {path.name: _sha256(path) for path in (train_path, stores_path)},
        "source_rows": len(daily),
        "metadata_rows": len(meta),
        "duplicate_rows_removed": len(daily) - len(distinct),
        "selection_start": str(DEV_START.date()),
        "selection_end": str(DEV_END.date()),
        "required_days": (DEV_END - DEV_START).days + 1,
        "seed": seed,
        "stores": cohort.store.tolist(),
        "stores_per_type": count // len(STORE_TYPES),
        "date_start": str(panel.date.min().date()),
        "date_end": str(panel.date.max().date()),
        "rows": len(panel),
    }
    manifest["profile"] = "research"
    if (raw / "synthetic.json").is_file():
        from .demo_source import SEED, hashes

        if hashes() != manifest["sha256"]:
            raise ValueError("Synthetic inputs do not match generator")
        manifest.update(
            source="Synthetic Demo Data", url="local generator", profile="demo", demo_seed=SEED
        )
    out.mkdir(parents=True, exist_ok=True)
    cohort.to_csv(out / "selected_stores.csv", index=False)
    profile.to_csv(out / "source_profile.csv", index=False)
    panel.to_parquet(out / "source_panel.parquet", index=False)
    (out / "source_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return panel


if __name__ == "__main__":
    collect()
