"""Part 7 entry point: replay three scenarios, raise alerts, test the retraining rule.

    monitoring_signals.csv   daily metrics, status and action per scenario
    monitoring_summary.csv   first alert and worst values per scenario
    retraining.csv           champion against challenger after the demand shift
"""

import joblib
import pandas as pd

from ..common.settings import CONFIG, MODELS, PROCESSED, TABLES
from ..part4_features.splits import window_origins
from ..part6_deployment.service import BUNDLE
from .alerts import add_alerts
from .charts import plot_psi_example, plot_scenarios
from .drift_metrics import daily_signals, psi_table
from .retraining import compare_challenger
from .scenarios import EVENT, SCENARIOS, latest_forecast, replay, with_ratios

FIRST_WINDOW = (EVENT, EVENT + pd.Timedelta(days=CONFIG["monitoring"]["window_days"] - 1))


def summarise(name, signals) -> dict:
    alerts = signals[signals.status.isin(["data", "model"])]
    first = alerts.iloc[0] if len(alerts) else None
    return {
        "scenario": name, "days": len(signals), "alert_days": len(alerts),
        "first_alert": first.date if first is not None else None,
        "action": first.action if first is not None else "No action",
        "max_wape_ratio": signals.wape_ratio.max(),
        "worst_bias": signals.bias.loc[signals.bias.abs().idxmax()],
        "min_coverage": signals.coverage.min(), "max_psi_input": signals.psi_input.max(),
        "max_psi_demand": signals.psi_demand.max(),
    }


def run():
    champion = joblib.load(MODELS / "champion.joblib")
    panel = pd.read_parquet(PROCESSED / "panel_clean.parquet")
    calendar = pd.read_parquet(PROCESSED / "calendar.parquet")
    info = pd.read_csv(PROCESSED / "series_info.csv")
    features = pd.read_parquet(PROCESSED / "features.parquet")
    past = pd.read_parquet(PROCESSED / "champion_forecasts.parquet")
    past = past.drop(columns=["lower", "upper", "horizon_week"])

    # Reference = the last period before go-live, on which quality was accepted.
    accepted = past[past.origin.isin(window_origins("policy"))]
    reference = with_ratios(latest_forecast(accepted), features)

    signals, summaries = [], []
    for name in SCENARIOS:
        live, data = replay(name, champion, past, panel, calendar, info)
        daily = add_alerts(daily_signals(live, reference)).assign(scenario=name)
        signals.append(daily)
        summaries.append(summarise(name, daily))
        if name == "demand shift" and summaries[-1]["first_alert"] is not None:
            example = psi_table(reference.demand_ratio, live[live.date.between(*FIRST_WINDOW)].demand_ratio)
            example.to_csv(TABLES / "psi_example.csv", index=False)
            plot_psi_example(example)
            result = compare_challenger(champion, data, calendar, info, summaries[-1]["first_alert"])
            pd.DataFrame([result]).to_csv(TABLES / "retraining.csv", index=False)
            print(f"  Retraining: {result['decision']} (gain {result['gain']:.1%})")
    signals = pd.concat(signals)
    signals.to_csv(TABLES / "monitoring_signals.csv", index=False)
    signals.to_csv(BUNDLE / "monitoring_signals.csv", index=False)      # shown in the dashboard
    plot_scenarios(signals)
    summary = pd.DataFrame(summaries)
    summary.to_csv(TABLES / "monitoring_summary.csv", index=False)
    print(summary[["scenario", "alert_days", "first_alert", "action"]].to_string(index=False))


if __name__ == "__main__":
    run()
