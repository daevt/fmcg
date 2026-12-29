"""REST API.   Start: uvicorn fmcg.part6_deployment.api:app   Docs: /docs"""

from datetime import date
from functools import lru_cache
from typing import Literal

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

from .service import PlanningService

app = FastAPI(title="Shelfwise API", version="1.0",
              description="14-day demand forecasts and weekly order quantities by store and category.")
Category = Literal["fresh", "packaged"]


@lru_cache(maxsize=1)
def service() -> PlanningService:
    return PlanningService()


def guarded(call, *args, **kwargs):
    """Translate planning errors into clear HTTP answers."""
    try:
        return call(*args, **kwargs)
    except KeyError as error:
        raise HTTPException(404, str(error.args[0])) from error
    except ValueError as error:
        raise HTTPException(422, str(error)) from error


class ReorderRequest(BaseModel):
    store: int
    category: Category
    on_hand: int = Field(ge=0, description="Units on the shelf at the close of the order day")
    on_order: int = Field(0, ge=0, description="Units ordered earlier and not yet delivered")
    quantile: float | None = Field(None, description="Safety quantile; empty = released policy")
    origin: date | None = Field(None, description="Order date (a Friday); empty = latest")


@app.get("/health")
def health():
    """Is the service up, and which model does it serve?"""
    return {"status": "ok", **service().card}


@app.get("/series")
def series():
    """Stores and categories that can be planned."""
    return service().info.reset_index().fillna("").to_dict("records")


@app.get("/forecast")
def forecast(store: int, category: Category, days: int = Query(14, ge=1, le=14), origin: date | None = None):
    """Demand forecast for the next N days with a 90% interval."""
    table = guarded(service().forecast, store, category, days, origin)
    table["date"] = table.date.dt.strftime("%Y-%m-%d")
    return {"store": store, "category": category, "days": days,
            "forecast": table.round(1).to_dict("records")}


@app.post("/reorder")
def reorder(request: ReorderRequest):
    """Suggested order quantity and how it was calculated."""
    return guarded(service().reorder, **request.model_dump())
