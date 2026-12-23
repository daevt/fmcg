# Data dictionary

Each row represents one store, modeled category and calendar date. The raw source supplies one turnover amount per store and date. Keep a single source amount or sum the two allocated amounts. Adding the repeated source amounts would double turnover. The local source manifest records the SHA-256 digests and selected IDs.

## Observed inputs

| Field | Type | Unit and valid values | Source or interpretation |
|---|---|---|---|
| store | integer | Positive ID | Rossmann Store |
| date | date | Calendar date | Rossmann Date, daily resolution |
| revenue_source | float | EUR ≥ 0 | Sales, repeated for both categories. Missing on inserted dates |
| open | integer | 0 or 1 | Store trading flag |
| promo_source | integer | 0 or 1 | Original Rossmann promotion |
| holiday | string | 0, a, b, c | No state holiday, public holiday, Easter, Christmas |
| school_holiday | integer | 0 or 1 | Rossmann school holiday |
| store_type | string | a, b, c, d, unknown | StoreType, normalized to lowercase |
| assortment | string | a, b, c, unknown | Assortment, normalized to lowercase |
| competition_distance | float | Metres ≥ 0 or missing | Reported nearest competition |

## Scenario fields

Defaults below come from `config/simulation.yaml`. Seed 42 and store ID determine each store's stream. Weekly discount streams also use the category index and week counted from 1 January 2013. Prices and unit costs use illustrative euro amounts. Annual and weekly patterns in actual turnover pass through to the modeled series.

| Field | Type | Unit and valid values | Generation or business assumption |
|---|---|---|---|
| category | string | short_life or long_life | Two groups contrast expiry risk and delivery times |
| region | string | north, central, south, west | Uniform draw per store for a synthetic geographic comparison. No real location inference |
| weather_index | float | Dimensionless, −1 to 1 | Sine of 2π × (day of year − 105) / 365.25 plus store phase uniform from −0.40 to 0.40 radians inside the sine. A known calendar proxy |
| weather_sensitivity | float | 0.10–0.40 short, 0.04–0.16 long | Uniform base by store, multiplied by 0.4 for the less sensitive category |
| promo_synthetic | integer | 0 or 1 | Friday and Saturday in one store-specific week per eight weeks. A planned campaign can coincide with closure |
| promo_plan | integer | 0 or 1 | Union of recorded and added campaigns. Treated as known at issue time |
| revenue_share | float | 0.12–0.55 short, 0.45–0.88 long | Short base drawn uniformly from 0.20–0.40. Add 0.025 Friday–Sunday, 0.025 during promotions and 0.04 × weather index × short sensitivity. Clip to bounds. Long share equals one minus short share |
| revenue_allocated | float | EUR ≥ 0 or missing | Source turnover × share. Sum of both categories agrees with the store total within numerical precision |
| list_price | float | EUR/unit, 4.50 or 8.00 | A stylized basket item for each group |
| discount_depth | float | Fraction, 0 or 0.10–0.25 short, 0 or 0.05–0.15 long | Weekly uniform draw rounded to four decimals, applied only during planned promotions |
| unit_price | float | EUR/unit, 3.375–4.50 short, 6.80–8.00 long | List price × (1 − discount depth) |
| demand_units | integer | Units/day ≥ 0 | Nearest integer to allocated turnover divided by unit price. Rounding discrepancy is at most half a unit price. Represents unconstrained scenario demand |
| lead_time_days | integer | Days, 1–4 short or 4–7 long | Discrete uniform draw fixed by store and group. Shorter replenishment delay for perishable products |
| perishable | integer | 0 or 1 | 1 for short life. Long-life items can still expire |
| shelf_life_days | integer | Days, 10 or 90 | Usable from receipt up to, but excluding, receipt date plus shelf life |
| initial_stock_units | integer | Units, 1,200 or 1,800 | Illustrative healthy opening lot per store and category |

## Reference ledger and quality flags

