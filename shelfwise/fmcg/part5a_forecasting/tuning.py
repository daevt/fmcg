"""Choose LightGBM hyperparameters on the tuning window only."""

from itertools import product

import pandas as pd

from ..common.metrics import score
from ..part4_features.splits import window_origins
from .backtest import issue_forecast
from .regression_models import LightGBM

GRID = {"num_leaves": [15, 31, 63], "min_child_samples": [20, 60], "learning_rate": [0.03, 0.06]}


def tune_lightgbm(data) -> tuple[dict, pd.DataFrame]:
    """Fit each setting once at the start of the window, score all its Fridays."""
    origins = window_origins("tuning")
    results = []
    for values in product(*GRID.values()):
        params = dict(zip(GRID, values))
        model = LightGBM(params).fit(data, origins[0])
        rows = pd.concat([issue_forecast(model, data, origin) for origin in origins])
        rows = rows[(rows.open == 1) & (rows.demand_source == "observed")]
        results.append({**params, **score(rows.demand, rows.forecast)})
    table = pd.DataFrame(results).sort_values("WAPE").reset_index(drop=True)
    best = table.loc[0, list(GRID)].to_dict()
    for name in ("num_leaves", "min_child_samples"):
        best[name] = int(best[name])
    return best, table
