"""Rebuild all result macros and report figures from the selected local run."""

import json
import shutil
from pathlib import Path

import matplotlib
import pandas as pd
import yaml

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
from decision_evidence import decisions

from fmcg.inference import forecast
from fmcg.inventory import reorder
from fmcg.paths import FIG, OUT

HERE = Path(__file__).resolve().parent
IMAGES = HERE / "figures"
IMAGES.mkdir(exist_ok=True)
macros = {}


def read(name):
    return json.loads((OUT / (name + ".json")).read_text(encoding="utf-8"))


def csv(name):
    return pd.read_csv(OUT / (name + ".csv"))


def val(name, value):
    macros[name] = str(value)


def number(x):
    return f"{x:,.0f}"


def pct(x):
    return f"{100 * x:.1f}\\%"


def group(cat):
    return cat.replace("_", " ").capitalize()


def method(s):
    return {
        "lightgbm": "LightGBM",
        "seasonal_naive": "Weekly repetition",
        "ma7": "7-day mean",
        "ma28": "28-day mean",
        "ets": "Holt--Winters",
        "ets_damped": "Damped Holt--Winters",
    }[s]


def rows(name, values):
    val(name, "\n".join(" & ".join(map(str, row)) + r" \\" for row in values))


def evidence():
    src = read("source_manifest")
    eda = read("eda_summary")
    clean = read("cleaning")
    sim = read("simulation_checks")
    for label, value in {
        "RawRows": src["source_rows"],
        "Stores": src["metadata_rows"],
        "StoreDays": src["rows"],
        "PanelSize": sim["rows"],
        "ExtraPromo": sim["extra_promo_store_days"],
        "DevRows": eda["rows"],
        "PromoGroups": eda["matched_groups"],
        "Peaks": eda["peaks"],
        "PromoPeaks": eda["promo_peaks"],
        "Troughs": eda["troughs"],
        "Closures": eda["closures"],
        "Stockouts": clean["simulated_stockout_days"],
        "Censored": clean["zero_sales_with_demand"],
        "WarmRows": clean["invalid_history_origins"],
        "Before": clean["rows_before"],
        "Duplicates": clean["exact_duplicates_removed"],
        "Inserted": clean["missing_days_filled"],
        "Unknown": clean["unobserved_targets"],
        "ClosedFix": clean["closed_nonzero_corrected"],
    }.items():
        val(label, number(value))
    val("RoundError", f"{sim['max_category_rounding_error']:.4f}")
    val("PromoGap", f"{eda['median_promo_gap']:.1f}")
    val("Series", f"{eda['sample_store']}, {group(eda['sample_category']).lower()}")
    val("AcfWeek", f"{eda['acf_7']:.3f}")
    val("AcfTwo", f"{eda['acf_14']:.3f}")
    rows(
        "Stats",
        [
            (
                group(r.category),
                number(r.n),
                f"{r.mean:.1f}",
                number(r.median),
                number(r.q1),
                number(r.q3),
                f"{r.cv:.2f}",
            )
            for r in csv("eda_summary").itertuples()
        ],
    )
    abc = csv("eda_abc_xyz")
    a = pd.crosstab(abc.abc, abc.xyz).reindex(index=list("ABC"), columns=list("XYZ"), fill_value=0)
    rows("Segments", [(cat, *a.loc[cat].values, a.loc[cat].sum()) for cat in a.index])
    r = abc.iloc[0]
    val("Largest", f"Store {int(r.store)}, {group(r.category).lower()}")
    val("Share", pct(r.value_share))
    sample = pd.read_parquet(OUT / "cleaned_panel.parquet")
    first = sample[(sample.open == 1) & (sample.revenue_source > 0) & (sample.promo_plan == 1)].iloc[0]
    g = sample[(sample.store == first.store) & (sample.date == first.date)]
    val("ExampleDate", f"store {first.store} on {first.date:%d %B %Y}")
    val("ExampleSales", number(first.revenue_source))
    rows(
        "Allocation",
        [
            (
                group(r.category),
                pct(r.revenue_share),
                f"{r.revenue_allocated:,.2f}",
                f"{r.unit_price:.3f}",
                number(r.demand_units),
            )
            for r in g.itertuples()
        ],
    )
    val("LeadCap", len(sample[sample.lead_time_days.eq(7)].drop_duplicates(["store", "category"])))
    rows(
        "FoldRows",
        [
            (r.origin, number(r.train_rows), r.last_label, number(r.forecast_rows))
            for r in csv("selection_windows").itertuples()
        ],
    )
    feat = pd.read_parquet(OUT / "features.parquet", columns=["origin"])
    val("FeatureSize", number(len(feat)))


