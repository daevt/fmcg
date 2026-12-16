"""Assemble aggregate presentation evidence and exercise a local planning request."""

import json

import pandas as pd
import yaml

from api.main import ForecastInput, planning
from fmcg.paths import CFG, CONFIG, OUT


def load(name):
    return json.loads((OUT / f"{name}.json").read_text(encoding="utf-8"))


def csv(name):
    return pd.read_csv(OUT / f"{name}.csv")


def deck_data():
    source = load("source_manifest")
    model = load("model_manifest")
    best = model["champion"]
    choices = csv("choices")
    policies = csv("policies")
    test = policies.query("phase == 'test' and scenario == 'base'")
    picked = test.merge(choices[["category", "model", "multiplier"]], validate="one_to_one")
    reference = test[test.model.eq(best) & test.multiplier.eq(1)]
    policy_rows = []
    for category in ["long_life", "short_life"]:
        before = reference[reference.category.eq(category)].iloc[0].to_dict()
        after = picked[picked.category.eq(category)].iloc[0].to_dict()
        policy_rows.append({"before": before, "after": after})
    monitor = load("monitoring_summary")
    if monitor["model_version"] != model["version"]:
        raise ValueError("Monitoring and forecast releases differ")
    site = load("pilot")
    if site:
        pilot = csv("recommendations")
        selected = pilot[
            pilot.pilot & pilot.store.eq(site["store"]) & pilot.category.eq(site["category"])
        ]
        if len(selected) != 1:
            raise ValueError("Selection and test records disagree on the proposed pilot site")
        site = selected.iloc[0].to_dict()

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
        "intervals": csv("test_interval_coverage").loc[lambda t: t.model.eq(best)].to_dict("records"),
        "proxy": csv("sales_proxy_metrics").set_index("candidate").mae.to_dict(),
        "policies": policy_rows,
        "site": site,
        "demo": demo,
    }


if __name__ == "__main__":
    print(json.dumps(deck_data(), allow_nan=False))
