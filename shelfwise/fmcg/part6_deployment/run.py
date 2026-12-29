"""Part 6 entry point: collect everything the running application needs in bundle/.

The API and the dashboard read only this folder, so the deployed service needs neither
the Kaggle files nor the training pipeline.
"""

import json
import shutil

import joblib
import pandas as pd

from ..common.settings import CONFIG, DATES, KEY, MODELS, PROCESSED, ROOT, SERIES, TABLES
from ..part4_features.splits import window_origins
from ..part5a_forecasting.uncertainty import GROUP, matured_errors
from ..part5b_replenishment.safety_stock import cumulative_errors, safety_factors
from .service import BUNDLE

HISTORY_DAYS = 120
TABLES_SHOWN = ["model_selection", "model_test", "policy_test", "policy_savings"]


def interval_table(issued, origins, coverage) -> pd.DataFrame:
    """Relative error quantiles per origin, ready to be applied at request time."""
    tail = (1 - coverage) / 2
    parts = []
    for origin in origins:
        errors = matured_errors(issued, origin).groupby(GROUP).relative_error
        bands = errors.quantile([tail, 1 - tail]).unstack()
        bands.columns = ["q_low", "q_high"]
        parts.append(bands.reset_index().assign(origin=origin))
    return pd.concat(parts, ignore_index=True)


def run():
    shutil.rmtree(BUNDLE, ignore_errors=True)
    BUNDLE.mkdir()
    origins = window_origins("test")
    issued = pd.read_parquet(PROCESSED / "champion_forecasts.parquet")
    features = pd.read_parquet(PROCESSED / "features.parquet")
    panel = pd.read_parquet(PROCESSED / "panel_clean.parquet")

    joblib.dump(joblib.load(MODELS / "champion.joblib"), BUNDLE / "champion.joblib", compress=3)
    inputs = features[features.origin.isin(origins)].drop(columns=["demand", "demand_source"])
    inputs.to_parquet(BUNDLE / "inputs.parquet", index=False)
    recent = panel[panel.date > DATES["test_start"] - pd.Timedelta(days=HISTORY_DAYS)]
    recent[[*KEY, "open", "promo", "demand", "closing_stock", "on_order"]].to_parquet(
        BUNDLE / "history.parquet", index=False)
    interval_table(issued, origins, CONFIG["interval_coverage"]).to_csv(BUNDLE / "intervals.csv", index=False)
    safety_factors(cumulative_errors(issued), origins).to_csv(BUNDLE / "safety_factors.csv", index=False)
    pd.read_csv(PROCESSED / "series_info.csv").to_csv(BUNDLE / "series_info.csv", index=False)

    card = json.loads((MODELS / "model_card.json").read_text())
    card["policy"] = json.loads((MODELS / "policy.json").read_text())
    (BUNDLE / "model_card.json").write_text(json.dumps(card, indent=2))
    for name in TABLES_SHOWN:
        shutil.copy(TABLES / f"{name}.csv", BUNDLE / f"{name}.csv")
    size = sum(f.stat().st_size for f in BUNDLE.iterdir()) / 1e6
    print(f"  {BUNDLE.relative_to(ROOT)}/ ready: {recent.groupby(SERIES).ngroups} series, {size:.1f} MB")


if __name__ == "__main__":
    run()
