"""Figures for the monitoring replays."""

import matplotlib.dates as mdates
import pandas as pd

from ..common.charts import ALERT, EDGE, GREY, NEUTRAL, OURS, SALMON, SAND, legend_above, plt, save
from ..common.settings import CONFIG

LIMITS = CONFIG["monitoring"]
ALERT_COLORS = {"model": SAND, "data": SALMON}
PANELS = [("wape_ratio", "WAPE ratio", [LIMITS["wape_ratio_limit"]]),
          ("bias", "Bias", [-LIMITS["bias_limit"], LIMITS["bias_limit"]]),
          ("psi_input", "Input PSI", [LIMITS["psi_alert"]])]


def plot_scenarios(signals):
    """WAPE ratio, bias and input PSI for every scenario. Shading shows alert days."""
    scenarios = list(signals.scenario.unique())
    fig, axes = plt.subplots(3, 3, figsize=(10, 4.9), sharex=True, sharey="row")
    for column, scenario in enumerate(scenarios):
        days = signals[signals.scenario == scenario]
        axes[0, column].set_title(scenario.capitalize())
        for ax, (name, label, limits) in zip(axes[:, column], PANELS):
            for day in days[days.status.isin(ALERT_COLORS)].itertuples():
                ax.axvspan(day.date, day.date + pd.Timedelta(days=1), lw=0, color=ALERT_COLORS[day.status], alpha=0.45)
            for limit in limits:
                ax.axhline(limit, color=ALERT, ls="--", lw=1.4)
            ax.plot(days.date, days[name], color=OURS, lw=2.4)
            if column == 0:
                ax.set_ylabel(label)
            ax.xaxis.set_major_locator(mdates.WeekdayLocator(interval=2))
            ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
    fig.align_ylabels(axes[:, 0])
    handles = [plt.Line2D([], [], color=ALERT, ls="--", lw=1.6, label="Limit"),
               plt.Rectangle((0, 0), 1, 1, color=SAND, alpha=0.6, label="Alert: check the model"),
               plt.Rectangle((0, 0), 1, 1, color=SALMON, alpha=0.6, label="Alert: repair the data")]
    fig.tight_layout()
    fig.legend(handles=handles, ncols=3, loc="lower center", bbox_to_anchor=(0.5, -0.05))
    save(fig, "monitoring_scenarios")


def plot_psi_example(table):
    """Reference against recent shares for each bin. The bin that contributes most is blue."""
    fig, ax = plt.subplots(figsize=(8.2, 3.4))
    position = range(len(table))
    top = table.contribution.idxmax()
    ax.bar([p - 0.2 for p in position], 100 * table.p_ref, width=0.4, color=NEUTRAL, label="Reference period", **EDGE)
    bars = ax.bar([p + 0.2 for p in position], 100 * table.p_now, width=0.4, color="#A9C4E4", label="Last 14 days",
                  **EDGE)
    bars[top].set_facecolor(OURS)
    ax.annotate(f"adds {table.contribution[top]:.2f}\nto the PSI", (top + 0.2, 100 * table.p_now[top]),
                xytext=(-92, -30), textcoords="offset points", color=OURS, fontweight="bold",
                arrowprops={"arrowstyle": "->", "color": OURS, "lw": 1.6})
    ax.axhline(0, color=GREY, lw=1)
    ax.set(xlabel="Bin of demand / normal level (low to high)", ylabel="Share of days (%)")
    ax.set_xticks(position, [str(p + 1) for p in position])
    legend_above(ax, 2)
    save(fig, "psi_example")
