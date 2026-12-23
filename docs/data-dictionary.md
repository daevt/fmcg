# Data dictionary

Each row represents one store, modeled category and calendar date. The raw source supplies one turnover amount per store and date. Keep a single source amount or sum the two allocated amounts. Adding the repeated source amounts would double turnover. The local source manifest records the SHA-256 digests and selected IDs.

## Observed inputs

| Field | Type | Unit and valid values | Source or interpretation |
|---|---|---|---|
| store | integer | Positive ID | Rossmann Store |
| date | date | Calendar date | Rossmann Date, daily resolution |
| revenue_source | numeric | EUR ≥ 0 | Sales, repeated for both categories. Missing on inserted dates |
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

The ledger consumes first-expiring lots first. Receive deliveries and discard expired lots before demand. Every seventh day beginning at the end of the first date, use the mean demand over up to 14 calendar days ending today. The target is round(0.90 × mean × (lead days + 7)). This deliberately modest coverage creates cases of unmet demand. The reference ledger is for diagnostic use. Evaluate alternative inventory policies on matched initial conditions.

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

## Synthetic demo inputs

Only the demo profile replaces the raw Rossmann files. In `src/fmcg/demo_source.py`, seed 20261216 fixes the generator, i is a zero-based store index and t counts days since 1 January 2013. The generator builds the two source tables before the same scenario and cleaning steps used in research.

| Field | Type | Unit and valid values | Generation |
|---|---|---|---|
| Store | integer | ID 9001–9020 | 9001 + i, shared by both files |
| StoreType | string | a, b, c, d | Five consecutive stores per type |
| Assortment | string | a, b, c | Cycle through the three values by i |
| CompetitionDistance | integer | 20–4,199 metres | One discrete uniform draw per store |
| Date | date | 2013-01-01 through 2015-07-31 | One row per calendar day per store |
| StateHoliday | string | 0, a, b, c | Demo-specific calendar. a is 1 January, b is 25 December, c is 1 May and 0 covers other dates |
| SchoolHoliday | integer | 0 or 1 | July and August |
| Open | integer | 0 or 1 | Closed on the three holidays. Only type b opens on Sundays |
| Promo | integer | 0 or 1 | Open weekdays when (floor(t / 7) + i) mod 4 equals 1 |
| Sales | integer | Simulated currency per day ≥ 0 | Zero on closures. Otherwise round the product of the factors below |

Base turnover is 3,400 + 300 × i. Multiply by the seasonal trend 1 + 0.08 × sin(2π(t + i) / 365.25) + 0.00014 × t, the Monday–Sunday factor (1.17, 1, 0.92, 1.02, 1.08, 1.22, 0.78), 1.32 during promotions or 1 otherwise, and lognormal noise with log mean 0 and log standard deviation 0.095.

## Forecast inputs

These fields come from `src/fmcg/features.py`. Compute history within a store and category using consecutive completed dates. The sales comparison substitutes sales for demand. Only training rows determine the numeric scales, missing-value medians and category codes.

| Field | Type | Unit and valid values | Generation |
|---|---|---|---|
| origin | date | Completed day with valid 28-day history | Close of business when issuing the forecast |
| horizon | integer | 1–14 calendar days | Target date minus origin |
| weekday, week, month | integer | 0–6, 1–53, 1–12 | Target weekday starting Monday, ISO week, calendar month |
| weekend | integer | 0 or 1 | One for Saturday and Sunday |
| lag_1, lag_7, lag_14, lag_21, lag_28 | numeric | Units/day ≥ 0 | Lag i uses the observation i − 1 days before origin, so lag_1 is the latest completed day |
| mean_7, mean_14, mean_28 | float | Units/day ≥ 0 | Arithmetic mean of the last 7, 14 or 28 days including origin |
| std_7, std_28 | float | Units/day ≥ 0 | Population standard deviation over the indicated window including origin |

## Public demo and replay calendar

The immutable forecast key combines model version, store, category, origin and horizon. Each label has its own release date. One label may match forecasts from several origins.

