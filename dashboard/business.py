"""Financial comparison and separate tactical/strategic simulators."""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from .display import (
    CATEGORIES,
    COPPER,
    NAVY,
    TEAL,
    date_label,
    get,
    insight,
    metrics,
    plot,
    series_picker,
    title,
)


def money(x):
    return "N/A" if x is None else f"{x:,.2f}"


def controls(key):
    a, b, c, d, e = st.columns(5)
    return {
        name: col.number_input(label, 0.0, 1e7, default, step, key=key + name)
        for col, name, label, default, step in [
            (a, "penalty", "Per unit short", 2.0, 0.25),
            (b, "holding", "Per unit-day", 0.02, 0.01),
            (c, "waste_factor", "Write-off factor", 1.0, 0.1),
            (d, "express_fee", "Per early delivery", 0.0, 5.0),
            (e, "investment", "Setup per store", 500.0, 250.0),
        ]
    }


def performance(s):
    metrics(
        [
            ("Gross savings", money(s["gross"]), None, "off"),
            ("Setup cost", money(s["invested"]), None, "off"),
            ("Net savings", money(s["net"]), None, "off"),
            ("ROI", "N/A" if s["roi"] is None else f"{s['roi']:+.1%}", None, "off"),
        ]
    )


def delta_table(s):
    cols = [
        "holding_cost",
        "expiry_cost",
        "shortage_cost",
        "express_cost",
        "cost",
        "lost",
        "expired",
        "service",
    ]
    labels = [
        "Holding",
        "Write-offs",
        "Shortages",
        "Early delivery",
        "Operating cost",
        "Unfilled units",
        "Expired items",
        "Cycle service",
    ]
    entries = []
    for col, label in zip(cols, labels):
        ref, new = s["base_" + col], s[col]
        if col == "service":
            entries.append([label, f"{ref:.1%}", f"{new:.1%}", f"{100 * (new - ref):+.1f} pp"])
        else:
            entries.append([label, money(ref), money(new), f"{new - ref:+,.2f}"])
    st.dataframe(
        pd.DataFrame(entries, columns=["Measure", "Reference 1×", "Scenario", "Change"]),
        hide_index=True,
        width="stretch",
    )


def finance():
    catalog = pd.DataFrame(get("catalog"))
    with st.container(border=True):
        a, b, c = st.columns(3)
        rule = a.selectbox(
            "Policy",
            ["store", "category"],
            format_func=lambda x: {"store": "By store", "category": "By product group"}[x],
        )
        store = b.selectbox(
            "Store",
            [None, *sorted(map(int, catalog.store.unique()))],
            format_func=lambda x: f"Store {x}" if x else "All stores",
        )
        category = c.selectbox(
            "Product group", [None, *CATEGORIES], format_func=lambda x: CATEGORIES.get(x, "All groups")
        )
        terms = controls("fin")
    data = get(
        "analysis/financial", payload={"policy": rule, "store": store, "category": category, **terms}
    )
    s = data["summary"]
    performance(s)
    cap = s["max_investment"]
    msg = (
        f"Setup can cost up to {money(cap)} across {s['changed_stores']} changed stores before savings disappear."
        if cap is not None
        else "This policy already costs more before any setup charge."
    )
    insight(
        "Eight-week decision",
        msg + " ROI requires a positive investment. Recurring charges are included in gross savings.",
    )
    a, b = st.columns(2)
    with a.container(border=True):
        title("Operating trade-offs", "Matched demand and opening inventory across eight weeks.")
        delta_table(s)
    with b.container(border=True):
        title(
            "Setup sensitivity",
            "Net savings at the current fee and three reference fees per changed store.",
        )
        fees = sorted({250.0, 500.0, 1000.0, terms["investment"]})
        net = [s["gross"] - s["changed_stores"] * fee for fee in fees]
        fig = go.Figure(
            go.Bar(
                x=[f"{fee:,.2f}" for fee in fees],
                y=net,
                marker_color=[TEAL if v >= 0 else COPPER for v in net],
                text=[f"{v:+,.0f}" for v in net],
                textposition="auto",
            )
        )
        fig.update_xaxes(type="category")
        plot(fig, yaxis="Net savings", height=235)
        st.caption(
            f"Operating break-even per unit short · {money(s['break_even_shortage'])}   |   Maximum fee per early delivery · {money(s['max_express_fee'])}"
        )
        st.caption(
            f"Maximum early delivery fee after setup · {money(s['max_express_after_investment'])}. N/A indicates no applicable volume or no affordable fee."
        )
    title(
        "Store outcomes",
        "Changes are priced under your assumptions. Adjusting fees does not reselect stores.",
    )
    if rule == "store" and data["pilot"]:
        st.caption(
            f"Store {data['pilot']} was shortlisted on the earlier 16 weeks at the original operating rates. Verify setup costs before a trial."
        )
    ranked = pd.DataFrame(data["stores"]).drop(columns=["eligible"]).sort_values("net", ascending=False)
    ranked["roi"] = ranked.roi * 100
    st.dataframe(
        ranked.rename(
            columns={
                "roi": "ROI (%)",
                "store": "Store",
                "base_lost": "Original shortages",
                "base_expired": "Original expiry",
            }
        ).round(2),
        hide_index=True,
        width="stretch",
    )
    st.download_button(
        "Download comparison", ranked.to_csv(index=False).encode(), "store_costs.csv", "text/csv"
    )


