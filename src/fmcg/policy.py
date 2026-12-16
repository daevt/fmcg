"""Score complete review cycles and lock decisions without future outcomes."""

import json

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from .inventory import BY, KEY
from .paths import CONFIG, FIG, OUT

METRICS = ["demand", "sold", "lost", "expired", "holding_cost", "expiry_cost", "shortage_cost"]


def score(frame, keys):
    valid = frame[frame.eligible].copy()
    if valid.empty:
        raise ValueError("No complete observed review weeks")
    valid["stockout"] = (valid.lost > 0) & (valid.open == 1)
    # Keep weeks from different stores separate when pooling by category.
    cycle_keys = list(dict.fromkeys([*keys, *KEY, "cycle"]))
    weeks = valid.groupby(cycle_keys, as_index=False)[METRICS + ["stockout", "open"]].sum()
    weeks["served"] = weeks.lost.eq(0).astype(int)
    weeks["cycles"] = 1
    s = weeks.groupby(keys, as_index=False)[METRICS + ["served", "cycles", "stockout", "open"]].sum()
    s["cost"] = s.holding_cost + s.expiry_cost + s.shortage_cost
    s["service"] = s.served / s.cycles
    s["fill_rate"] = s.sold / s.demand.replace(0, np.nan)
    s["stockout_rate"] = s.stockout / s.open.replace(0, np.nan)
    return s


def choose(scores, target=CONFIG["service_target"]):
    candidates = scores[(scores.phase == "selection") & (scores.scenario == "base")].copy()
    if candidates.empty:
        raise ValueError("Missing selection results")
    candidates["meets_target"] = candidates.service >= target
    candidates["priority"] = np.where(candidates.meets_target, 1.0, candidates.service)
    return (
        candidates.sort_values(
            ["category", "priority", "cost", "expired", "model", "multiplier"],
            ascending=[True, False, True, True, True, True],
        )
        .drop_duplicates("category")
        .drop(columns="priority")
        .reset_index(drop=True)
    )


def contrast(table, choices, champion):
    selected = table.merge(
        choices[["category", "model", "multiplier"]],
        on=["category", "model", "multiplier"],
        validate="many_to_one",
    )
    ref = table[table.model.eq(champion) & table.multiplier.eq(1)]
    fields = ["cost", "lost", "expired", "service", "fill_rate"]
    paired = selected.merge(
        ref[KEY + fields].rename(columns={c: "base_" + c for c in fields}), on=KEY, validate="one_to_one"
    )
    if len(paired) != len(ref):
        raise ValueError("Incomplete store comparison")
    for k in fields:
        paired["delta_" + k] = paired[k] - paired["base_" + k]
    return paired


def lock_pilot(selection, weeks=16):
    eligible = selection[
        (selection.delta_lost < 0)
        & (selection.delta_expired <= 0)
        & (selection.delta_cost <= 0)
        & (selection.cycles == weeks)
    ]
    if eligible.empty:
        return None
    row = eligible.sort_values(["delta_lost", "delta_cost", *KEY]).iloc[0]
    return {
        "store": int(row.store),
        "category": row.category,
        "model": row.model,
        "multiplier": float(row.multiplier),
        "selection_change_lost": int(row.delta_lost),
        "selection_change_cost": float(row.delta_cost),
    }