| Field | Type | Unit and valid values | Generation |
|---|---|---|---|
| model_version | string | 16 lowercase hex characters | Identifier from the model manifest, not an application commit |
| cutoff | date | Day within the replay calendar | Latest day included in the observation snapshot |
| issued | integer | Forecast rows ≥ 0 | Count of issues with origin at or before cutoff |
| available_at | date | On or after target date | First scoring date. Defaults to the target date when omitted in a sales upload |
| released, two_days_late | integer | Observations ≥ 0 | Counts of observed labels available by cutoff under the original schedule and after adding two calendar days |

## Inventory replay and policy evaluation

Each scenario starts from identical lots and scheduled receipts within each series and phase. An order placed during morning processing arrives after the stated supplier delay. The interactive order uses the preceding close as its review date.

| Field | Type | Unit and valid values | Generation |
|---|---|---|---|
| phase, cycle | string, integer | selection 0–15 or test 0–7 | Cycle index within the 16 selection or eight test weeks |
| origin | date | Day before a cycle starts | Forecast issue shared by the seven dates in that cycle |
| model | string | lightgbm or seasonal_naive | Forecast model for the replay |
| scenario | string | base, delay, penalty, express, control | Regular supply, an extra day, double shortage cost, one day earlier for short-life goods or the matched forecast control |
| observed, eligible | boolean | true or false | Daily target observed, and all seven daily targets observed within that cycle, respectively |
| initial_state | string | 12 hex characters | Fingerprint of the common starting stock and outstanding orders after warm-up |
| regular_lead, lead | integer | 1–7 days | Standard and scenario supplier delays, clipped to the range |
| multiplier | float | 0, 0.5, 1, 1.5, 2 | Reserve factor, with 1 as the reference |
| demand, prediction | integer, float | Units/day ≥ 0 | Simulated demand and the corresponding daily forecast available at review |
| buffer | float | Units ≥ 0 | Multiplier times the calibrated cumulative reserve for the protection period |
| opening, received, expired | integer | Units ≥ 0 | Prior closing balance, arrivals due today, units discarded before sales |
| ordered | integer | Units ≥ 0 | New order in the first morning of each cycle, zero otherwise |
| sold, lost | integer | Units/day ≥ 0 | Demand fulfilled from usable stock, then demand minus sold |
| closing | integer | Units ≥ 0 | Opening + received − expired − sold |
| holding_cost, expiry_cost, shortage_cost | float | Simulated currency/day ≥ 0 | 0.02 × closing units, unit price × expired units and 2 × lost units (4 in the penalty case) |
| express_orders | integer | Orders ≥ 0 | Count of positive orders with a shorter lead than usual |
| before_delivery | integer | Units ≥ 0 | Loss before the earliest possible receipt from that review |
| above_forecast, within_forecast | integer | Units ≥ 0 | Loss on later days with demand above the forecast or at most equal to it, respectively |

The three timing buckets sum to `lost`. The regular delivery comparison recalculates quantities with the same reserve multiplier.

## Weekly order CSV

One row per store and category on the review date, including zero orders. The keys store, category, model_version and multiplier follow the definitions above. Manual inventory inputs apply to the selected series.

| Field | Type | Unit and valid values | Generation |
|---|---|---|---|
| review_date, next_review | date | Supported origin, then seven days later | Closing decision date and next scheduled review |
| policy | string | standard, optimized, custom, budget | Applied rule for this series |
| lead_days, protection_days | integer | 1–7, 8–14 days | Supplier delay and supplier delay plus the seven-day review interval |
| arrival | date | Review date + 1 + lead_days | Earliest receipt after one processing day |
| stock, inbound, reserved | integer | Units ≥ 0 | Closing balance, timely receipts, prior commitments |
| pack, capacity | integer | Case size ≥ 1 unit, capacity ≥ 0 units or blank | Case multiple and optional storage ceiling |
| inventory_position | integer | Signed units | Stock + inbound − reserved, possibly negative |
| expected_demand, safety_stock | float | Units ≥ 0 | Forecast sum over protection days and scaled calibrated reserve, displayed to two decimals |
| quantity | integer | Units ≥ 0 in whole cases | Round positive expected demand plus reserve minus inventory position up to packs, then apply shelf and space limits |
| limited_by_shelf, limited_by_capacity | boolean | true or false | Whether each successive limit reduced the order |
