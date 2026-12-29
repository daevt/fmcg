"""Pages for the store planner: overview, one series in detail, and the full order plan."""

import pandas as pd
import streamlit as st

from ...common.settings import CONFIG
from ..service import STATUSES
from . import charts
from .style import AMBER, INK, RED, SOFT, STATUS_COLORS, badge, card, card_title, dot, html, item, kpi

URGENT = STATUSES[:2]
TIMELINE_DAYS = 8


def label(row):
    return f"Store {row.store} · {row.category.capitalize()}"


def lead_days(days):
    return f"{days} day" if days == 1 else f"{days} days"


# ------------------------------------------------------------------ overview
def overview(service, outlook, previous, origin):
    urgent = outlook[outlook.status.isin(URGENT)]
    units, before = outlook.order_quantity.sum(), previous.order_quantity.sum() if previous is not None else None
    fresh = outlook.loc[outlook.category == "fresh", "order_quantity"].sum() / units
    change = f"{units / before - 1:+.0%} vs last Friday" if before else "First order day of the release"
    at_risk, demand = outlook.units_at_risk.sum(), outlook.expected_demand_14.sum()

    cells = st.columns(4)
    with cells[0]:
        kpi("Units to order", f"{units:,}", f"{change} · {fresh:.0%} fresh", fresh)
    with cells[1]:
        kpi("Series at risk", f"{len(urgent)} of {len(outlook)}", "Run empty before the delivery",
            len(urgent) / len(outlook), RED)
    with cells[2]:
        kpi("Units at risk", f"{at_risk:,.0f}", "Demand lost before the delivery")
    with cells[3]:
        cover = (outlook.on_hand + outlook.on_order).sum() / demand
        kpi("Demand, next 14 days", f"{demand:,.0f}", f"Current stock covers {cover:.0%} of it", cover)

    left, right = st.columns([2, 1])
    with left, card("activity"):
        card_title("Demand activity", "All stores and categories, units per day. Most stores close on Sundays.")
        history = service.history[service.history.date.between(origin - pd.Timedelta(days=27), origin)]
        future = pd.concat([service.forecast(r.store, r.category, origin=origin) for r in outlook.itertuples()])
        charts.demand_activity(history.groupby("date").demand.sum(), future.groupby("date").forecast.sum())
    with right, card("status"):
        card_title("Stock status", "How long the stock lasts, by series")
        counts = outlook.status.value_counts().reindex(STATUSES, fill_value=0)
        charts.status_donut(counts)
        html("".join(f'<div class="legend">{dot(STATUS_COLORS[name])}{name}<b>{n}</b>'
                     f'<span class="share">{n / counts.sum():.0%}</span></div>' for name, n in counts.items()))

    left, right = st.columns([2, 1])
    # Without urgent series the lists show the shortest coverage instead, so they are never empty.
    ranked = outlook.sort_values(["units_at_risk", "days_covered"], ascending=[False, True])
    with left, card("timeline"):
        card_title("Delivery timeline", "When the shelf runs empty and when an order placed today can be sold")
        timeline(ranked.head(7), origin)
    with right, card("first"):
        card_title("Act first", "An order cannot arrive in time here: move stock from another store"
                   if len(urgent) else "Nothing runs empty before the delivery. Shortest coverage:")
        html("".join(item(label(row), row.status, f"{row.units_at_risk:,.0f}" if len(urgent) else
                          lead_days(row.days_covered), "units short" if len(urgent) else "of stock",
                          STATUS_COLORS[row.status]) for row in ranked.head(5).itertuples()))


def timeline(rows, origin):
    """Stock, gap and delivery per series on an eight-day calendar (CSS grid, no chart library)."""
    width = 100 / TIMELINE_DAYS
    days = pd.date_range(origin + pd.Timedelta(days=1), periods=TIMELINE_DAYS)
    lines = ['<div class="gantt"><div class="line"><div></div><div class="days">'
             + "".join(f"<div>{day:%a %d}</div>" for day in days) + "</div></div>"]
    for row in rows.itertuples():
        covered, lead = min(row.days_covered, TIMELINE_DAYS), row.lead_time_days
        bars = []                                               # (first day, number of days, style, text)
        if covered:
            bars.append((0, covered, f"background:{SOFT}", "In stock"))
        if covered < lead:
            bars.append((covered, lead - covered, f"background:#F6E3E1;color:{RED};border:1px dashed {RED};"
                         "line-height:20px", "Runs out"))
        if lead < TIMELINE_DAYS:
            bars.append((lead, TIMELINE_DAYS - lead, f"background:{INK};color:#fff",
                         f"New delivery: {row.order_quantity:,} units"))
        if covered > lead:                                      # some stock is left on delivery day
            bars[0] = (0, lead, f"background:{SOFT}", "In stock")
        track = "".join(f'<div class="bar" style="left:calc({start * width}% + 2px);'
                        f'width:calc({length * width}% - 4px);'
                        f'{style}">{text}</div>' for start, length, style, text in bars)
        lines.append(f'<div class="line"><div><b>Store {row.store}</b><br><span class="card-note">'
                     f'{row.category.capitalize()}</span></div><div class="track">{track}</div></div>')
    html("".join(lines) + "</div>")


