"""Development-only demand summaries and diagnostics for weekly planning."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
from statsmodels.tsa.seasonal import STL
from statsmodels.tsa.stattools import acf, pacf

from .collection import DEV_END, DEV_START
from .paths import FIG, OUT
from .reference_stock import KEY, SERIES


def development(panel):
    frame = panel[panel.date.between(DEV_START, DEV_END) & panel.target_observed].copy()
    if frame.duplicated(KEY).any():
        raise ValueError("Resolve duplicate store-category days before EDA")
    frame["weekday"] = frame.date.dt.dayofweek
    frame["state_holiday"] = frame.holiday.ne("0")
    return frame.sort_values(KEY).reset_index(drop=True)


def describe(frame, by):
    stats = frame.groupby(by).demand_units.agg(
        n="size",
        mean="mean",
        median="median",
        variance="var",
        sd="std",
        q1=lambda s: s.quantile(0.25),
        q3=lambda s: s.quantile(0.75),
        minimum="min",
        maximum="max",
    )
    stats["cv"] = stats.sd / stats["mean"].where(stats["mean"].gt(0))
    stats["iqr"] = stats.q3 - stats.q1
    return stats.reset_index()


def promo_pairs(frame):
    """Compare only trading days with and without a promotion in the same stratum."""
    keys = SERIES + ["weekday", "promo_plan"]
    groups = frame[frame.open.eq(1)].groupby(keys).demand_units.agg(["mean", "size"])
    regular = groups[groups.index.get_level_values("promo_plan") == 0].droplevel(-1)
    promo = groups[groups.index.get_level_values("promo_plan") == 1].droplevel(-1)
    result = regular.join(promo, how="inner", lsuffix="_regular", rsuffix="_promo")
    result["gap_units"] = result.mean_promo - result.mean_regular
    return result.reset_index()


def abc_xyz(frame):
    """ABC measures allocated value. XYZ measures variability of complete weeks."""
    weekly = frame.groupby([*SERIES, pd.Grouper(key="date", freq="W-SUN")]).agg(
        days=("date", "nunique"), units=("demand_units", "sum")
    )
    weekly = weekly.loc[weekly.days.eq(7)].reset_index()
    weekly = weekly.groupby(SERIES).units.agg(weeks="size", mean="mean", sd="std")
    value = frame.groupby(SERIES).revenue_allocated.sum().rename("turnover")
    table = value.to_frame().join(weekly).sort_values("turnover", ascending=False)
    if table.turnover.sum() <= 0:
        raise ValueError("Positive turnover is required for ABC classification")
    table["value_share"] = table.turnover / table.turnover.sum()
    prior = table.value_share.cumsum().shift(fill_value=0)
    table["abc"] = np.select([prior.lt(0.80), prior.lt(0.95)], ["A", "B"], default="C")
    table["weekly_cv"] = table.sd / table["mean"].where(table["mean"].gt(0))
    table["xyz"] = pd.cut(table.weekly_cv, [-np.inf, 0.25, 0.50, np.inf], labels=["X", "Y", "Z"])
    return table.reset_index()


def anomaly_flags(frame):
    """Evaluate positive and negative tails among trading days only."""
    keys = SERIES + ["weekday"]
    active = frame.loc[frame.open.eq(1)].copy()
    groups = active.groupby(keys).demand_units
    low, high = groups.transform("quantile", 0.25), groups.transform("quantile", 0.75)
    median = groups.transform("median")
    active["deviation"] = active.demand_units - median
    active["abs_deviation"] = active.deviation.abs()
    mad = active.groupby(keys).abs_deviation.transform("median")
    active["robust_z"] = 0.67448975 * active.deviation / mad.where(mad.gt(0))
    active["iqr_flag"] = (
        (active.demand_units > high + 1.5 * (high - low))
        | (active.demand_units < low - 1.5 * (high - low))
    ) & high.gt(low)
    active["mad_flag"] = active.robust_z.abs().gt(3.5)
    flagged = active.iqr_flag | active.mad_flag
    active["event"] = np.select(
        [flagged & active.deviation.gt(0), flagged & active.deviation.lt(0)],
        ["peak", "trough"],
        default="ordinary",
    )
    extra = ["iqr_flag", "mad_flag", "robust_z", "event"]
    result = frame[KEY + ["open", "holiday", "promo_plan", "demand_units"]].join(active[extra])
    result["event"] = result.event.fillna("closed")
    for field in ("iqr_flag", "mad_flag"):
        result[field] = result[field].eq(True)
    return result


def temporal_diagnostics(frame):
    counts = frame.groupby(SERIES).date.nunique()
    store, category = counts.idxmax()
    sample = frame[frame.store.eq(store) & frame.category.eq(category)].set_index("date").sort_index()
    y = sample.demand_units.asfreq("D")
    if y.isna().any() or len(y) < 60:
        raise ValueError("Need a complete continuous series of at least 60 days for STL and PACF")
    fit = STL(y, period=7, robust=True).fit()
    components = pd.DataFrame(
        {
            "units": y,
            "mean_7": y.rolling(7).mean(),
            "mean_28": y.rolling(28).mean(),
            "trend": fit.trend,
            "seasonal": fit.seasonal,
            "residual": fit.resid,
        }
    )
    correlations = pd.DataFrame(
        {
            "lag": np.arange(29),
            "acf": acf(y, nlags=28, fft=True),
            "pacf": pacf(y, nlags=28, method="ywm"),
        }
    )
    return int(store), category, components, correlations


def aggregate_trend(frame):
    """Use full dates for a comparable cross-store denominator in all periods."""
    rows = []
    for category, group in frame.groupby("category"):
        exposure = group.groupby("date").store.nunique()
        daily = group.groupby("date").demand_units.sum().where(exposure.eq(group.store.nunique()))
        for unit, rule in [("day", "D"), ("week", "W-SUN"), ("month", "ME")]:
            period = daily.resample(rule).agg(["count", "sum", "mean"])
            required = {"day": 1, "week": 7, "month": period.index.days_in_month}[unit]
            rows.append(
                period.loc[period["count"].eq(required)]
                .rename(
                    columns={
                        "count": "calendar_days",
                        "sum": "units",
                        "mean": "daily_average",
                    }
                )
                .assign(category=category, period=unit)
                .reset_index()
            )
    return pd.concat(rows, ignore_index=True)


def analyze(out=OUT, fig=None):
    from .eda_plots import render

    out = Path(out)
    fig = Path(fig) if fig is not None else (FIG if out == OUT else out / "figures")
    fig.mkdir(parents=True, exist_ok=True)
    d = development(pd.read_parquet(out / "generated_panel.parquet"))
    active = d[d.open.eq(1)]
    pairs, segments, flags = promo_pairs(d), abc_xyz(d), anomaly_flags(d)
    store, category, components, correlations = temporal_diagnostics(d)
    trends = aggregate_trend(d)
    holiday = (
        d.groupby(["category", "holiday"])
        .agg(
            dates=("date", "nunique"),
            scheduled=("store", "size"),
            traded=("open", "sum"),
            mean_calendar_units=("demand_units", "mean"),
        )
        .join(active.groupby(["category", "holiday"]).demand_units.mean().rename("mean_open_units"))
    )
    tables = {
        "summary": describe(active, ["category"]),
        "stores": describe(active, SERIES),
        "regions": describe(active, ["region", "category"]),
        "promo_matched": pairs,
        "holiday": holiday.reset_index(),
        "abc_xyz": segments,
        "anomalies": flags[flags.event.ne("ordinary")],
        "trend": trends,
        "components": components.reset_index(),
        "correlations": correlations,
    }
    for name, table in tables.items():
        table.to_csv(out / f"eda_{name}.csv", index=False)
    peaks = flags[flags.event.eq("peak")]
    summary = {
        "development_end": str(d.date.max().date()),
        "rows": len(d),
        "matched_groups": len(pairs),
        "median_promo_gap": float(pairs.gap_units.median()) if len(pairs) else None,
        "peaks": len(peaks),
        "promo_peaks": int(peaks.promo_plan.sum()),
        "troughs": int(flags.event.eq("trough").sum()),
        "closures": int(flags.event.eq("closed").sum()),
        "sample_store": store,
        "sample_category": str(category),
        "acf_7": float(correlations.loc[7, "acf"]),
        "acf_14": float(correlations.loc[14, "acf"]),
    }
    (out / "eda_summary.json").write_text(
        json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    render(fig, d, tables, summary)
    return summary


if __name__ == "__main__":
    analyze()
