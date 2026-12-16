# Local milestones

Follow `git log --first-parent --oneline codex/ba-main` for accepted changes. Each record below is completed only after the branch checks have run. Notebook outputs remain local. Hosting and remote publication are separate.

| Branch | Evidence | State |
|---|---|---|
| codex/01-foundation | configure Python 3.12, independent data paths and isolated notebook execution | Checked locally |
| codex/02-business-data | select stores using the development calendar and define business KPIs | Checked locally |
| codex/03-synthetic-data | generate two product groups and audit the supply assumptions | Checked locally |
| codex/04-eda | diagnose seasonality, promotions and variation across stores | Checked locally |
| codex/05-data-cleaning | reconcile calendar gaps and distinguish censored sales | Checked locally |
| codex/06-feature-engineering | build point-in-time features and validate expanding windows | Checked locally |
| codex/07-forecasting | compare weekly forecasts, means, smoothing and the LightGBM grid | Checked locally |
| codex/08-model-evaluation | calibrate daily uncertainty and save the fitted forecasting package | Checked locally |
| codex/09-inventory-optimization | simulate lot expiry and select replenishment policies before evaluation | Checked locally |
| codex/10-api | serve model predictions and stock decisions through FastAPI | Checked locally |
| codex/11-dashboard | present business and planning views in Streamlit | Checked locally |
| codex/12-monitoring-deployment | track delayed actuals and prepare a containerized local release | Checked locally |
