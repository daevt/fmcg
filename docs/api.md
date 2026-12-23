# Replenishment API

The [public API](https://fmcg-planning-demo.onrender.com/api/docs) uses synthetic stores 9001–9020. Check [readiness](https://fmcg-planning-demo.onrender.com/api/health) for its model version.

After generating outputs through notebook 23, run `uv run python -m uvicorn api.main:app --port 8000` at the checkout root. For packaged runs use [the joint launcher](dashboard.md). Open [Swagger](http://127.0.0.1:8000/api/docs) or the [OpenAPI schema](http://127.0.0.1:8000/api/openapi.json). All routes below include the public prefix.

## Readiness and planning

| Method and path | Inputs and outputs |
|---|---|
| GET /api/health | Checks one inference on first use. Returns `status`, `profile` and `version`. The two profiles are `research` and `demo`. |
| GET /api/catalog | Returns valid combinations of `store`, `category` and `origin`. Use an entire row from the active profile. The synthetic demo uses stores 9001–9020. |
| POST /api/forecast | Accepts a catalog row, optional `days` from 1 to 14 and stock constraints. Returns daily forecasts with nominal 90% bounds, up to 56 historical days, a weekly order and `model_version`. |

For the local research release, use the following forecast body. Replace 93 with 9001 for the synthetic release.

```json
{"store":93,"category":"long_life","origin":"2015-05-29","days":14,"stock":1287,"inbound":1880,"pack":12}
```

The planner takes stock at close of business. It computes all 14 days with the frozen champion. The default `policy` is `standard` (1×). Choose `optimized` to use the locked store rule from the selection cutoff onward, or `custom` to set `lead` (1–7 days) and `multiplier` (0, 0.5, 1, 1.5, 2). Only custom requests accept overrides. The response includes the selected `order`, `delta_quantity` versus standard and `plans` with quantities under matching stock constraints. It covers the supplier lead time plus seven review days even if `days` is 1. Omit `stock` and `inbound` to use closing inventory and protected-period receipts. Explicit zeros override them. The inventory position is `stock + inbound - committed`. The order respects whole packs, the shelf-life limit and optional `capacity`.

An existing order submitted on day D arrives at the start of D + lead. A recommendation at close of D enters processing the following morning and arrives on D + 1 + lead. Weekly policy evaluation refits forecasts and maintains a separate inventory ledger for each strategy. Use its matched test results to compare policy costs.

### Weekly export

Send a forecast request inside `selected` to `POST /api/orders/weekly`. Use the version from health. The research release accepts the following request.

```json
{"model_version":"2f6e339e27e59af4","selected":{"store":733,"category":"short_life","origin":"2015-07-17","policy":"optimized"}}
```

The JSON array contains one row per catalog series on that date, including zero quantities. Stock and packing overrides affect only the selected series. Other series follow the same policy, except that custom uses standard elsewhere. An optional sibling `budget` object matching the budget endpoint below recalculates rules for every series and takes precedence. Stale versions return 409, unknown keys 404 and infeasible plans 422. The dashboard converts the rows to a UTF-8 CSV.

## Business analysis and scenarios

The category values are `long_life` and `short_life`. Filter GET requests with query parameters and supply POST inputs as JSON.

| Method and path | Inputs and outputs |
|---|---|
| GET /api/analysis/summary | Optional `category`. The overview uses `store_totals` for the store-specific rules, `totals` for the common group rules and `compare` for the champion at 1×. |
| GET /api/analysis/store | Optional `store` and `category`. Returns daily modeled demand, fulfilled sales, losses, open-day promotion profiles and excluded row counts. |
| GET /api/analysis/shortages | Optional `store` and `category`. Returns unmet units by timing under locked store rules over eight test weeks. Fields ending in `_regular` show ordinary delivery at the same reserve multiplier. |
| GET /api/analysis/policies | Common group grid. Choose `phase` from `selection` or `test`, `scenario` from `base`, `delay` or `penalty` and optional `category`. |
| GET /api/analysis/store-policies | Optional `store` and `category`. Returns base results under locked store policies for 16 selection weeks and eight test weeks. |
| POST /api/analysis/budget | Choose store rules on the 16 selection weeks and evaluate the locked rules on the next eight weeks. |
| POST /api/analysis/financial | Reprices the test comparison. Choose `policy` from `store` or `category` with optional store and group filters. Returns summary, stores, details, assumptions and the original pilot chosen on the selection window. Unfiltered store-policy requests include the original shortlist ranked by selection-period gross savings. |
| POST /api/what-if | Use `mode` equal to `order` for a single recommendation or `policy` for a store and group over the eight test weeks. Both modes accept multipliers 0, 0.5, 1, 1.5 or 2. |

**Network budget.** Send to `POST /api/analysis/budget`.

```json
{"budget":10000,"max_stores":20,"investment":500,"express_fee":0,"target":0.95,"expiry_ratio":1}
```

The setup budget covers a single investment per changed store. The objective minimizes setup plus eight weeks of projected operating costs including early orders, estimated from half the 16-week selection costs. The network service floor and maximum expired units relative to 1× apply in selection. The optional shortage, holding and write-off terms match the financial API. A response of `below_target` maximizes service under all hard limits then maximizes net savings at that service. A response of `infeasible` has no plan. For a valid plan, match a row of `rules` by store and category and pass its lead and multiplier to a custom forecast. Keep the same model version.

**Financial example.** Send the default assumptions to `POST /api/analysis/financial`. Holding is per unit-day, penalty per unfilled unit and express fee per early delivery. Setup applies once per changed store. Gross savings include recurring costs, net savings deduct setup and `roi` is null for zero investment.

```json
{"policy":"store","penalty":2,"holding":0.02,"waste_factor":1,"express_fee":0,"investment":500}
```

**Order example.** Send to `POST /api/what-if`. The new lead time can be 1–7 days. Reference and alternative share existing stock and inbound. Inspect `delta_quantity`.

```json
{"mode":"order","store":93,"category":"long_life","origin":"2015-05-29","lead":3,"multiplier":1.5,"pack":12}
```

**Policy example.** Send to the same endpoint. Choose `base`, `delay` or `express` for short-life goods. Long-life goods support standard and delayed delivery. The financial charge fields also apply here. Changes do not reselect a policy.

```json
{"mode":"policy","store":93,"category":"short_life","multiplier":1.5,"scenario":"express","express_fee":10}
```

## Forecast accuracy and development diagnostics

- `GET /api/analysis/performance` accepts optional `store`, `category` and `horizon` (1–14). It returns matched holdout scores, errors by horizon, daily totals, a shared-bin error histogram and the global importance sample. Packaging computes Holt-Winters from the history available at each origin.
- `GET /api/analysis/seasonality` accepts optional `store` and `category`. It returns weekly STL components, autocorrelation through day 28 and the release cleaning audit.

## Monitoring and model review

- `POST /api/monitoring/import` accepts JSON with `model_version` from health, `csv_text` and optional `previous_csv`. It returns normalized CSV, a list of series, missing dates and the scoring basis. Keep the returned CSV in the session and supply it as `previous_csv` to append a batch. See the [CSV contract](monitoring.md).
- `POST /api/monitoring/actuals` accepts `model_version`, merged `csv_text`, `store`, `category`, `horizon` and optional `as_of`. It returns dated errors, episode markers, pending counts and review status. Both endpoints are stateless. A version mismatch returns 409.

- `GET /api/monitoring?store=93&category=long_life&horizon=7&mode=normal&as_of=2015-06-20` returns released matches, pending labels, rolling errors, alert episodes and category-level drift. Select a horizon from 1 to 14. Use `late` to delay labels by two days or `shock` for a demand stress test. See [monitoring](monitoring.md) for the review thresholds.
- `GET /api/models/comparison?as_of=2015-06-20` withholds candidate scores until evaluation is complete. Omit the cutoff for the final decision. Possible states are `insufficient_data`, `retain` and `pending_approval`. Neither endpoint trains or promotes a model.

## Validation and recovery

Expect 422 for invalid fields or ranges in the request body, 404 for an unsupported planning key and 503 for unavailable release data or inference. The API makes no persistent inventory changes. Restore the last verified bundle and restart the process after a release failure.

Run `uv run pytest tests/test_api.py tests/test_finance.py tests/test_monitoring.py`. Use notebooks 16 and 23 for full-run planning and monitoring checks. See [deployment](deployment.md) for the HTTP smoke test on a single public origin.
