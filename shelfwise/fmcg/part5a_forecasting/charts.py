"""Figures for model accuracy and prediction intervals."""

import matplotlib.dates as mdates

from ..common.charts import EDGE, GREY, INK, MODEL_COLORS, OURS, legend_above, plt, save
from ..common.metrics import score_by

MARKERS = ["o", "s", "^", "D"]


def plot_model_comparison(selection, test):
    """WAPE of every model with a 95% store bootstrap interval. The best model is on top."""
    order = selection.model[::-1]
    fig, axes = plt.subplots(1, 2, figsize=(9.6, 3.5), sharey=True, sharex=True)
    for ax, table, title in zip(axes, (selection, test), ("Selection window (decides)", "Test window (confirms)")):
        table = table.set_index("model").loc[order]
        spread = [table.WAPE - table.WAPE_low, table.WAPE_high - table.WAPE]
        ax.barh(order, table.WAPE, xerr=spread, color=[MODEL_COLORS[m] for m in order], height=0.72,
                error_kw={"ecolor": INK, "capsize": 4, "elinewidth": 1.6, "capthick": 1.6}, **EDGE)
        for y, row in enumerate(table.itertuples()):
            best = y == len(table) - 1
            ax.text(row.WAPE_high + 0.8, y, f"{row.WAPE:.1f}", va="center", fontweight="bold" if best else "normal",
                    color=OURS if best else INK)
        ax.set(title=title, xlabel="WAPE (%), lower is better")
        ax.tick_params(axis="y", length=0)
    axes[0].set_xlim(0, 1.13 * max(selection.WAPE_high.max(), test.WAPE_high.max()))
    axes[0].get_yticklabels()[-1].set(fontweight="bold", color=OURS)
    fig.tight_layout(w_pad=2)
    save(fig, "model_comparison")


def plot_error_by_horizon(test_rows, models):
    """WAPE for each day ahead. A good direct model stays flat."""
    fig, ax = plt.subplots(figsize=(7, 4.1))
    for model, marker in zip(models, MARKERS):
        table = score_by(test_rows[test_rows.model == model], "horizon")
        first = model == models[0]
        ax.plot(table.horizon, table.WAPE, marker=marker, ms=7, color=MODEL_COLORS[model], label=model,
                markeredgecolor=INK, markeredgewidth=0.7, lw=3 if first else 2, zorder=3 if first else 2)
    ax.set(xlabel="Days ahead", ylabel="WAPE (%)", ylim=(0, None), xticks=range(1, 15))
    legend_above(ax, 2)
    save(fig, "model_error_by_horizon")


def plot_forecast_example(banded, store, category):
    """One series over the test window, using the forecasts issued 1 to 7 days ahead."""
    rows = banded[(banded.store == store) & (banded.category == category) & (banded.horizon <= 7)]
    rows = rows.sort_values("date")
    fig, ax = plt.subplots(figsize=(8.2, 3.6))
    ax.fill_between(rows.date, rows.lower, rows.upper, color="#C9DAEE", lw=0, label="90% interval")
    ax.plot(rows.date, rows.forecast, color=OURS, lw=2.6, label="Forecast")
    ax.plot(rows.date, rows.actual, "o", color="white", markeredgecolor=INK, markeredgewidth=1.4, ms=5.5,
            label="True demand")
    ax.plot(rows.date, rows.actual, color=GREY, lw=0.8, zorder=1)
    ax.set(ylabel="Units per day", ylim=(0, None))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
    legend_above(ax, 3)
    save(fig, "forecast_example")
