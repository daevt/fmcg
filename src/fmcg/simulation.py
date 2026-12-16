"""Build a deterministic category scenario from observed store turnover."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from .paths import CONFIG, OUT, ROOT
from .reference_stock import KEY, SERIES, attach_stock


def read_settings():
    return yaml.safe_load((ROOT / "config/simulation.yaml").read_text(encoding="utf-8"))


def _store_scenario(source, settings, seed):
    """Stable store-specific streams keep earlier values invariant to later dates."""
    store = int(source.store.iloc[0])
    rng = np.random.default_rng([seed, store])
    data = source.copy()
    data["region"] = rng.choice(settings["regions"])
    offset = rng.uniform(-0.40, 0.40)
    sensitivity = rng.uniform(*settings["weather_sensitivity"])
    data["weather_index"] = np.sin(2 * np.pi * (data.date.dt.dayofyear - 105) / 365.25 + offset)
    period = settings["promotion_period_weeks"]
    week = (data.date - pd.Timestamp("2013-01-01")).dt.days // 7
    special = (week + rng.integers(period)) % period == 0
    data["promo_synthetic"] = (special & data.date.dt.dayofweek.isin([4, 5])).astype(int)
    data["promo_plan"] = (data.promo_source.eq(1) | data.promo_synthetic.eq(1)).astype(int)
    base = rng.uniform(*settings["share_bounds"])
    share = (
        base
        + settings["weekend_shift"] * data.date.dt.dayofweek.ge(4)
        + settings["promotion_shift"] * data.promo_plan
        + settings["seasonal_swing"] * data.weather_index * sensitivity
    ).clip(0.12, 0.55)
    parts = []
    for index, (category, cfg) in enumerate(settings["categories"].items()):
        stream = np.random.default_rng([seed, store, 10 + index])
        branch = data.assign(
            category=category,
            revenue_share=share if category == "short_life" else 1 - share,
            list_price=cfg["price"],
            shelf_life_days=cfg["shelf_days"],
            perishable=int(category == "short_life"),
            initial_stock_units=cfg["opening_units"],
            weather_sensitivity=sensitivity * cfg["weather_factor"],
            lead_time_days=int(stream.integers(cfg["lead_days"][0], cfg["lead_days"][1] + 1)),
        )
        # A fixed weekly campaign depth is known from the planning calendar.
        depth = {
            w: np.random.default_rng([seed, store, index, int(w) + 10000]).uniform(*cfg["discount"])
            for w in week.unique()
        }
        branch["discount_depth"] = week.map(depth).round(4) * branch.promo_plan
        branch["unit_price"] = branch.list_price * (1 - branch.discount_depth)
        branch["revenue_allocated"] = branch.revenue_source * branch.revenue_share
        branch["demand_units"] = (branch.revenue_allocated / branch.unit_price).round().astype(int)
        parts.append(branch)
    return pd.concat(parts, ignore_index=True)


def validate_scenario(panel):
    if panel.duplicated(KEY).any():
        raise ValueError("Duplicate category-day rows")
    sums = panel.groupby(["store", "date"]).agg(
        count=("category", "size"),
        share=("revenue_share", "sum"),
        source=("revenue_source", "first"),
        allocated=("revenue_allocated", "sum"),
    )
    if not sums["count"].eq(2).all() or not np.allclose(sums.share, 1):
        raise ValueError("Both category shares must sum to one")
    difference = (sums.source - sums.allocated).abs()
    if difference.gt(1e-7).any():
        raise ValueError("Allocated turnover does not reconcile")
    error = (panel.demand_units * panel.unit_price - panel.revenue_allocated).abs()
    if panel.unit_price.le(0).any() or (error > panel.unit_price / 2 + 1e-8).any():
        raise ValueError("Invalid price or rounding discrepancy")
    return {
        "rows": len(panel),
        "series": panel.groupby(SERIES).ngroups,
        "max_store_day_allocation_error": float(difference.max()),
        "max_category_rounding_error": float(error.max()),
        "extra_promo_store_days": int(
            (panel.promo_source.eq(0) & panel.promo_synthetic.eq(1)).sum() // 2
        ),
    }


def simulate(source, settings, seed=42):
    """Generate the as-observed calendar. Cleaning later fills missing dates."""
    if source.revenue_source.isna().any() or source.revenue_source.lt(0).any():
        raise ValueError("Expected nonnegative observed turnover")
    if (source.open.eq(0) & source.revenue_source.gt(0)).any():
        raise ValueError("Resolve closed-day turnover before allocating it")
    parts = [
        _store_scenario(group, settings, seed)
        for _, group in source.sort_values(["store", "date"]).groupby("store")
    ]
    panel = pd.concat(parts, ignore_index=True)
    panel["target_observed"] = True
    panel["calendar_missing"] = False
    panel["long_gap"] = False
    panel = panel.sort_values(KEY).reset_index(drop=True)
    span = panel.date - panel.groupby(SERIES).date.shift(27)
    panel["history_valid"] = span.eq(pd.Timedelta(days=27))
    validate_scenario(panel)
    return attach_stock(panel, settings)


def generate(out=OUT, seed=None):
    out = Path(out)
    seed = CONFIG["seed"] if seed is None else seed
    panel = simulate(pd.read_parquet(out / "source_panel.parquet"), read_settings(), seed)
    checks = validate_scenario(panel)
    checks["seed"] = seed
    (out / "simulation_checks.json").write_text(json.dumps(checks, indent=2) + "\n", encoding="utf-8")
    panel.to_parquet(out / "generated_panel.parquet", index=False)
    return panel


if __name__ == "__main__":
    generate()
