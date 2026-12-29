"""Figures for the four EDA questions."""

import matplotlib.dates as mdates

from ..common.charts import ALERT, CATEGORY_COLORS, EDGE, GREY, NEUTRAL, OURS, SALMON, SAND, legend_above, plt, save

EVENT_COLORS = {"Christmas season": ALERT, "Next to a holiday closure": SAND, "Promotion": OURS, "Unexplained": NEUTRAL}


def plot_autocorrelation(table):
    fig, ax = plt.subplots(figsize=(8.2, 3.5))
    shown = table[table.lag > 0]
    colors = {7: SALMON, 14: OURS, 28: OURS}
    ax.bar(shown.lag, shown.acf, width=0.78, color=[colors.get(lag, NEUTRAL) for lag in shown.lag], **EDGE)
    ax.axhline(0, color=GREY, lw=1.2)
    for lag in colors:
        value = table.acf[lag]
        ax.annotate(f"{value:.2f}".replace("-", "−"), (lag, max(value, 0)), xytext=(0, 4), ha="center",
                    textcoords="offset points", fontweight="bold", color=ALERT if lag == 7 else OURS)
    ax.set(xlabel="Lag (days)", ylabel="Autocorrelation", xticks=range(7, 29, 7), ylim=(-0.32, 0.68))
    save(fig, "eda_autocorrelation")


def plot_decomposition(parts):
    fig, axes = plt.subplots(4, 1, figsize=(8.2, 5.8), sharex=True)
    colors = {"observed": GREY, "trend": OURS, "seasonal": OURS, "residual": ALERT}
    for ax, name in zip(axes, parts.columns):
        ax.plot(parts.index, parts[name], color=colors.get(name, OURS), lw=2.6 if name == "trend" else 1.1)
        ax.set_ylabel(name.capitalize())
    fig.align_ylabels(axes)
    axes[-1].xaxis.set_major_formatter(mdates.DateFormatter("%b\n%Y"))
    save(fig, "eda_decomposition")


def plot_promotion(uplift):
    fig, ax = plt.subplots(figsize=(8.2, 3.4))
    wide = uplift.pivot(index="store", columns="category", values="uplift").sort_values("fresh")
    for offset, category in ((-0.2, "fresh"), (0.2, "packaged")):
        color, mean = CATEGORY_COLORS[category], 100 * wide[category].mean()
        ax.bar([i + offset for i in range(len(wide))], 100 * wide[category], width=0.4, color=color,
               label=f"{category.capitalize()} (mean +{mean:.0f}%)", **EDGE)
    ax.set_xticks(range(len(wide)), wide.index, fontsize=10)
    ax.set(xlabel="Store", ylabel="Demand uplift (%)", xlim=(-0.7, len(wide) - 0.3))
    ax.legend(loc="upper left")
    save(fig, "eda_promotion")


def plot_outliers(flagged):
    fig, ax = plt.subplots(figsize=(8.2, 3.3))
    counts = flagged.groupby(["date", "event"]).size().unstack(fill_value=0)
    weekly = counts.resample("W").sum()
    bottom = 0
    for event in [e for e in EVENT_COLORS if e in weekly]:
        ax.bar(weekly.index, weekly[event], width=6.5, bottom=bottom, color=EVENT_COLORS[event], label=event,
               edgecolor="white", linewidth=0.3)
        bottom = bottom + weekly[event]
    ax.set_ylabel("Flagged days per week")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b\n%Y"))
    legend_above(ax, 4)
    save(fig, "eda_outliers")


def plot_abc_xyz(table):
    fig, ax = plt.subplots(figsize=(8.2, 3.8))
    for category, group in table.groupby("category"):
        ax.scatter(100 * group.share, group.cv, s=95, color=CATEGORY_COLORS[category], label=category.capitalize(),
                   edgecolor="#272727", linewidth=1)
    right = 100 * table.share.max() * 1.08
    for limit in (0.20, 0.30):
        ax.axhline(limit, color=GREY, lw=1.4, ls="--", zorder=0)
    for name, height in {"Z: volatile": 0.313, "Y: variable": 0.25, "X: steady": 0.15}.items():
        ax.text(right, height, name, ha="right", va="center", color=GREY, fontweight="bold")
    ax.set(xlabel="Share of revenue (%)", ylabel="Weekly variation (CV)", xlim=(0, right), ylim=(0.08, 0.335))
    legend_above(ax, 2, 0.98)
    save(fig, "eda_abc_xyz")
