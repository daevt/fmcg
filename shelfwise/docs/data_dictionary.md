# Data dictionary

`Source` tells you where a field comes from: **Rossmann** (Kaggle), **Simulated** (Part 1) or **Derived** (Parts 3 and 4).
All simulation settings are in [`config.yaml`](../config.yaml). Seed 42 and the store ID fix every random draw.

## 1. Calendar: one row per store and day (`calendar.parquet`)

| Column | Type | Unit | Valid range | Source | Logic or business assumption |
|---|---|---|---|---|---|
| store | integer | ID | 1–1115 | Rossmann | 20 stores sampled, 5 per store type |
| date | date | day | 2013-01-01 to 2015-07-31 | Rossmann | |
| revenue | integer | EUR | ≥ 0 | Rossmann | Store turnover of the day (`Sales`) |
| open | integer | flag | 0, 1 | Rossmann | Planned opening day |
| promo_rossmann | integer | flag | 0, 1 | Rossmann | Chain promotion |
| state_holiday | string | code | 0, a, b, c | Rossmann | None, public, Easter, Christmas |
| school_holiday | integer | flag | 0, 1 | Rossmann | |
| promo | integer | flag | 0, 1 | Simulated | Rossmann promotion **or** an extra store campaign, Friday and Saturday, once every 8 weeks |
| discount_fresh | float | share of list price | 0 or 0.10–0.25 | Simulated | Uniform draw per week, applied on promotion days only |
| discount_packaged | float | share of list price | 0 or 0.05–0.15 | Simulated | Same logic; packaged goods get smaller discounts |
| weather_index | float | none | −1 to 1 | Simulated | sin(2π(day of year − 105)/365.25): peaks in mid July. Climate, not a forecast, so it is known in advance |

## 2. Product and store attributes: one row per store and category (`series_info.csv`)

| Column | Type | Unit | Valid range | Source | Logic or business assumption |
|---|---|---|---|---|---|
| category | string | label | fresh, packaged | Simulated | Two groups that contrast spoilage risk with long lead times |
| store_type, assortment | string | code | a–d, a–c | Rossmann | |
| competition_distance | float | metres | ≥ 0 or missing | Rossmann | Distance to the nearest competitor |
| region | string | label | north, central, south, west | Simulated | Uniform draw per store |
| weather_sensitivity | float | none | 0.10–0.40 fresh, 0.04–0.16 packaged | Simulated | How strongly the category share follows the weather index |
| list_price | float | EUR per unit | 4.50 or 8.00 | Simulated | Typical basket item of each category |
| shelf_life_days | integer | days | 10 or 90 | Simulated | Units can be sold on this many days after arrival |
| perishable | integer | flag | 0, 1 | Simulated | 1 for fresh |
| lead_time_days | integer | days | 1–4 fresh, 4–7 packaged | Simulated | Drawn once per store; fresh suppliers deliver faster |

## 3. Point-of-sale export: what the store system reports (`pos_export.parquet`)

| Column | Type | Unit | Valid range | Source | Logic or business assumption |
|---|---|---|---|---|---|
| units_sold | integer | units per day | ≥ 0 after cleaning | Simulated | min(true demand, stock available) |
| stock_available | integer | units | ≥ 0 | Simulated | Previous closing stock + received − expired |
| closing_stock | integer | units | ≥ 0 | Simulated | stock_available − units_sold |
| on_order | integer | units | ≥ 0 | Simulated | Ordered earlier and not delivered yet, at the close of the day |
| received | integer | units | ≥ 0 | Simulated | Orders arrive lead time + 1 days after the Friday order |
| expired | integer | units | ≥ 0 | Simulated | Units past their shelf life, oldest sold first |

**Injected defects.** Kaggle data are already tidy. To give the cleaning step a verifiable task we remove 1% of the rows,
duplicate 0.5%, misspell 3% of the category labels and turn 0.2% of the sales negative.

## 4. True demand: scoring only (`ground_truth.parquet`)

| Column | Type | Unit | Valid range | Source | Logic or business assumption |
|---|---|---|---|---|---|
| demand_true | integer | units per day | ≥ 0 | Simulated | revenue × category share ÷ price of the day |
| units_lost | integer | units per day | ≥ 0 | Simulated | demand_true − units_sold |

Category share of fresh = store base (0.20–0.40) + 0.025 Friday–Sunday + 0.025 on promotion days
+ 0.04 × weather index × sensitivity + persistent noise (AR(1), coefficient 0.6, sd 0.015), kept between 0.10 and 0.60.
Packaged receives the rest. A real retailer never sees this table. A test checks that features, models, the application
and monitoring do not read it.

## 5. Clean panel: one row per store, category and day (`panel_clean.parquet`)

| Column | Type | Unit | Valid range | Source | Logic |
|---|---|---|---|---|---|
| reported | boolean | flag | | Derived | False if the export had no usable row for the day |
| stockout | boolean | flag | | Derived | Open, reported, closing stock = 0 |
| demand | float | units per day | ≥ 0 | Derived | Sales on normal days, estimated demand on stockout and unreported days |
| demand_source | string | label | observed, stockout, unreported, closed | Derived | Origin of the demand value |

## 6. Features (`features.parquet`)

One row per origin, series and horizon (1–14 days). Ratios are divided by `level_28`.

| Column | Meaning | Known when |
|---|---|---|
| level_28 | Average open-day demand, last 28 days | Close of the origin day |
| level_7_ratio, level_14_ratio | Recent level against `level_28` | Close of the origin day |
| volatility_28 | Standard deviation ÷ mean, last 28 days | Close of the origin day |
| promo_uplift_56 | Promotion days ÷ regular days, last 56 days | Close of the origin day |
| lag_14_ratio, lag_21_ratio, lag_28_ratio | Demand 14, 21 and 28 days before the target day | At or before the origin |
| promo_lag_21 | Was the day 21 days earlier a promotion day? | At or before the origin |
| comparable_4_ratio | Mean of the last 4 days with the same weekday and promotion status, at least 14 days old | At or before the origin |
| horizon, weekday, day_of_month, week_of_year, month | Position in time | Always |
| promo, discount_depth, is_holiday, school_holiday, closed_yesterday, closed_tomorrow, weather_index | Plan for the target day | Published in advance |
| store, category, store_type, assortment, region, competition_distance, weather_sensitivity | Profile | Fixed |
