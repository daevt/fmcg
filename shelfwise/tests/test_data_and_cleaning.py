import pandas as pd
import pytest

from fmcg.common.settings import ROOT
from fmcg.common.stock_ledger import simulate_stock
from fmcg.part3_cleaning.clean_export import clean_export
from fmcg.part3_cleaning.recover_demand import recover_demand
from fmcg.part3_cleaning.run import add_promotion_plan

FRIDAY = pd.Timestamp("2015-01-02")


def test_stock_balances_and_order_arrives_after_the_lead_time():
    dates = pd.date_range(FRIDAY, periods=14)
    ledger = simulate_stock(dates, [10] * 14, 30, 2, 90, lambda day, on_hand, on_order, sold: 100)
    assert (ledger.stock_available - ledger.units_sold == ledger.closing_stock).all()
    assert (ledger.units_sold + ledger.units_lost == 10).all()
    assert ledger.received.tolist()[3] == 100            # ordered on day 0, lead time 2 days
    assert ledger.units_sold.tolist()[:4] == [10, 10, 10, 10]


def test_expired_units_cannot_be_sold():
    dates = pd.date_range(FRIDAY, periods=5)
    ledger = simulate_stock(dates, [1] * 5, 50, 1, 3, lambda *_: 0)
    assert ledger.expired.sum() == 47
    assert ledger.units_sold.tolist() == [1, 1, 1, 0, 0]


def test_cleaning_repairs_every_injected_defect(small):
    calendar, info, pos = small
    dirty = pos.drop(index=[10, 11]).copy()
    dirty.loc[20, "units_sold"] = -5
    dirty.loc[30, "category"] = " Fresh"
    dirty = pd.concat([dirty, dirty.loc[[40]]])
    clean, log = clean_export(dirty, calendar, info)
    assert len(clean) == len(pos) and set(clean.category) == {"fresh", "packaged"}
    assert [entry["rows_affected"] for entry in log] == [1, 1, 1, 3]


def test_conflicting_duplicates_stop_the_pipeline(small):
    calendar, info, pos = small
    conflict = pos.loc[[40]].assign(units_sold=1)
    with pytest.raises(ValueError, match="share the same"):
        clean_export(pd.concat([pos, conflict]), calendar, info)


def test_stockout_demand_is_recovered_from_comparable_past_days(small):
    calendar, info, pos = small
    day = 98                                              # Wednesday, promotion week
    pos.loc[day, ["units_sold", "closing_stock"]] = [20, 0]
    pos.loc[day + 14, "units_sold"] = 9999                # a later value must not matter
    clean, _ = clean_export(pos, calendar, info)
    panel = recover_demand(add_promotion_plan(clean, calendar))
    row = panel[(panel.category == "fresh") & (panel.date == pos.date[day])].iloc[0]
    assert row.stockout and row.promo == 1 and row.demand == 150


def test_only_scoring_code_reads_the_simulated_truth():
    allowed = {"part1_data", "part3_cleaning/run.py", "part5a_forecasting/run.py", "part5b_replenishment/run.py"}
    for path in (ROOT / "fmcg").rglob("*.py"):
        name = path.relative_to(ROOT / "fmcg").as_posix()
        if "ground_truth.parquet" in path.read_text() and not any(name.startswith(a) for a in allowed):
            pytest.fail(f"{name} must not read the true demand")