def forecasting(evidence):
    spec = read("model_manifest")
    champion = spec["champion"]
    val("Winner", method(champion))
    val("Release", spec["version"])
    cfg = spec["lightgbm"]
    val(
        "Params",
        f"a learning rate of {cfg['learning_rate']}, {cfg['num_leaves']} leaves, a minimum of {cfg['min_child_samples']} observations per leaf and {cfg['n_estimators']} rounds",
    )
    promos = csv("test_by_promo")
    promos = promos[promos.model.eq(champion)].set_index("promo_plan")
    val("PromoMAE", f"{promos.loc[1, 'open_mae']:.1f}")
    val("NormalMAE", f"{promos.loc[0, 'open_mae']:.1f}")
    table = csv("validation_metrics").sort_values("mae").drop_duplicates("model")
    rows(
        "Models",
        [
            (method(r.model), f"{r.mae:.2f}", f"{r.rmse:.2f}", f"{r.mape:.2f}", f"{r.bias:.2f}")
            for r in table.itertuples()
        ],
    )
    t = csv("test_metrics").set_index("model")
    best = t.loc[champion]
    ref = t.loc[spec["baseline"]]
    val("Benchmark", method(spec["baseline"]))
    val("BestMae", f"{best.mae:.2f}")
    val("RefMae", f"{ref.mae:.2f}")
    val("MaeGain", pct(1 - best.mae / ref.mae))
    val("Coverage", pct(best.interval_coverage))
    val("ForecastN", number(best.n))
    val("MapeN", number(best.mape_n))
    val("OpenN", number(best.open_n))
    val("Width", f"{best.mean_width:.1f}")
    rows(
        "Test",
        [
            (
                method(m),
                f"{r.mae:.2f}",
                f"{r.rmse:.2f}",
                f"{r.mape:.2f}",
                f"{r.wape:.2f}",
                f"{r.bias:.2f}",
            )
            for m, r in pd.DataFrame(evidence['scores']).set_index('model').iterrows()
        ],
    )
    proxy = csv("sales_proxy_metrics").set_index("candidate")
    val("ProxyGap", f"{proxy.loc['sales', 'mae'] - proxy.loc['demand', 'mae']:+.2f}")
    rows(
        "Proxy",
        [
            (k.capitalize(), f"{v.mae:.2f}", f"{v.rmse:.2f}", f"{v.bias:.2f}")
            for k, v in proxy.iterrows()
        ],
    )
    top = csv("importance").iloc[0]
    val("Important", str(top.feature).replace("_", r"\_"))
    val("Damage", f"{top.mae_increase:.1f}")
    p = csv("test_by_horizon")
    p = p[p.model.eq(champion)]
    biggest = p.loc[p.mae.idxmax()]
    val("Hardest", number(biggest.horizon))
    val("HardestMae", f"{biggest.mae:.1f}")


