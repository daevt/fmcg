"""Choose a network plan on the selection grid, then price the locked rules on later weeks."""

from math import ceil, floor

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp

from .finance import KEY, compare, reprice, summary

RULE = [*KEY, "model", "scenario", "multiplier", "lead"]
SELECTION_WEEKS = 16
TEST_WEEKS = 8


def baseline(rows):
    return rows.loc[rows.scenario.eq("base") & rows.multiplier.eq(1)]


def choose(rows, terms, budget, max_stores, target, expiry_ratio):
    if set(rows.phase) != {"selection"} or not rows.cycles.eq(SELECTION_WEEKS).all():
        raise ValueError("The optimizer needs 16 complete selection weeks per option")
    options = (
        rows.loc[
            rows.scenario.eq("base") | (rows.scenario.eq("express") & rows.lead.lt(rows.regular_lead))
        ]
        .sort_values(RULE)
        .reset_index(drop=True)
    )
    reference = baseline(options)
    groups = options.groupby(KEY, sort=True)
    if (
        options.empty
        or options.duplicated(RULE).any()
        or reference.duplicated(KEY).any()
        or len(reference) != groups.ngroups
        or groups.demand.nunique().ne(1).any()
        or rows.groupby(KEY).ngroups != groups.ngroups
    ):
        raise ValueError("Incomplete or unmatched selection grid")

    # One binary per option, followed by one setup switch shared by both groups in each store.
    stores = sorted(options.store.unique())
    n = len(options)
    size = n + len(stores)
    changed = options.multiplier.ne(1) | options.lead.ne(options.regular_lead)
    constraints = []

    def vector(values):
        return np.r_[np.asarray(values, dtype=float), np.zeros(len(stores))]

    for positions in groups.indices.values():
        row = np.zeros(size)
        row[positions] = 1
        constraints.append(LinearConstraint(row, 1, 1))
    for switch, store in enumerate(stores, start=n):
        mask = options.store.eq(store)
        # changed groups >= switch and <= number of groups * switch, even with zero setup fees.
        row = vector(mask & changed)
        row[switch] = -1
        constraints.append(LinearConstraint(row.copy(), 0, np.inf))
        row[switch] = -options.loc[mask, "category"].nunique()
        constraints.append(LinearConstraint(row, -np.inf, 0))

    switches = np.r_[np.zeros(n), np.ones(len(stores))]
    expiry_cap = floor(int(reference.expired.sum()) * expiry_ratio + 1e-9)
    constraints.extend(
        [
            LinearConstraint(switches, 0, max_stores),
            LinearConstraint(switches * terms.investment, 0, budget),
            LinearConstraint(vector(options.expired), 0, expiry_cap),
        ]
    )
    served = vector(options.served)
    required = ceil(int(reference.cycles.sum()) * target - 1e-9)
    # Estimate eight weeks of recurring charges from the first 16, paying setup once.
    cost = vector(reprice(options, terms).cost) * (TEST_WEEKS / SELECTION_WEEKS)
    cost += switches * terms.investment

    def solve(objective, minimum):
        result = milp(
            c=objective,
            integrality=np.ones(size),
            bounds=Bounds(0, 1),
            constraints=[*constraints, LinearConstraint(served, minimum, np.inf)],
            options={"mip_rel_gap": 0.0, "time_limit": 8},
        )
        if result.status == 2:
            return None
        if not result.success:
            raise RuntimeError(result.message)
        return result.x > 0.5

    solution = solve(cost, required)
    feasible = solution is not None
    minimum = required
    if not feasible:
        best = solve(-served, 0)
        if best is None:
            return None
        minimum = int(served @ best)
        solution = solve(cost, minimum)
    if solution is None:
        raise RuntimeError("Could not reproduce the maximum feasible service")
    chosen = options.loc[solution[:n]]
    count = int(chosen.loc[changed.loc[chosen.index], "store"].nunique())
    if (
        len(chosen) != len(reference)
        or chosen.duplicated(KEY).any()
        or count > max_stores
        or count * terms.investment > budget + 1e-7
        or chosen.expired.sum() > expiry_cap
        or chosen.served.sum() < minimum
    ):
        raise RuntimeError("Invalid portfolio returned by solver")
    return chosen, {
        "target_feasible": feasible,
        "required_served": required,
        "expiry_cap": expiry_cap,
        "expected_net": float(
            (reprice(reference, terms).cost.sum() - reprice(chosen, terms).cost.sum())
            * TEST_WEEKS
            / SELECTION_WEEKS
            - count * terms.investment
        ),
    }


def optimize(grid, champion, terms, budget, max_stores, target, expiry_ratio):
    pool = grid[grid.model.eq(champion)]
    selected = pool[pool.phase.eq("selection")]
    result = choose(selected, terms, budget, max_stores, target, expiry_ratio)
    if result is None:
        return {"status": "infeasible"}
    chosen, diagnostics = result
    # Only the locked keys cross into evaluation. Never optimize against test outcomes.
    later = pool[pool.phase.eq("test")]
    matched = later.merge(chosen[RULE], on=RULE, validate="one_to_one")
    if len(matched) != len(chosen) or not matched.cycles.eq(TEST_WEEKS).all():
        raise ValueError("Missing evaluation weeks for selected rules")
    selection = compare(baseline(selected), chosen, terms)
    test = compare(baseline(later), matched, terms)
    return {
        "status": "optimal" if diagnostics["target_feasible"] else "below_target",
        **diagnostics,
        "selection": summary(selection),
        "test": summary(test),
        "rules": test[
            [
                *RULE,
                "regular_lead",
                "changed",
                "served",
                "cycles",
                "lost",
                "expired",
                "express_orders",
                "gross",
            ]
        ].to_dict("records"),
    }
