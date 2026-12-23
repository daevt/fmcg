"""Run with python -m uvicorn api.main:app from the repository root."""

import json
import logging
import math
from datetime import date, timedelta
from functools import lru_cache
from importlib.util import find_spec
from typing import Literal

import pandas as pd
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator

from fmcg.inference import forecast
from fmcg.inventory import reorder
from fmcg.paths import CONFIG, OUT

from .analysis import router as analysis_router
from .scenarios import BudgetInput, budget_plan
from .scenarios import router as scenarios_router

log = logging.getLogger(__name__)
app = FastAPI(
    title="FMCG • Demand planning",
    description="Weekly ordering decisions using a historical operating calendar and simulated units.",
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
    redoc_url=None,
)

app.include_router(analysis_router)
app.include_router(scenarios_router)
if find_spec("api.monitoring") is not None:
    from .monitoring import router as monitoring_router

    app.include_router(monitoring_router)


class ForecastInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    store: int = Field(gt=0, strict=True)
    category: str = Field(min_length=1)
    origin: date = Field(description="Close of business on a supported planning date")
    days: int = Field(default=14, ge=1, le=14, strict=True)
    stock: int | None = Field(default=None, ge=0, strict=True)
    inbound: int | None = Field(default=None, ge=0, strict=True)
    committed: int = Field(default=0, ge=0, strict=True)
    pack: int = Field(default=1, ge=1, strict=True)
    capacity: int | None = Field(default=None, ge=0, strict=True)
    policy: Literal["standard", "optimized", "custom"] = "standard"
    multiplier: Literal[0, 0.5, 1, 1.5, 2] | None = None
    lead: int | None = Field(default=None, ge=1, le=7, strict=True)

    @model_validator(mode="after")
    def check_policy(self):
        if self.policy != "custom" and (self.multiplier is not None or self.lead is not None):
            raise ValueError("Only custom orders can override the multiplier or lead")
        return self


@lru_cache(maxsize=1)
def store_choices(folder):
    path = folder / "store_choices.csv"
    if not path.exists():
        return {}
    try:
        rows = pd.read_csv(path)
        if not rows.phase.eq("selection").all() or rows.duplicated(["store", "category"]).any():
            raise ValueError("Invalid locked rules")
        return {(r.store, r.category): r for r in rows.itertuples()}
    except (OSError, ValueError, KeyError, AttributeError) as exc:
        raise HTTPException(503, "Store policy release unavailable.") from exc


@lru_cache(maxsize=1)
def release():
    """Immutable during service lifetime. Restart the service to change releases."""
    manifest = json.loads((OUT / "model_manifest.json").read_text(encoding="utf-8"))
    name, version = manifest["champion"], manifest["version"]
    keys = ["store", "category", "origin"]
    inputs = pd.read_parquet(OUT / "best_model" / "inputs.parquet", columns=keys + ["horizon"])
    counts = inputs.groupby(keys, observed=True).horizon.agg(["size", "nunique", "min", "max"])
    if counts.empty or not (counts.eq([14, 14, 1, 14])).all().all():
        raise ValueError("Each planning date must have the 14 unique horizons")
    catalog = counts.reset_index()[keys]
    catalog["origin"] = pd.to_datetime(catalog.origin).dt.date
    histories = pd.read_parquet(
        OUT / "cleaned_panel.parquet",
        columns=[
            "store",
            "category",
            "date",
            "closing_stock",
            "sales_units",
            "demand_units",
            "order_units",
            "lead_time_days",
            "shelf_life_days",
            "lost_units",
            "target_observed",
        ],
    ).sort_values(["store", "category", "date"])
    buffers = pd.read_csv(OUT / "safety_stock.csv")
    buffer_lookup = (
        buffers[buffers.model.eq(name)]
        .set_index(["category", "protection_days"], verify_integrity=True)
        .buffer_units
    )
    if buffer_lookup.empty or not version:
        raise ValueError("Missing release information")
    return manifest, catalog, histories, buffer_lookup


def load_release():
    try:
        return release()
    except (OSError, ValueError, KeyError, TypeError) as exc:
        log.exception("Failed to open the planning release")
        raise HTTPException(503, "Planning data unavailable. Check the release files.") from exc


def infer(store, category, origin):
    """Always compute the complete protection window before selecting display rows."""
    try:
        frame = forecast(store, category, pd.Timestamp(origin)).sort_values("horizon")
        expected_dates = pd.date_range(pd.Timestamp(origin) + pd.Timedelta(days=1), periods=14)
        if (
            frame.horizon.tolist() != list(range(1, 15))
            or not pd.DatetimeIndex(frame.date).equals(expected_dates)
            or not frame.lower.ge(0).all()
            or not frame.prediction.between(frame.lower, frame.upper).all()
            or not frame.upper.map(math.isfinite).all()
        ):
            raise ValueError("Invalid forecast dates or prediction bounds")
        return frame
    except Exception as exc:
        # Unsupported keys were rejected against the catalog. Remaining errors indicate a bad release.
        log.exception("Inference failed for a published planning key")
        raise HTTPException(503, "Forecast model unavailable. Check the model package.") from exc


@lru_cache(maxsize=1)
def ready_version():
    manifest, catalog, _, _ = load_release()
    first = catalog.iloc[0]
    infer(int(first.store), first.category, first.origin)
    return manifest["version"]


@app.get("/api/health")
def health():
    """Readiness includes one live prediction on startup."""
    return {
        "status": "ready",
        "version": ready_version(),
        "profile": load_release()[0].get("profile", "research"),
    }


