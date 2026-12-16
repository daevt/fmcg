"""Business views of the locked policies and modeled demand history."""

import json
from functools import lru_cache
from typing import Literal

import pandas as pd
from fastapi import APIRouter, HTTPException, Query

from fmcg.paths import OUT

router = APIRouter(prefix="/api/analysis", tags=["Business analysis"])
Category = Literal["short_life", "long_life"]


def records(rows):
    return json.loads(rows.to_json(orient="records", date_format="iso"))


@lru_cache(maxsize=1)
def tables():
    try:
        grid = pd.read_csv(OUT / "policies.csv")
        decisions = pd.read_csv(OUT / "choices.csv")
        stores = pd.read_csv(OUT / "recommendations.csv")
        manifest = json.loads((OUT / "model_manifest.json").read_text(encoding="utf-8"))
        if grid.empty or decisions.empty or stores.empty:
            raise ValueError("Empty policy analysis")
        return grid, decisions, stores, manifest["champion"]
    except (OSError, ValueError, KeyError) as exc:
        raise HTTPException(503, "Inventory results unavailable. Check the release.") from exc


def filter_group(table, category):
    return table if category is None else table[table.category.eq(category)]


def totals(table):
    # Pool counts and currency before taking ratios. A store percentage is not a weight.
    sums = (
        table[
            [
                "cycles",
                "served",
                "demand",
                "sold",
                "lost",
                "expired",
                "cost",
                "holding_cost",
                "expiry_cost",
                "shortage_cost",
            ]
        ]
        .sum()
        .to_dict()
    )
    sums["service"] = sums["served"] / sums["cycles"] if sums["cycles"] else None
    sums["fill_rate"] = sums["sold"] / sums["demand"] if sums["demand"] else None
    return sums


@router.get("/summary")
def summary(category: Category | None = None):
    """Compare the locked selection with the champion's standard buffer on unseen policy weeks."""
    grid, decisions, stores, champion = tables()
    choices = filter_group(decisions, category)
    test = filter_group(grid.loc[grid.phase.eq("test") & grid.scenario.eq("base")], category)
    reference = test.loc[test.model.eq(champion) & test.multiplier.eq(1)]
    selected = test.merge(
        choices[["category", "model", "multiplier"]],
        on=["category", "model", "multiplier"],
        validate="one_to_one",
    )
    if choices.empty or len(reference) != len(choices) or len(selected) != len(choices):
        raise HTTPException(503, "Incomplete policy comparison. Rebuild the release.")
    extra = {}
    store_path = OUT / "store_evaluation.csv"
    if store_path.is_file():
        by_store = pd.read_csv(store_path)
        rows = filter_group(
            by_store[
                (by_store.phase == "test") & (by_store.stress == "base") & (by_store.policy == "store")
            ],
            category,
        )
        extra = {"store_totals": totals(rows), "store_rules": records(rows)}
    return {
        **extra,
        "choices": records(choices),
        "evaluation": records(selected),
        "reference": records(reference),
        "totals": totals(selected),
        "compare": totals(reference),
        "champion": champion,
        "stores": records(filter_group(stores, category).sort_values("lost", ascending=False)),
    }


@router.get("/policies")
def policies(
    phase: Literal["selection", "test"] = "test",
    scenario: Literal["base", "delay", "penalty"] = "base",
    category: Category | None = None,
):
    """Cost and service sensitivity. This endpoint never re-selects a policy on the test set."""
    grid, _, _, _ = tables()
    subset = filter_group(grid.loc[grid.phase.eq(phase) & grid.scenario.eq(scenario)], category)
    if subset.empty:
        raise HTTPException(404, "No results for this comparison.")
    return records(subset.sort_values(["category", "model", "multiplier"]))


@lru_cache(maxsize=1)
def history():
    try:
        return pd.read_parquet(
            OUT / "cleaned_panel.parquet",
            columns=[
                "store",
                "date",
                "category",
                "open",
                "promo_plan",
                "target_observed",
                "sales_units",
                "demand_units",
                "lost_units",
            ],
        )
    except (OSError, ValueError, KeyError) as exc:
        raise HTTPException(503, "Store history unavailable. Check the release.") from exc


@router.get("/store")
def store(store: int | None = Query(default=None, gt=0), category: Category | None = None):
    """Explore past demand and censored sales, excluding imputed labels from all ratios."""
    raw = filter_group(history(), category)
    if store is not None:
        raw = raw.loc[raw.store.eq(store)]
    series = raw.loc[raw.target_observed].copy()
    if series.empty:
        raise HTTPException(404, "No history for this store and category.")
    series["shortage"] = series.lost_units.gt(0) & series.open.eq(1)
    daily = series.groupby("date", as_index=False).agg(
        demand=("demand_units", "sum"),
        sales=("sales_units", "sum"),
        lost=("lost_units", "sum"),
        open_days=("open", "sum"),
        stockouts=("shortage", "sum"),
        series=("store", "size"),
    )
    daily["date"] = daily.date.dt.strftime("%Y-%m-%d")
    active = series.loc[series.open.eq(1)].assign(weekday=lambda x: x.date.dt.weekday)
    profile = active.groupby(["weekday", "promo_plan"], as_index=False).agg(
        demand=("demand_units", "mean"),
        observations=("demand_units", "size"),
    )
    return {
        "daily": records(daily),
        "profile": records(profile),
        "excluded_rows": len(raw) - len(series),
    }