# ------------------------------------------------------------------ one series
def forecast_and_order(service, outlook, previous, origin):
    pick_store, pick_category, _ = st.columns([1, 1, 2])
    store = pick_store.selectbox("Store", sorted(outlook.store.unique()), key="store")
    category = pick_category.segmented_control("Category", ["fresh", "packaged"], default="fresh", key="category",
                                               format_func=str.capitalize) or "fresh"
    row = outlook[(outlook.store == store) & (outlook.category == category)].iloc[0]
    history = service.history[(service.history.store == store) & (service.history.category == category)]
    forecast = service.forecast(store, category, origin=origin)

    with card("forecast"):
        title, switch = st.columns([3, 1])
        with title:
            card_title(f"{label(row)}: demand and 14-day forecast", "Six weeks of history, then the forecast "
                       "with its 90% interval")
        reveal = switch.toggle("Show actual demand", help="Compare the forecast with what happened later")
        past = history[history.date.between(origin - pd.Timedelta(days=41), origin)]
        actual = history[history.date.between(origin + pd.Timedelta(days=1), forecast.date.max())]
        charts.forecast_chart(past, forecast, actual if reveal else None)

    with card("order"):
        title, status = st.columns([3, 1])
        with title:
            card_title("Suggested order", "Change the stock or the safety level and the order follows")
        with status:
            html(badge(row.status, STATUS_COLORS[row.status]))
        inputs = st.columns(3)
        series = f"{store}{category}{origin.date()}"              # new series or date = fresh default values
        on_hand = inputs[0].number_input("Units on hand", 0, value=int(row.on_hand), key=f"hand{series}")
        on_order = inputs[1].number_input("Units already on order", 0, value=int(row.on_order), key=f"order{series}")
        options = [0.0, *CONFIG["safety_quantiles"]]
        released = service.card["policy"]["buffers"][category]
        quantile = inputs[2].selectbox("Safety level", options, index=options.index(released), key=f"level{series}",
                                       format_func=lambda q: f"{100 * q:g}%" + (" (released)" if q == released else "")
                                       if q else "No safety stock")
        order = service.reorder(store, category, on_hand, on_order, quantile, origin)
        steps(order, on_hand, on_order)


def steps(order, on_hand, on_order):
    """The order formula, one box per term."""
    parts = [("Expected demand", order["expected_demand"], f"next {order['protection_days']} days"), "+",
             ("Safety stock", order["safety_stock"], f"{order['safety_factor']:.1%} of demand"), "−",
             ("On hand", on_hand, "at Friday close"), "−", 
             ("On order", on_order, "arrives tomorrow" if on_order else "nothing on the way"), "="]
    boxes = "".join(f'<span class="sign">{p}</span>' if isinstance(p, str) else
                    f'<div class="step"><div class="card-note">{p[0]}</div><b>{p[1]:,.0f}</b>'
                    f'<div class="card-note">{p[2]}</div></div>' for p in parts)
    needed = order["order_up_to"] - on_hand - on_order
    if order["order_quantity"] == 0:
        note = "stock is sufficient"
    elif order["order_quantity"] < needed - 1:
        note = "capped: more would expire"
    else:
        note = f"arrives after {lead_days(order['lead_time_days'])}"
    html(f'<div class="steps">{boxes}<div class="step final"><div class="card-note">Order now</div>'
         f'<b>{order["order_quantity"]:,} units</b><div class="card-note">{note}</div></div></div>')


# ------------------------------------------------------------------ full plan
def order_plan(service, outlook, previous, origin):
    left, right = st.columns([1, 2])
    categories = left.segmented_control("Category", ["fresh", "packaged"], selection_mode="multi", key="plan_category",
                                        format_func=str.capitalize)
    statuses = right.pills("Stock status", STATUSES, selection_mode="multi", key="plan_status")
    # No selection means no filter.
    shown = outlook[outlook.category.isin(categories or outlook.category)
                    & outlook.status.isin(statuses or STATUSES)]
    shown = shown.sort_values(["units_at_risk", "days_covered"], ascending=[False, True])
    with card("plan"):
        card_title(f"{len(shown)} orders, {shown.order_quantity.sum():,} units",
                   "Most urgent first. Click a column to sort.")
        number = st.column_config.NumberColumn
        st.dataframe(
            shown[["store", "category", "status", "days_covered", "lead_time_days", "on_hand", "on_order",
                   "expected_demand", "safety_stock", "order_quantity"]].assign(
                category=shown.category.str.capitalize()),
            hide_index=True, width="stretch", height=560,
            column_config={
                "store": number("Store", format="%d"), "category": "Category", "status": "Stock status",
                "days_covered": st.column_config.ProgressColumn("Days covered", min_value=0, max_value=14, format="%d",
                                                                color=AMBER),
                "lead_time_days": number("Lead time (days)"), "on_hand": number("On hand", format="localized"),
                "on_order": number("On order", format="localized"),
                "expected_demand": number("Expected demand", format="%,.0f"),
                "safety_stock": number("Safety stock", format="%,.0f"),
                "order_quantity": number("Order", format="localized")})
