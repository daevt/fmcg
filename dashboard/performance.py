"""Out-of-sample accuracy and development diagnostics."""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from dashboard.display import CATEGORIES, COPPER, NAVY, SLATE, TEAL, get, line, metrics, plot, title

NAMES = {"lightgbm": "LightGBM", "ets": "Holt-Winters", "seasonal_naive": "Seasonal Naive"}
COLORS = {"lightgbm": TEAL, "ets": COPPER, "seasonal_naive": SLATE}


def performance():
    catalog = pd.DataFrame(get("catalog"))
    with st.container(border=True):
        a, b, c = st.columns(3)
        store = a.selectbox(
            "Store",
            [None, *sorted(map(int, catalog.store.unique()))],
            format_func=lambda value: f"Store {value}" if value else "All stores",
            key="accuracy_store",
        )
        category = b.selectbox(
            "Product group",
            [None, *CATEGORIES],
            format_func=lambda value: CATEGORIES.get(value, "All groups"),
            key="accuracy_category",
        )
        horizon = c.selectbox(
            "Forecast horizon",
            [None, *range(1, 15)],
            format_func=lambda value: f"{value} d" if value else "All horizons",
            key="accuracy_horizon",
        )
    data = get("analysis/performance", store=store, category=category, horizon=horizon)
    scores = pd.DataFrame(data["scores"])
    best = scores.iloc[0]
    metrics(
        [
            ("Lowest MAE", NAMES[best.model], None, "off"),
            ("MAE · units", f"{best.mae:,.2f}", None, "off"),
            ("RMSE · units", f"{best.rmse:,.2f}", None, "off"),
            ("MAPE", f"{best.mape:.2f}%" if pd.notna(best.mape) else "N/A", None, "off"),
        ]
    )
    scores["model"] = scores.model.map(NAMES)
    st.dataframe(
        scores[["model", "n", "mae", "rmse", "mape", "mape_n", "bias"]]
        .rename(
            columns={
                "model": "Model",
                "n": "Forecasts",
                "mae": "MAE",
                "rmse": "RMSE",
                "mape": "MAPE (%)",
                "mape_n": "Positive targets",
                "bias": "Bias",
            }
        )
        .round(2),
        hide_index=True,
        width="stretch",
    )
    st.caption("MAPE uses positive demand only. Positive bias means the forecast fell short.")
    daily = pd.DataFrame(data["daily"])
    with st.container(border=True):
        title(
            "Actual demand and forecasts",
            "Daily totals across the selection. Multiple forecasts of the same store, group and date are averaged first.",
        )
        fig = go.Figure()
        truth = daily[daily.model.eq("lightgbm")]
        line(fig, truth.date, truth.actual, "Actual", NAVY)
        for name, block in daily.groupby("model"):
            line(
                fig,
                block.date,
                block.prediction,
                NAMES[name],
                COLORS[name],
                dash="dot" if name != "lightgbm" else "solid",
            )
        plot(fig, yaxis="Units per day", height=350)
    a, b = st.columns(2)
    with a.container(border=True):
        title("Error by horizon", "Choose a metric to compare forecast lead times.")
        metric = st.radio(
            "Error metric", ["MAE", "RMSE", "MAPE"], horizontal=True, label_visibility="collapsed"
        )
        fig = go.Figure()
        for name, block in pd.DataFrame(data["horizons"]).groupby("model"):
            line(fig, block.horizon, block[metric.lower()], NAMES[name], COLORS[name], dots=True)
        fig.update_xaxes(title="Days ahead", dtick=1)
        plot(fig, height=300, yaxis="Percent" if metric == "MAPE" else "Units")
    with b.container(border=True):
        title("Forecast error distribution", "Actual minus predicted units across individual forecasts.")
        bins = pd.DataFrame(data["histogram"])
        fig = go.Figure()
        for name, label in NAMES.items():
            fig.add_bar(
                x=(bins.left + bins.right) / 2,
                y=bins[name],
                name=label,
                marker_color=COLORS[name],
                opacity=0.67,
            )
        fig.update_layout(barmode="overlay", bargap=0.03)
        fig.add_vline(x=0, line_color=NAVY, line_dash="dot")
        fig.update_xaxes(title="Error in units")
        plot(fig, height=342, yaxis="Forecasts")
    with st.container(border=True):
        features = pd.DataFrame(data["importance"]).head(10).iloc[::-1]
        title(
            "LightGBM feature importance",
            f"Global sample of {int(features.n.iloc[0]):,} open-day forecasts across all stores. Bars show the increase in MAE after shuffling each input.",
        )
        fig = go.Figure(
            go.Bar(
                y=features.feature,
                x=features.mae_increase,
                orientation="h",
                error_x={"type": "data", "array": features.sd},
                marker_color=TEAL,
            )
        )
        fig.update_xaxes(title="Additional MAE in units")
        plot(fig, height=380, hover="closest")


def seasonality(store, category):
    data = get("analysis/seasonality", store=store, category=category)
    rows = pd.DataFrame(data["components"])
    if rows.empty:
        st.info("Weekly decomposition needs 60 consecutive days with complete observations.")
    else:
        with st.container(border=True):
            title(
                "Weekly demand decomposition",
                f"Robust STL on the longest complete development period, {rows.date.iloc[0]} to {rows.date.iloc[-1]}.",
            )
            fig = make_subplots(rows=4, cols=1, shared_xaxes=True, vertical_spacing=0.06)
            for i, (field, color) in enumerate(
                zip(["observed", "trend", "seasonal", "residual"], [NAVY, TEAL, COPPER, SLATE]), start=1
            ):
                fig.add_scatter(
                    x=rows.date,
                    y=rows[field],
                    mode="lines",
                    line={"color": color, "width": 1.5},
                    name=field.title(),
                    row=i,
                    col=1,
                )
                fig.update_yaxes(title_text=field.title(), row=i, col=1)
            fig.update_layout(showlegend=False)
            plot(fig, height=560)
        if data["acf"]:
            with st.container(border=True):
                title(
                    "Demand autocorrelation",
                    "Recurring peaks at 7, 14, 21 or 28 days indicate a weekly pattern.",
                )
                lags = list(range(1, len(data["acf"]) + 1))
                fig = go.Figure(
                    go.Bar(
                        x=lags, y=data["acf"], marker_color=[TEAL if d % 7 == 0 else SLATE for d in lags]
                    )
                )
                fig.update_xaxes(title="Lag in days", dtick=1)
                plot(fig, height=240, yaxis="Correlation")
    audit = data["quality"]
    title(
        "Data cleaning · all stores",
        "Full release audit before and after cleaning, across both product groups.",
    )
    metrics(
        [
            ("Original rows", f"{audit['rows_before']:,}", None, "off"),
            ("Cleaned rows", f"{audit['rows_after']:,}", None, "off"),
            ("Duplicates removed", f"{audit['exact_duplicates_removed']:,}", None, "off"),
            ("Missing days filled", f"{audit['missing_days_filled']:,}", None, "off"),
        ]
    )
    st.caption(
        f"{sum(audit['labels_normalized'].values()):,} labels normalized · "
        f"{audit['closed_nonzero_corrected']:,} closed-day corrections · "
        f"{audit['unobserved_targets']:,} unobserved targets excluded from accuracy · "
        f"{audit['zero_sales_with_demand']:,} zero-sales days with unmet demand."
    )
