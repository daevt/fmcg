"""Figures for the service-cost trade-off and the policy comparison."""

from ..common.charts import ALERT, COST_COLORS, EDGE, INK, OURS, SALMON, SAND, plt, save
from ..common.settings import CONFIG

COST_LABELS = {"shortage_cost": "Shortage", "waste_cost": "Waste", "holding_cost": "Holding"}


def stack_costs(draw, positions, table, start, **style):
    """Stacked cost bars in thousand EUR. `start` is 'left' for horizontal and 'bottom' for vertical bars."""
    total = 0
    for column, label in COST_LABELS.items():
        part = table[column].to_numpy() / 1000
        draw(positions, part, **{start: total}, color=COST_COLORS[column], label=label, **EDGE, **style)
        total = total + part
    return total


def plot_tradeoff(options):
    """Stacked cost per buffer. The number on top is the service level; blue marks the choice."""
    fig, axes = plt.subplots(1, 2, figsize=(9.6, 4), sharey=True)
    for ax, (category, table) in zip(axes, options.groupby("category")):
        positions = range(len(table))
        total = stack_costs(ax.bar, positions, table, "bottom", width=0.72)
        for x, (row, cost) in enumerate(zip(table.itertuples(), total)):
            color = OURS if row.chosen else INK
            ax.text(x, cost + 5, f"{row.service:.0%}", ha="center", fontweight="bold", color=color)
            if row.chosen:
                ax.bar(x, cost, width=0.86, fill=False, edgecolor=OURS, lw=3.2)
        labels = [f"{q * 100:g}%" if q else "None" for q in table["quantile"]]
        ax.set_xticks(positions, labels)
        for tick, chosen in zip(ax.get_xticklabels(), table.chosen):
            tick.set(fontweight="bold" if chosen else "normal", color=OURS if chosen else INK)
        ax.set(title=category.capitalize(), xlabel="Safety quantile")
    axes[0].set(ylabel="Cost (thousand EUR)", ylim=(0, 1.12 * options.total_cost.max() / 1000))
    axes[1].legend(loc="upper right")
    fig.tight_layout(w_pad=2)
    save(fig, "policy_tradeoff")


def plot_policy_comparison(summary, names):
    """Service, lost and expired units, and cost of the compared policies. The proposal is the last bar."""
    table = summary.set_index("policy").loc[list(names)[::-1]]
    positions = range(len(table))
    fig, (service, units, cost) = plt.subplots(1, 3, figsize=(10.4, 3.5), sharey=True)

    colors = [OURS if policy == list(names)[-1] else "#D6DEE8" for policy in table.index[::-1]][::-1]
    service.barh(positions, 100 * table.service, color=colors, height=0.66, **EDGE)
    service.axvline(100 * CONFIG["service_target"], color=ALERT, ls="--", lw=1.8)
    for y, value in enumerate(100 * table.service):
        service.text(value - 3, y, f"{value:.1f}%", ha="right", va="center", fontweight="bold",
                     color="white" if colors[y] == OURS else INK)
    service.set(title="Weeks without stockout", xlabel="% (dashed: target)", xlim=(0, 105))

    for offset, column, color in ((0.18, "lost", SALMON), (-0.18, "expired", SAND)):
        values = table[column] / 1000
        units.barh([y + offset for y in positions], values, height=0.34, color=color, label=column.capitalize(), **EDGE)
        for y, value in enumerate(values):
            units.text(value + 1, y + offset, f"{value:.1f}", va="center", fontsize=11)
    largest = table[["lost", "expired"]].max().max() / 1000
    units.set(title="Units lost and expired", xlabel="Thousand units", xlim=(0, 1.18 * largest))

    total = stack_costs(cost.barh, positions, table, "left", height=0.66)
    for y, value in enumerate(total):
        cost.text(value + 6, y, f"{value:.0f}", va="center", fontweight="bold")
    cost.set(title="Total cost", xlabel="Thousand EUR", xlim=(0, 1.15 * total.max()))

    service.set_yticks(positions, [names[policy] for policy in table.index])
    service.get_yticklabels()[0 if colors[0] == OURS else -1].set(fontweight="bold", color=OURS)
    for ax in (service, units, cost):
        ax.tick_params(axis="y", length=0)
    for ax, columns in ((units, 2), (cost, 3)):
        ax.legend(ncols=columns, loc="upper center", bbox_to_anchor=(0.5, -0.24), columnspacing=0.9, handlelength=1,
                  handletextpad=0.4, fontsize=11)
    fig.tight_layout(w_pad=1.2)
    save(fig, "policy_comparison")
