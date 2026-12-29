# Metrics: what they mean and how we compute them

Example used throughout: demand was **100, 200, 100** units, the forecast was **90, 230, 100**.
Errors (actual − forecast) are therefore **+10, −30, 0**.

## Forecast accuracy (`fmcg/common/metrics.py`)

| Metric | Formula | Example | How to read it |
|---|---|---|---|
| MAE | mean of \|error\| | (10 + 30 + 0) / 3 = 13.3 units | Average miss per day, in units |
| RMSE | √ mean of error² | √((100 + 900 + 0) / 3) = 18.3 units | Like MAE, but large misses count more |
| MAPE | mean of \|error\| / actual | (10% + 15% + 0%) / 3 = 8.3% | Average percentage miss; small stores weigh as much as large ones |
| WAPE | Σ\|error\| / Σ actual | 40 / 400 = 10% | Share of the volume we got wrong. **Main metric**, because stock follows volume |
| Bias | Σ error / Σ actual | −20 / 400 = −5% | Sign matters: + means we forecast too little |

Closed days are left out. Their forecast and demand are both zero and would make every model look better.

## Prediction interval

| Metric | Formula | How to read it |
|---|---|---|
| Coverage | share of days with lower ≤ actual ≤ upper | Target 90%. Lower: too optimistic. Higher: too wide and therefore expensive |
| Relative width | mean(upper − lower) / mean(actual) | At equal coverage, narrower is better |

## Replenishment

| Metric | Formula | How to read it |
|---|---|---|
| Cycle service level | store-category weeks without a stockout / all weeks | Target 95% |
| Fill rate | units sold / units demanded | Share of the demanded volume that was served |
| Total cost | 0.50 × price × units lost + 0.70 × price × units expired + 0.002 × price × closing stock per day | Assumptions in `config.yaml` |

## Monitoring (`fmcg/part7_monitoring/drift_metrics.py`)

Each day uses the last 14 days of forecasts issued 1–7 days ahead.

| Metric | Formula | Limit | Question it answers |
|---|---|---|---|
| WAPE ratio | rolling WAPE / validation WAPE | > 1.25 | Is the model worse than when we accepted it? |
| Rolling bias | Σ(actual − forecast) / Σ actual | outside ±10% | Do we systematically forecast too little or too much? |
| Coverage | share of actuals inside the interval | < 80% | Can we still trust the safety stock? |
| PSI | Σ (p_now − p_ref) × ln(p_now / p_ref) | ≥ 0.25 | Has a distribution moved away from the reference? |

**PSI step by step.** (1) Cut the reference values into 10 bins with equal counts, so p_ref ≈ 10% each.
(2) Compute which share of the recent values falls into each bin, p_now. (3) Add up the formula over the bins.
Example with two bins: reference 50% / 50%, now 70% / 30% →
(0.7 − 0.5) ln(0.7/0.5) + (0.3 − 0.5) ln(0.3/0.5) = 0.067 + 0.102 = **0.17**, between 0.10 (stable) and 0.25 (alert).

**From metric to action.** Input PSI is checked first. If the planning feed is broken we repair the feed, because
retraining on bad inputs would make the model worse. Only if the inputs are healthy and accuracy has been outside its
limits for 3 consecutive days do we train a challenger. The challenger replaces the champion only if its WAPE is at
least 5% lower on the same weeks.

## Deployment and monitoring are different things

| | Deployment (Part 6) | Monitoring (Part 7) |
|---|---|---|
| Question | Can a planner get a forecast and an order now? | Is that forecast still good enough? |
| Runs | On request | Every day, after sales are reported |
| Input | Store, category, stock | Issued forecasts and actual demand |
| Output | Forecast, interval, order quantity | Metrics, status, action |
| Needs actual demand? | No | Yes, except for the input PSI |
