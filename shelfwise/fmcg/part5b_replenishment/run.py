"""Part 5b entry point: choose the buffer on the policy window, confirm it on the test window.

    buffer_options.csv      service and cost of every buffer (policy window)
    policy_test.csv         KPIs of the compared policies (test window)
    policy_savings.csv      savings with bootstrap intervals (test window)
    cost_sensitivity.csv    does the conclusion survive other cost assumptions?
    policy_by_store.csv     where the new policy helps most
"""

import json

import pandas as pd

from ..common.settings import CONFIG, MODELS, PROCESSED, TABLES
from .charts import plot_policy_comparison, plot_tradeoff
from .policy import CURRENT, add_costs, choose_buffers, cost_difference, evaluate_policies, in_window, summarise

BASELINE = "Moving average"
PROPOSED = "Proposed policy"


def tuned_policy(ledger, model, name) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Choose one buffer per category for a model and combine them into one policy."""
    options = choose_buffers(ledger, model)
    chosen = options.loc[options.chosen, ["category", "quantile"]]
    rows = ledger[ledger.model == model].merge(chosen, on=["category", "quantile"])
    return options, rows.assign(policy=name)


def cost_sensitivity(test) -> pd.DataFrame:
    """Reprice the same physical flows with a cheaper and a dearer shortage and waste."""
    rows = []
    for item in ("shortage", "waste"):
        for factor in (0.5, 1.0, 2.0):
            costs = {**CONFIG["costs"], item: CONFIG["costs"][item] * factor}
            rows.append({"cost": item, "factor": factor,
                         **cost_difference(add_costs(test, costs), CURRENT, PROPOSED)})
    return pd.DataFrame(rows)


def run():
    champion = json.loads((MODELS / "model_card.json").read_text())["champion"]
    forecasts = pd.read_parquet(PROCESSED / "forecasts.parquet")
    truth = pd.read_parquet(PROCESSED / "ground_truth.parquet")
    info = pd.read_csv(PROCESSED / "series_info.csv")

    ledger = evaluate_policies(forecasts, truth, info, [BASELINE, champion])
    # The baseline forecast gets a buffer chosen by the same rule, so the comparison is fair.
    options, proposal = tuned_policy(ledger, champion, PROPOSED)
    _, baseline = tuned_policy(ledger, BASELINE, f"{BASELINE} + safety stock")
    options.to_csv(TABLES / "buffer_options.csv", index=False)
    plot_tradeoff(options)
    buffers = options[options.chosen].set_index("category")["quantile"].to_dict()
    (MODELS / "policy.json").write_text(json.dumps({"model": champion, "buffers": buffers}, indent=2))

    ledger = pd.concat([ledger, baseline, proposal], ignore_index=True)
    test = in_window(ledger, "test")
    results = summarise(test, ["policy"])
    results.to_csv(TABLES / "policy_test.csv", index=False)
    plot_policy_comparison(results, {
        CURRENT: "Current practice", f"{BASELINE} + safety stock": "Moving average\n+ safety stock",
        f"{champion}, no buffer": f"{champion},\nno safety stock", PROPOSED: f"{champion}\n+ safety stock"})
    summarise(test, ["policy", "category"]).to_csv(TABLES / "policy_test_by_category.csv", index=False)
    rivals = [CURRENT, f"{BASELINE} + safety stock", f"{champion}, no buffer"]
    pd.DataFrame([cost_difference(test, rival, PROPOSED) for rival in rivals]).to_csv(
        TABLES / "policy_savings.csv", index=False)
    pd.DataFrame([{"category": name, **cost_difference(rows, CURRENT, PROPOSED)}
                  for name, rows in test.groupby("category")]).to_csv(
        TABLES / "policy_savings_by_category.csv", index=False)
    cost_sensitivity(test).to_csv(TABLES / "cost_sensitivity.csv", index=False)

    compared = test[test.policy.isin([CURRENT, PROPOSED])]
    summarise(compared, ["policy", "store"]).to_csv(TABLES / "policy_by_store.csv", index=False)
    compared.to_parquet(PROCESSED / "policy_ledger.parquet", index=False)
    print(f"  Buffers chosen: {buffers}")
    shown = summarise(test[test.policy.isin([CURRENT, PROPOSED])], ["policy"])
    print(shown[["policy", "service", "fill_rate", "lost", "expired", "total_cost"]].round(3).to_string(index=False))


if __name__ == "__main__":
    run()
