"""Read-only daily replay and the recorded release decision."""

import json
from datetime import date
from functools import lru_cache
from typing import Literal

import pandas as pd
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

from fmcg.actuals import MAX_BYTES, describe, validate
from fmcg.monitoring import evaluate, sources, stability
from fmcg.paths import OUT
from fmcg.replay_inputs import feature_sample

router = APIRouter(tags=["Forecast monitoring"])
DELAY = 2


@lru_cache(maxsize=1)
def load(folder, actuals_stamp):
    issued, actuals, reference = sources(folder)
    if set(issued.model_version) != {folder.name}:
        raise ValueError("Monitoring release mismatch")
    return issued, actuals, reference


@lru_cache(maxsize=1)
def _features(folder, first, last):
    compact = folder / "lag_sample.parquet"
    if compact.is_file():
        return pd.read_parquet(compact)
    if (folder.parents[1] / "features.parquet").is_file():
        return feature_sample(folder.parents[1], first, last)
    return None


def drift(folder, issued, category, cutoff):
    features = _features(folder, issued.origin.min(), issued.origin.max())
    if features is None:
        return None
    group = features[features.category.eq(category)]
    prior = group.loc[group.training, "lag_1"]
    day = min(pd.Timestamp(cutoff), issued.origin.max())
    recent = group.loc[~group.training & group.origin.between(day - pd.Timedelta(days=27), day), "lag_1"]
    if prior.empty or recent.empty:
        return None
    return {
        "feature": "lag_1",
        "through": day.date(),
        "reference_n": len(prior),
        "recent_n": len(recent),
        "psi": float(stability(prior, recent).contribution.sum()),
    }


def status(data, expected):
    if data.empty or data.date.max() < expected:
        return "waiting"
    last = data.iloc[-1]
    if pd.isna(last.rolling_mae):
        return "warming"
    if last.alert:
        return "alert"
    return "watch" if last.above else "stable"


def manifest():
    return json.loads((OUT / "model_manifest.json").read_text(encoding="utf-8"))


@router.get("/api/models/comparison")
def comparison(as_of: date | None = None):
    """View the challenger decision only when its full evaluation period is available."""
    try:
        model = manifest()
        report = json.loads((OUT / "model_comparison.json").read_text(encoding="utf-8"))
        if report["model_version"] != model["version"]:
            raise ValueError("Mismatched champion")
        end = report.get("evaluation_end")
        if as_of and (not end or as_of < pd.Timestamp(end).date()):
            return {
                "model_version": model["version"],
                "status": "insufficient_data",
                "evaluation_end": end,
                "reasons": ["Waiting for the complete evaluation window."],
            }
        return report
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise HTTPException(503, "Model review unavailable for the active version.") from exc


class SalesFile(BaseModel):
    model_config = ConfigDict(extra="forbid")
    model_version: str = Field(min_length=1, max_length=64)
    csv_text: str = Field(min_length=1, max_length=MAX_BYTES)


class ImportRequest(SalesFile):
    previous_csv: str | None = Field(default=None, max_length=MAX_BYTES)


class SalesRequest(SalesFile):
    store: int = Field(gt=0, strict=True)
    category: str = Field(min_length=1)
    horizon: int = Field(default=7, ge=1, le=14, strict=True)
    as_of: date | None = None


def sales_data(request, previous=None):
    try:
        model = manifest()
        if model["version"] != request.model_version:
            raise HTTPException(409, "The model version changed. Reload the template for this release.")
        folder = OUT / "monitoring" / model["version"]
        issued, actuals, reference = load(folder, (folder / "actuals.parquet").stat().st_mtime_ns)
    except (OSError, KeyError, ValueError) as exc:
        raise HTTPException(503, "Monitoring release unavailable.") from exc
    try:
        frame = validate(request.csv_text, issued, previous)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return model, frame, issued, actuals, reference


@router.post("/api/monitoring/import")
def import_sales(request: ImportRequest):
    """Validate an entire batch and return the merged, portable session ledger."""
    model, frame, *_ = sales_data(request, request.previous_csv)
    return {"model_version": model["version"], **describe(frame)}


