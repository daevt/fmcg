"""Interactive replay controls. Only per-session calendar state changes on this page."""

from datetime import timedelta

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard.display import (
    CATEGORIES,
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
    shared_filter,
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
    sales_only = report.get("basis") == "sales"
    if mode == "upload":
        st.caption(
            f"{report['outside_horizon']} uploaded rows outside this horizon’s issued dates. "
            "Only released observations from the import contribute to the rolling metrics."
        )
        if sales_only:
            st.info(
                "Scoring recorded sales against forecast demand. Stockouts can suppress sales. Check stock availability before retraining."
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
        st.info(
            "No released actuals match this horizon and cutoff."
            if mode == "upload"
            else "Waiting for the first actual to arrive. Advance the replay to release more labels."
        )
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
    st.caption(
        "Retraining status · "
        + ("Manual review required" if report.get("review") else "No active review trigger")
        + ". Model changes require offline approval."
    )
    with st.container(border=True):
        title(
            "Sales against demand forecasts" if sales_only else "Demand against forecasts",
            "Sales can be limited by stock. Positive bias indicates underforecasting.",
        )
        fig = go.Figure()
        for key, name, color in [
            ("demand_units", "Demand", NAVY),
            ("prediction", "Forecast", TEAL),
            ("sales_units", "Sales", SLATE),
        ]:
            if sales_only and key == "demand_units":
                continue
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
        if not alerts.empty:
            title("Alert history", "Flagged dates and the rolling error that triggered review.")
            log = alerts[["date", "available_at", "rolling_mae", "threshold", "episode"]].copy()
            log["date"] = pd.to_datetime(log.date).dt.date
            log["available_at"] = pd.to_datetime(log.available_at).dt.date
            log["episode"] = log.episode.map({True: "Started", False: "Ongoing"})
            st.dataframe(
                log.rename(
                    columns={
                        "date": "Target day",
                        "available_at": "Label received",
                        "rolling_mae": "Rolling MAE",
                        "threshold": "Threshold",
                        "episode": "Episode",
                    }
                ).round(2),
                hide_index=True,
                width="stretch",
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


def uploaded_sales(catalog):
    from fmcg.actuals import MAX_BYTES

    release = get("health")["version"]
    state = st.session_state
    if state.get("sales_import", {}).get("model_version") != release:
        state.pop("sales_import", None)
    previous = state.get("sales_import")
    title(
        "Import actual sales",
        "CSV in UTF-8 with store, category, date and sales_units. Optional demand_units and available_at "
        "let you report unmet demand and late labels. Use YYYY-MM-DD dates.",
    )
    example = catalog.iloc[0]
    history = get("monitoring", store=int(example.store), category=example.category, horizon=1)
    sample = pd.DataFrame(history["daily"])[["store", "category", "date", "sales_units"]].head(14)
    st.download_button(
        "Download example CSV",
        sample.to_csv(index=False).encode(),
        "sales_example.csv",
        "text/csv",
    )
    st.caption(
        f"The example contains 14 simulated days. Forecast targets span "
        f"{date_label(pd.Timestamp(catalog.origin.min()) + timedelta(days=1))} to "
        f"{date_label(pd.Timestamp(catalog.origin.max()) + timedelta(days=14))}. "
        "Imports stay in this browser session. Download the merged file to keep it."
    )
    with st.form("actuals_import", clear_on_submit=True):
        upload = st.file_uploader("Sales CSV · up to 384 KiB", type=["csv"], key="sales_csv")
        operation = "Replace"
        if previous:
            operation = st.radio("Update", ["Append", "Replace"], horizontal=True)
        submit = st.form_submit_button("Import sales", type="primary")
    if submit:
        if upload is None or upload.size > MAX_BYTES:
            st.error("Choose a CSV file up to 384 KiB.")
            return
        try:
            text = upload.getvalue().decode("utf-8-sig")
        except UnicodeDecodeError:
            st.error("Save the CSV as UTF-8 and import it again.")
            return
        payload = {"model_version": release, "csv_text": text}
        if operation == "Append":
            payload["previous_csv"] = previous["csv_text"]
        state.sales_import = get("monitoring/import", payload=payload)
        st.rerun()
    batch = state.get("sales_import")
    if not batch:
        return
    groups = batch["groups"]
    missing = sum(len(group["missing"]) for group in groups)
    st.success(
        f"{batch['rows']:,} daily observations · {len(groups)} series · {missing} missing calendar days"
    )
    if missing:
        with st.expander("Missing dates · gaps break alert streaks", expanded=True):
            st.dataframe(
                pd.DataFrame(
                    [
                        {"Store": row["store"], "Group": CATEGORIES[row["category"]], "Date": day}
                        for row in groups
                        for day in row["missing"]
                    ]
                ),
                hide_index=True,
                width="stretch",
            )
    a, b = st.columns([2, 1])
    a.download_button(
        "Download merged CSV", batch["csv_text"].encode(), "session_actuals.csv", "text/csv"
    )
    if b.button("Clear session data"):
        state.pop("sales_import", None)
        st.rerun()
    with st.container(border=True):
        a, b, c = st.columns([2, 1, 1])
        index = a.selectbox(
            "Uploaded series",
            range(len(groups)),
            format_func=lambda i: f"Store {groups[i]['store']} · {CATEGORIES[groups[i]['category']]}",
        )
        group = groups[index]
        horizon = b.selectbox("Forecast horizon", range(1, 15), format_func=lambda h: f"{h} d")
        cutoff = c.date_input(
            "Actuals through",
            value=pd.Timestamp(group["latest_release"]).date(),
            min_value=pd.Timestamp(group["first"]).date(),
            max_value=pd.Timestamp(group["latest_release"]).date(),
        )
    report = get(
        "monitoring/actuals",
        payload={
            "model_version": release,
            "csv_text": batch["csv_text"],
            "store": group["store"],
            "category": group["category"],
            "horizon": horizon,
            "as_of": cutoff.isoformat(),
        },
    )
    _results(report, "upload", cutoff)


def monitor():
    catalog = pd.DataFrame(get("catalog"))
    source = st.radio(
        "Actuals source", ["Historical replay", "Upload CSV"], horizontal=True, key="monitor_source"
    )
    if source == "Upload CSV":
        st.session_state.review_play = False
        uploaded_sales(catalog)
        return
    with st.container(border=True):
        a, b = st.columns(2)
        with a:
            store, category, days = series_picker(catalog, prefix="monitor")
        with b:
            c, d = st.columns(2)
            horizon = shared_filter(
                c,
                "horizon",
                "Forecast horizon",
                list(range(1, 15)),
                lambda h: f"{h} d",
                "monitor",
                default=6,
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
