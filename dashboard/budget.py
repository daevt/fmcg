"""Budget-constrained plan for the active Streamlit session."""

import pandas as pd
import streamlit as st

from dashboard.display import CATEGORIES, get, insight, metrics, title


def budget_planner():
    previous = st.session_state.get("budget_plan", {})
    defaults = previous.get("assumptions", {})
    with st.form("network_budget", border=True):
        title(
            "Network limits",
            "Setup is charged once per changed store. Early deliveries are charged per order. "
            "The expiry limit is relative to standard 1× stock across all stores.",
        )
        a, b, c = st.columns(3)
        budget = a.number_input("Setup budget", 0.0, 1e7, defaults.get("budget", 10000.0), 500.0)
        investment = b.number_input("Setup per store", 0.0, 1e7, defaults.get("investment", 500.0), 50.0)
        express = c.number_input("Per early delivery", 0.0, 1e7, defaults.get("express_fee", 0.0), 5.0)
        stores = a.number_input("Max stores changed", 0, 20, defaults.get("max_stores", 20))
        target = b.number_input(
            "Cycle service target (%)", 0.0, 100.0, defaults.get("target", 0.95) * 100, 0.5
        )
        expiry = c.number_input(
            "Max expiry (% of standard)", 0.0, 500.0, defaults.get("expiry_ratio", 1.0) * 100, 5.0
        )
        submitted = st.form_submit_button("Optimize plan", type="primary")
    if submitted:
        inputs = {
            "budget": budget,
            "investment": investment,
            "express_fee": express,
            "max_stores": stores,
            "target": target / 100,
            "expiry_ratio": expiry / 100,
        }
        st.session_state.pop("budget_plan", None)
        with st.spinner("Comparing replenishment policies…"):
            result = get("analysis/budget", payload=inputs)
        if result["status"] == "infeasible":
            st.warning(
                "No plan meets the setup, store and expiry limits together. Relax a limit and try again."
            )
            return
        st.session_state.budget_plan = result
    plan = st.session_state.get("budget_plan")
    if not plan:
        st.caption("Optimize to select rules on 16 weeks and measure the same rules on the next eight.")
        return
    source, test = plan["selection"], plan["test"]
    terms = plan["assumptions"]
    title(
        "Last solved plan",
        f"Setup budget {terms['budget']:,.2f} · {terms['investment']:,.2f} per store · "
        f"{terms['express_fee']:,.2f} per early order · up to {terms['max_stores']} stores · "
        f"{terms['target']:.1%} service · expiry cap {plan['expiry_cap']:,} units in selection.",
    )
    if not plan["target_feasible"]:
        st.warning(
            f"The requested service was infeasible. The highest attainable selection service was "
            f"{source['service']:.2%}. The plan maximizes net savings at that level."
        )
    metrics(
        [
            ("Stores changed", f"{test['changed_stores']} / 20", None, "off"),
            ("Setup cost", f"{test['invested']:,.2f}", None, "off"),
            (
                "Test cycle service",
                f"{test['service']:.2%}",
                f"{(test['service'] - terms['target']) * 100:+.2f} pp vs target",
                "normal",
            ),
            ("Test net savings", f"{test['net']:+,.2f}", None, "off"),
        ]
    )
    roi = f"{test['roi']:+.1%}" if test["roi"] is not None else "N/A"
    insight(
        "Eight-week outcome",
        f"Projected net savings were {plan['expected_net']:+,.2f} using half of the 16-week operating difference. "
        f"On the next eight weeks, {test['gross']:+,.2f} operating savings less setup gave "
        f"{test['net']:+,.2f} net savings and {roi} ROI.",
    )
    rows = []
    for label, data in [("Selection · 16 weeks", source), ("Test · 8 weeks", test)]:
        for prefix, rule in [("base_", "Standard"), ("", "Budget plan")]:
            rows.append(
                {
                    "Period": label,
                    "Policy": rule,
                    "Service": f"{data[prefix + 'service']:.2%}",
                    "Unfilled units": int(data[prefix + "lost"]),
                    "Expired units": int(data[prefix + "expired"]),
                    "Early orders": int(data[prefix + "express_orders"]),
                    "Operating cost": round(data[prefix + "cost"], 2),
                }
            )
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    title(
        "Store decisions",
        "Use Budget plan in Demand Forecasting to size an order. Operating savings below include early delivery fees. "
        "Setup is shared across product groups.",
    )
    table = pd.DataFrame(plan["rules"]).sort_values(["changed", "store"], ascending=[False, True])
    table["category"] = table.category.map(CATEGORIES)
    table["multiplier"] = table.multiplier.map(lambda value: f"{value:g}×")
    st.dataframe(
        table[
            [
                "store",
                "category",
                "changed",
                "multiplier",
                "regular_lead",
                "lead",
                "express_orders",
                "gross",
            ]
        ]
        .rename(
            columns={
                "store": "Store",
                "category": "Product group",
                "changed": "Changed",
                "multiplier": "Reserve",
                "regular_lead": "Standard days",
                "lead": "Plan days",
                "express_orders": "Early orders",
                "gross": "Test operating savings",
            }
        )
        .round(2),
        hide_index=True,
        width="stretch",
    )