The ledger consumes first-expiring lots first. Receive deliveries and discard expired lots before demand. Every seventh day beginning at the end of the first date, use the mean demand over up to 14 calendar days ending today. The target is 90% of this mean times lead time plus the seven-day review period. This deliberately modest coverage creates cases of unmet demand. The reference ledger is for diagnostic use. Evaluate alternative inventory policies on matched initial conditions.

| Field | Type | Unit and valid values | Generation or business assumption |
|---|---|---|---|
| received_units | integer | Units/day ≥ 0 | Orders arriving after the applicable lead time |
| expired_units | integer | Units/day ≥ 0 | Remaining units in lots whose expiry date has arrived |
| stock_on_hand | integer | Units ≥ 0 | Previous closing stock or initial lot plus receipts minus expiry, before sales |
| order_units | integer | Units ≥ 0 | Positive part of rounded target minus closing stock and inbound units inside the protection window. Zero between reviews |
| sales_units | integer | Units/day ≥ 0 | Smaller of available stock and requested demand |
| lost_units | integer | Units/day ≥ 0 | Demand minus sales. Lost demand is never backordered |
| closing_stock | integer | Units ≥ 0 | Stock on hand minus sales |
| stock_status | string | closed, stockout, open_available | Closed first, otherwise stockout if any units are lost |
| calendar_missing | boolean | true or false | No input row for that store, category and date |
| target_observed | boolean | true or false | Source-backed scenario target available. False for inserted or invalid targets even after imputation |
| long_gap | boolean | true or false | Belongs to a run of more than seven consecutive missing dates, flagged retrospectively for quality auditing |
| history_valid | boolean | true or false | 28 calendar days of usable history with no long gap. Short gaps can use past-only estimates |
| closed_corrected | boolean | true or false | Cleaning replaced inconsistent positive demand on a closed day with zero |

Inserted dates have no measured turnover, allocated amount or observed category mix. The cleaned ledger uses only information available by the affected date for its placeholders. Exclude imputed targets from forecast errors and cycles with unavailable demand from policy scoring. Distinguish a store closure from an open store reporting zero sales due to exhausted stock.

The source contains no observed item counts, local weather, inventory or supplier records. Price reductions mechanically increase estimated quantity at fixed turnover. Promotion gaps, region comparisons and temperature patterns describe this scenario and do not identify causal effects.

## Public demo and replay calendar

The independent seed 20261216 generates stores 9001–9020 with 4 store types, weekday effects, annual seasonality, closures and a four-week promotion schedule. It needs no Rossmann files. Collection verifies both generated input hashes. The release profile identifies the data source.

The immutable forecast key consists of model version, store, category, origin and horizon. Labels have a target date and an available_at date. Arrival counts are cumulative by cutoff, with a second scenario that delays publication by two calendar days. The express scenario advances only new short-life orders by one day, subject to a one-day minimum. Prices and quantities remain simulated.

| Field | Meaning |
|---|---|
| `cutoff`, `issued` | Calendar date and cumulative forecast rows issued by then, including future targets |
| `available_at` | First date the recorded outcome can be used for scoring |
| `released`, `two_days_late` | Counts of observed labels available by the cutoff under recorded and two-day delayed release schedules |

## Policy evaluation and weekly orders

| Field | Meaning |
|---|---|
| `regular_lead`, `lead` | Standard and chosen supplier lead times in calendar days |
| `multiplier` | Factor applied to the reserve, with 1 as the reference |
| `express_orders` | Count of positive orders with a shorter lead than usual |
| `before_delivery` | Unmet units before the first possible receipt from that week's review |
| `above_forecast`, `within_forecast` | Unmet units from that receipt date onward, on days with demand above or at most equal to the daily forecast |
| `review_date`, `next_review` | Closing date of the order decision and the next review seven days later |
| `lead_days`, `arrival` | Supplier delay and earliest receipt date, one processing day plus that delay after review |
| `reserved`, `quantity` | Units committed to other uses and recommended order units after case rounding and limits |

The three timing buckets sum to `lost`. They locate the shortage in the review cycle. The comparison with ordinary delivery recomputes quantities while holding the reserve multiplier fixed. The weekly order file is a planning snapshot, separate from the historical policy replay.
