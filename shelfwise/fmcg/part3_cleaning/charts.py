"""Figure that shows why sales are not demand."""

import matplotlib.dates as mdates
import pandas as pd

from ..common.charts import ALERT, EDGE, INK, NEUTRAL, OURS, legend_above, plt, save
from ..common.settings import DATES, KEY


def typical_example(panel, days=35):
    """The last five weeks before the selection window, for the fresh series with a typical number of stockouts."""
    end = DATES["selection_start"]
    recent = panel[(panel.category == "fresh") & (panel.date <= end) & (panel.date > end - pd.Timedelta(days=days))]
    count = recent.groupby("store").stockout.sum().sort_values()
    return recent[recent.store == count.index[len(count) // 2]]


def plot_recovery(panel, truth):
    """Sales, recovered demand and the simulated truth for one typical series."""
    rows = typical_example(panel).merge(truth[[*KEY, "demand_true"]], on=KEY)
    rows = rows[rows.open == 1].fillna({"units_sold": 0})
    estimated = rows[rows.demand_source != "observed"]
    fig, ax = plt.subplots(figsize=(8.6, 3.0))
    ax.bar(rows.date, rows.units_sold, width=0.8, color=NEUTRAL, label="Units sold", **EDGE)
    ax.bar(estimated.date, estimated.demand - estimated.units_sold, bottom=estimated.units_sold, width=0.8,
           color="#A9C4E4", hatch="///", label="Recovered demand", **{**EDGE, "edgecolor": OURS})
    ax.plot(rows.date, rows.demand_true, "o", color=ALERT, ms=5, markeredgecolor=INK, markeredgewidth=0.6,
            label="True demand (simulated)")
    ax.set_ylabel("Units per day")
    ax.xaxis.set_major_locator(mdates.WeekdayLocator(mdates.MO))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
    legend_above(ax, 3)
    save(fig, "demand_recovery")
