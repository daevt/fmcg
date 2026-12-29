"""Part 5a entry point: tune -> backtest -> choose -> test -> save the champion.

    forecasts.parquet         every weekly forecast of every model
    model_selection.csv       leaderboard on the selection window (decides the champion)
    model_test.csv            the same models on the untouched test window
    champion.joblib           model refitted at the start of the test window
"""

import json

import joblib
import pandas as pd

from ..common.metrics import score, score_by
from ..common.settings import DATES, MODELS, PROCESSED, SERIES, TABLES
from ..part4_features.build_features import build_features
from ..part4_features.splits import forecast_origins, training_origins, window_origins
from .backtest import issue_forecast, walk_forward
from .baseline_models import MovingAverage, SeasonalNaive
from .charts import plot_error_by_horizon, plot_forecast_example, plot_model_comparison
from .classical_models import HoltWinters, Sarimax
from .data import ForecastData
from .evaluation import leaderboard, paired_test, scored_rows
from .regression_models import LightGBM, LinearRegression
from .tuning import tune_lightgbm
from .uncertainty import add_intervals, interval_quality


def load_data() -> ForecastData:
    return ForecastData(pd.read_parquet(PROCESSED / "panel_clean.parquet"),
                        pd.read_parquet(PROCESSED / "features.parquet"))


def cleaning_ablation(data, truth, params) -> pd.DataFrame:
    """Does demand recovery help? Train the same model on raw sales and on clean demand."""
    calendar = pd.read_parquet(PROCESSED / "calendar.parquet")
    info = pd.read_csv(PROCESSED / "series_info.csv")
    origins = window_origins("selection")
    raw_sales = data.panel.assign(demand=data.panel.units_sold.fillna(0))
    raw_features = build_features(raw_sales, calendar, info, training_origins().union(origins))
    results = []
    for label, source in {"Raw sales": ForecastData(raw_sales, raw_features), "Recovered demand": data}.items():
        model = LightGBM(params).fit(source, origins[0])
        rows = pd.concat([issue_forecast(model, source, origin) for origin in origins])
        rows = scored_rows(rows, truth, "selection")
        results.append({"trained_on": label, **score(rows.actual, rows.forecast)})
    return pd.DataFrame(results)


def run():
    data = load_data()
    truth = pd.read_parquet(PROCESSED / "ground_truth.parquet")

    best_params, tuning = tune_lightgbm(data)
    tuning.to_csv(TABLES / "tuning.csv", index=False)
    print(f"  LightGBM settings chosen: {best_params}")

    models = [MovingAverage(), SeasonalNaive(), HoltWinters(), Sarimax(), LinearRegression(),
              LightGBM(best_params)]
    # The first origins of the tuning window are only needed to calibrate later intervals.
    forecasts = pd.concat([walk_forward(model, data, forecast_origins()) for model in models])
    forecasts.to_parquet(PROCESSED / "forecasts.parquet", index=False)

    # The selection window decides. The test window only confirms.
    selection = leaderboard(scored_rows(forecasts, truth, "selection"))
    champion, runner_up = selection.model[0], selection.model[1]
    test_rows = scored_rows(forecasts, truth, "test")
    selection.to_csv(TABLES / "model_selection.csv", index=False)
    confirmation = leaderboard(test_rows)
    confirmation.to_csv(TABLES / "model_test.csv", index=False)
    plot_model_comparison(selection, confirmation)
    pd.DataFrame([paired_test(test_rows, champion, rival) for rival in selection.model[1:]]).to_csv(
        TABLES / "model_significance.csv", index=False)
    print(selection[["model", "MAE", "MAPE", "WAPE"]].round(2).to_string(index=False))

    best = test_rows[test_rows.model == champion]
    for name in ("horizon", "category", "store", "promo"):
        score_by(best, name).to_csv(TABLES / f"test_by_{name}.csv", index=False)
    cleaning_ablation(data, truth, best_params).to_csv(TABLES / "cleaning_ablation.csv", index=False)

    issued = add_intervals(forecasts[forecasts.model == champion])
    issued.to_parquet(PROCESSED / "champion_forecasts.parquet", index=False)
    banded = scored_rows(issued, truth, "test")
    interval_quality(banded, ["category", "horizon_week"]).to_csv(TABLES / "interval_quality.csv", index=False)
    largest = banded.groupby(SERIES).actual.sum().idxmax()
    plot_forecast_example(banded, *largest)
    plot_error_by_horizon(test_rows, selection.model[:4])

    final = {model.name: model for model in models}[champion].fit(data, DATES["test_start"])
    joblib.dump(final, MODELS / "champion.joblib")
    if hasattr(final, "importance"):
        pd.Series(final.importance(), name="gain_share").rename_axis("feature").sort_values(
            ascending=False).to_csv(TABLES / "feature_importance.csv")
    (MODELS / "model_card.json").write_text(json.dumps({
        "champion": champion, "runner_up": runner_up, "parameters": best_params,
        "trained_until": str(DATES["test_start"].date()),
        "selection_WAPE": round(float(selection.WAPE[0]), 2),
    }, indent=2))


if __name__ == "__main__":
    run()
