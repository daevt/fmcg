"""Monitoring chart client. The API owns release timing and alert calculations."""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard.display import (
    COPPER,
    NAVY,
    SLATE,
    TEAL,
    get,
    insight,
    line,
    metrics,
    plot,
    series_picker,
    title,
)


def monitor():
    catalog = pd.DataFrame(get("catalog"))
    with st.container(border=True):
        a, b = st.columns(2)
        with a:
            store, category, days = series_picker(catalog, prefix="monitor")
        with b:
            c, d = st.columns(2)
            horizon = c.selectbox(
                "Forecast horizon", range(1, 15), index=6, format_func=lambda h: f"{h} d"
            )
            mode = d.selectbox(
                "Replay",
                ["normal", "shock"],
                format_func={"normal": "Recorded", "shock": "Demand shock"}.get,
            )
        until = st.date_input(
            "Actuals available through",
            min_value=(pd.Timestamp(days[-1]) + pd.Timedelta(days=1)).date(),
            max_value=(pd.Timestamp(days[0]) + pd.Timedelta(days=14)).date(),
            value=(pd.Timestamp(days[0]) + pd.Timedelta(days=14)).date(),
        )
    report = get(
        "monitoring", store=store, category=category, horizon=horizon, mode=mode, as_of=until.isoformat()
    )
    data = pd.DataFrame(report["daily"])
    if data.empty:
        st.info("No actuals have arrived for this horizon. Select a later cutoff.")
        return
    last = data.iloc[-1]
    if mode == "shock":
        st.caption(
            "Stress test adds 1,000 demand units on open days after the first week. "
            "The stock ledger and forecasts stay unchanged."
        )
    metrics(
        [
            (
                "Rolling MAE",
                f"{last.rolling_mae:,.1f}" if pd.notna(last.rolling_mae) else "—",
                None,
                "off",
            ),
            (
                "Rolling MAPE",
                f"{last.rolling_mape:.1f}%" if pd.notna(last.rolling_mape) else "—",
                None,
                "off",
            ),
            (
                "Rolling bias",
                f"{last.rolling_bias:+,.1f}" if pd.notna(last.rolling_bias) else "—",
                None,
                "off",
            ),
            ("Flagged days", f"{data.alert.sum()} of {len(data)}", None, "off"),
        ]
    )
    if last.alert:
        insight(
            "Review required",
            "Check late arrivals, promotion changes and stockouts before retraining. "
            "Positive bias means the model has underestimated demand.",
        )
    elif pd.isna(last.rolling_mae):
        insight(
            "Collecting data",
            "Seven matched observations in the last 14 days are required to assess performance.",
        )
    else:
        insight(
            "No active alert",
            "The latest date did not meet the two-day trigger. "
            "Review persistent bias even when average error is below the threshold.",
        )
    with st.container(border=True):
        title(
            "Demand against forecasts",
            "Daily scenario units. Sales can fall below modeled demand due to stockouts.",
        )
        fig = go.Figure()
        line(fig, data.date, data.demand_units, "Demand", NAVY)
        line(fig, data.date, data.prediction, "Forecast", TEAL)
        line(fig, data.date, data.sales_units, "Sales", SLATE, dash="dot")
        plot(fig, yaxis="Units per day", height=290)
    with st.container(border=True):
        title(
            "Sustained error",
            "Review when 14-day MAE exceeds the higher of 10 units and 125% of "
            "calibration MAE on two consecutive days.",
        )
        fig = go.Figure()
        line(fig, data.date, data.rolling_mae, "Rolling MAE", TEAL)
        line(fig, data.date, data.threshold, "Review threshold", SLATE, dash="dash")
        alerts = data.loc[data.alert]
        fig.add_scatter(
            x=alerts.date,
            y=alerts.rolling_mae,
            name="Alert",
            mode="markers",
            marker={"color": COPPER, "size": 8},
        )
        plot(fig, yaxis="Units", height=270)
        with st.expander("Matched forecasts and denominators"):
            st.dataframe(
                data[
                    [
                        "date",
                        "origin",
                        "observations",
                        "mape_observations",
                        "rolling_mae",
                        "rolling_rmse",
                        "rolling_mape",
                        "rolling_bias",
                        "rolling_coverage",
                        "sales_mae",
                        "alert",
                    ]
                ].round(2),
                width="stretch",
                hide_index=True,
            )
