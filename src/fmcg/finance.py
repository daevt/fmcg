"""Matched, fixed-policy cost scenarios. Never choose a policy on the test results."""

import json
from dataclasses import asdict, dataclass
from math import isfinite

import numpy as np
import pandas as pd

from .paths import OUT

KEY = ["store", "category"]
SUMS = [
    "cost",
    "lost",
    "expired",
    "holding_cost",
    "expiry_cost",
    "express_cost",
    "shortage_cost",
    "served",
    "cycles",
    "express_orders",
    "demand",
]
FEES = (250, 500, 1000)


@dataclass(frozen=True)
class Terms:
    penalty: float = 2.0
    holding: float = 0.02
    waste_factor: float = 1.0
    express_fee: float = 0.0
    investment: float = 500.0

    def __post_init__(self):
        if not all(isfinite(x) and x >= 0 for x in asdict(self).values()):
            raise ValueError("Charges must be finite and nonnegative")


def reprice(frame, terms):
    t = frame.copy()
    t["holding_cost"] = t.holding_cost * (terms.holding / 0.02)
    t["expiry_cost"] = t.expiry_cost * terms.waste_factor
    t["shortage_cost"] = t.lost * terms.penalty
    t["express_cost"] = t.express_orders * terms.express_fee
    t["cost"] = t.holding_cost + t.expiry_cost + t.shortage_cost + t.express_cost
    return t


def compare(reference, alternative, terms):
    """Allocate the one-time fee to one changed row per store. Sum fees, never row ROIs."""
    a, b = (reprice(x, terms) for x in (reference, alternative))
    if a.empty or len(a) != len(b):
        raise ValueError("Incomplete comparison")
    fields = [*SUMS, "service", "model", "multiplier", "lead"]
    joined = b.merge(
        a[KEY + fields].rename(columns={k: "base_" + k for k in fields}), on=KEY, validate="one_to_one"
    )
    if (
        len(joined) != len(a)
        or not joined.demand.eq(joined.base_demand).all()
        or not joined.cycles.eq(joined.base_cycles).all()
    ):
        raise ValueError("Policies must cover the same time and demand")
    joined["changed"] = (
        joined.model.ne(joined.base_model)
        | joined.multiplier.ne(joined.base_multiplier)
        | joined.lead.ne(joined.base_lead)
    )
    joined = joined.sort_values(["store", "changed", "category"], ascending=[True, False, True])
    joined["investment"] = terms.investment
    joined["invested"] = terms.investment * (joined.changed & ~joined.store.duplicated())
    joined["gross"] = joined.base_cost - joined.cost
    joined["net"] = joined.gross - joined.invested
    grouped = joined.groupby("store")
    fee = grouped.invested.transform("sum")
    joined["roi"] = grouped.net.transform("sum") / fee.replace(0, np.nan)
    return joined


def summary(rows):
    out = {
        c: float(rows[c].sum())
        for c in SUMS + ["base_" + c for c in SUMS] + ["invested", "gross", "net"]
    }
    out["changed_stores"] = int(rows.loc[rows.changed, "store"].nunique())
    out["service"] = out["served"] / out["cycles"]
    out["base_service"] = out["base_served"] / out["base_cycles"]
    out["roi"] = out["net"] / out["invested"] if out["invested"] else None
    out["max_investment"] = out["gross"] if out["gross"] >= 0 else None
    saved = out["base_lost"] - out["lost"]
    extra = out["cost"] - out["shortage_cost"] - out["base_cost"] + out["base_shortage_cost"]
    out["break_even_shortage"] = max(0, extra / saved) if saved > 0 else None
    count = out["express_orders"] - out["base_express_orders"]
    budget = out["gross"] + out["express_cost"] - out["base_express_cost"]
    out["max_express_fee"] = budget / count if count > 0 and budget >= 0 else None
    out["max_express_after_investment"] = (
        (budget - out["invested"]) / count if count > 0 and budget >= out["invested"] else None
    )
    return out


def ranked(rows):
    scores = rows.groupby("store", as_index=False)[
        ["gross", "invested", "net", "lost", "base_lost", "expired", "base_expired"]
    ].sum()
    scores["roi"] = scores.net / scores.invested.replace(0, np.nan)
    scores["eligible"] = (
        (scores.lost < scores.base_lost) & (scores.expired <= scores.base_expired) & (scores.gross > 0)
    )
    return scores.sort_values(["eligible", "gross", "store"], ascending=[False, False, True])


def select(frame, phase="test", policy="store", terms=Terms(), store=None, category=None):
    pool = frame[(frame.phase == phase) & (frame.stress == "base")]
    if store is not None:
        pool = pool[pool.store == store]
    if category is not None:
        pool = pool[pool.category == category]
    return compare(pool[pool.policy == "reference"], pool[pool.policy == policy], terms)


def run(out=OUT):
    frame = pd.read_csv(out / "store_evaluation.csv")
    # The 16-week ranking is locked before reading later outcomes.
    ranking = ranked(select(frame, "selection"))
    qualifying = ranking[ranking.eligible]
    site = int(qualifying.iloc[0].store) if not qualifying.empty else None
    ranking.to_csv(out / "pilot_ranking.csv", index=False)
    (out / "financial_pilot.json").write_text(
        json.dumps({"store": site, "based_on": "selection"}), encoding="utf-8"
    )
    detail = []
    totals = []
    for phase in ("selection", "test"):
        for policy in ("category", "store"):
            for fee in FEES:
                comparison = select(frame, phase, policy, Terms(investment=fee))
                comparison["pilot"] = comparison.store.eq(site)
                detail.append(comparison)
                totals.append(
                    {"phase": phase, "policy": policy, "investment": fee, **summary(comparison)}
                )
    pd.concat(detail, ignore_index=True).to_csv(out / "finance.csv", index=False)
    totals = pd.DataFrame(totals)
    totals.to_csv(out / "financial_totals.csv", index=False)
    sensitivity = []
    for field, values in {
        "penalty": [0, 1, 2, 3, 4, 6],
        "holding": [0, 0.01, 0.02, 0.04],
        "waste_factor": [0, 0.5, 1, 1.5, 2],
        "express_fee": [0, 25, 50, 100, 150, 200],
    }.items():
        for v in values:
            for policy in ("category", "store"):
                sensitivity.append(
                    {
                        "factor": field,
                        "level": v,
                        "policy": policy,
                        **summary(select(frame, policy=policy, terms=Terms(**{field: v}))),
                    }
                )
    pd.DataFrame(sensitivity).to_csv(out / "cost_sensitivity.csv", index=False)
    return totals