def policies():
    model = read("model_manifest")["champion"]
    grid = csv("policies")
    test = grid[grid.phase.eq("test")]
    ref = test[test.model.eq(model) & test.multiplier.eq(1)]
    choices = csv("choices")
    paired = csv("recommendations")
    selected = test[test.scenario.eq("base")].merge(
        choices[["model", "multiplier", "category"]],
        on=["model", "multiplier", "category"],
        validate="one_to_one",
    )
    base = ref[ref.scenario.eq("base")]
    val("Service", pct(selected.served.sum() / selected.cycles.sum()))
    val("Satisfied", number(selected.served.sum()))
    val("Cycles", number(selected.cycles.sum()))
    val("BaseService", pct(base.served.sum() / base.cycles.sum()))
    val("BaseCost", number(base.cost.sum()))
    val("SelectedCost", number(selected.cost.sum()))
    val("CostDelta", f"{selected.cost.sum() - base.cost.sum():+,.0f}")

    def change(delta, label):
        if delta == 0:
            return f"no change in {label}"
        direction = "fewer" if delta < 0 else "more"
        return f"{number(abs(delta))} {direction} {label}"

    impact = (
        change(selected.lost.sum() - base.lost.sum(), "unfilled units")
        + " and "
        + change(selected.expired.sum() - base.expired.sum(), "expired items")
    )
    val("ImpactDetail", impact)
    val("ImpactSentence", f"The selected rules led to {impact}.")
    val("Fill", pct(selected.sold.sum() / selected.demand.sum()))
    rows(
        "Decisions",
        [
            (
                group(r.category),
                method(r.model),
                f"{r.multiplier:g}",
                pct(r.service),
                number(r.cost),
                "Yes" if r.meets_target else "No",
            )
            for r in choices.itertuples()
        ],
    )
    rows(
        "TestPolicies",
        [
            (
                group(r.category),
                label,
                f"{r.served}/{r.cycles}",
                pct(r.fill_rate),
                number(r.lost),
                number(r.expired),
                number(r.cost),
            )
            for cat in sorted(choices.category)
            for label, arm in [("Reference", base), ("Selected", selected)]
            for r in arm[arm.category.eq(cat)].itertuples()
        ],
    )
    rows(
        "Costs",
        [
            (
                group(r.category),
                number(r.holding_cost),
                number(r.shortage_cost),
                number(r.expiry_cost),
                number(r.cost),
            )
            for r in selected.itertuples()
        ],
    )
    rows(
        "Scenarios",
        [
            (label, number(s.lost.sum()), pct(s.served.sum() / s.cycles.sum()), number(s.cost.sum()))
            for key, label in [
                ("base", "Reference"),
                ("delay", "Extra day"),
                ("penalty", "Double charge"),
            ]
            for s in [ref[ref.scenario.eq(key)]]
        ],
    )
    ctrl = csv("fixed_buffer_comparison")
    rows(
        "Control",
        [
            (
                method(k),
                number(v.lost.sum()),
                number(v.expired.sum()),
                pct(v.served.sum() / v.cycles.sum()),
                number(v.cost.sum()),
            )
            for k, v in ctrl.groupby("model")
        ],
    )
    top = csv("pareto").iloc[0]
    val("Priority", int(top.store))
    val("TopLost", number(top.lost))
    val("TopShare", pct(top.cumulative))
    rows(
        "Sites",
        [
            (
                int(r.store),
                group(r.category),
                pct(r.service),
                number(r.lost),
                number(r.expired),
                f"{r.delta_cost:+,.0f}",
            )
            for r in paired.nlargest(5, "lost").itertuples()
        ],
    )
    pilot = paired[paired.pilot]
    text = "No store qualified on the selection weeks. Keep the reference rule and inspect the largest shortages before testing a larger reserve."
    if len(pilot):
        site = pilot.iloc[0]
        expiry = (
            "Neither policy recorded any expiry."
            if site.expired == 0 and site.base_expired == 0
            else f"Expired units changed from {number(site.base_expired)} to {number(site.expired)}."
        )
        service = (
            f"Both policies avoided shortages in {int(site.served)} of {int(site.cycles)} weeks."
            if site.service == site.base_service
            else f"Weekly service changed from {pct(site.base_service)} to {pct(site.service)}."
        )
        text = (
            f"Store {int(site.store)} qualified for a trial with a reserve multiplier of {site.multiplier:g} for {site.category.replace('_', '-')} goods. "
            f"Over the eight later weeks, missed demand changed from {number(site.base_lost)} to {number(site.lost)} units. "
            f"Simulated cost moved from {number(site.base_cost)} to {number(site.cost)}. {expiry} {service}"
        )
    val("Recommendation", text)
    bycat = selected.set_index("category")
    val(
        "GoalNote",
        f"The overall rate hides a difference. Long-life goods reached {pct(bycat.loc['long_life', 'service'])} and short-life goods reached {pct(bycat.loc['short_life', 'service'])}.",
    )
    short = paired[paired.category.eq("short_life")]
    biggest = short.nlargest(1, "delta_expired").iloc[0]
    val(
        "ExpiryCase",
        f"Among the 20 short-life series, unmet demand fell in {int(short.delta_lost.lt(0).sum())} stores, but cost rose in {int(short.delta_cost.gt(0).sum())}. Store {int(biggest.store)} alone discarded {number(biggest.delta_expired)} more units while avoiding only {number(-biggest.delta_lost)} missed units. Its simulated cost increased by {number(biggest.delta_cost)}.",
    )
    val(
        "PilotAction",
        "A small controlled trial is warranted at the selected site."
        if paired.action.eq("Test at this store").any()
        else "Review the source of missed demand before changing the order rule.",
    )


