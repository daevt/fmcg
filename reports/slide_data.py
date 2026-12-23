"""Assemble aggregate presentation evidence and exercise a local planning request."""

import json

import pandas as pd
import yaml
from decision_evidence import decisions

from api.main import ForecastInput, planning
from fmcg.paths import CFG, CONFIG, OUT


def load(name):
    return json.loads((OUT / f"{name}.json").read_text(encoding="utf-8"))


def csv(name):
    return pd.read_csv(OUT / f"{name}.csv")


def investment_case(finance, selection, *, cost=500):
    """Keep the site fixed across periods. Both product groups share one setup fee."""
    arm = finance.loc[finance.policy.eq("store") & finance.investment.eq(cost)]
    initial = arm.loc[arm.phase.eq("selection")]
    trial = arm.loc[arm.phase.eq("test")]
    if len(initial) != 40 or len(trial) != 40 or trial.duplicated(["store", "category"]).any():
        raise ValueError("Incomplete store-level financing evidence")
    proposed = initial.loc[initial.pilot, "store"].unique()
    if len(proposed) > 1:
        raise ValueError("The report requires a single pilot")
    chosen = int(proposed[0]) if len(proposed) else int(initial.groupby("store").gross.sum().idxmax())
    sample = trial.loc[trial.store.eq(chosen)]
    if len(sample) != 2 or not sample.pilot.eq(bool(len(proposed))).all():
        raise ValueError("The pilot changed during the test")
    rollout = trial.groupby("store").agg(changed=("changed", "any"), invested=("invested", "sum"))
    if not rollout.invested.eq(rollout.changed.astype(int) * cost).all():
        raise ValueError("Setup cost must be charged once per changed store")

    def summary(rows):
        gross = float(rows.gross.sum())
        invested = float(rows.invested.sum())
        net = gross - invested
        if abs(net - rows.net.sum()) > 0.01:
            raise ValueError("Net savings do not match the ledger")
        return {
            "gross": gross,
            "net": net,
            "invested": invested,
            "roi": net / invested if invested else None,
        }

    site_rows = selection.loc[selection.policy.eq("store") & selection.store.eq(chosen)]
    site = {
        "store": chosen,
        "pilot": bool(len(proposed)),
        "less_lost": int((sample.base_lost - sample.lost).sum()),
        "extra_expiry": int((sample.expired - sample.base_expired).sum()),
        "served": int(site_rows.served.sum()),
        "cycles": int(site_rows.cycles.sum()),
        "expedites": int(site_rows.express_orders.sum()),
        **summary(sample),
    }
    scenarios = []
    for fee in (250, 500, 1000):
        subset = finance.loc[
            finance.policy.eq("store") & finance.investment.eq(fee) & finance.phase.eq("test")
        ]
        if len(subset) != 40:
            raise ValueError("Missing investment scenario")
        scenarios.append({"fee": fee, **summary(subset)})
    return site, {
        "stores": int(rollout.changed.sum()),
        "cost": cost,
        "scenarios": scenarios,
        **summary(trial),
    }


def portfolio():
    table = csv("store_evaluation").query("stress == 'base' and phase == 'test'")
    if len(table) != 120 or table.duplicated(["policy", "category", "store"]).any():
        raise ValueError("Expected three paired inventory rules across 40 series")
    site, economics = investment_case(csv("finance"), table)
    totals = table.groupby("policy")[
        ["cost", "cycles", "served", "expired", "lost", "express_orders"]
    ].sum()
    totals["service"] = totals.served / totals.cycles
    if abs(totals.loc["reference", "cost"] - totals.loc["store", "cost"] - economics["gross"]) > 0.01:
        raise ValueError("Finance and inventory totals disagree")
    category = table[table.policy.eq("store")].groupby("category")[["served", "cycles"]].sum()
    service = (category.served / category.cycles).to_dict()
    return totals.to_dict("index"), service, site, economics


def deck_data():
    source = load("source_manifest")
    model = load("model_manifest")
    best = model["champion"]
    if model.get("profile") != "research":
        raise ValueError("Class results must use the research release")
    policies, service, site, economics = portfolio()
    comparison = load("model_comparison")
    monitor = load("monitoring_summary")
    if comparison["model_version"] != model["version"] or monitor["model_version"] != model["version"]:
        raise ValueError("Retraining or monitoring results refer to a different release")
    intervals = csv("interval_selection")
    methods = intervals.loc[intervals.model.eq(best), "method"].value_counts().to_dict()
    audits = csv("interval_comparison")
    original = audits.loc[audits.model.eq(best) & audits.variant.eq("original")].iloc[0].to_dict()

    # A new order is only a simulation. The two requests exercise the same released model.
    key = {
        "store": min(source["stores"]),
        "category": "long_life",
        "origin": model["first_origin"],
        "pack": 12,
    }
    primary = planning(ForecastInput(**key, days=14))
    short = planning(ForecastInput(**key, days=1))
    if primary["order"] != short["order"] or primary["model_version"] != model["version"]:
        raise ValueError("Display horizon changes the order or the model version is stale")
    raised = planning(ForecastInput(**key, stock=primary["stock"] + 120))
    if raised["order"]["quantity"] > primary["order"]["quantity"]:
        raise ValueError("Extra stock should never increase the order")
    demo = {
        **key,
        "stock": primary["stock"],
        "inbound": primary["inbound"],
        "lead": primary["lead_time_days"],
        "order": primary["order"],
        "adjusted": raised["order"]["quantity"],
    }
    roles = yaml.safe_load((CFG / "roles.yaml").read_text(encoding="utf-8"))
    presenters = {
        str(slide): f"{code} ({person['role']})"
        for code, person in roles.items()
        for slide in person["slides"]
    }
    validation = csv("validation_metrics").drop_duplicates("model")
    return {
        "source": source,
        "presenters": presenters,
        "settings": CONFIG,
        "simulation": load("simulation_checks"),
        "categories": yaml.safe_load((CFG / "simulation.yaml").read_text())["categories"],
        "eda": load("eda_summary"),
        "acf": csv("eda_correlations").query("1 <= lag <= 14").acf.tolist(),
        "clean": load("cleaning"),
        "model": model,
        "monitor": monitor,
        "grid": len(csv("grid_search")),
        "validation": validation.to_dict("records"),
        "metrics": csv("test_metrics").to_dict("records"),
        "decisions": decisions(),
        "intervals": csv("test_interval_coverage").loc[lambda t: t.model.eq(best)].to_dict("records"),
        "proxy": csv("sales_proxy_metrics").set_index("candidate").mae.to_dict(),
        "policies": policies,
        "service": service,
        "economics": economics,
        "trial": comparison,
        "methods": methods,
        "original": original,
        "solver": csv("store_solver").set_index("category").to_dict("index"),
        "site": site,
        "demo": demo,
    }


if __name__ == "__main__":
    print(json.dumps(deck_data(), allow_nan=False))
