"""Lock a store-level replenishment portfolio on development weeks only."""

import math

import numpy as np
import pandas as pd
from scipy.optimize import Bounds, LinearConstraint, milp

from .paths import CONFIG, OUT
from .policy import METRICS

SERIES = ["store", "category"]
ARM = [*SERIES, "model", "multiplier", "scenario"]
POLICIES = ["reference", "category", "store"]
STRESSES = ["base", "delay", "penalty"]
TOTALS = [*METRICS, "open", "stockout", "cycles", "served", "express_orders", "orders"]


def _rates(table):
    table = table.copy()
    table["cost"] = table.holding_cost + table.expiry_cost + table.shortage_cost
    table["service"] = table.served / table.cycles
    table["fill_rate"] = table.sold / table.demand.replace(0, np.nan)
    table["stockout_rate"] = table.stockout / table.open.replace(0, np.nan)
    return table


def aggregate(rows, keys):
    return _rates(rows.groupby(keys, as_index=False, observed=True)[TOTALS].sum())


def weekly_grid(ledger):
    """One row per complete policy week. Never pool raw days across stores."""
    rows = ledger.loc[ledger.scenario.isin(["base", "delay", "penalty", "express"])].copy()
    key = ["phase", *ARM, "cycle"]
    if rows.duplicated(["phase", *ARM, "date"]).any():
        raise ValueError("Duplicate daily ledger rows")
    if not rows.groupby(["phase", *SERIES]).initial_state.nunique().eq(1).all():
        raise ValueError("All policy arms must start with the same stock and inbound orders")
    reference = rows[rows.scenario.eq("base")].groupby(["phase", *SERIES]).lead.first()
    rows = rows.join(reference.rename("regular_lead"), on=["phase", *SERIES])
    if rows.regular_lead.isna().any():
        raise ValueError("Missing base lead")
    rows["orders"] = rows.ordered.gt(0)
    rows["express_orders"] = rows.orders & rows.scenario.eq("express") & rows.lead.lt(rows.regular_lead)
    rows["stockout"] = rows.lost.gt(0) & rows.open.eq(1)
    by_week = rows.groupby(key, observed=True)
    counts = by_week.agg(
        days=("date", "nunique"),
        start=("date", "min"),
        end=("date", "max"),
        eligible=("eligible", "all"),
        observed=("observed", "all"),
        lead=("lead", "first"),
        regular_lead=("regular_lead", "first"),
    )
    if (
        not counts.days.eq(7).all()
        or not (counts.end - counts.start).dt.days.eq(6).all()
        or not counts.eligible.eq(counts.observed).all()
    ):
        raise ValueError("Expected complete weeks with matching eligibility")
    data = counts.join(by_week[[*METRICS, "stockout", "open", "orders", "express_orders"]].sum())
    data = data[data.eligible].reset_index()
    data["served"] = data.lost.eq(0).astype(int)
    data["cycles"] = 1
    return _rates(data)


def _solve(cost, constraints):
    n = len(cost)
    return milp(
        c=cost,
        integrality=np.ones(n),
        bounds=Bounds(np.zeros(n), np.ones(n)),
        constraints=constraints,
        options={"mip_rel_gap": 0.0},
    )


