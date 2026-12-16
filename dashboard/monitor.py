"""Interactive replay controls. Only per-session calendar state changes on this page."""

from datetime import timedelta

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard.display import (
    COPPER,
    NAVY,
    SLATE,
    TEAL,
    date_label,
    get,
    insight,
    line,
    metrics,
    model,
    plot,
    series_picker,
    title,
)

MESSAGES = {
    "waiting": (
        "Awaiting labels",
        "The latest target has no released actual. The chart stops at the last match.",
    ),
    "warming": ("Collecting data", "The 14-day window needs at least seven valid labels."),
    "stable": (
        "No active alert",
        "Review sustained bias even when average error stays below the threshold.",
    ),
    "watch": (
        "Watch next release",
        "MAE is above threshold. A second consecutive breach will trigger review.",
    ),
    "alert": (
        "Review required",
        "Check late labels, promotion changes and stockouts before considering retraining.",
    ),
}


def _review(report, cutoff):
    if not report.get("comparison_available"):
        return
    decision = get("models/comparison", as_of=cutoff.isoformat())
    labels = {
        "retain": "Retain champion",
        "pending_approval": "Candidate awaits approval",
        "insufficient_data": "Waiting for evidence",
    }
    with st.container(border=True):
        title("Champion and challenger", labels[decision["status"]] + " · Read-only release review")
        if decision.get("champion") and decision.get("challenger"):
            rows = []
            for label in ("champion", "challenger"):
                record = decision[label]
                rows.append(
                    {
                        "Role": label.title(),
                        "Version": decision.get(
                            "model_version" if label == "champion" else "candidate_version"
                        ),
                        "MAE": record.get("mae"),
                        "WAPE (%)": record.get("wape"),
                        "Cost": record.get("cost"),
                        "Service (%)": None
                        if record.get("service") is None
                        else record["service"] * 100,
                        "Forecasts": record.get("n"),
                        "Cycles": record.get("cycles"),
                    }
                )
            st.dataframe(pd.DataFrame(rows).round(2), hide_index=True, width="stretch")
            st.caption(
                f"Independent comparison · {decision['evaluation_start']} through {decision['evaluation_end']}. "
                "Replay scenarios leave the selection unchanged."
            )
        for note in decision.get("reasons") or []:
            st.caption(note)


def _results(report, mode, cutoff):
    data = pd.DataFrame(report["daily"])
    if report.get("model_version"):
        st.caption(
            f"{model(report['champion'])} · {report['model_version']} · "
            f"Last match {report['last_matched'] or 'pending'} · {report['pending']} unmatched · "
            f"{report['episodes']} alert episodes"
        )
    if mode == "shock":
        st.caption(
            "The stress test adds 1,000 units on open days from day eight. Issued forecasts stay fixed."
        )
    elif mode == "late":
        st.caption(
            "Each label arrives two days later. All error measures use only released observations."
        )
    if data.empty:
        st.info("Waiting for the first actual to arrive. Advance the replay to release more labels.")
        return
    last = data.iloc[-1]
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
    label, action = MESSAGES[report.get("status", "warming")]
    insight(label, action)
    st.caption("Retraining requires an offline review. This replay never changes the released model.")
    with st.container(border=True):
        title(
            "Demand against forecasts",
            "Sales can be limited by stock. Positive bias indicates underforecasting.",
        )
        fig = go.Figure()
        for key, name, color in [
            ("demand_units", "Demand", NAVY),
            ("prediction", "Forecast", TEAL),
            ("sales_units", "Sales", SLATE),
        ]:
            line(
                fig,
                data.date,
                data[key],
                name,
                color,
                dots=len(data) < 3,
                dash="dot" if key == "sales_units" else "solid",
            )
        plot(fig, yaxis="Units per day", height=290)
    with st.container(border=True):
        title(
            "Sustained error",
            "Two consecutive days above the higher of 10 units and 125% of "
            "calibration MAE trigger a review. Gaps break the streak.",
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
        drift = report.get("drift")
        if drift:
            st.caption(
                f"Lagged demand PSI {drift['psi']:.3f} · {drift['recent_n']:,} recent and "
                f"{drift['reference_n']:,} training observations across this group through "
                f"{date_label(drift['through'])}. Review shifts in promotions and store mix separately."
            )
        with st.expander("Matched forecasts and denominators"):
            fields = [
                "date",
                "available_at",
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
            st.dataframe(data.reindex(columns=fields).round(2), hide_index=True, width="stretch")
    _review(report, cutoff)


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
                ["normal", "shock", "late"],
                format_func={"normal": "Recorded", "shock": "Demand shock", "late": "Late labels"}.get,
            )
    first = pd.Timestamp(days[-1]).date() + timedelta(days=horizon)
    final = pd.Timestamp(days[0]).date() + timedelta(days=14 + (2 if mode == "late" else 0))
    state = st.session_state
    selection = (store, category, horizon, mode, first, final)
    if state.get("review_series") != selection:
        state.review_series = selection
        state.review_day = final
        state.review_play = False

    def command(action):
        state.review_ticking = False
        state.review_play = action == "play"
        if action == "reset" or (action == "play" and state.review_day >= final):
            state.review_day = first
        elif action == "next":
            state.review_day = min(state.review_day + timedelta(days=1), final)

    with st.container(border=True):
        for column, action, label in zip(
            st.columns(4),
            ["play", "pause", "next", "reset"],
            ["Play", "Pause", "Next day", "Reset"],
            strict=True,
        ):
            disabled = (
                (action == "play" and state.review_play)
                or (action == "pause" and not state.review_play)
                or (action == "next" and state.review_day >= final)
            )
            column.button(
                label,
                key=f"monitor_{action}",
                on_click=command,
                args=(action,),
                disabled=disabled,
                width="stretch",
                type="primary" if action == "play" else "secondary",
            )

    @st.fragment(run_every=2 if state.review_play else None)
    def frame():
        if state.review_play and state.review_day >= final:
            state.review_play = False
            st.rerun()
        if state.review_play and state.get("review_ticking", False):
            state.review_day = min(final, state.review_day + timedelta(days=1))
        state.review_ticking = state.review_play
        cutoff = state.review_day
        day_index = (cutoff - first).days + 1
        span = (final - first).days + 1
        progress = "Playing" if state.review_play else ("Complete" if cutoff == final else "Paused")
        st.progress(
            day_index / span, text=f"{progress} · {date_label(cutoff)} · Day {day_index} of {span}"
        )
        if not state.review_play and first < final:
            seek_key = f"monitor_seek_{cutoff}"

            def seek():
                state.review_day = state[seek_key]

            st.date_input(
                "Actuals available through",
                value=cutoff,
                min_value=first,
                max_value=final,
                key=seek_key,
                on_change=seek,
            )
        report = get(
            "monitoring",
            store=store,
            category=category,
            horizon=horizon,
            mode=mode,
            as_of=cutoff.isoformat(),
        )
        _results(report, mode, cutoff)

    frame()
