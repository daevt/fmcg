# Monitoring and retraining

Run notebook 17 after the planning release. For a replay without notebook charts, use `uv run python -m fmcg.monitoring`. The optional `--as-of 2015-06-20` produces an earlier evaluation snapshot. Rerun without that flag before packaging the final results.

## Inputs and publication times

- Each model version owns a folder under `artifacts/monitoring/`. The register in `issued.parquet` preserves the original prediction and bounds for every issue date, target date, horizon, store and category. Changing the forecast under an existing version is an error.
- The initial `actuals.parquet` is a historical simulation. Each store, category and target date has at most one row. Initially, `available_at` equals the target day. Use a later release date to simulate a delayed label. Subsequent runs preserve the actuals table. To incorporate newly arrived labels, replace the file atomically with the complete updated table and the original schema. Keep revision history outside the active directory.
- The evaluator filters out incomplete source labels and uses only actuals released by the cutoff. Late arrivals can revise retrospective windows. A prior alert report can be reproduced against its original as-of date and actuals version.
- `reference.csv` contains category and horizon MAE from calibration. The API reads the three inputs when serving `GET /api/monitoring?store=93&category=long_life&horizon=7&mode=normal&as_of=2015-07-31`. Use a supported key from `/api/catalog`. Set `mode=shock` for the stress replay or `mode=late` to delay every actual by two calendar days. Historical mode adds no fresh data from outside the local bundle.

## Interactive replay

The dashboard opens at the final date. Play restarts a completed replay at the first target for the selected horizon and advances one calendar day every two seconds. Pause to inspect the ledger. Next day advances one day. Reset returns to the first eligible target. Select a specific date while paused to inspect a cutoff directly. Switching the series, mode or horizon starts a new review. The cursor belongs to the current browser session.

The latest matched date and pending count distinguish a late label from a low error. A series can be waiting, warming up, stable, under watch or awaiting review. The PSI panel compares recent lagged demand for the category to training deciles, using up to 28 available forecast origins. Notebook 23 checks normal and delayed releases on every replay day and verifies the review outcome.

## Review criteria

Track demand MAE, RMSE, bias, MAPE and open-day prediction coverage over 14 calendar days. Require seven matched labels. MAPE counts positive demand only. Demand minus forecast defines bias. Also compare the forecast with actual sales under the simulated stock constraints. Low sales on stockout days can hide true demand.

Review a series when MAE stays above the higher of ten units and 1.25 times calibration MAE for two consecutive target dates. Count the first alert day of each streak as one episode. Missing dates break the streak. The stress scenario adds 1,000 units to modeled demand on open days starting on day eight of the shared target calendar (6 June 2015). The seven-day horizon starts on 5 June, so the stress begins on its second replay day. This diagnostic leaves actual sales and the inventory path fixed. Notebook 17 also computes lagged-demand PSI from training quantile bins and the latest 28 forecast origins.

## Response

1. The analyst checks late labels, closed dates, promotion schedules, stockouts, input drift and forecast bias. Correct bad inputs before changing a model.
2. If the same error trigger persists after those checks, the modeling owner starts a candidate retraining run using only labels available at the new cutoff. Reserve subsequent dates for validation. Keep the current release active.
3. Refit transformations and rerun time-ordered model selection, interval calibration, matched inventory simulations and HTTP tests. On matched forecast rows and weekly cycles, require at least 5% lower MAE, no increase in WAPE or simulated cost and no decrease in cycle service. Document the review even when the 95% service target remains unmet.
4. Retain the signed-off model version and bundle digest. If the release fails parity, readiness or inventory checks, retain or restore the previous image. A historical replay alone cannot certify production reliability.

Normal and shock scores, per-mode alert files and a versioned feature diagnostic are available in the monitoring folder. `artifacts/monitoring_summary.json` reports the latest cutoff, matched rows, alert rows and distinct episodes.

`GET /api/models/comparison` reads the saved decision for the active release. With `as_of` before the evaluation end, it withholds the candidate scores. An incomplete comparison reports insufficient data. A failed criterion retains the champion. A passing challenger awaits human approval. Neither the API nor the dashboard runs training or promotes a candidate.