def solve_category(grid, target=0.95):
    """Binary choice per store. A service shortfall never relaxes the expiry budget."""
    if set(grid.phase) != {"selection"} or grid.category.nunique() != 1:
        raise ValueError("Supply selection rows for a single category")
    choices = grid.loc[grid.model.eq("lightgbm") & grid.scenario.isin(["base", "express"])].copy()
    # A one-day supplier cannot expedite further. Keep the ordinary arm for an exact tie.
    choices = choices[choices.scenario.eq("base") | choices.lead.lt(choices.regular_lead)]
    choices = choices.sort_values(["store", "scenario", "multiplier"]).reset_index(drop=True)
    reference = choices[choices.scenario.eq("base") & choices.multiplier.eq(1)]
    if (
        choices.empty
        or choices.duplicated(ARM).any()
        or reference.store.nunique() != grid.store.nunique()
        or not choices.groupby("store").cycles.nunique().eq(1).all()
    ):
        raise ValueError("Need unique matched options and one 1x reference per store")
    n = int(reference.cycles.sum())
    required = math.ceil(target * n)
    cap = int(reference.expired.sum())
    one_hot = pd.get_dummies(choices.store, dtype=float).to_numpy().T
    served = choices.served.to_numpy(dtype=float)
    cost = choices.cost.to_numpy(dtype=float)
    hard = [LinearConstraint(one_hot, 1, 1), LinearConstraint(choices.expired, -np.inf, cap)]
    result = _solve(cost, [*hard, LinearConstraint(served, required, np.inf)])
    feasible = result.success
    floor = required
    if result.status == 2:
        maximum = _solve(-served, hard)
        if not maximum.success:
            raise RuntimeError(maximum.message)
        floor = round(-maximum.fun)
        result = _solve(cost, [*hard, LinearConstraint(served, floor, np.inf)])
    if not result.success:
        raise RuntimeError(result.message)
    solution = choices.loc[result.x > 0.5].copy()
    if (
        solution.store.duplicated().any()
        or len(solution) != len(reference)
        or solution.expired.sum() > cap
        or solution.served.sum() < floor
    ):
        raise ArithmeticError("The returned portfolio violates its constraints")
    report = {
        "category": grid.category.iloc[0],
        "stores": len(solution),
        "candidates": len(choices),
        "cycles": n,
        "target": target,
        "required_served": required,
        "expiry_cap": cap,
        "target_feasible": bool(feasible),
        "served": int(solution.served.sum()),
        "expired": int(solution.expired.sum()),
        "cost": float(solution.cost.sum()),
        "status": "min_cost" if feasible else "max_service_then_min_cost",
        "mip_gap": float(result.mip_gap),
    }
    return solution, report


def lock(selection, categories):
    if set(selection.phase) != {"selection"} or set(categories.phase) != {"selection"}:
        raise ValueError("Test outcomes cannot be used to select policies")
    ref = selection[
        selection.model.eq("lightgbm") & selection.multiplier.eq(1) & selection.scenario.eq("base")
    ]
    if not categories.scenario.eq("base").all() or categories.category.duplicated().any():
        raise ValueError("Expected one base policy per category")
    category = selection.merge(
        categories[["model", "category", "scenario", "multiplier"]],
        on=["model", "category", "scenario", "multiplier"],
        validate="many_to_one",
    )
    chosen, reports = [], []
    for _, block in selection.groupby("category"):
        result, row = solve_category(block, CONFIG["service_target"])
        chosen.append(result)
        reports.append(row)
    rules = pd.concat(
        [
            ref.assign(policy="reference"),
            category.assign(policy="category"),
            pd.concat(chosen).assign(policy="store"),
        ],
        ignore_index=True,
    )
    if rules.duplicated([*SERIES, "policy"]).any() or len(rules) != 3 * len(ref):
        raise ValueError("A comparison rule is missing for a store")
    return rules, pd.DataFrame(reports)


def apply_rules(weekly, rules):
    """Evaluate the same decisions across stresses, without re-optimizing."""
    results = []
    keys = ["phase", *ARM, "cycle"]
    for stress in STRESSES:
        terms = rules[[*ARM, "policy", "regular_lead"]].copy()
        terms["chosen_scenario"] = terms.scenario
        express = terms.scenario.eq("express")
        if stress == "delay":
            # With express +1 day, a faster route reverts to the original lead.
            terms["scenario"] = np.where(express & terms.regular_lead.gt(1), "base", "delay")
        elif stress == "penalty":
            terms.loc[~express, "scenario"] = "penalty"
        merged = weekly.merge(terms.drop(columns="regular_lead"), how="inner", on=ARM)
        if merged.duplicated([*keys, "policy"]).any():
            raise ValueError("Duplicate weekly matches")
        merged["ledger_scenario"] = merged.scenario
        merged["scenario"] = merged.pop("chosen_scenario")
        fast = merged.scenario.eq("express")
        if stress == "penalty":
            merged.loc[fast, "shortage_cost"] = 4 * merged.loc[fast, "lost"]
        merged["express_orders"] = np.where(fast & merged.regular_lead.gt(1), merged.orders, 0)
        results.append(merged.assign(stress=stress))
    data = _rates(pd.concat(results, ignore_index=True))
    matched = data.groupby(["phase", *SERIES, "cycle"])
    if (
        not matched.size().eq(len(POLICIES) * len(STRESSES)).all()
        or not matched.demand.nunique().eq(1).all()
        or not matched.start.nunique().eq(1).all()
    ):
        raise ValueError("Every compared policy needs the same calendar and demand")
    return data


