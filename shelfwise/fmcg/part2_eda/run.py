"""Part 2 entry point: tables and figures for the four EDA questions.

Only data before the selection window are used. Looking at later periods while exploring
would leak information into the modelling decisions.
"""

import pandas as pd

from ..common.settings import DATES, PROCESSED, TABLES
from .analysis import abc_xyz, autocorrelation, decompose, outliers, promotion_effect, seasonal_strength
from .charts import plot_abc_xyz, plot_autocorrelation, plot_decomposition, plot_outliers, plot_promotion


def run():
    panel = pd.read_parquet(PROCESSED / "panel_clean.parquet")
    calendar = pd.read_parquet(PROCESSED / "calendar.parquet")
    info = pd.read_csv(PROCESSED / "series_info.csv")
    panel = panel[panel.date <= DATES["selection_start"]]
    calendar = calendar[calendar.date <= DATES["selection_start"]]

    correlation = autocorrelation(panel)
    parts = decompose(panel, "packaged")
    uplift, tests = promotion_effect(panel)
    flagged, events = outliers(panel, calendar)
    classes = abc_xyz(panel, info)

    correlation.to_csv(TABLES / "autocorrelation.csv", index=False)
    pd.Series(seasonal_strength(parts), name="strength").to_csv(TABLES / "seasonal_strength.csv")
    tests.to_csv(TABLES / "promotion_test.csv", index=False)
    events.to_csv(TABLES / "outlier_events.csv", index=False)
    classes.to_csv(TABLES / "abc_xyz.csv", index=False)
    panel[panel.open == 1].groupby("category").demand.describe().to_csv(TABLES / "demand_summary.csv")

    plot_autocorrelation(correlation)
    plot_decomposition(parts)
    plot_promotion(uplift)
    plot_outliers(flagged)
    plot_abc_xyz(classes)
    print(f"  ACF lag 7 = {correlation.acf[7]:.2f}, lag 14 = {correlation.acf[14]:.2f}; "
          f"{len(flagged)} unusual days, "
          f"{1 - events.loc[events.event == 'Unexplained', 'share'].sum():.0%} linked to an event")


if __name__ == "__main__":
    run()