def money(value):
    return "--" if pd.isna(value) else f"{value:,.2f}"


def updated_intervals():
    spec = read("model_manifest")
    if spec.get("profile", "research") != "research":
        raise ValueError("Build the research report from the private analytical profile")
    champion = spec["champion"]
    selected = csv("interval_selection")
    test = csv("interval_comparison")
    original = selected[selected.model.eq(champion)]
    val("SignedCount", int(original.method.eq("original").sum()))
    val("Cells", len(original))
    val("WithinBand", int(original.within_target.sum()))
    weekly = csv("interval_stability")
    stable = weekly[weekly.model.eq(champion) & weekly.variant.eq("selected")]
    val("MinCoverage", pct(stable.interval_coverage.min()))
    val("MaxCoverage", pct(stable.interval_coverage.max()))
    rows(
        "BandScores",
        [
            (
                method(r.model),
                r.variant.capitalize(),
                pct(r.interval_coverage),
                f"{r.mean_width:.1f}",
                f"{r.interval_score:.1f}",
            )
            for r in test.sort_values(["model", "variant"]).itertuples()
        ],
    )


def optimized_policies():
    solver = csv("store_solver")
    rows(
        "Solver",
        [
            (
                group(r.category),
                number(r.required_served),
                f"{r.served}/{r.cycles}",
                number(r.expired),
                number(r.expiry_cap),
                "Yes" if r.target_feasible else "No",
            )
            for r in solver.itertuples()
        ],
    )
    policies = csv("store_policy_summary")
    later = policies[policies.phase.eq("test")]
    base = later[later.stress.eq("base")]
    plan = base[base.policy.eq("store")]
    rows(
        "Portfolios",
        [
            (
                group(r.category),
                label,
                f"{r.served}/{r.cycles}",
                pct(r.service),
                number(r.lost),
                number(r.expired),
                number(r.cost),
            )
            for category in sorted(base.category.unique())
            for key, label in [("reference", "Reference"), ("category", "Group"), ("store", "Store")]
            for r in base[base.category.eq(category) & base.policy.eq(key)].itertuples()
        ],
    )
    val("PortfolioCost", money(plan.cost.sum()))
    val("PortfolioService", pct(plan.served.sum() / plan.cycles.sum()))
    val("PortfolioServed", number(plan.served.sum()))
    comparison = base[base.policy.eq("reference")]
    val("Avoided", number(comparison.lost.sum() - plan.lost.sum()))
    val("WasteSaved", number(comparison.expired.sum() - plan.expired.sum()))
    response = later[later.policy.eq("store")].groupby("stress").sum(numeric_only=True)
    rows(
        "StressPortfolio",
        [
            (name, number(r.lost), number(r.expired), pct(r.served / r.cycles), money(r.cost))
            for stress, name in [
                ("base", "Base"),
                ("delay", "Delivery delay"),
                ("penalty", "Double penalty"),
            ]
            for r in [response.loc[stress]]
        ],
    )
    boot = csv("store_bootstrap")
    paired = boot[boot.metric.eq("cost")]
    rows(
        "WeeklyRange",
        [
            (
                group(r.category),
                "Reference" if r.comparator == "reference" else "Group",
                f"{r.delta:+,.0f}",
                f"{r.p025:+,.0f}",
                f"{r.p975:+,.0f}",
            )
            for r in paired.itertuples()
        ],
    )
    val("Draws", number(boot.draws.unique().item()))


