"""Read the Kaggle files and draw a balanced sample of stores."""

import numpy as np
import pandas as pd

from ..common.settings import CONFIG, DATES, RAW, SEED

DAILY_COLUMNS = {
    "Store": "store", "Date": "date", "Sales": "revenue", "Open": "open", "Promo": "promo_rossmann",
    "StateHoliday": "state_holiday", "SchoolHoliday": "school_holiday",
}
STORE_COLUMNS = {
    "Store": "store", "StoreType": "store_type", "Assortment": "assortment",
    "CompetitionDistance": "competition_distance",
}


def load_rossmann() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (daily store revenue, store profiles) with readable column names."""
    missing = [name for name in ("train.csv", "store.csv") if not (RAW / name).exists()]
    if missing:
        raise FileNotFoundError(f"Put {missing} from Kaggle 'Rossmann Store Sales' into {RAW}")
    daily = pd.read_csv(RAW / "train.csv", usecols=list(DAILY_COLUMNS),
                        dtype={"StateHoliday": str}, parse_dates=["Date"])
    stores = pd.read_csv(RAW / "store.csv", usecols=list(STORE_COLUMNS))
    return daily.rename(columns=DAILY_COLUMNS), stores.rename(columns=STORE_COLUMNS)


def sample_stores(daily: pd.DataFrame, stores: pd.DataFrame) -> pd.DataFrame:
    """Draw the same number of stores from each type.

    Only the history before `tuning_start` decides which stores are eligible, so the
    sample cannot depend on anything that happens in later evaluation periods.
    """
    start, end = DATES["history_start"], DATES["tuning_start"]
    past = daily[daily.date.between(start, end)]
    days_recorded = past.groupby("store").date.nunique()
    complete = days_recorded.index[days_recorded == (end - start).days + 1]
    eligible = stores[stores.store.isin(complete)].sort_values("store")

    rng = np.random.default_rng(SEED)
    chosen = [
        rng.choice(group.store.to_numpy(), size=CONFIG["stores_per_type"], replace=False)
        for _, group in eligible.groupby("store_type")
    ]
    return eligible[eligible.store.isin(np.concatenate(chosen))].reset_index(drop=True)