@router.post("/api/monitoring/actuals")
def actuals_report(request: SalesRequest):
    """Score only uploaded observations against forecasts already issued for this model."""
    model, frame, issued, actuals, reference = sales_data(request)

    def subset(table):
        return table[table.store.eq(request.store) & table.category.eq(request.category)]

    labels = subset(frame).copy()
    series = subset(issued)
    series = series[series.horizon.eq(request.horizon)]
    if labels.empty or series.empty:
        raise HTTPException(404, "No uploaded data or issued series for this selection.")
    cutoff = request.as_of or labels.available_at.max().date()
    sales_only = "demand_units" not in labels
    if sales_only:
        labels["demand_units"] = labels.sales_units
    labels["lost_units"] = labels.demand_units - labels.sales_units
    labels["target_observed"] = True
    calendar = subset(actuals).set_index("date").open
    labels["open"] = labels.date.map(calendar).fillna(1).astype(int)
    data = evaluate(series, labels, reference, cutoff)
    through = min(pd.Timestamp(cutoff), labels.date.max(), series.date.max())
    first = max(labels.date.min(), series.date.min())
    due = series.date.between(first, through)
    condition = status(data, through)
    return {
        "model_version": model["version"],
        "champion": model["champion"],
        "basis": "sales" if sales_only else "demand",
        "as_of": cutoff,
        "status": condition,
        "review": condition == "alert",
        "retraining": "manual_review" if condition == "alert" else "idle",
        "last_matched": data.date.max().date() if len(data) else None,
        "pending": int(due.sum() - len(data)),
        "outside_horizon": int((~labels.date.isin(series.date)).sum()),
        "episodes": int(data.episode.sum()),
        "daily": json.loads(data.to_json(orient="records", date_format="iso", date_unit="s")),
    }


@router.get("/api/monitoring")
def monitoring(
    store: int = Query(gt=0),
    category: str = Query(min_length=1),
    horizon: int = Query(default=7, ge=1, le=14),
    mode: Literal["normal", "shock", "late"] = "normal",
    as_of: date | None = None,
):
    """Evaluate a single series against labels published by the specified calendar date."""
    try:
        model = manifest()
        folder = OUT / "monitoring" / model["version"]
        stamp = (folder / "actuals.parquet").stat().st_mtime_ns
        issued, actuals, reference = load(folder, stamp)
        series = issued.loc[
            issued.store.eq(store) & issued.category.eq(category) & issued.horizon.eq(horizon)
        ]
        if series.empty:
            raise HTTPException(404, "Unsupported monitoring series")
        labels = actuals.loc[actuals.store.eq(store) & actuals.category.eq(category)].copy()
        if mode == "late":
            labels["available_at"] += pd.Timedelta(days=DELAY)
        end = series.date.max() + pd.Timedelta(days=DELAY if mode == "late" else 0)
        cutoff = as_of or max(issued.date.max(), end).date()
        data = evaluate(
            series, labels, reference, cutoff, mode == "shock", first_target=issued.date.min()
        )
        expected = min(pd.Timestamp(cutoff), series.date.max())
        condition = status(data, expected)
        shift = drift(folder, issued, category, cutoff)
        pending = series.date.le(pd.Timestamp(cutoff)).sum() - len(data)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise HTTPException(503, "Monitoring data unavailable. Check the monitoring release.") from exc
    for field in ("date", "origin", "available_at"):
        data[field] = data[field].dt.strftime("%Y-%m-%d")
    return {
        "model_version": model["version"],
        "champion": model["champion"],
        "profile": model.get("profile", "research"),
        "as_of": cutoff,
        "mode": mode,
        "status": condition,
        "review": condition == "alert",
        "retraining": "manual_review" if condition == "alert" else "idle",
        "last_matched": data.date.max() if len(data) else None,
        "pending": int(pending),
        "finished": pd.Timestamp(cutoff) >= end,
        "drift": shift,
        "comparison_available": (OUT / "model_comparison.json").is_file(),
        "episodes": int(data.episode.sum()),
        "daily": json.loads(data.to_json(orient="records")),
    }
