"""Add the supply-chain context that Rossmann does not publish.

Rossmann gives one revenue figure per store and day. We
    1. plan a promotion calendar with a discount depth,
    2. split the revenue between two product categories,
    3. convert revenue to units with the price of the day  -> TRUE demand,
    4. run a simple weekly ordering routine                -> stock and SOLD units.

The true demand goes to a separate file. Cleaning, features and training never read it.
It is used only to score results, which is possible because the data are simulated.
"""

import numpy as np
import pandas as pd

from ..common.settings import CONFIG, SEED, SERIES
from ..common.stock_ledger import protection_days, simulate_stock

SIM = CONFIG["simulation"]


def build_series_info(stores: pd.DataFrame) -> pd.DataFrame:
    """One row per store and category: prices, shelf life, lead time, region."""
    records = []
    for store in stores.itertuples():
        rng = np.random.default_rng([SEED, store.store])
        region = rng.choice(SIM["regions"])
        sensitivity = rng.uniform(*SIM["weather_sensitivity"])
        for category, cfg in CONFIG["categories"].items():
            low, high = cfg["lead_time_days"]
            records.append({
                "store": store.store, "category": category, "store_type": store.store_type,
                "assortment": store.assortment, "competition_distance": store.competition_distance,
                "region": region, "weather_sensitivity": round(sensitivity * cfg["weather_factor"], 3),
                "list_price": cfg["list_price"], "shelf_life_days": cfg["shelf_life_days"],
                "perishable": int(category == "fresh"),
                "lead_time_days": int(rng.integers(low, high + 1)),
            })
    return pd.DataFrame(records)


def build_calendar(daily: pd.DataFrame) -> pd.DataFrame:
    """One row per store and day with everything planned in advance."""
    parts = []
    for store, days in daily.groupby("store"):
        rng = np.random.default_rng([SEED, store, 1])
        days = days.sort_values("date").copy()
        week = (days.date - pd.Timestamp("2012-12-31")).dt.days // 7
        every = SIM["extra_campaign_every_weeks"]
        campaign_week = (week + rng.integers(every)) % every == 0
        extra = campaign_week & days.date.dt.dayofweek.isin([4, 5])
        days["promo"] = (days.promo_rossmann.eq(1) | extra).astype(int)
        # Discount depth is fixed for a whole campaign week.
        for category, cfg in CONFIG["categories"].items():
            depth = rng.uniform(*cfg["discount_depth"], size=week.max() + 1).round(3)
            days[f"discount_{category}"] = depth[week] * days.promo
        # Smooth yearly temperature proxy: +1 in mid July, -1 in mid January.
        days["weather_index"] = np.sin(2 * np.pi * (days.date.dt.dayofyear - 105) / 365.25).round(3)
        parts.append(days)
    return pd.concat(parts, ignore_index=True)


def _persistent_noise(rng, length):
    """First-order autoregressive noise: today's mix resembles yesterday's."""
    cfg = SIM["share_noise"]
    noise = np.zeros(length)
    for t in range(1, length):
        noise[t] = cfg["persistence"] * noise[t - 1] + rng.normal(0, cfg["sd"])
    return noise


def simulate_demand(calendar: pd.DataFrame, info: pd.DataFrame) -> pd.DataFrame:
    """Split revenue between categories and convert it to units."""
    parts = []
    for store, days in calendar.groupby("store"):
        rng = np.random.default_rng([SEED, store, 2])
        sensitivity = info[(info.store == store) & (info.category == "fresh")].weather_sensitivity.item()
        fresh_share = (
            rng.uniform(*SIM["fresh_share"])
            + SIM["weekend_shift"] * days.date.dt.dayofweek.ge(4)
            + SIM["promo_shift"] * days.promo
            + SIM["seasonal_swing"] * days.weather_index * sensitivity
            + _persistent_noise(rng, len(days))
        ).clip(0.10, 0.60)
        for category, share in {"fresh": fresh_share, "packaged": 1 - fresh_share}.items():
            price = CONFIG["categories"][category]["list_price"] * (1 - days[f"discount_{category}"])
            parts.append(pd.DataFrame({
                "store": store, "category": category, "date": days.date, "open": days.open,
                "demand_true": (days.revenue * share / price).round().astype(int),
            }))
    return pd.concat(parts, ignore_index=True)


def current_practice(lead_time: int):
    """How the stores order today: average recent sales plus a flat margin, no forecast."""
    habit = SIM["current_practice"]

    def rule(day, on_hand, on_order, sold_history):
        recent = sold_history[-habit["average_days"]:]
        target = sum(recent) / len(recent) * protection_days(lead_time) * (1 + habit["margin"])
        return max(0, round(target - on_hand - on_order))
    return rule


def opening_stock(demand) -> int:
    """Two weeks of average demand, taken from the first four weeks of history."""
    return int(np.mean(demand[:28]) * SIM["opening_stock_days"])


def simulate_sales(demand: pd.DataFrame, info: pd.DataFrame) -> pd.DataFrame:
    """Run current practice over the history. Stockouts hide part of the demand."""
    terms = info.set_index(SERIES)
    parts = []
    for (store, category), days in demand.groupby(SERIES):
        item = terms.loc[(store, category)]
        wanted = days.demand_true.to_numpy()
        ledger = simulate_stock(
            days.date, wanted, opening_stock(wanted), item.lead_time_days, item.shelf_life_days,
            current_practice(item.lead_time_days),
        )
        parts.append(ledger.assign(store=store, category=category))
    return pd.concat(parts, ignore_index=True)