def financial_case():
    totals = csv("financial_totals")
    pool = totals[totals.phase.eq("test") & totals.policy.eq("store")].set_index("investment")
    row = pool.loc[500]
    if abs(row.cost - float(macros["PortfolioCost"].replace(",", ""))) > 0.01:
        raise ValueError("Financial scenario does not match the selected operating policy")
    for name, value in {
        "Gross": row.gross,
        "Setup": row.invested,
        "Net": row.net,
        "ExpressCap": row.max_express_fee,
        "PenaltyCap": row.break_even_shortage,
        "SetupCap": row.gross / row.changed_stores if row.changed_stores else None,
        "CheapExpress": pool.loc[250, "max_express_after_investment"],
    }.items():
        val(name, money(value))
    val("ROI", pct(row.roi) if pd.notna(row.roi) else "--")
    val("Changed", number(row.changed_stores))
    val("EarlyOrders", number(row.express_orders))
    rows(
        "Investments",
        [
            (
                number(fee),
                money(r.invested),
                money(r.gross),
                money(r.net),
                pct(r.roi) if pd.notna(r.roi) else "--",
            )
            for fee, r in pool.sort_index().iterrows()
        ],
    )
    details = csv("finance")
    site = details[
        details.phase.eq("test")
        & details.policy.eq("store")
        & details.investment.eq(500)
        & details.pilot
    ]
    if site.empty:
        val(
            "SiteReview",
            "No site qualified in the selection period. Retain the current rule and investigate delays before considering a trial.",
        )
    else:
        store = int(site.store.unique().item())
        if len(site) != 2:
            raise ValueError("The pilot review requires both categories")
        val(
            "SiteReview",
            (
                f"Store {store} qualified on the earlier weeks. Across both groups in the later period, "
                f"unfilled demand changed from {number(site.base_lost.sum())} to {number(site.lost.sum())} units. "
                f"Fully served cycles changed from {number(site.base_served.sum())} to {number(site.served.sum())} "
                f"out of {number(site.cycles.sum())}. Gross savings were {money(site.gross.sum())}. "
                f"After one setup charge of {money(site.invested.sum())}, the net result was "
                f"{money(site.net.sum())} before any premium on {number(site.express_orders.sum())} early orders."
            ),
        )
    rows(
        "PilotGroups",
        [
            (
                group(r.category),
                f"{r.multiplier:g}",
                f"{r.regular_lead:g} to {r.lead:g}",
                f"{r.base_lost:g} to {r.lost:g}",
                f"{r.base_expired:g} to {r.expired:g}",
                money(r.gross),
            )
            for r in site.sort_values("category").itertuples()
        ],
    )


def challenger_review():
    challenger = read("model_comparison")
    calendar = csv("arrival_calendar")
    if challenger["model_version"] != macros["Release"] or set(calendar.model_version) != {
        macros["Release"]
    }:
        raise ValueError("Monitoring, model comparison and report versions disagree")
    val("Labels", number(calendar.released.iloc[-1]))
    val("Delayed", number(calendar.two_days_late.iloc[-1]))
    val("UpdateCut", pd.Timestamp(challenger["cutoff"]).strftime("%d %B %Y"))
    val("UpdateGain", pct(challenger["mae_gain"]) if challenger["mae_gain"] is not None else "--")
    val("TrialStatus", challenger["status"].replace("_", " "))
    val("Rollback", "matched" if challenger["rollback_verified"] else "failed to match")
    val("TrialRows", number(challenger["champion"]["n"]))
    val("TrialCycles", number(challenger["champion"]["cycles"]))
    rows(
        "Trial",
        [
            (arm.capitalize(), money(r["mae"]), money(r["wape"]), pct(r["service"]), money(r["cost"]))
            for arm in ("champion", "challenger")
            for r in [challenger[arm]]
        ],
    )


