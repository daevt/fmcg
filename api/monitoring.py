"""As-of monitoring views over an immutable issue ledger."""

import json
from datetime import date
from functools import lru_cache
from typing import Literal

from fastapi import APIRouter, HTTPException, Query

from fmcg.monitoring import evaluate, sources
from fmcg.paths import OUT

router = APIRouter(tags=["Forecast monitoring"])


@lru_cache(maxsize=1)
def load(folder, actuals_stamp):
    issued, actuals, reference = sources(folder)
    if set(issued.model_version) != {folder.name}:
        raise ValueError("Monitoring release mismatch")
    return issued, actuals, reference


@router.get("/api/monitoring")
def monitoring(
    store: int = Query(gt=0),
    category: str = Query(min_length=1),
    horizon: int = Query(default=7, ge=1, le=14),
    mode: Literal["normal", "shock"] = "normal",
    as_of: date | None = None,
):
    """Inspect one series for the latest release or a historical cutoff."""
    try:
        manifest = json.loads((OUT / "model_manifest.json").read_text(encoding="utf-8"))
        folder = OUT / "monitoring" / manifest["version"]
        stamp = (folder / "actuals.parquet").stat().st_mtime_ns
        issued, actuals, reference = load(folder, stamp)
        series = issued.loc[
            issued.store.eq(store) & issued.category.eq(category) & issued.horizon.eq(horizon)
        ]
        if series.empty:
            raise HTTPException(404, "Unsupported monitoring series")
        labels = actuals.loc[actuals.store.eq(store) & actuals.category.eq(category)]
        cutoff = as_of or issued.date.max().date()
        data = evaluate(
            series, labels, reference, cutoff, mode == "shock", first_target=issued.date.min()
        )
    except (OSError, ValueError, KeyError) as exc:
        raise HTTPException(503, "Monitoring data unavailable. Check the monitoring release.") from exc
    for field in ("date", "origin", "available_at"):
        data[field] = data[field].dt.strftime("%Y-%m-%d")
    return {
        "model_version": manifest["version"],
        "as_of": cutoff,
        "mode": mode,
        "episodes": int(data.episode.sum()),
        "daily": json.loads(data.to_json(orient="records")),
    }
