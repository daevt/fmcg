"""Run with python -m streamlit run dashboard/app.py from the checkout root."""

from pathlib import Path

import streamlit as st

from dashboard.business import finance, simulator
from dashboard.display import get
from dashboard.monitor import monitor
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
            "Single-order simulation using the frozen champion, a 1× buffer and reference stock. "
            "Adjust stock to test a different order."
        ),
    ),
    "Inventory Optimization": (
        inventory,
        "Inventory policy comparison",
        (
            "Separate weekly replay with model refits. The model choice and buffer multiplier "
            "stay fixed after selection."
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
        "Follow one forecast horizon as demand becomes available in a historical replay.",
    ),
}


def main():
    st.set_page_config(
        page_title="FMCG | Demand planning", layout="wide", initial_sidebar_state="collapsed"
    )
    st.html(Path(__file__).with_name("theme.css"))
    demo = get("health").get("profile") == "demo"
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
            "Independent synthetic demo. All data was generated for this demonstration. "
            if demo
            else "Rossmann store turnover underlies the research scenario. "
        )
        + "Product units, stock balances and monetary "
        "costs are simulated. Cycle service measures the share of weekly cycles with no unmet demand."
    )


if __name__ == "__main__":
    main()
