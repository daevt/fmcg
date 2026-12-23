"""Locate unmet units in the weekly ledger for the locked store policy."""

import numpy as np
import pandas as pd

KEYS = ["store", "category", "model", "scenario", "multiplier", "lead"]


def delivery_comparison(evaluation, grid):
    """Replay ordinary lead times for the same stores, forecast model and reserve multiplier."""
    chosen = evaluation.query("phase == 'test' and stress == 'base' and policy == 'store'")
    regular = grid.query("phase == 'test' and scenario == 'base'")
    keys = ["store", "category", "model", "multiplier"]
    paired = chosen.merge(regular, on=keys, suffixes=("", "_regular"), validate="one_to_one")
    if (
        len(paired) != len(chosen)
        or not paired.demand.eq(paired.demand_regular).all()
        or not paired.cycles.eq(paired.cycles_regular).all()
    ):
        raise ValueError("Unmatched standard delivery comparison")
    return paired[
        [
            *keys,
            "scenario",
            "lost",
            "lost_regular",
            "expired",
            "expired_regular",
            "cost",
            "cost_regular",
            "express_orders",
        ]
    ]


def shortage_breakdown(source):
    compact = source / "shortages.csv"
    if compact.is_file() and not (source / "inventory_ledger.parquet").exists():
        return pd.read_csv(compact)
    rules = pd.read_csv(source / "store_choices.csv")
    if not rules.phase.eq("selection").all() or rules.duplicated(["store", "category"]).any():
        raise ValueError("Expected one locked selection per store and category")
    ledger = pd.read_parquet(
        source / "inventory_ledger.parquet",
        columns=[*KEYS, "date", "origin", "prediction", "demand", "lost"],
        filters=[("phase", "==", "test"), ("eligible", "==", True)],
    )
    days = ledger.merge(rules[KEYS], on=KEYS, validate="many_to_one")
    if days.duplicated(["store", "category", "date"]).any():
        raise ValueError("Duplicate day in the store ledger")
    # An order reviewed at the close of D first reaches the store on D + lead + 1.
    early = (days.date - days.origin).dt.days <= days.lead
    high = days.demand.gt(days.prediction)
    days["before_delivery"] = np.where(early, days.lost, 0)
    days["above_forecast"] = np.where(~early & high, days.lost, 0)
    days["within_forecast"] = np.where(~early & ~high, days.lost, 0)
    totals = days.groupby(["store", "category"], as_index=False)[
        ["before_delivery", "above_forecast", "within_forecast", "lost"]
    ].sum()
    results = pd.read_csv(source / "store_evaluation.csv")
    expected = results.query("phase == 'test' and stress == 'base' and policy == 'store'")
    keys = ["store", "category"]
    if len(totals) != len(rules) or not totals.set_index(keys).lost.sort_index().equals(
        expected.set_index(keys).lost.sort_index()
    ):
        raise ValueError("Shortage breakdown does not reconcile to the published store plan")
    return totals
