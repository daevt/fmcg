"""Run with python -m streamlit run dashboard/app.py from the checkout root."""

from pathlib import Path

import streamlit as st

from dashboard.business import finance, simulator
from dashboard.display import get
from dashboard.monitor import monitor
from dashboard.performance import performance
from dashboard.planning import demand, forecasting, inventory, overview

SECTIONS = {
    "Executive Overview": (
        overview,
        "Weekly replenishment",
        "Store-specific policies on the eight test weeks compared with a 1× safety-stock buffer. Charges exclude setup and express fees.",
    ),
    "Demand Analysis": (
        demand,
        "Demand and availability",
        "Explore weekday patterns, promotions and the difference between demand and sales.",
    ),
    "Demand Forecasting": (
        forecasting,
        "Plan a weekly order",
        (
            "Compare the standard reserve, the store rule and your own order settings "
            "using the same forecast and inventory."
        ),
    ),
    "Model Performance": (
        performance,
        "Forecast accuracy",
        "Compare three models on the same held-out forecasts. Each forecast counts once at its own horizon.",
    ),
    "Inventory Optimization": (
        inventory,
        "Inventory policy comparison",
        (
            "Compare the original policies or build a network plan within a setup budget. "
            "Each plan is evaluated on the following eight weeks."
        ),
    ),
    "Financial Analysis": (
        finance,
        "Investment and returns",
        "Reprice the eight-week comparison. Setup is charged once per changed store.",
    ),
    "What-if Simulator": (
        simulator,
        "Test an operating decision",
        "Compare weekly policies or size a single order. Changes apply only in this session.",
    ),
    "Model Monitoring": (
        monitor,
        "Forecast reliability",
        "Compare issued forecasts with historical releases or import actual sales for this session.",
    ),
}


def main():
    st.set_page_config(
        page_title="FMCG | Demand planning", layout="wide", initial_sidebar_state="collapsed"
    )
    st.html(Path(__file__).with_name("theme.css"))
    health = get("health")
    demo = health.get("profile") == "demo"
    if st.session_state.get("budget_plan", {}).get("model_version") != health.get("version"):
        st.session_state.pop("budget_plan", None)
    st.html(
        """
        <div class="brand">
          <svg width="31" height="31" viewBox="0 0 32 32" aria-hidden="true">
            <rect width="32" height="32" rx="8" fill="#163852"/>
            <path d="M7 22V17H11V22ZM14 22V12H18V22ZM21 22V7H25V22Z" fill="#8AE0CD"/>
          </svg>
          <b>FMCG</b><span>Demand planning</span><small>Historical simulation</small>
        </div>
    """.replace("Historical simulation", "Synthetic Demo Data" if demo else "Historical simulation")
    )
    section = st.segmented_control(
        "Workspace",
        list(SECTIONS),
        default=next(iter(SECTIONS)),
        key="navigation",
        label_visibility="collapsed",
        width="stretch",
    )
    view, headline, description = SECTIONS[section or next(iter(SECTIONS))]
    st.title(headline, anchor=False)
    st.caption(description)
    view()
    st.caption(
        (
            "Synthetic demo. The example dataset is independently generated. "
            if demo
            else "Rossmann store turnover underlies the research scenario. "
        )
        + "Stock balances and costs are simulated. Cycle service measures the share of weekly cycles with no unmet demand."
    )


if __name__ == "__main__":
    main()