def optimize():
    ledger = pd.read_parquet(OUT / "inventory_ledger.parquet")
    meta = json.loads((OUT / "model_manifest.json").read_text())
    champ = meta["champion"]
    grid = ledger[ledger.scenario.isin(["base", "delay", "penalty"])]
    keys = BY + ["category"]
    # Lock choices and site on the first window before scoring the later one.
    selection = grid[grid.phase.eq("selection")]
    dev = score(selection, keys)
    choices = choose(dev)
    choices.to_csv(OUT / "choices.csv", index=False)
    first = score(selection[selection.scenario.eq("base")], ["model", "multiplier", *KEY])
    pilot = lock_pilot(contrast(first, choices, champ))
    (OUT / "pilot.json").write_text(json.dumps(pilot, indent=2), encoding="utf-8")
    test = grid[grid.phase.eq("test")]
    evaluated = score(test, keys)
    grid_scores = pd.concat([dev, evaluated], ignore_index=True)
    grid_scores.to_csv(OUT / "policies.csv", index=False)
    daily = score(test[test.scenario.eq("base")], ["model", "multiplier", *KEY])
    paired = contrast(daily, choices, champ)
    paired["action"] = "Keep reference"
    investigate = (paired.delta_lost > 0) | (paired.delta_cost > 0) | (paired.delta_expired > 0)
    paired.loc[investigate, "action"] = "Review cost and waste"
    paired["pilot"] = False
    if pilot:
        site = paired.store.eq(pilot["store"]) & paired.category.eq(pilot["category"])
        paired.loc[site, "pilot"] = True
        verified = site & ~investigate & paired.delta_lost.lt(0) & paired.cycles.eq(8)
        paired.loc[site, "action"] = "Investigate before pilot"
        paired.loc[verified, "action"] = "Test at this store"
    paired.to_csv(OUT / "recommendations.csv", index=False)
    control = ledger[
        ledger.phase.eq("test")
        & (
            ledger.scenario.eq("control")
            | (ledger.scenario.eq("base") & ledger.model.eq(champ) & ledger.multiplier.eq(1))
        )
    ]
    score(control, ["model", "category"]).to_csv(OUT / "fixed_buffer_comparison.csv", index=False)
    return choices, paired


def impact():
    s = pd.read_csv(OUT / "policies.csv")
    r = pd.read_csv(OUT / "recommendations.csv")
    choices = pd.read_csv(OUT / "choices.csv")
    fig, axes = plt.subplots(1, 2, figsize=(11, 4), layout="constrained")
    for ax, (cat, g) in zip(
        axes, s[s.phase.eq("selection") & s.scenario.eq("base")].groupby("category"), strict=True
    ):
        for color, (model, sub) in zip(["#087e80", "#b04c29"], g.groupby("model"), strict=True):
            sub = sub.sort_values("multiplier")
            ax.plot(sub.cost / 1000, sub.service * 100, "o-", label=model.replace("_", " "), color=color)
        picked = choices[choices.category.eq(cat)].iloc[0]
        ax.scatter(
            picked.cost / 1000,
            picked.service * 100,
            s=130,
            facecolors="none",
            edgecolors="#122d47",
            label="Locked choice",
            zorder=4,
        )
        ax.axhline(95, color="#687788", ls="--", lw=1)
        ax.set(
            title=cat.replace("_", " ").title(),
            xlabel="Simulated cost (thousands)",
            ylabel="Cycles served (%)",
            ylim=(0, 103),
        )
        ax.legend(frameon=False, fontsize=8)
        ax.spines[["top", "right"]].set_visible(False)
    fig.savefig(FIG / "cost_service.png", dpi=180)
    plt.close(fig)
    p = r.groupby("store", as_index=False).lost.sum().sort_values("lost", ascending=False)
    p["cumulative"] = p.lost.cumsum() / max(1, p.lost.sum())
    p.to_csv(OUT / "pareto.csv", index=False)
    fig, ax = plt.subplots(figsize=(10, 3.6), layout="constrained")
    x = np.arange(len(p))
    ax.bar(x, p.lost, color="#174768")
    ax.set(xticks=x, xticklabels=p.store.astype(str), xlabel="Store", ylabel="Unserved units")
    right = ax.twinx()
    right.plot(x, p.cumulative * 100, "o-", color="#be5729", ms=4)
    right.set(ylabel="Cumulative share (%)", ylim=(0, 105))
    fig.savefig(FIG / "pareto.png", dpi=180)
    plt.close(fig)
    return r.groupby("category")[
        ["cost", "base_cost", "lost", "base_lost", "expired", "base_expired"]
    ].sum()