def demo():
    settings = read("model_manifest")
    origin = pd.Timestamp("2015-06-05")
    store = int(read("source_manifest")["stores"][0])
    cat = "short_life"
    data = pd.read_parquet(OUT / "cleaned_panel.parquet")
    data = data[data.store.eq(store) & data.category.eq(cat)].set_index("date")
    lead = int(data.lead_time_days.iloc[0])
    forecast_rows = forecast(store, cat, origin)
    s = csv("safety_stock")
    b = s[
        s.category.eq(cat) & s.model.eq(settings["champion"]) & s.protection_days.eq(lead + 7)
    ].buffer_units.item()
    req = {
        "forecast": forecast_rows.prediction.tolist(),
        "lead": lead,
        "stock": 1200,
        "inbound": 300,
        "buffer": b,
        "shelf_life": 10,
        "pack": 12,
        "capacity": 6000,
    }
    q = reorder(**req)
    val("OrderStore", store)
    val("OrderLead", lead)
    val("OrderPeriod", lead + 7)
    val("OrderExpected", number(q["expected_demand"]))
    val("OrderReserve", number(q["safety_stock"]))
    val("OrderQty", number(q["quantity"]))
    val("OrderNext", number(reorder(**{**req, "stock": 2400})["quantity"]))
    val(
        "OrderLimit",
        "Space limits the initial order."
        if q["limited_by_capacity"]
        else (
            "Shelf life limits the initial order."
            if q["limited_by_shelf"]
            else "Neither limit reduces the initial order."
        ),
    )
    fig, ax = plt.subplots(figsize=(10, 3.9), layout="constrained")
    df = forecast_rows
    history = data.loc[origin - pd.Timedelta(days=20) : origin]
    ax.plot(history.index, history.sales_units, color="#28465d", label="Simulated sales")
    ax.fill_between(
        df.date, df.lower, df.upper, color="#86c6c1", alpha=0.45, label="90% prediction band"
    )
    ax.plot(df.date, df.prediction, color="#027875", marker="o", ms=3, label="Forecast")
    ax.plot(
        df.date, data.loc[df.date].demand_units, color="#bc5121", ls="--", label="Later modeled demand"
    )
    ax.set(ylabel="Units per day")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
    ax.legend(ncol=2, frameon=False, fontsize=9)
    ax.spines[["top", "right"]].set_visible(False)
    fig.savefig(IMAGES / "order.png", dpi=180)
    plt.close(fig)
    monitor = read("monitoring_summary")
    if monitor["model_version"] != settings["version"]:
        raise ValueError("Rebuild monitoring to match the model")
    rows(
        "Monitoring",
        [
            (k.capitalize(), number(s["matched"]), number(s["alert_rows"]), number(s["episodes"]))
            for k in ("normal", "shock")
            for s in [monitor[k]]
        ],
    )


if __name__ == "__main__":
    roles = yaml.safe_load((HERE.parent / "config" / "roles.yaml").read_text(encoding="utf-8"))
    rows(
        "RoleWork",
        [
            (
                code,
                r["role"].replace(" — ", r"\newline "),
                r["work"],
                ", ".join(f"{idx:02}" for idx in r["notebooks"]),
            )
            for code, r in roles.items()
        ],
    )
    rows(
        "RoleTalk",
        [
            (
                code,
                ", ".join(map(str, r["slides"])),
                r["review"],
                r"\texttt{" + r["branch"].removeprefix("role/") + "}",
            )
            for code, r in roles.items()
        ],
    )
    evidence()
    planning = decisions()
    forecasting(planning)
    plan = planning["plan"]
    val("PlanStores", number(plan["changed_stores"]))
    val("OriginalExpiry", number(planning["original_expired"]))
    val("PlanSetup", money(plan["invested"]))
    val("PlanService", pct(plan["service"]))
    val("PlanSelection", pct(planning["selection_service"]))
    val("PlanGross", money(plan["gross"]))
    val("PlanNet", money(plan["net"]))
    val("PlanExpected", money(planning["expected"]))
    val("PlanLost", number(plan["lost"]))
    val("PlanExpired", number(plan["expired"]))
    val("PlanReturn", pct(plan["roi"]))
    val("EarlyLoss", number(planning["before"]))
    val("AllLoss", number(planning["unfilled"]))
    val("FastLoss", number(planning["express_lost"]))
    val("RegularLoss", number(planning["regular_lost"]))
    val("FastSavings", money(planning["express_savings"]))
    val("ExpirySaved", number(planning["expiry_saved"]))
    policies()
    updated_intervals()
    optimized_policies()
    financial_case()
    challenger_review()
    demo()
    for name in [
        "eda_trend",
        "eda_patterns",
        "eda_stl",
        "eda_dependence",
        "eda_anomalies",
        "timeline",
        "holdout_by_horizon",
        "importance",
        "cost_service",
        "pareto",
    ]:
        shutil.copyfile(FIG / f"{name}.png", IMAGES / f"{name}.png")
    content = "".join(
        "\\newcommand{\\BA" + name + "}{" + str(value) + "}\n" for name, value in macros.items()
    )
    (HERE / "results.tex").write_text(content, encoding="utf-8")
    print(f"Wrote {len(macros)} fields for {macros['Release']}")
