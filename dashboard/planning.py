"""Demand planning, store exploration and policy selection."""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard.budget import budget_planner
from dashboard.display import (
    CATEGORIES,
    COPPER,
    NAVY,
    TEAL,
    date_label,
    filters,
    forecast_chart,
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


def overview():
    summary = get("analysis/summary")
    selected, base = summary.get("store_totals", summary["totals"]), summary["compare"]
    decisions = pd.DataFrame(summary.get("store_rules", summary["stores"]))
    gap = 100 * (selected["service"] - 0.95)
    cost = selected["cost"] - base["cost"]
    metrics(
        [
            ("Cycle service", f"{selected['service']:.1%}", f"{gap:+.1f} pp vs 95% target", "normal"),
            (
                "Demand filled",
                f"{selected['fill_rate']:.1%}",
                f"{(selected['fill_rate'] - base['fill_rate']) * 100:+.1f} pp",
                "normal",
            ),
            (
                "Unmet demand",
                f"{selected['lost']:,}",
                f"{selected['lost'] - base['lost']:+,} units",
                "inverse",
            ),
            ("Simulated cost", f"{selected['cost']:,.0f}", f"{cost:+,.0f} vs standard", "inverse"),
        ]
    )
    action = "Review the highest-shortage stores first." if gap < 0 else "Check waste before scaling up."
    insight(
        "Decision brief",
        f"{selected['served']:,} of {selected['cycles']:,} weekly cycles avoided a "
        f"shortage. The selected policies changed simulated cost by {cost:+,.0f} "
        f"against the standard {model(summary['champion'])} buffer. {action}",
    )
    if "store_totals" in summary:
        finance = get("analysis/financial", payload={"policy": "store"})
        result = finance["summary"]
        count = result["changed_stores"]
        threshold = result["max_investment"]
        limit = f"{threshold / count:,.2f}" if count and threshold is not None else "N/A"
        with st.container(border=True):
            title(
                "Setup break-even and pilot stores",
                f"At zero express fees, the eight-week break-even setup cost is {limit} per changed store. "
                f"At 500 each, net savings are {result['net']:+,.2f}.",
            )
            if finance["shortlist"]:
                ids = ", ".join(str(row["store"]) for row in finance["shortlist"])
                st.write(f"**First pilot · Store {finance['pilot']}**")
                st.caption(
                    f"Ranked on the first 16 weeks · {ids}. Each reduced shortages, kept expiry at or below standard "
                    "and saved operating costs. Confirm supplier fees before a trial."
                )
            else:
                st.caption("No store met the pilot criteria during selection.")
    a, b = st.columns(2, gap="medium")
    with a.container(border=True):
        title("Where the money goes", "Simulated cost by policy on the same test weeks")
        fig = go.Figure()
        for key, label, color in [
            ("holding_cost", "Holding", NAVY),
            ("shortage_cost", "Shortage", COPPER),
            ("expiry_cost", "Expiry", TEAL),
        ]:
            fig.add_bar(
                y=["Standard", "Selected"],
                x=[base[key], selected[key]],
                name=label,
                orientation="h",
                marker_color=color,
                hovertemplate="%{x:,.0f}<extra>%{fullData.name}</extra>",
            )
        fig.update_layout(barmode="stack", bargap=0.48)
        plot(fig, height=304, hover="y unified")
    with b.container(border=True):
        title("Shortage hotspots", "Store and product groups with the most unmet units")
        top = decisions.nlargest(6, "lost").sort_values("lost")
        names = (
            top.store.astype(str)
            + "  ·  "
            + top.category.map({"long_life": "Long", "short_life": "Short"})
        )
        fig = go.Figure(
            go.Bar(
                x=top.lost,
                y=names,
                orientation="h",
                texttemplate="%{x:,.0f}",
                textposition="outside",
                marker_color=TEAL,
                cliponaxis=False,
            )
        )
        fig.update_xaxes(range=[0, max(top.lost.max() * 1.4, 1)])
        plot(fig, height=304, hover="closest")
    with st.container(border=True):
        if "store_totals" in summary:
            title(
                "Service and cost comparison",
                "All three rules use the same calendar. Store contracts were fixed on the first 16 weeks.",
            )
            st.dataframe(
                pd.DataFrame(
                    [
                        {
                            "Policy": label,
                            "Service": f"{r['service']:.1%}",
                            "Unfilled units": r["lost"],
                            "Expired units": r["expired"],
                            "Cost": round(r["cost"], 2),
                        }
                        for label, r in [
                            ("Reference", base),
                            ("Product group", summary["totals"]),
                            ("Store", selected),
                        ]
                    ]
                ),
                hide_index=True,
                width="stretch",
            )
        title(
            "Group-level benchmark",
            "One common rule per group, evaluated separately from the store-specific policy",
        )
        rows = pd.DataFrame(summary["evaluation"])
        rows["Product group"] = rows.category.map(CATEGORIES)
        rows["Demand model"] = rows.model.map(model)
        rows["Buffer"] = rows.multiplier.map(lambda x: f"{x:g}×")
        rows["Service"] = rows.service.map("{:.1%}".format)
        rows["Target"] = rows.service.map(lambda v: "Met" if v >= 0.95 else "Below 95%")
        rows["Expired units"] = rows.expired.map("{:,.0f}".format)
        rows["Cost"] = rows.cost.map("{:,.0f}".format)
        st.dataframe(
            rows[
                ["Product group", "Demand model", "Buffer", "Service", "Target", "Expired units", "Cost"]
            ],
            hide_index=True,
            width="stretch",
        )


def shortage_analysis(store, category):
    rows = pd.DataFrame(get("analysis/shortages", store=store, category=category))
    totals = rows.sum(numeric_only=True)
    title(
        "Shortages in the eight-week test",
        "Original store rules. A new order placed after close can arrive only after the full supplier lead time.",
    )
    metrics(
        [
            ("Unfilled units", f"{totals.lost:,.0f}", None, "off"),
            ("Before delivery", f"{totals.before_delivery:,.0f}", None, "off"),
            ("Later · above forecast", f"{totals.above_forecast:,.0f}", None, "off"),
            ("Later · within forecast", f"{totals.within_forecast:,.0f}", None, "off"),
        ]
    )
    if totals.lost:
        insight(
            "Timing",
            f"{totals.before_delivery / totals.lost:.1%} of unfilled units arose before "
            "the earliest possible receipt from that week's review. Check carryover stock, prior orders "
            "and review timing. The two later groups compare daily demand with its forecast.",
        )
    else:
        st.success("All demand was filled in this selection.")
    accelerated = rows[rows.scenario.eq("express")]
    if not accelerated.empty:
        title(
            "What changed with earlier delivery?",
            "Same stores, forecast model and reserve multipliers. The order calculations adapt to each lead time. "
            "Operating costs exclude express fees and setup.",
        )
        comparison = []
        for suffix, name in [("_regular", "Regular delivery"), ("", "Earlier delivery")]:
            comparison.append(
                {
                    "Route": name,
                    "Unfilled units": int(accelerated["lost" + suffix].sum()),
                    "Expired units": int(accelerated["expired" + suffix].sum()),
                    "Operating cost": round(accelerated["cost" + suffix].sum(), 2),
                }
            )
        st.dataframe(pd.DataFrame(comparison), hide_index=True, width="stretch")
    rows["category"] = rows.category.map(CATEGORIES)
    st.dataframe(
        rows[
            ["store", "category", "lost", "before_delivery", "above_forecast", "within_forecast"]
        ].rename(
            columns={
                "store": "Store",
                "category": "Group",
                "lost": "Unfilled",
                "before_delivery": "Before delivery",
                "above_forecast": "Later · above forecast",
                "within_forecast": "Later · within forecast",
            }
        ),
        hide_index=True,
        width="stretch",
    )


def demand():
    from dashboard.performance import seasonality

    catalog = pd.DataFrame(get("catalog"))
    section = st.radio(
        "Demand view",
        ["Demand patterns", "Seasonality & quality", "Shortage analysis"],
        horizontal=True,
        key="demand_view",
    )
    with st.container(border=True):
        a, b = st.columns(2)
        store, category = filters(catalog, a, b, "demand")
    if section == "Shortage analysis":
        shortage_analysis(store, category)
        return
    if section == "Seasonality & quality":
        seasonality(store, category)
        return
    result = get("analysis/store", store=store, category=category)
    daily = pd.DataFrame(result["daily"])
    daily["date"] = pd.to_datetime(daily.date)
    active = daily.open_days.sum()
    metrics(
        [
            ("Modeled demand", f"{daily.demand.sum():,}", None, "off"),
            ("Sales fulfilled", f"{daily.sales.sum():,}", None, "off"),
            ("Unmet units", f"{daily.lost.sum():,}", None, "off"),
            (
                "Open-day stockouts",
                f"{daily.stockouts.sum() / active:.1%}" if active else "—",
                None,
                "off",
            ),
        ]
    )
    with st.container(border=True):
        title(
            "Demand and fulfilled sales",
            f"{date_label(daily.date.min())} – {date_label(daily.date.max())}"
            f" · {result['excluded_rows']:,} imputed rows excluded",
        )
        weekly = daily.set_index("date").resample("W-SUN").sum(min_count=1).reset_index()
        fig = go.Figure()
        line(fig, weekly.date, weekly.demand, "Modeled demand", TEAL)
        line(fig, weekly.date, weekly.sales, "Sales after stock limits", NAVY, dash="dot")
        plot(fig, yaxis="Units per week")
    profile = pd.DataFrame(result["profile"])
    with st.container(border=True):
        title(
            "Promotion and weekday patterns",
            "Average units per open store and group. "
            "The comparison is descriptive and includes promotion timing effects.",
        )
        if profile.empty:
            st.info("No open dates are available in this selection.")
            return
        days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        fig = go.Figure()
        for flag, label, color in [(0, "Regular day", NAVY), (1, "Promotion", TEAL)]:
            sub = profile[profile.promo_plan.eq(flag)].set_index("weekday").reindex(range(7))
            fig.add_bar(
                x=days,
                y=sub.demand,
                name=label,
                marker_color=color,
                customdata=sub.observations,
                hovertemplate="%{y:,.1f} units · %{customdata:,} observations<extra>%{fullData.name}</extra>",
            )
        plot(fig, yaxis="Units per open day", height=280)


def forecasting():
    catalog = pd.DataFrame(get("catalog"))
    with st.container(border=True):
        left, right = st.columns(2)
        with left:
            store, category, origins = series_picker(catalog, prefix="forecast")
        with right:
            a, b = st.columns(2)
            origin = shared_filter(a, "origin", "Planning date", origins, date_label, "forecast")
            days = b.selectbox("Days shown", range(1, 15), index=13)
        budget = st.session_state.get("budget_plan")
        modes = ["Standard", "Optimized", "Custom"]
        if budget:
            modes.append("Budget plan")
        mode = st.radio("Order policy", modes, horizontal=True, key="order_policy")
        settings = {"policy": mode.lower()}
        if mode == "Custom":
            a, b = st.columns(2)
            settings.update(
                multiplier=a.select_slider(
                    "Safety stock multiplier",
                    [0.0, 0.5, 1.0, 1.5, 2.0],
                    value=1.0,
                    format_func=lambda x: f"{x:g}×",
                    key="order_multiplier",
                ),
                lead=b.number_input(
                    "New shipment lead (days)",
                    1,
                    7,
                    value=None,
                    placeholder="Standard delivery",
                    key="order_lead",
                ),
            )
        elif mode == "Budget plan":
            rule = next(r for r in budget["rules"] if r["store"] == store and r["category"] == category)
            settings = {"policy": "custom", "multiplier": rule["multiplier"], "lead": rule["lead"]}
            st.caption(
                f"Session plan · {budget['test']['changed_stores']} stores changed · "
                f"{budget['test']['invested']:,.2f} setup · {budget['selection']['service']:.1%} selection service."
            )
        with st.expander("Stock and ordering constraints"):
            st.caption(
                "Leave stock and inbound blank to use the modeled closing balance and planned receipts."
            )
            a, b, c, d, e = st.columns(5)
            stock = a.number_input("On hand", min_value=0, value=None, step=1)
            inbound = b.number_input("Inbound", min_value=0, value=None, step=1)
            committed = c.number_input("Reserved", min_value=0, value=0, step=1)
            pack = d.number_input("Case size", min_value=1, value=1, step=1)
            capacity = e.number_input("Capacity", min_value=0, value=None, step=1)
    request = {
        "store": store,
        "category": category,
        "origin": origin,
        "days": days,
        **settings,
        "inbound": inbound,
        "stock": stock,
        "committed": committed,
        "pack": pack,
        "capacity": capacity,
    }
    response = get("forecast", payload=request)
    order = response["order"]
    metrics(
        [
            ("Order now", f"{order['quantity']:,} units", None, "off"),
            ("Protected demand", f"{order['expected_demand']:,.0f}", None, "off"),
            ("Safety stock", f"{order['safety_stock']:,.0f}", None, "off"),
            ("Inventory position", f"{order['inventory_position']:,}", None, "off"),
        ]
    )
    plans = response["plans"]
    standard = plans["standard"]["order"]
    selected = plans[response["policy"]]
    delta = order["quantity"] - standard["quantity"]
    limits = []
    if order["limited_by_shelf"]:
        limits.append("shelf life")
    if order["limited_by_capacity"]:
        limits.append("storage capacity")
    explanation = (
        f"{selected['lead']} delivery days plus 7 review days at {selected['multiplier']:g}× safety stock. "
        f"Stock position includes {response['stock']:,} on hand, {response['inbound']:,} inbound "
        f"and {committed:,} reserved."
    )
    if mode != "Standard":
        explanation += (
            f" Compared with standard, demand changes by "
            f"{order['expected_demand'] - standard['expected_demand']:+,.0f} units and "
            f"the reserve by {order['safety_stock'] - standard['safety_stock']:+,.0f}."
        )
    if limits:
        explanation += " Order capped by " + " and ".join(limits) + "."
    if pack > 1:
        explanation += f" Orders use whole cases of {pack:,}."
    insight(mode if mode == "Standard" else f"{mode} · {delta:+,} units", explanation)
    with st.container(border=True):
        title(
            "Order comparison",
            "Optimized uses the original store rule. All columns share the same stock and supply commitments.",
        )
        for column, (name, plan) in zip(st.columns(len(plans)), plans.items()):
            units = plan["order"]["quantity"]
            label = mode if name == "custom" else name.title()
            column.markdown(f"**{label}** · {plan['multiplier']:g}× · {plan['lead']} days")
            column.write(
                f"{units:,} units"
                + (f" ({units - standard['quantity']:+,} vs standard)" if name != "standard" else "")
            )
    with st.expander("Weekly order list"):
        st.caption(
            "All stores and groups on this planning date. Manual stock and packing inputs apply only "
            "to the selected series. Custom orders use Standard for other series."
        )
        payload = {
            "model_version": response["model_version"],
            "selected": request,
            "budget": budget["assumptions"] if mode == "Budget plan" else None,
        }
        if st.button("Prepare weekly orders"):
            orders = pd.DataFrame(get("orders/weekly", payload=payload))
            st.session_state.weekly_export = (payload, orders)
        saved = st.session_state.get("weekly_export")
        if saved and saved[0] == payload:
            orders = saved[1]
            st.download_button(
                f"Download {len(orders)} orders · {orders.quantity.sum():,} units",
                orders.to_csv(index=False).encode("utf-8-sig"),
                f"weekly-orders-{origin}.csv",
                "text/csv",
            )
            st.dataframe(
                orders[["store", "category", "policy", "quantity", "arrival", "next_review"]],
                hide_index=True,
                width="stretch",
            )
    daily, past = pd.DataFrame(response["forecast"]), pd.DataFrame(response["history"])
    with st.container(border=True):
        title(
            "Demand outlook",
            f"{model(response['model'])} · version {response['model_version']} · "
            f"{date_label(origin)} marks the final day of sales history",
        )
        plot(forecast_chart(past, daily, origin), yaxis="Units per day", height=365)
        st.caption(
            f"Displaying {days} days. The order always covers {order['protection_days']} days. "
            "Past sales may understate demand on stockout days."
        )
        with st.expander("Daily forecast and prediction bounds"):
            st.dataframe(daily.round(2), hide_index=True, width="stretch")


def inventory():
    view = st.radio(
        "Analysis", ["Policy comparison", "Budget planner"], horizontal=True, key="inventory_view"
    )
    if view == "Budget planner":
        budget_planner()
        return
    with st.container(border=True):
        a, b, c = st.columns(3)
        category = shared_filter(
            a, "category", "Product group", list(CATEGORIES), CATEGORIES.get, "inventory"
        )
        phase = b.selectbox("Period", ["test", "selection"], format_func=str.title)
        scenario = c.selectbox(
            "Scenario",
            ["base", "delay", "penalty"],
            format_func={
                "base": "Standard",
                "delay": "Slower delivery",
                "penalty": "Costlier shortages",
            }.get,
        )
    summary = get("analysis/summary", category=category)
    if "store_rules" in summary:
        with st.container(border=True):
            title(
                "Store-specific policy",
                "Locked on 16 weeks. This table shows the eight-week base test, before setup and express fees.",
            )
            rules = pd.DataFrame(summary["store_rules"])
            st.caption(
                f"Cycle service by store policy · {rules.served.sum() / rules.cycles.sum():.1%}. Target · 95%."
            )
            st.dataframe(
                rules[
                    ["store", "multiplier", "scenario", "lead", "service", "lost", "expired", "cost"]
                ].round(3),
                hide_index=True,
                width="stretch",
                height=242,
            )
        st.subheader("Common group rule", anchor=False)
        st.caption(
            "The remaining charts compare one common multiplier across the group under the selected stress scenario."
        )
    rows = pd.DataFrame(get("analysis/policies", category=category, phase=phase, scenario=scenario))
    choice = summary["choices"][0]
    chosen = rows[rows.model.eq(choice["model"]) & rows.multiplier.eq(choice["multiplier"])].iloc[0]
    reference = rows[rows.model.eq(summary["champion"]) & rows.multiplier.eq(1)].iloc[0]
    metrics(
        [
            (
                "Cycle service",
                f"{chosen.service:.1%}",
                f"{100 * (chosen.service - reference.service):+.1f} pp",
                "normal",
            ),
            ("Unmet units", f"{chosen.lost:,}", f"{chosen.lost - reference.lost:+,}", "inverse"),
            (
                "Expired units",
                f"{chosen.expired:,}",
                f"{chosen.expired - reference.expired:+,}",
                "inverse",
            ),
            (
                "Simulated cost",
                f"{chosen.cost:,.0f}",
                f"{chosen.cost - reference.cost:+,.0f}",
                "inverse",
            ),
        ]
    )
    insight(
        "Selected policy",
        f"{model(chosen.model)} at {chosen.multiplier:g}× safety stock versus "
        f"{model(reference.model)} at 1×. The selected rule served {int(chosen.served)} of "
        f"{int(chosen.cycles)} cycles in this view. Alternative scenarios keep the same selection.",
    )
    with st.container(border=True):
        title(
            "The cost of protecting service",
            "Each point shows one safety-stock multiplier. "
            "Lower cost and higher cycle service are preferred.",
        )
        fig = go.Figure()
        for name, group in rows.groupby("model"):
            points = group.sort_values("multiplier")
            fig.add_scatter(
                x=points.service,
                y=points.cost,
                mode="lines+markers",
                name=model(name),
                marker_size=10,
                customdata=points.multiplier,
                hovertemplate="%{customdata:g}× · %{x:.1%} served · %{y:,.0f} cost<extra>%{fullData.name}</extra>",
            )
        fig.add_vline(
            x=0.95,
            line_dash="dot",
            line_color=COPPER,
            annotation_text="95% target",
            annotation_position="top left",
        )
        fig.update_xaxes(title="Cycle service", tickformat=".0%")
        plot(fig, yaxis="Simulated cost", hover="closest", height=365)
        with st.expander("Review all alternatives"):
            st.dataframe(
                rows[["model", "multiplier", "service", "fill_rate", "lost", "expired", "cost"]].round(
                    4
                ),
                hide_index=True,
                width="stretch",
            )
    with st.container(border=True):
        title(
            "Group rule by store",
            "Standard scenario on the test weeks only. Changes use the 1× reference.",
        )
        stores = pd.DataFrame(summary["stores"])
        table = pd.DataFrame(
            {
                "Store": stores.store,
                "Service": stores.service.map("{:.1%}".format),
                "Unmet units": stores.lost,
                "Expired units": stores.expired,
                "Cost change": (stores.cost - stores.base_cost).round(2),
                "Action": stores.action,
            }
        )
        st.dataframe(table, hide_index=True, width="stretch")
