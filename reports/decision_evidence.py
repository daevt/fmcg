"""Shared holdout, constrained investment and delivery evidence for the PDF and slides."""

import json

import pandas as pd

from fmcg.budget import optimize
from fmcg.finance import Terms
from fmcg.paths import OUT
from fmcg.performance import comparison_points
from fmcg.selection import score
from fmcg.shortages import delivery_comparison, shortage_breakdown


def decisions():
    model = json.loads((OUT / "model_manifest.json").read_text(encoding="utf-8"))
    if model.get("profile") != "research":
        raise ValueError("Report evidence requires the local research run")
    points = comparison_points(OUT, model["version"])
    metrics = score(points, ["model"]).sort_values("mae")
    grid = pd.read_csv(OUT / "store_grid.csv")
    budget = optimize(grid, model["champion"], Terms(), 10000, 20, 0.95, 1)
    timing = shortage_breakdown(OUT)
    matched = delivery_comparison(pd.read_csv(OUT / "store_evaluation.csv"), grid)
    fast = matched[matched.scenario.eq("express")]
    return {
        "scores": metrics.to_dict("records"),
        "plan": budget["test"],
        "expected": budget["expected_net"],
        "selection_service": budget["selection"]["service"],
        "before": int(timing.before_delivery.sum()),
        "original_expired": int(matched.expired.sum()),
        "unfilled": int(timing.lost.sum()),
        "express_lost": int(fast.lost.sum()),
        "regular_lost": int(fast.lost_regular.sum()),
        "express_savings": float(fast.cost_regular.sum() - fast.cost.sum()),
        "expiry_saved": int(fast.expired_regular.sum() - fast.expired.sum()),
    }
