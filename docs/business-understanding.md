# Weekly replenishment decisions

A store planner reviews each category at close of business every seven days. The decision is the number of units to order now. The next delivery must cover demand until the order placed at the following review arrives. A lead time of one to seven days implies an eight to fourteen day protection window. The daily forecast extends to day 14.

The team acts as a demand-planning function. Store managers need quantities and arrival dates, supply planners need shortage and expiry risks, and finance needs comparable scenario costs. Compare policies on the same trading calendar, starting inventory, receipts and demand. Preserve the weekly seasonal forecast as a benchmark. Test inventory buffers separately for short-life and long-life goods. Consider a limited pilot when the service gain justifies incremental cost and waste.

## Decision measures

| Measure | Calculation and interpretation |
|---|---|
| Forecast error | MAE in units per prediction, RMSE for larger misses, MAPE over strictly positive targets. Publish the number of predictions behind each. |
| Stockout rate | Open category-store days with unmet demand divided by eligible open category-store days. |
| Cycle service | Share of complete store-category review cycles with no unmet demand. The planning target is 95%. |
| Fill rate | Units sold divided by units requested across eligible days. Large orders receive greater weight here than in cycle service. |
| Inventory cost | Sum the daily holding charge on closing stock, penalties for lost units and disposal cost of expired units. Report each component separately. |
| Waste | Units that expire before sale. Compare short-life waste with incremental units sold. |

Undefined denominators should be shown as unavailable. A 95% service target refers to cycles, so a high fill rate alone cannot establish success. Report forecasts on verified target days and flag simulated demand. Exclude incomplete cycles from service comparisons. Keep model selection, calibration and final evaluation chronological.

## Evidence and boundaries

Rossmann supplies store turnover and a trading calendar. Volumes, category mix, price discounts, supply conditions and inventory are scenario assumptions. No SKU-level sales, margins, inventory or observed lost sales are available. Financial comparisons therefore indicate sensitivity to a modeled policy. A real rollout would need supplier records, receipts, write-offs and cost validation.

The balanced sample draws five stores per type with seed 42. Eligibility requires a record on all 655 days from 1 January 2013 through 17 October 2014 and at least one open day. This favors complete histories and gives a small store type as much weight as a large one. A chain estimate would require representative weights. Promotions and the operating calendar are assumed to be available when an order is placed.
