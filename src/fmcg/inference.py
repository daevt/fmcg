"""Point forecasts and daily prediction bands from the frozen release bundle."""

from __future__ import annotations

import json
from functools import lru_cache

import joblib
import numpy as np
import pandas as pd

from .paths import OUT
from .selection import ML, baseline_values, global_values, open_only

BAND_KEYS = ["model", "category", "horizon"]


def with_bands(points, bands):
    """Clip the lower end to nonnegative demand and close the interval on closed days."""
    data = points.merge(bands, on=BAND_KEYS, how="left", validate="many_to_one")
    if data[["p05", "p95"]].isna().any().any():
        raise ValueError("Calibration does not cover all forecast cells")
    lower = np.maximum(0, data.prediction + np.minimum(data.p05, 0))
    upper = data.prediction + np.maximum(data.p95, 0)
    data["lower"] = np.where(data.open.eq(1), lower, 0.0)
    data["upper"] = np.where(data.open.eq(1), upper, 0.0)
    return data.drop(columns=["p05", "p95"])


@lru_cache(maxsize=2)
def _load(folder, modified, input_modified, manifest_modified):
    # Only load the trusted training bundle created by fmcg.evaluation.
    pack = joblib.load(folder / "model.joblib")
    manifest = json.loads((folder.parent / "model_manifest.json").read_text(encoding="utf-8"))
    if any(pack.get(key) != manifest.get(key) or not pack.get(key) for key in ("champion", "version")):
        raise ValueError("Model bundle and manifest describe different releases")
    inputs = pd.read_parquet(folder / "inputs.parquet")
    return pack, inputs.set_index(["store", "category", "origin"], drop=False).sort_index()


def forecast(store: int, category: str, origin: pd.Timestamp) -> pd.DataFrame:
    """Infer all fourteen dates at request time using release-date features."""
    folder = OUT / "best_model"
    model_stamp = (folder / "model.joblib").stat().st_mtime_ns
    input_stamp = (folder / "inputs.parquet").stat().st_mtime_ns
    manifest_stamp = (OUT / "model_manifest.json").stat().st_mtime_ns
    pack, inputs = _load(folder, model_stamp, input_stamp, manifest_stamp)
    key = (int(store), str(category), pd.Timestamp(origin))
    block = inputs.loc[[key]].reset_index(drop=True).sort_values("horizon")
    if block.horizon.tolist() != list(range(1, 15)):
        raise ValueError("Release input is missing horizons")
    name = pack["champion"]
    if name == ML:
        path = global_values(block, pack["fitted"])
    else:
        history = pack["past"]
        history = history[
            (history.store == store) & (history.category == category) & (history.date <= key[2])
        ]
        path = baseline_values(history, block, [name])[name]
    points = block.assign(prediction=open_only(block, path), model=name)
    return with_bands(points, pack["bands"])[["date", "horizon", "prediction", "lower", "upper"]]
