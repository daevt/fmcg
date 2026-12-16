"""Development-period diagnostics. Each chart is usable in the report or notebook."""

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import TwoSlopeNorm

INK, GREEN, ORANGE = "#18373B", "#00786E", "#BD5922"
COLORS = {"short_life": GREEN, "long_life": ORANGE}
LABELS = {"short_life": "Short life", "long_life": "Long life"}
WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def _style(axes):
    for ax in np.atleast_1d(axes).ravel():
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.spines["bottom"].set_color("#C4D4D1")
        ax.set_axisbelow(True)
        ax.grid(axis="y", color="#E0E9E7", linewidth=0.65)
        ax.tick_params(length=0, pad=6, colors=INK)


def _save(figure, folder, name):
    figure.savefig(folder / f"eda_{name}.png", dpi=155, bbox_inches="tight", facecolor="white")
    plt.close(figure)


def _dates(axis):
    axis.xaxis.set_major_locator(mdates.MonthLocator(interval=3))
    axis.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))


def _trend(folder, table):
    fig, axes = plt.subplots(3, 1, figsize=(10.5, 6), sharex=True, layout="constrained")
    _style(axes)
    fig.suptitle("Daily demand across stores, averaged over complete periods", color=INK, weight="bold")
    for ax, period in zip(axes, ("day", "week", "month")):
        for category, data in table[table.period.eq(period)].groupby("category"):
            ax.plot(
                data.date,
                data.daily_average,
                color=COLORS[category],
                label=LABELS[category],
                lw=0.8 if period == "day" else 1.8,
                alpha=0.75 if period == "day" else 1,
            )
        ax.set_ylabel({"day": "Day", "week": "Week", "month": "Month"}[period] + "\nunits/day")
    axes[0].legend(frameon=False, ncol=2, loc="upper right", bbox_to_anchor=(1, 1.22))
    _dates(axes[-1])
    _save(fig, folder, "trend")


def _patterns(folder, d, pairs):
    active = d[d.open.eq(1)]
    ratio = active.pivot_table(values="demand_units", index=["store", "category"], columns="weekday")
    ratio = ratio.div(active.groupby(["store", "category"]).demand_units.mean(), axis=0)
    ratio = ratio.reindex(columns=range(7))
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(11.4, 6), width_ratios=(1.35, 1), layout="constrained")
    _style(bx)
    image = ax.imshow(ratio, aspect="auto", cmap="BrBG", norm=TwoSlopeNorm(1, 0.55, 1.45))
    ax.set(
        xticks=range(7),
        xticklabels=WEEKDAYS,
        yticks=np.arange(0, len(ratio), 2) + 0.5,
        yticklabels=ratio.index.get_level_values("store")[::2],
        ylabel="Store ID",
    )
    ax.set_title("Open-day demand relative to each series mean", fontsize=11, weight="bold")
    ax.set_xlabel(
        "Each pair shows long life above short life. White cells lack trading days.", fontsize=9
    )
    fig.colorbar(image, ax=ax, shrink=0.7, label="Ratio")
    for i, category in enumerate(("short_life", "long_life")):
        series = (
            pairs[pairs.category.eq(category)].groupby("weekday").gap_units.median().reindex(range(7))
        )
        bx.barh(
            np.arange(7) + 0.34 * (i - 0.5),
            series,
            height=0.32,
            color=COLORS[category],
            label=LABELS[category],
        )
    bx.set(yticks=range(7), yticklabels=WEEKDAYS, xlabel="Median difference in modeled units/day")
    bx.invert_yaxis()
    bx.set_title("Promotion minus regular day", fontsize=11, weight="bold")
    bx.legend(frameon=False, loc="lower right")
    _save(fig, folder, "patterns")


def _series(folder, table, corr, summary):
    label = f"Store {summary['sample_store']}  ·  {LABELS[summary['sample_category']]}"
    fig, axes = plt.subplots(4, 1, figsize=(10.2, 6.8), sharex=True, layout="constrained")
    _style(axes)
    fig.suptitle(f"Weekly decomposition in units per day  |  {label}", weight="bold", color=INK)
    for ax, field, color in zip(
        axes, ("units", "trend", "seasonal", "residual"), (INK, GREEN, GREEN, ORANGE)
    ):
        ax.plot(table.date, table[field], color=color, lw=0.8 if field != "trend" else 1.4)
        ax.set_ylabel(field.capitalize())
    _dates(axes[-1])
    _save(fig, folder, "stl")
    fig = plt.figure(figsize=(10.5, 5.1), layout="constrained")
    grid = fig.add_gridspec(2, 2, height_ratios=(1.15, 1))
    top = fig.add_subplot(grid[0, :])
    lower = [fig.add_subplot(grid[1, i]) for i in range(2)]
    _style([top, *lower])
    fig.suptitle(f"Rolling averages and dependence  |  {label}", weight="bold", color=INK)
    top.plot(table.date, table.mean_7, color=GREEN, lw=1.1, label="7 days")
    top.plot(table.date, table.mean_28, color=ORANGE, lw=1.7, label="28 days")
    top.set_ylabel("Units/day")
    top.legend(frameon=False, ncol=2)
    _dates(top)
    for ax, key in zip(lower, ("acf", "pacf")):
        bars = corr.loc[corr.lag.gt(0)]
        ax.bar(bars.lag, bars[key], color=np.where(bars.lag.mod(7).eq(0), ORANGE, GREEN), width=0.75)
        ax.axhline(0, color=INK, lw=0.6)
        ax.set(xticks=[1, 7, 14, 21, 28], xlabel="Lag in days", ylabel=key.upper())
    _save(fig, folder, "dependence")


def _anomalies(folder, d, table, summary):
    fig, ax = plt.subplots(figsize=(10.3, 3.8), layout="constrained")
    _style(ax)
    store, category = summary["sample_store"], summary["sample_category"]
    sample = d[d.store.eq(store) & d.category.eq(category)]
    ax.plot(sample.date, sample.demand_units, color="#94AAA8", lw=0.85, label="Demand")
    select = table[table.store.eq(store) & table.category.eq(category)]
    for event, color, marker in (("peak", ORANGE, "^"), ("trough", GREEN, "v"), ("closed", INK, ".")):
        part = select[select.event.eq(event)]
        ax.scatter(
            part.date, part.demand_units, color=color, marker=marker, s=23, label=event.capitalize()
        )
    ax.set(ylabel="Units/day")
    ax.set_title(
        f"Trading-day outliers and closures  |  Store {store}  ·  {LABELS[category]}",
        color=INK,
        weight="bold",
        pad=20,
    )
    ax.legend(frameon=False, ncol=4, loc="upper left", bbox_to_anchor=(0, 1.08))
    _dates(ax)
    _save(fig, folder, "anomalies")


def render(folder, d, tables, summary):
    with plt.rc_context({"axes.labelcolor": INK, "text.color": INK, "font.size": 9.5}):
        _trend(folder, tables["trend"])
        _patterns(folder, d, tables["promo_matched"])
        _series(folder, tables["components"], tables["correlations"], summary)
        _anomalies(folder, d, tables["anomalies"], summary)
