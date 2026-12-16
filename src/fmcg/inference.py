"""Point forecasts and daily prediction bands from the frozen release bundle."""

from __future__ import annotations

import json
from functools import lru_cache

import joblib
import numpy as np
import pandas as pd

from .paths import OUT

BAND_KEYS = ["model", "category", "horizon"]


def with_bands(points, bands):
    """Clip the lower end to nonnegative demand and close the interval on closed days."""
    data = points.merge(bands, on=BAND_KEYS, how="left", validate="many_to_one")
    if data[["p05", "p95"]].isna().any().any():
        raise ValueError("Calibration does not cover all forecast cells")
    # Old releases use signed errors in units. The second method stores relative
    # errors and transforms them back at request time, with a one-unit floor.
    scale = 1.0
    if "method" in bands:
        if not data.method.isin(["original", "conformal"]).all():
            raise ValueError("Unknown prediction interval method")
        scale = np.where(data.method.eq("conformal"), data.prediction.clip(lower=1), 1.0)
    lower = np.maximum(0, data.prediction + np.minimum(data.p05, 0) * scale)
    upper = data.prediction + np.maximum(data.p95, 0) * scale
    data["lower"] = np.where(data.open.eq(1), lower, 0.0)
    data["upper"] = np.where(data.open.eq(1), upper, 0.0)
    return data.drop(columns=[c for c in bands.columns if c not in BAND_KEYS])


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
    if name == "lightgbm":
        encoder, model = pack["fitted"]
        path = model.predict(encoder.transform(block), num_threads=2)
    else:
        from .selection import baseline_values

        history = pack["past"]
        history = history[
            (history.store == store) & (history.category == category) & (history.date <= key[2])
        ]
        path = baseline_values(history, block, [name])[name]
    prediction = np.where(block.open.eq(1), np.maximum(np.asarray(path), 0.0), 0.0)
    points = block.assign(prediction=prediction, model=name)
    return with_bands(points, pack["bands"])[["date", "horizon", "prediction", "lower", "upper"]]
