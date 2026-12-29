"""Replay ordering policies against the true demand and price the result.

A policy is a forecasting model plus a safety quantile (0 = no buffer).
All policies share the same history: they start on `policy_start` with exactly the stock
that current practice left behind.
"""

import numpy as np
import pandas as pd

from ..common.settings import CONFIG, DATES, REVIEW, SEED, SERIES
from ..common.stock_ledger import simulate_stock
from ..part1_data.simulate_supply_chain import current_practice, opening_stock
from .safety_stock import cumulative_errors, order_quantity, safety_factors

CURRENT = "Current practice"
BURN_IN = pd.Timedelta(days=14)    # orders placed before the switch are still arriving


def policy_name(model, quantile) -> str:
    return f"{model} + {quantile:.1%} buffer" if quantile else f"{model}, no buffer"


def forecast_rule(plan: dict, dates, lead_time, shelf_life):
    """Current practice before the switch, forecast-based orders afterwards."""
    before = current_practice(lead_time)

    def rule(day, on_hand, on_order, sold_history):
        if dates[day] not in plan:
            return before(day, on_hand, on_order, sold_history)
        path, factor = plan[dates[day]]
        return order_quantity(path, lead_time, shelf_life, factor, on_hand, on_order)["order_quantity"]
    return rule


def replay(truth, info, make_rule) -> pd.DataFrame:
    """Run one policy over all series and keep the days after the switch."""
    parts = []
    terms = info.set_index(SERIES)
    for (store, category), days in truth.groupby(SERIES):
        item = terms.loc[(store, category)]
        dates, demand = list(days.date), days.demand_true.to_numpy()
        ledger = simulate_stock(dates, demand, opening_stock(demand), item.lead_time_days,
                                item.shelf_life_days, make_rule((store, category), dates, item))
        parts.append(ledger[ledger.date > DATES["policy_start"]].assign(
            store=store, category=category, list_price=item.list_price))
    return pd.concat(parts, ignore_index=True)


def add_costs(ledger: pd.DataFrame, costs=CONFIG["costs"]) -> pd.DataFrame:
    return ledger.assign(
        shortage_cost=costs["shortage"] * ledger.list_price * ledger.units_lost,
        waste_cost=costs["waste"] * ledger.list_price * ledger.expired,
        holding_cost=costs["holding_per_day"] * ledger.list_price * ledger.closing_stock,
    )


def build_plans(issued, info, origins, quantile) -> dict:
    """For every series: order date -> (14-day forecast, safety factor)."""
    factors = safety_factors(cumulative_errors(issued), origins)
    lookup = factors.set_index(["origin", "category", "protection", "quantile"]).safety_factor
    lead_times = info.set_index(SERIES).lead_time_days
    plans = {}
    for (store, category, origin), block in issued[issued.origin.isin(origins)].groupby([*SERIES, "origin"]):
        protection = REVIEW + lead_times[(store, category)]
        factor = lookup[(origin, category, protection, quantile)] if quantile else 0.0
        path = block.sort_values("horizon").forecast.tolist()
        plans.setdefault((store, category), {})[origin] = (path, factor)
    return plans


def evaluate_policies(forecasts, truth, info, models) -> pd.DataFrame:
    """Daily ledger of current practice and of every model x buffer combination."""
    truth = truth[truth.date <= DATES["test_end"]].sort_values([*SERIES, "date"])
    origins = pd.date_range(DATES["policy_start"], DATES["test_end"], freq="7D")

    def unchanged(key, dates, item):
        return current_practice(item.lead_time_days)

    ledgers = [replay(truth, info, unchanged).assign(policy=CURRENT, model="None", quantile=0.0)]
    for model in models:
        issued = forecasts[forecasts.model == model]
        for quantile in [0.0, *CONFIG["safety_quantiles"]]:
            plans = build_plans(issued, info, origins, quantile)

            def planned(key, dates, item, plans=plans):
                return forecast_rule(plans[key], dates, item.lead_time_days, item.shelf_life_days)

            ledgers.append(replay(truth, info, planned).assign(
                policy=policy_name(model, quantile), model=model, quantile=quantile))
    return add_costs(pd.concat(ledgers, ignore_index=True))


def in_window(ledger, window) -> pd.DataFrame:
    start, end = {"policy": (DATES["policy_start"] + BURN_IN, DATES["test_start"]),
                  "test": (DATES["test_start"], DATES["test_end"])}[window]
    return ledger[(ledger.date > start) & (ledger.date <= end)]


def summarise(ledger, by) -> pd.DataFrame:
    """KPIs per group. A cycle is one store, one category, one Saturday-to-Friday week."""
    ledger = ledger.assign(week=(ledger.date - DATES["policy_start"]).dt.days.sub(1) // REVIEW)
    cycles = ledger.groupby([*by, *SERIES, "week"]).units_lost.sum().eq(0)
    table = ledger.groupby(by).agg(
        demand=("units_sold", "sum"), lost=("units_lost", "sum"), expired=("expired", "sum"),
        shortage_cost=("shortage_cost", "sum"), waste_cost=("waste_cost", "sum"),
        holding_cost=("holding_cost", "sum"))
    table["demand"] += table.lost
    table["service"] = cycles.groupby(by).mean()
    table["fill_rate"] = 1 - table.lost / table.demand
    table["total_cost"] = table.shortage_cost + table.waste_cost + table.holding_cost
    return table.reset_index()


def choose_buffers(ledger, champion) -> pd.DataFrame:
    """Per category: the cheapest buffer that meets the service target on the policy window.

    If no buffer reaches the target, take the one with the highest service.
    """
    options = summarise(in_window(ledger[ledger.model == champion], "policy"), ["category", "quantile"])
    options["meets_target"] = options.service >= CONFIG["service_target"]
    chosen = []
    for _, table in options.groupby("category"):
        valid = table[table.meets_target]
        chosen.append(valid.sort_values("total_cost").iloc[0] if len(valid)
                      else table.sort_values(["service", "total_cost"], ascending=[False, True]).iloc[0])
    options["chosen"] = options.index.isin([row.name for row in chosen])
    return options


def cost_difference(ledger, baseline, proposal, repeats=5000) -> dict:
    """Bootstrap interval of the saving. Stores are resampled because weeks are dependent."""
    costs = ledger.assign(cost=ledger.shortage_cost + ledger.waste_cost + ledger.holding_cost)
    by_store = costs.pivot_table(index="store", columns="policy", values="cost", aggfunc="sum")
    saving = (by_store[baseline] - by_store[proposal]).to_numpy()
    rng = np.random.default_rng(SEED)
    totals = rng.choice(saving, size=(repeats, len(saving))).sum(axis=1)
    low, high = np.quantile(totals, [0.025, 0.975])
    return {"baseline": baseline, "saving": saving.sum(), "ci_low": low, "ci_high": high,
            "saving_pct": 100 * saving.sum() / by_store[baseline].sum(),
            "stores_better": int((saving > 0).sum()), "stores": len(saving)}
