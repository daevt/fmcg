"""Part 1 entry point: Rossmann + simulated supply chain -> five tables.

    calendar.parquet       planned promotions, holidays, opening days
    series_info.csv        product and store attributes
    pos_export.parquet     what the store system reports (sold units, with defects)
    ground_truth.parquet   true demand, used for scoring only
    simulation_checks.csv  realism and consistency checks
    current_kpis.csv       how well the stores are doing today
"""

import pandas as pd

from ..common.settings import KEY, PROCESSED, SERIES, TABLES
from .inject_defects import inject_defects
from .load_rossmann import load_rossmann, sample_stores
from .simulate_supply_chain import build_calendar, build_series_info, simulate_demand, simulate_sales

POS_COLUMNS = [*KEY, "units_sold", "stock_available", "closing_stock", "on_order",
               "received", "expired"]


def check_simulation(calendar, demand, sales) -> pd.DataFrame:
    """Rules that must hold if the generated history is internally consistent."""
    merged = sales.merge(demand, on=KEY)
    open_days = merged[merged.open == 1].merge(calendar[["store", "date", "promo"]], on=["store", "date"])
    uplift = open_days.groupby("promo").demand_true.mean()
    previous = merged.groupby(SERIES).closing_stock.shift()
    balance = previous + merged.received - merged.expired - merged.units_sold - merged.closing_stock
    checks = {
        "One row per store, category and day": not merged.duplicated(KEY).any(),
        "Sold + lost = true demand": (merged.units_sold + merged.units_lost).eq(merged.demand_true).all(),
        "Stock balances every day": balance.dropna().eq(0).all(),
        "No negative stock": merged.closing_stock.ge(0).all(),
        "Closed days have no demand": merged.loc[merged.open == 0, "demand_true"].eq(0).all(),
        "Promotions raise average demand": uplift[1] > uplift[0],
        "Discount only during promotions": calendar.loc[calendar.promo == 0, "discount_fresh"].eq(0).all(),
    }
    return pd.DataFrame({"check": checks.keys(), "passed": [bool(v) for v in checks.values()]})


def current_kpis(sales, demand) -> pd.DataFrame:
    """The starting point: stockouts, lost demand and waste under current practice."""
    rows = sales.merge(demand[[*KEY, "open"]], on=KEY)
    rows = rows[rows.open == 1]
    table = rows.assign(stockout=rows.units_lost > 0).groupby("category").agg(
        open_days=("date", "size"), stockout_days=("stockout", "sum"), sold=("units_sold", "sum"),
        lost=("units_lost", "sum"))
    table["expired"] = sales.groupby("category").expired.sum()
    table.loc["total"] = table.sum()
    table["stockout_rate"] = table.stockout_days / table.open_days
    table["lost_share"] = table.lost / (table.lost + table.sold)
    table["waste_share"] = table.expired / table.sold
    return table.reset_index()


def run():
    daily, stores = load_rossmann()
    sample = sample_stores(daily, stores)
    daily = daily[daily.store.isin(sample.store)]

    info = build_series_info(sample)
    calendar = build_calendar(daily)
    demand = simulate_demand(calendar, info)
    sales = simulate_sales(demand, info)
    checks = check_simulation(calendar, demand, sales)
    if not checks.passed.all():
        raise ValueError(f"Simulation is inconsistent:\n{checks[~checks.passed]}")
    export, defects = inject_defects(sales[POS_COLUMNS])

    calendar.to_parquet(PROCESSED / "calendar.parquet", index=False)
    info.to_csv(PROCESSED / "series_info.csv", index=False)
    export.to_parquet(PROCESSED / "pos_export.parquet", index=False)
    truth = demand.merge(sales[[*KEY, "units_lost"]], on=KEY)
    truth.to_parquet(PROCESSED / "ground_truth.parquet", index=False)
    current_kpis(sales, demand).to_csv(TABLES / "current_kpis.csv", index=False)
    checks.to_csv(TABLES / "simulation_checks.csv", index=False)
    pd.Series(defects, name="rows").rename_axis("defect").to_csv(TABLES / "injected_defects.csv")
    print(f"  {len(sample)} stores, {len(truth):,} store-category-days, "
          f"{len(checks)}/{len(checks)} consistency checks passed")


if __name__ == "__main__":
    run()