@app.get("/api/catalog")
def catalog():
    """Supported store, product group and close-of-day combinations."""
    return load_release()[1].to_dict("records")


class WeeklyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    model_version: str
    selected: ForecastInput
    budget: BudgetInput | None = None


@app.post("/api/orders/weekly")
def weekly_orders(request: WeeklyRequest):
    """Export a single review date. Manual inventory overrides belong to the selected series."""
    selected = request.selected
    manifest, catalog, _, _ = load_release()
    if request.model_version != manifest["version"]:
        raise HTTPException(409, "The model version changed. Reload the planner.")
    scope = catalog[catalog.origin.eq(selected.origin)]
    if not (scope.store.eq(selected.store) & scope.category.eq(selected.category)).any():
        raise HTTPException(404, "Unsupported planning key.")
    rules = {}
    if request.budget is not None:
        result = budget_plan(request.budget)
        if result["status"] == "infeasible":
            raise HTTPException(422, "No feasible budget plan.")
        rules = {(r["store"], r["category"]): r for r in result["rules"]}
        if set(rules) != set(zip(scope.store, scope.category)):
            raise HTTPException(503, "Incomplete budget plan.")
    output = []
    for row in scope.itertuples():
        key = (row.store, row.category)
        if key == (selected.store, selected.category):
            item = selected
        else:
            policy = "optimized" if selected.policy == "optimized" else "standard"
            item = ForecastInput(
                store=row.store, category=row.category, origin=row.origin, policy=policy
            )
        if rules:
            rule = rules[key]
            item = item.model_copy(
                update={"policy": "custom", "lead": rule["lead"], "multiplier": rule["multiplier"]}
            )
        response = planning(item)
        lead = response["lead_time_days"]
        output.append(
            {
                "model_version": response["model_version"],
                "review_date": row.origin,
                "next_review": row.origin + timedelta(days=7),
                "store": row.store,
                "category": row.category,
                "policy": "budget" if rules else item.policy,
                "multiplier": response["plans"][item.policy]["multiplier"],
                "lead_days": lead,
                "arrival": row.origin + timedelta(days=lead + 1),
                "stock": response["stock"],
                "inbound": response["inbound"],
                "reserved": item.committed,
                "pack": item.pack,
                "capacity": item.capacity,
                **response["order"],
            }
        )
    return output


@app.post("/api/forecast")
def planning(request: ForecastInput):
    """Estimate demand for 1 to 14 days and size a weekly order using lead time plus 7 days."""
    manifest, catalog, histories, buffers = load_release()
    valid = (
        catalog.store.eq(request.store)
        & catalog.category.eq(request.category)
        & catalog.origin.eq(request.origin)
    )
    if not valid.any():
        raise HTTPException(404, "Unavailable store, category or planning date. Check /api/catalog.")
    estimates = infer(request.store, request.category, request.origin)
    cutoff = pd.Timestamp(request.origin)
    past = histories.loc[
        histories.store.eq(request.store)
        & histories.category.eq(request.category)
        & histories.date.le(cutoff)
    ]
    if past.empty or past.date.iloc[-1] != cutoff:
        raise HTTPException(503, "Inventory is missing for this planning date.")
    last = past.iloc[-1]
    lead = int(last.lead_time_days)
    stock = int(last.closing_stock) if request.stock is None else request.stock
    receipts = past.date + pd.to_timedelta(past.lead_time_days, unit="D")
    pending = past.order_units.loc[
        (receipts > cutoff) & (receipts <= cutoff + pd.Timedelta(days=lead + 7))
    ]
    inbound = int(pending.sum()) if request.inbound is None else request.inbound

    def calculate(delay, multiplier):
        buffer = float(buffers.get((request.category, delay + 7), float("nan")))
        if not math.isfinite(buffer) or buffer < 0:
            raise HTTPException(503, "Safety stock is missing for this product group and lead time.")
        order = reorder(
            estimates.prediction.tolist(),
            delay,
            stock,
            inbound,
            buffer * multiplier,
            int(last.shelf_life_days),
            committed=request.committed,
            pack=request.pack,
            capacity=request.capacity,
        )
        return {"lead": delay, "multiplier": multiplier, "order": order}

    plans = {"standard": calculate(lead, 1)}
    if cutoff >= pd.Timestamp(CONFIG["policy_end"]):
        rule = store_choices(OUT).get((request.store, request.category))
        if rule and rule.model == manifest["champion"] and rule.regular_lead == lead:
            plans["optimized"] = calculate(int(rule.lead), float(rule.multiplier))
    if request.policy == "custom":
        multiplier = 1 if request.multiplier is None else request.multiplier
        plans["custom"] = calculate(request.lead or lead, multiplier)
    if request.policy not in plans:
        raise HTTPException(404, "No locked store policy is available for this issue date.")
    selected = plans[request.policy]
    order = selected["order"]
    daily = estimates.head(request.days)[["date", "horizon", "prediction", "lower", "upper"]].copy()
    history = past.tail(56)[
        ["date", "demand_units", "sales_units", "lost_units", "target_observed"]
    ].copy()
    for table in (daily, history):
        table["date"] = table.date.dt.strftime("%Y-%m-%d")
    return {
        "store": request.store,
        "category": request.category,
        "origin": request.origin,
        "model": manifest["champion"],
        "model_version": manifest["version"],
        "stock": stock,
        "inbound": inbound,
        "lead_time_days": selected["lead"],
        "policy": request.policy,
        "plans": plans,
        "delta_quantity": order["quantity"] - plans["standard"]["order"]["quantity"],
        "order": order,
        "history": history.to_dict("records"),
        "forecast": daily.round(4).to_dict("records"),
    }
