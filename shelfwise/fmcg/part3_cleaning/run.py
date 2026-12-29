"""Part 3 entry point: damaged export -> complete daily panel with recovered demand.

    panel_clean.parquet     one row per store, category and day
    cleaning_log.csv        audit trail: issue, rule, rows before and after
    demand_recovery.csv     how close the recovered demand is to the truth
"""

import pandas as pd

from ..common.metrics import score
from ..common.settings import KEY, PROCESSED, SERIES, TABLES
from .charts import plot_recovery
from .clean_export import clean_export
from .recover_demand import recover_demand


def add_promotion_plan(pos: pd.DataFrame, calendar: pd.DataFrame) -> pd.DataFrame:
    """Attach the planned promotion and the discount of the matching category."""
    plan = calendar.melt(["store", "date", "promo"], ["discount_fresh", "discount_packaged"],
                         var_name="category", value_name="discount_depth")
    plan["category"] = plan.category.str.removeprefix("discount_")
    return pos.merge(plan, on=KEY).sort_values(KEY).reset_index(drop=True)


def measure_recovery(panel: pd.DataFrame, truth: pd.DataFrame) -> pd.DataFrame:
    """Compare sales and recovered demand with the simulated truth, before and after."""
    merged = panel.merge(truth[[*KEY, "demand_true"]], on=KEY)
    records = []
    for source in ("stockout", "unreported"):
        days = merged[merged.demand_source == source]
        for label, values in {"before": days.units_sold.fillna(0), "after": days.demand}.items():
            records.append({"days": source, "stage": label, **score(days.demand_true, values)})
    return pd.DataFrame(records)


def run():
    calendar = pd.read_parquet(PROCESSED / "calendar.parquet")
    info = pd.read_csv(PROCESSED / "series_info.csv")
    export = pd.read_parquet(PROCESSED / "pos_export.parquet")

    pos, log = clean_export(export, calendar, info)
    panel = recover_demand(add_promotion_plan(pos, calendar))

    stockouts = int(panel.stockout.sum())
    log.append({"issue": "Stockout days hide demand",
                "rule": "Replace with median of comparable past days, never below units sold",
                "rows_affected": stockouts, "rows_before": len(panel), "rows_after": len(panel)})
    if panel.duplicated(KEY).any() or panel.groupby(SERIES).size().nunique() != 1:
        raise ValueError("The cleaned panel must have every day exactly once")

    panel.to_parquet(PROCESSED / "panel_clean.parquet", index=False)
    pd.DataFrame(log).to_csv(TABLES / "cleaning_log.csv", index=False)
    truth = pd.read_parquet(PROCESSED / "ground_truth.parquet")      # only used to check the result
    measure_recovery(panel, truth).to_csv(TABLES / "demand_recovery.csv", index=False)
    plot_recovery(panel, truth)
    print(f"  {len(export):,} exported rows -> {len(panel):,} clean rows, "
          f"{stockouts:,} stockout days corrected")


if __name__ == "__main__":
    run()