def _resampled(block, metric, index):
    numerator = {"service": "served", "fill_rate": "sold"}.get(metric, metric)
    denominator = {"service": "cycles", "fill_rate": "demand"}.get(metric)
    values = block[numerator].to_numpy()[index].sum(axis=-1)
    if denominator is not None:
        base = block[denominator].to_numpy()[index].sum(axis=-1)
        return values / base
    return values


def bootstrap(weekly, draws=2000, seed=42):
    """Resample shared calendar weeks. Preserve all stores and paired policies together."""
    frame = weekly[weekly.phase.eq("test") & weekly.stress.eq("base")]
    result = []
    rng = np.random.default_rng(seed)
    for group, data in frame.groupby("category"):
        totals = aggregate(data, ["policy", "cycle"])
        blocks = {key: g.set_index("cycle").sort_index() for key, g in totals.groupby("policy")}
        n = len(blocks["store"])
        indices = rng.integers(n, size=(draws, n))
        for other in ("reference", "category"):
            if not blocks["store"].index.equals(blocks[other].index):
                raise ValueError("Cannot resample unpaired review weeks")
            for metric in ("cost", "lost", "expired", "service", "fill_rate"):
                change = _resampled(blocks["store"], metric, indices) - _resampled(
                    blocks[other], metric, indices
                )
                all_weeks = np.arange(n)
                estimate = _resampled(blocks["store"], metric, all_weeks) - _resampled(
                    blocks[other], metric, all_weeks
                )
                low, high = np.quantile(change, [0.025, 0.975])
                result.append(
                    {
                        "category": group,
                        "policy": "store",
                        "comparator": other,
                        "metric": metric,
                        "weeks": n,
                        "draws": draws,
                        "seed": seed,
                        "delta": estimate,
                        "p025": low,
                        "p975": high,
                    }
                )
    return pd.DataFrame(result)


def run():
    ledger = pd.read_parquet(OUT / "inventory_ledger.parquet")
    periods = {
        "selection": ("calibration_end", "policy_end"),
        "test": ("policy_end", "test_end"),
    }
    if set(ledger.phase) != set(periods):
        raise ValueError("Expected independent selection and test ledgers")
    for phase, (start, end) in periods.items():
        dates = ledger.loc[ledger.phase.eq(phase), "date"]
        if not dates.between(
            pd.Timestamp(CONFIG[start]), pd.Timestamp(CONFIG[end]), inclusive="right"
        ).all():
            raise ValueError("A policy date is outside its assigned period")
    weekly = weekly_grid(ledger)
    grid = aggregate(weekly, ["phase", *ARM, "lead", "regular_lead"])
    selection = grid[grid.phase.eq("selection")].copy()
    if (
        not selection.cycles.eq(16).all()
        or set(selection.scenario) != {"base", "express", "delay", "penalty"}
        or not selection.loc[selection.scenario.eq("express"), "category"].eq("short_life").all()
    ):
        raise ValueError("Need a complete 16-week grid including short-life express")
    categories = pd.read_csv(OUT / "choices.csv")
    locked, reports = lock(selection, categories)
    reports.to_csv(OUT / "store_solver.csv", index=False)
    locked[locked.policy.eq("store")].to_csv(OUT / "store_choices.csv", index=False)
    grid.to_csv(OUT / "store_grid.csv", index=False)
    rows = apply_rules(weekly, locked)
    results = aggregate(rows, ["phase", "stress", "policy", *ARM, "lead", "regular_lead"])
    expected = len(locked) * 2 * len(STRESSES)
    if len(results) != expected or not results[results.phase.eq("test")].cycles.eq(8).all():
        raise ValueError("Each rule needs eight complete evaluation weeks")
    summary = aggregate(rows, ["phase", "stress", "policy", "category"])
    results.to_csv(OUT / "store_evaluation.csv", index=False)
    summary.to_csv(OUT / "store_policy_summary.csv", index=False)
    rows.to_parquet(OUT / "store_policy_weekly.parquet", index=False)
    bootstrap(rows, seed=int(CONFIG["seed"])).to_csv(OUT / "store_bootstrap.csv", index=False)
    return summary


if __name__ == "__main__":
    print(run().to_string(index=False))
