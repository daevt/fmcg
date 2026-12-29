"""Shelfwise, the planner dashboard.   Start: streamlit run fmcg/part6_deployment/dashboard.py

This file only builds the frame: sidebar, header and page routing. The pages are in ui/.
"""

import sys
from datetime import date
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from fmcg.part6_deployment.service import PlanningService  # noqa: E402
from fmcg.part6_deployment.ui import planning, quality  # noqa: E402
from fmcg.part6_deployment.ui.style import CSS, LOGO, card, html  # noqa: E402

NAME = "Shelfwise"
EXPORT = ["store", "category", "status", "on_hand", "on_order", "lead_time_days", "expected_demand", "safety_stock",
          "order_quantity"]
st.set_page_config(page_title=f"{NAME} · demand and order planning", page_icon=":material/shelves:", layout="wide",
                   initial_sidebar_state=250)


@st.cache_resource
def get_service():
    return PlanningService()


@st.cache_data
def get_outlook(origin):
    return get_service().stock_outlook(origin)


def heading(eyebrow, title, subtitle):
    html(f'<div class="eyebrow">{eyebrow}</div><div class="title">{title}</div><div class="subtitle">{subtitle}</div>')


def planning_page(show, crumb, title, subtitle):
    """Pages that depend on the order date share the date picker and the download button."""
    def page():
        service = get_service()
        dates = service.origins[::-1]
        if "order_date" not in st.session_state:
            st.session_state.order_date = st.session_state.get("last_date", dates[0])
        text, pick, download = st.columns([3.2, 1.2, 1], vertical_alignment="bottom")
        origin = pick.selectbox("Order date", dates, key="order_date", format_func=lambda d: f"{d:%a %d %b %Y}")
        st.session_state.last_date = origin                     # survives a visit to pages without the picker
        with text:
            heading(f"Planning / {crumb}", title, subtitle)
        outlook = get_outlook(origin)
        position = service.origins.index(origin)
        previous = get_outlook(service.origins[position - 1]) if position else None
        download.download_button("Download plan", outlook[EXPORT].to_csv(index=False), f"orders_{origin.date()}.csv",
                                 type="primary", icon=":material/download:", width="stretch")
        show(service, outlook, previous, origin)
    return page


def quality_page(show, crumb, title, subtitle):
    def page():
        heading(f"Model quality / {crumb}", title, subtitle)
        show()
    return page


def sidebar(pages, current):
    model = get_service().card
    trained = f"{date.fromisoformat(model['trained_until']):%d %B %Y}"
    with st.sidebar:
        html(f'<div class="brand">{LOGO}{NAME}</div>')
        for page in pages:
            with st.container(key="active" if page is current else f"link_{page.url_path or 'home'}"):
                st.page_link(page)
        html('<div style="height:1.5rem"></div>')
        with card("model"):
            html(f'<div class="card-title">Live model</div><div class="card-note">{model["champion"]}, trained until '
                 f'{trained}.<br><br>Revenue is real (Rossmann). Units, stock and costs are simulated.</div>')


def main():
    html(CSS)
    pages = [
        st.Page(planning_page(planning.overview, "Overview", "Here's your order plan for the week",
                              "See what runs out, what to order and when it arrives"),
                title="Overview", icon=":material/home:", url_path="overview", default=True),
        st.Page(planning_page(planning.forecast_and_order, "Forecast & order", "How much should one store order?",
                              "Check one store and category before you order"),
                title="Forecast & order", icon=":material/monitoring:", url_path="forecast"),
        st.Page(planning_page(planning.order_plan, "Order plan", "All orders for this Friday",
                              "Filter, sort and download the full list"),
                title="Order plan", icon=":material/list_alt:", url_path="plan"),
        st.Page(quality_page(quality.performance, "Performance", "Does the plan pay off?",
                             "Results on eight test weeks that no decision had seen"),
                title="Performance", icon=":material/bar_chart:", url_path="performance"),
        st.Page(quality_page(quality.monitoring, "Monitoring", "Can we still trust the forecast?",
                             "Replay a normal period, a change in demand and a broken data feed"),
                title="Monitoring", icon=":material/monitor_heart:", url_path="monitoring"),
    ]
    current = st.navigation(pages, position="hidden")
    sidebar(pages, current)
    current.run()


main()
