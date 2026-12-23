"""Read-only scenario endpoints. No request changes training or forecast history."""

from datetime import date
from functools import lru_cache
from typing import Annotated, Literal

import pandas as pd
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

from fmcg.finance import Terms, compare, ranked, select, summary
from fmcg.paths import OUT

from .analysis import Category, records

router = APIRouter(prefix="/api", tags=["Decision support"])
Money = Annotated[float, Field(ge=0, le=1e7, allow_inf_nan=False)]
Count = Annotated[int, Field(strict=True, ge=0, le=10**8)]
Multiplier = Literal[0, 0.5, 1, 1.5, 2]


class CostInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    penalty: Money = 2
    holding: Money = 0.02
    waste_factor: Money = 1
    express_fee: Money = 0
    investment: Money = 500

    def terms(self):
        return Terms(**self.model_dump(include=set(Terms.__annotations__)))


class FinanceInput(CostInput):
    policy: Literal["store", "category"] = "store"
    store: int | None = Field(default=None, gt=0, strict=True)
    category: Category | None = None


class PolicyInput(CostInput):
    mode: Literal["policy"]
    store: int = Field(gt=0, strict=True)
    category: Category
    multiplier: Multiplier
    scenario: Literal["base", "express", "delay"] = "base"


class OrderInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mode: Literal["order"]
    store: int = Field(gt=0, strict=True)
    category: Category
    origin: date
    multiplier: Multiplier = 1
    lead: int | None = Field(None, ge=1, le=7, strict=True)
    stock: Count | None = None
    inbound: Count | None = None
    committed: Count = 0
    pack: int = Field(default=1, ge=1, le=1000000, strict=True)
    capacity: Count | None = None


@lru_cache(maxsize=1)
def files():
    try:
        return tuple(
            pd.read_csv(OUT / f"{name}.csv") for name in ("store_evaluation", "store_grid", "finance")
        )
    except (OSError, ValueError) as e:
        raise HTTPException(503, "Complete notebooks 21 and 22 before serving.") from e


def scoped(df, store, category):
    if store is not None:
        df = df[df.store.eq(store)]
    if category is not None:
        df = df[df.category.eq(category)]
    if df.empty:
        raise HTTPException(404, "Unknown store or category")
    return df


@router.get("/analysis/store-policies")
def store_policies(store: int | None = Query(None, gt=0), category: Category | None = None):
    table, _, _ = files()
    subset = scoped(table[(table.stress == "base") & (table.policy == "store")], store, category)
    return {
        "selection": records(subset[subset.phase == "selection"]),
        "test": records(subset[subset.phase == "test"]),
    }


@router.post("/analysis/financial")
def financial(q: FinanceInput):
    table, _, f = files()
    subset = scoped(table, q.store, q.category)
    result = select(subset, policy=q.policy, terms=q.terms())
    pilot = f.loc[f.pilot & f.policy.eq("store"), "store"]
    shortlist = []
    if (
        q.policy == "store"
        and q.store is None
        and q.category is None
        and table.phase.eq("selection").any()
    ):
        candidates = ranked(select(table, phase="selection"))
        shortlist = records(candidates.loc[candidates.eligible, ["store", "gross"]])
    return {
        "summary": summary(result),
        "stores": records(ranked(result)),
        "details": records(result),
        "pilot": None if pilot.empty else int(pilot.iloc[0]),
        "shortlist": shortlist,
        "assumptions": q.terms().__dict__,
    }


class BudgetInput(CostInput):
    budget: Money = 10000
    max_stores: int = Field(default=20, ge=0, le=20, strict=True)
    target: float = Field(default=0.95, ge=0, le=1, allow_inf_nan=False)
    expiry_ratio: float = Field(default=1, ge=0, le=5, allow_inf_nan=False)


@router.post("/analysis/budget")
def budget_plan(q: BudgetInput):
    """Maximize projected eight-week net savings under network constraints."""
    from fmcg.budget import optimize

    from .main import load_release

    manifest = load_release()[0]
    _, grid, _ = files()
    try:
        result = optimize(
            grid, manifest["champion"], q.terms(), q.budget, q.max_stores, q.target, q.expiry_ratio
        )
    except (ValueError, KeyError, RuntimeError) as exc:
        raise HTTPException(503, "Unable to solve the release's policy grid.") from exc
    return {**result, "model_version": manifest["version"], "assumptions": q.model_dump()}


def order(q):
    from .main import ForecastInput, planning

    result = planning(ForecastInput(policy="custom", **q.model_dump(exclude={"mode"})))
    return {
        "mode": q.mode,
        "reference": result["plans"]["standard"]["order"],
        "alternative": result["order"],
        "delta_quantity": result["delta_quantity"],
        "model_version": result["model_version"],
        "lead": result["lead_time_days"],
        "stock": result["stock"],
        "inbound": result["inbound"],
    }


@router.post("/what-if")
def what_if(q: Annotated[OrderInput | PolicyInput, Field(discriminator="mode")]):
    if isinstance(q, OrderInput):
        return order(q)
    table, grid, _ = files()
    a = scoped(
        table[(table.phase == "test") & (table.stress == "base") & (table.policy == "reference")],
        q.store,
        q.category,
    )
    b = scoped(
        grid[
            (grid.phase == "test")
            & (grid.scenario == q.scenario)
            & (grid.multiplier == q.multiplier)
            & (grid.model == a.model.iloc[0])
        ],
        q.store,
        q.category,
    )
    result = compare(a, b, q.terms())
    return {"mode": q.mode, "summary": summary(result), "details": records(result)[0]}
