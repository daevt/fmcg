"""Post-selection checks, never used to choose features or fit a buffer."""

import joblib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from .paths import CONFIG, FIG, OUT


def importance(n=2400, repeats=3):
    encoder, booster = joblib.load(OUT / "trained_lightgbm.joblib")
    data = pd.read_parquet(OUT / "features.parquet")
    targets = data[
        data.origin.between(
            pd.Timestamp(CONFIG["policy_end"]), pd.Timestamp(CONFIG["tail_end"]) - pd.Timedelta(days=14)
        )
        & data.open.eq(1)
        & data.target_observed
    ]
    rng = np.random.default_rng(CONFIG["seed"])
    rows = targets.sample(n=min(n, len(targets)), random_state=CONFIG["seed"])
    x = encoder.transform(rows)
    y = rows.demand_units.to_numpy()

    def error():
        return np.abs(np.maximum(booster.predict(x, num_threads=2), 0) - y).mean()

    reference = error()
    results = []
    for col, gain in zip(x, booster.feature_importance(importance_type="gain"), strict=True):
        original = x[col].copy()
        delta = []
        for _ in range(repeats):
            x[col] = rng.permutation(original.to_numpy())
            delta.append(error() - reference)
        x[col] = original
        results.append((col, gain, np.mean(delta), np.std(delta), len(rows)))
    result = pd.DataFrame(results, columns=["feature", "gain", "mae_increase", "sd", "n"])
    result["gain_share"] = result.gain / max(1, result.gain.sum())
    result = result.sort_values("mae_increase", ascending=False)
    result.to_csv(OUT / "importance.csv", index=False)
    top = result.head(9).iloc[::-1]
    fig, (left, right) = plt.subplots(1, 2, figsize=(10, 4.2), layout="constrained")
    left.barh(top.feature, top.mae_increase, xerr=top.sd, color="#117875")
    left.set(xlabel="Additional MAE after shuffling (units)", title="LightGBM input sensitivity")
    pred = pd.read_parquet(OUT / "test_points.parquet")
    for model, part in pred[pred.open.eq(1) & pred.target_observed].groupby("model"):
        errors = part.demand_units - part.prediction
        right.hist(
            errors, bins=np.linspace(-750, 750, 51), density=True, histtype="step", lw=1.9, label=model
        )
    right.legend(frameon=False)
    right.set(
        xlabel="Demand minus forecast (units)", title="Open-day errors within ±750", ylabel="Density"
    )
    for ax in (left, right):
        ax.spines[["top", "right"]].set_visible(False)
    fig.savefig(FIG / "importance.png", dpi=160)
    plt.close(fig)
    return result
