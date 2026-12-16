# KPI dictionary

Calculate metrics for a specific forecast version or replenishment policy and date range. Break down by store and category before pooling. Use sums of numerators and denominators for pooled rates. Show missing results for zero denominators. A complete cycle spans seven review days with observed targets.

| KPI | Formula | Unit and use |
|---|---|---|
| MAE | Mean of absolute prediction error | Units per forecast, lower is better |
| RMSE | Square root of mean squared prediction error | Units per forecast, weighs large errors more |
| MAPE | Mean absolute error divided by actual demand at each strictly positive target, multiplied by 100 | Percent. Publish the positive target count |
| Interval coverage | Fraction of eligible observations inside the prediction interval | Percent. Compare with nominal coverage and interval width |
| Cycle service | Complete cycles with no lost units / all complete cycles | Percent. Target at least 95% |
| Fill rate | Sum of units sold / sum of demand | Percent of requested volume supplied |
| Stockout rate | Open days with one or more lost units / all open days | Percent of store-category trading days |
| Lost units | Sum of demand minus sales | Units of unmet demand |
| Holding cost | Closing units multiplied by the daily carrying charge, summed over time | Scenario currency |
| Shortage cost | Lost units multiplied by the shortage penalty | Scenario currency |
| Waste cost | Expired units multiplied by the disposal or write-off rate | Scenario currency |
| Total cost | Holding + shortage + waste costs on matching observations | Scenario currency. Lower is better at comparable service |
| Cost change | Candidate total minus comparator total | Negative values represent a modeled saving |

A forecast observation is an issue date, horizon, store and category. A policy observation is a date, store and category. Overlapping forecasts can score the same target at different horizons. Each day enters the inventory ledger once.
