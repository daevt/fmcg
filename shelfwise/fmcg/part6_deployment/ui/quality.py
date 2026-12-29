"""Pages for the analytics team: how good the model and the policy are, and daily monitoring."""

import pandas as pd
import streamlit as st

from ...common.settings import CONFIG
from ..service import BUNDLE
from . import charts
from .style import AMBER, GREEN, INK, MUTED, RED, card, card_title, html, item, kpi

LIMITS = CONFIG["monitoring"]
CURRENT, PROPOSED = "Current practice", "Proposed policy"
SCENARIOS = {"normal": "Normal operation", "demand shift": "Demand shift", "promo feed": "Broken promotion feed"}


# ------------------------------------------------------------------ performance
def performance():
    models = pd.read_csv(BUNDLE / "model_test.csv")
    policies = pd.read_csv(BUNDLE / "policy_test.csv").set_index("policy")
    now, new, best = policies.loc[CURRENT], policies.loc[PROPOSED], models.iloc[0]

    cells = st.columns(4)
    with cells[0]:
        kpi("Forecast error (WAPE)", f"{best.WAPE:.1f}%", f"Best of six models: {best.model}")
    with cells[1]:
        kpi("Weeks without stockout", f"{new.service:.1%}", f"Current practice: {now.service:.1%}", new.service)
    with cells[2]:
        kpi("Units lost", f"{new.lost:,.0f}", f"Current practice: {now.lost:,.0f}", new.lost / now.lost)
    with cells[3]:
        share = new.total_cost / now.total_cost
        kpi("Total cost", f"{new.total_cost:,.0f} €", f"{1 - share:.0%} below current practice", share)

    left, right = st.columns(2)
    with left, card("models"):
        card_title("Forecast error by model", "WAPE on the test window: units missed per 100 demanded, lower is better")
        ranked = models.sort_values("WAPE", ascending=False)
        charts.ranked_bars(ranked.model, ranked.WAPE, best.model, "models", "%")
    with right, card("policies"):
        card_title("Cost by ordering policy", "Shortage + waste + holding on the test window, thousand €")
        names = {CURRENT: CURRENT, "Moving average + safety stock": "Moving average + safety",
                 f"{best.model}, no buffer": f"{best.model}, no safety stock", PROPOSED: f"{best.model} + safety stock"}
        cost = (policies.total_cost.loc[list(names)] / 1000).rename(names).sort_values(ascending=False)
        charts.ranked_bars(cost.index, cost.values, names[PROPOSED], "policies")
        html('<div class="card-note">Orders and demand are replayed for 8 weeks. Units, stock and costs are '
             'simulated, so the comparison counts, not the exact amount.</div>')
    with st.expander("All metrics as tables"):
        st.dataframe(models.drop(columns="n").round(2), hide_index=True, width="stretch")
        st.dataframe(policies.loc[list(names), ["service", "fill_rate", "lost", "expired", "total_cost"]].round(3),
                     width="stretch")


# ------------------------------------------------------------------ monitoring
def monitoring():
    path = BUNDLE / "monitoring_signals.csv"
    if not path.exists():
        st.info("Run part 7 to create the monitoring history: python run_pipeline.py --only 7")
        return
    table = pd.read_csv(path, parse_dates=["date"])
    pick, slide = st.columns([1.3, 1])
    scenario = pick.segmented_control("Replay", list(SCENARIOS), default="normal", format_func=SCENARIOS.get,
                                      key="scenario") or "normal"
    signals = table[table.scenario == scenario]
    days = list(signals.date.dt.date)
    chosen = slide.select_slider("Day", days, value=days[-1], format_func=lambda d: f"{d:%d %b}", key=f"day{scenario}")
    today = signals[signals.date == pd.Timestamp(chosen)].iloc[0]

    color, state = {"ok": (GREEN, "Healthy"), "watch": (MUTED, "Watch"), "model": (AMBER, "Check the model"),
                    "data": (RED, "Repair the data")}[today.status]
    with card("state"):
        html(item(state, f"{today.date:%A %d %B %Y}", today.action, "recommended action", color))

    worse = today.wape_ratio > LIMITS["wape_ratio_limit"]
    cells = st.columns(4)
    with cells[0]:
        kpi("Rolling WAPE", f"{today.wape:.1f}%", f"{today.wape_ratio:.2f}× the accepted level, "
            f"limit {LIMITS['wape_ratio_limit']}×", today.wape_ratio / 2, RED if worse else INK)
    with cells[1]:
        kpi("Bias", f"{today.bias:+.1%}", f"Limit ±{LIMITS['bias_limit']:.0%}", abs(today.bias) / 0.2,
            RED if abs(today.bias) > LIMITS["bias_limit"] else INK)
    with cells[2]:
        kpi("Interval coverage", f"{today.coverage:.0%}", f"Target 90%, limit {LIMITS['coverage_floor']:.0%}",
            today.coverage, RED if today.coverage < LIMITS["coverage_floor"] else INK)
    with cells[3]:
        kpi("Input drift (PSI)", f"{today.psi_input:.2f}", f"Limit {LIMITS['psi_alert']}, demand PSI "
            f"{today.psi_demand:.2f}", today.psi_input / 0.5, RED if today.psi_input >= LIMITS["psi_alert"] else INK)

    panels = [("wape_ratio", "Forecast error", "Rolling WAPE ÷ accepted WAPE", [LIMITS["wape_ratio_limit"]], 1, "×"),
              ("bias", "Bias", "(actual − forecast) ÷ actual", [-LIMITS["bias_limit"], LIMITS["bias_limit"]], 100, "%"),
              ("coverage", "Interval coverage", "Days inside the 90% interval", [LIMITS["coverage_floor"]], 100, "%"),
              ("psi_input", "Input drift", "PSI of the promotion and discount plan", [LIMITS["psi_alert"]], 1, "")]
    for start in (0, 2):
        for column, (name, title, note, limits, scale, suffix) in zip(st.columns(2), panels[start:start + 2]):
            with column, card(name):
                card_title(title, note)
                charts.signal(signals.date, scale * signals[name], [scale * limit for limit in limits], today.date,
                              name, suffix)
    html('<div class="card-note">All metrics use the last 14 days. Dashed red line: limit. An alert needs '
         f'{LIMITS["consecutive_days"]} days in a row and starts a review, not an automatic retraining.</div>')
