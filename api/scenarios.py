"""Read-only scenario endpoints. No request changes training or forecast history."""

from datetime import date
from functools import lru_cache
from typing import Annotated, Literal

import pandas as pd
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

from fmcg.finance import Terms, compare, ranked, select, summary
from fmcg.inventory import reorder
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
    return {
        "summary": summary(result),
        "stores": records(ranked(result)),
        "details": records(result),
        "pilot": None if pilot.empty else int(pilot.iloc[0]),
        "assumptions": q.terms().__dict__,
    }


def order(q):
    from .main import ForecastInput, infer, load_release, planning

    base = planning(ForecastInput(**q.model_dump(exclude={"mode", "lead", "multiplier"})))
    _, _, _, buffers = load_release()
    lead = q.lead or base["lead_time_days"]
    path = infer(q.store, q.category, q.origin)
    buffer = buffers.get((q.category, lead + 7))
    if buffer is None or not pd.notna(buffer):
        raise HTTPException(503, "Missing safety stock")
    _, _, history, _ = load_release()
    row = history[
        (history.store == q.store)
        & (history.category == q.category)
        & history.date.eq(pd.Timestamp(q.origin))
    ].iloc[0]
    alternative = reorder(
        path.prediction.tolist(),
        lead,
        base["stock"],
        base["inbound"],
        float(buffer) * q.multiplier,
        int(row.shelf_life_days),
        q.committed,
        q.pack,
        q.capacity,
    )
    return {
        "mode": q.mode,
        "reference": base["order"],
        "alternative": alternative,
        "delta_quantity": alternative["quantity"] - base["order"]["quantity"],
        "model_version": base["model_version"],
        "lead": lead,
        "stock": base["stock"],
        "inbound": base["inbound"],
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