def simulator():
    catalog = pd.DataFrame(get("catalog"))
    mode = st.radio(
        "Decision",
        ["Policy simulation", "Order simulation"],
        horizontal=True,
        label_visibility="collapsed",
    )
    with st.container(border=True):
        store, cat, dates = series_picker(catalog, prefix="sim")
        a, b = st.columns(2)
        factor = a.select_slider(
            "Safety stock multiplier",
            [0.0, 0.5, 1.0, 1.5, 2.0],
            value=1.0,
            format_func=lambda n: f"{n:g}×",
        )
        q = {"store": store, "category": cat, "multiplier": factor}
        if mode == "Order simulation":
            origin = b.selectbox("Order date", dates, format_func=date_label)
            baseline = get("forecast", payload={"store": store, "category": cat, "origin": origin})
            a, b, c, d = st.columns(4)
            key = f"{store}-{cat}-{origin}"
            lead = a.number_input(
                "Lead time (days)", 1, 7, value=baseline["lead_time_days"], key=key + "lt"
            )
            stock = b.number_input("In stock", 0, 10**8, baseline["stock"], key=key + "st")
            inbound = c.number_input("In transit", 0, 10**8, baseline["inbound"], key=key + "ib")
            pack = d.number_input("Pack size", 1, 10**6, 1)
            q.update(mode="order", origin=origin, lead=lead, stock=stock, inbound=inbound, pack=pack)
        else:
            routes = {"base": "Standard", "delay": "One day later (max 7 days)"}
            if cat == "short_life":
                routes["express"] = "One day earlier (min 1 day)"
            route = b.selectbox("Delivery", list(routes), format_func=routes.get)
            q.update(mode="policy", scenario=route, **controls("what"))
    reply = get("what-if", payload=q)
    if reply["mode"] == "policy":
        s = reply["summary"]
        performance(s)
        insight(
            "Weekly decisions",
            f"Service moves from {s['base_service']:.1%} to {s['service']:.1%}. The scenario has {s['express_orders']:.0f} billable early orders. The eight-week simulation refits forecasts weekly.",
        )
        a, b = st.columns(2)
        with a.container(border=True):
            title("Scenario ledger", "Operating cost excludes one-time setup.")
            delta_table(s)
        with b.container(border=True):
            title("Volume at risk", "Weekly totals aggregated over eight weeks.")
            fig = go.Figure()
            for prefix, label, col in [("base_", "Reference", NAVY), ("", "Scenario", TEAL)]:
                fig.add_bar(
                    name=label,
                    x=["Unfilled", "Expired"],
                    y=[s[prefix + "lost"], s[prefix + "expired"]],
                    marker_color=col,
                )
            plot(fig, yaxis="Units")
    else:
        x, y = reply["reference"], reply["alternative"]
        metrics(
            [
                ("Reference order", f"{x['quantity']:,}", None, "off"),
                ("Trial order", f"{y['quantity']:,}", f"{reply['delta_quantity']:+,} units", "off"),
                ("Safety stock", money(y["safety_stock"]), None, "off"),
                ("Protection", f"{y['protection_days']} days", None, "off"),
            ]
        )
        insight(
            "Single order",
            "Both orders use the same current stock and committed deliveries. Only the new shipment changes lead time. No order is submitted.",
        )
        from .display import forecast_chart

        past = pd.DataFrame(baseline["history"])
        future = pd.DataFrame(baseline["forecast"])
        title(
            "Demand during replenishment",
            "The frozen model always predicts all 14 days. Order quantities include pack rounding and the shelf-life limit.",
        )
        fig = forecast_chart(past, future, origin)
        fig.add_vrect(
            x0=origin,
            x1=future.iloc[y["protection_days"] - 1].date,
            fillcolor=TEAL,
            opacity=0.09,
            line_width=0,
        )
        plot(fig, yaxis="Units")
