# Replenishment API

Start the service from the checkout root using `uv run python -m uvicorn api.main:app --port 8000` after generating model and policy outputs. Browse `http://127.0.0.1:8000/api/docs`. The public prefix is `/api`.

| Method and path | What to verify |
|---|---|
| GET /health | Readiness checks the planning release and one live inference on first use. |
| GET /catalog | Complete store, category and origin combinations for the historical calendar. |
| POST /forecast | Send one catalog row and optional integer overrides. Returns 1–14 daily predictions, 90% prediction bands, up to 56 days of history, the model version and a weekly order. |
| GET /analysis/summary | Test results under the policy chosen before testing and the champion at 1×. Filter by category. |
| GET /analysis/store | Daily modeled demand, sales, losses and weekday promotion profiles with optional store and category. |
| GET /analysis/policies | Sensitivity by phase (`selection` or `test`), scenario (`base`, `delay`, `penalty`) and optional category. |

An example POST body for a supported store follows. Use a row returned by the catalog for other runs.

```json
{"store": 93, "category": "long_life", "origin": "2015-05-29", "days": 7, "pack": 12}
```

**Decision rule.** The planner sees the close of the origin date. The service runs the released model on eligible features for the following 14 days. An order protects supplier lead time plus seven review days, regardless of the chart length. Omitting `stock` and `inbound` uses the modeled closing balance and receipts due during protection. Explicit zeros override these defaults. Reserved units (`committed`) reduce the inventory position. Whole packs (`pack`) and the optional storage limit (`capacity`) constrain the order.

**Two delivery clocks.** Existing inbound orders come from the reference ledger. An order already submitted on day D arrives at the start of D + lead. A new recommendation is made at close and submitted for processing the next morning. The policy replay allows the full lead time before its arrival on D + 1 + lead.

**Interpreting differences.** The forecast endpoint uses the frozen champion and a standard 1× buffer on reference stock. Inventory reports refit models weekly and replay separate inventory states with the model and multiplier locked during selection. A single planning request cannot reproduce the entire policy replay.

**Failure behavior.** A bad field or range returns 422. An unsupported planning key returns 404. Invalid assets or unavailable inference return 503. Restore the last verified bundle and restart the process after any release change. The API makes no persistent stock adjustments.

**Verification.** Run `uv run pytest tests/test_api.py` on synthetic fixtures. Execute notebook 16 on the full run for prediction parity and order stability. Confirm that category demand is modeled and distinguish sales limited by available stock from latent demand.
