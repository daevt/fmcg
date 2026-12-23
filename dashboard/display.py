"""Shared presentation and service client."""

import os
from html import escape

import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st

NAVY = "#183B57"
TEAL = "#007E72"
COPPER = "#B45427"
SLATE = "#647E94"
PALETTE = [TEAL, NAVY, COPPER, "#607FA7", "#9B526F", "#50745D"]
CATEGORIES = {"long_life": "Long shelf life", "short_life": "Short shelf life"}


def model(value):
    return {
        "lightgbm": "LightGBM",
        "seasonal_naive": "Weekly repetition",
        "ets": "Exponential smoothing",
    }.get(value, value.replace("_", " ").title())


def get(path, *, payload=None, **filters):
    url = os.environ.get("FMCG_API_URL", "http://127.0.0.1:8000/api").rstrip("/") + "/" + path
    try:
        response = (
            requests.post(url, json=payload, timeout=30)
            if payload is not None
            else requests.get(url, params=filters, timeout=30)
        )
        if path == "monitoring" and response.status_code in (404, 503):
            st.info("Monitoring data is unavailable. Run the monitoring step and restart the API.")
            st.stop()
        response.raise_for_status()
        return response.json()
    except requests.RequestException as exc:
        if exc.response is None:
            st.warning("The planning API is offline. Start the service, then reload the page.")
        elif path.startswith("monitoring/") and exc.response.status_code in (409, 422):
            detail = exc.response.json().get("detail")
            st.error(
                detail if isinstance(detail, str) else "Check the CSV size, model version and fields."
            )
        elif exc.response.status_code == 404:
            st.warning("No results are available for these filters. Choose another combination.")
        elif exc.response.status_code == 422:
            st.warning(
                "These inputs are outside the supported range. Check the selection and try again."
            )
        else:
            st.warning("The service could not load its results. Verify the release and try again.")
        st.stop()


def insight(label, text):
    st.html(f'<div class="insight"><strong>{escape(label)}</strong><span>{escape(text)}</span></div>')


def metrics(items):
    for column, (label, value, delta, mode) in zip(st.columns(len(items)), items):
        column.metric(label, value, delta, border=True, delta_color=mode)


def title(text, subtitle):
    st.subheader(text, anchor=False)
    st.caption(subtitle)


def plot(fig, *, height=330, yaxis="", hover="x unified"):
    fig.update_layout(
        template="plotly_white",
        colorway=PALETTE,
        height=height,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin={"l": 8, "r": 18, "t": 18, "b": 5},
        font={"family": "Arial, sans-serif", "color": "#405A70", "size": 12},
        legend={"orientation": "h", "x": 0, "y": -0.18, "traceorder": "normal", "font_size": 11},
        hovermode=hover,
        yaxis_title=yaxis or None,
        hoverlabel_bgcolor="#FFFFFF",
    )
    fig.update_yaxes(gridcolor="#E5ECF0", zeroline=False, automargin=True)
    fig.update_xaxes(showgrid=False, automargin=True)
    st.plotly_chart(
        fig, width="stretch", theme=None, config={"displayModeBar": False, "scrollZoom": False}
    )


def line(fig, x, y, name, color, *, dash="solid", dots=False):
    fig.add_scatter(
        x=x,
        y=y,
        name=name,
        mode="lines+markers" if dots else "lines",
        marker_size=5,
        line={"color": color, "width": 2.3, "dash": dash},
    )


def shared_filter(column, field, label, options, formatter, prefix, default=0):
    # Widget keys expire when leaving a view. Keep the selection separately in this session.
    saved = f"filter_{field}"
    key = f"{prefix}_{field}"

    def remember():
        st.session_state[saved] = st.session_state[key]

    if saved in st.session_state and st.session_state[saved] in options:
        default = options.index(st.session_state[saved])
    return column.selectbox(
        label, options, index=default, format_func=formatter, key=key, on_change=remember
    )


def filters(catalog, left, right, prefix, allow_all=True):
    optional = [None] if allow_all else []
    store = shared_filter(
        left,
        "store",
        "Store",
        optional + sorted(map(int, catalog.store.unique())),
        lambda value: f"Store {value}" if value else "All stores",
        prefix,
    )
    candidates = catalog if store is None else catalog[catalog.store.eq(store)]
    category = shared_filter(
        right,
        "category",
        "Product group",
        optional + sorted(candidates.category.unique()),
        lambda value: CATEGORIES.get(value, "All groups"),
        prefix,
    )
    return store, category


def series_picker(catalog, *, prefix):
    a, b = st.columns(2)
    store, category = filters(catalog, a, b, prefix, allow_all=False)
    candidates = catalog[catalog.store.eq(store)]
    dates = sorted(candidates.loc[candidates.category.eq(category), "origin"].unique(), reverse=True)
    return int(store), category, dates


def date_label(value):
    return pd.Timestamp(value).strftime("%d %b %Y")


def forecast_chart(history, daily, origin):
    fig = go.Figure()
    line(fig, history.date, history.sales_units, "Recorded sales", SLATE)
    fig.add_scatter(
        x=daily.date, y=daily.lower, mode="lines", line_width=0, hoverinfo="skip", showlegend=False
    )
    fig.add_scatter(
        x=daily.date,
        y=daily.upper,
        mode="lines",
        line_width=0,
        fill="tonexty",
        name="90% prediction interval",
        fillcolor="rgba(0,126,114,.16)",
        hoverinfo="skip",
    )
    line(fig, daily.date, daily.prediction, "Forecast demand", TEAL, dots=True)
    fig.add_vline(x=origin, line_color=NAVY, line_width=1, line_dash="dot")
    fig.update_xaxes(nticks=8, tickformat="%d %b")
    fig.update_yaxes(rangemode="tozero")
    return fig
