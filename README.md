# FMCG demand planning

[Live synthetic demo](https://fmcg-planning-demo.onrender.com/) · [Swagger](https://fmcg-planning-demo.onrender.com/api/docs) · [Deployment checks](docs/deployment.md) · [Kết quả kinh doanh V2](docs/V2.md)

The public app runs on a free instance. A cold start can take a minute or more. Its model uses independently generated data for stores 9001–9020. Use the local research profile to reproduce the report.

How much should a store order each week when additional stock could prevent a shortage or expire? This local Business Analytics project models two categories at 20 Rossmann stores. It includes 24 notebooks, a fitted forecasting API, eight Streamlit views, matched inventory experiments and monitoring.

**[Phân công 5 vai trò](docs/TEAM.md)** · [Nền tảng cần chuẩn bị](docs/PLATFORMS.md) · [Branch history](docs/PROGRESS.md) · [Submission checklist](docs/SUBMISSION.md) · [Report](reports/FMCG.pdf) · [Slides](reports/FMCG.pptx) · [Demo script](docs/DEMO.md)

This is an independent reference implementation prepared with AI assistance. The course brief requires team-authored submission code. The five role codes describe a proposed division of work. They do not attribute past commits to students.

## Submission and review

[Submission links](docs/LINKS.md) · [Executed notebook 23](reports/Monitoring.ipynb) · [Defense rehearsal](docs/DEFENSE.md)

Run `uv run --locked python -m tools.submission` from this checkout to validate and assemble `artifacts/FMCG-reference.zip`. The archive contains the PDF, PPTX, Beamer, monitoring evidence, data dictionary, links and a SHA-256 manifest. It omits student records, presenter notes, credentials, models and source data.

To refresh the evidence, run notebook 23 after the research pipeline, regenerate the report results and use `uv run --locked python -m tools.submission --refresh`. Review the visible outputs before committing. The research workflow checks Ruff, pytest and the reference archive on pushes and pull requests to `role/ba-main`. The lock uses NumPy 2.3.x with pandas 2.3 to avoid deprecated timedelta conversions.

## Start on this computer

Clone with `git clone --branch role/ba-main https://github.com/daevt/fmcg.git` or open the independent worktree on `role/ba-main` in VS Code. In PowerShell, from the root of that worktree, run the following command after a complete local run.

```powershell
.venv\Scripts\python.exe tools/demo.py
```

The process starts [Streamlit](http://127.0.0.1:8501) and [FastAPI docs](http://127.0.0.1:8000/api/docs) on loopback. Use Ctrl+C to stop both. Choose different ports with `--api 18049 --ui 18549` if needed. Run with `--check` to exercise the HTTP endpoints and all eight views, then stop automatically.

## Rebuild from source

Prepare Git, [uv](https://docs.astral.sh/uv/), Python 3.12 and VS Code with Python and Jupyter extensions. Obtain [Rossmann Store Sales](https://www.kaggle.com/competitions/rossmann-store-sales/data) under the competition terms. Place `train.csv` and `store.csv` under `data/raw`. Alternatively set `FMCG_RAW` or add a private `local.yaml` with a `raw` key and an absolute input directory. The current machine uses the original checkout's input files read-only.

```powershell
$env:UV_CACHE_DIR = Join-Path (Get-Location) '.cache/uv'
uv sync --frozen
$env:PYTEST_DEBUG_TEMPROOT = Join-Path (Get-Location) '.cache'
uv run python tools/run_notebooks.py 0 23
uv run pytest -q
uv run ruff check .
uv run python deploy/prepare.py
uv run python tools/demo.py --check --bundle
```

The pure test suite uses synthetic fixtures. The full pipeline uses the local Kaggle files. Notebook 11 refits on 24 Fridays and can take several minutes. Each notebook gets a fresh kernel. Use the project kernel in VS Code for interactive work. The original notebook files are clean, with executed copies kept locally under `artifacts/executed/`. To rebuild into a separate output folder, set `FMCG_ARTIFACTS` to an absolute directory before starting.

| Notebooks | Work | Main outputs under artifacts |
|---|---|---|
| 00–03 | Environment, KPI definitions, source audit, generation | source_manifest.json, generated_panel.parquet |
| 04–06 | EDA, seasonality, [cleaning](docs/cleaning-decisions.md) | figures, cleaning.json, cleaned_panel.parquet |
| 07–08 | Features and chronological splits | features.parquet, splits.json |
| 09–10 | Baselines and 16 LightGBM settings | validation_metrics.csv, selection.json |
| 11–12 | Forecast evaluation and calibration | test_metrics.csv, best_model, safety_stock.csv |
| 13–15 | Stock ledger, policy selection, business decision | policies.csv, recommendations.csv, pilot.json |
| 16–17 | [API](docs/api.md) checks and [monitoring](docs/monitoring.md) | monitoring_summary.json, versioned issued and actual data |
| 18–19 | Simulated arrivals and model retraining | arrival_calendar.csv, model_comparison.json |
| 20–21 | Interval comparison and constrained store policies | interval_selection.csv, store_solver.csv, store_policy_summary.csv |
| 22–23 | Financial sensitivity and dated monitoring checks | financial_totals.csv, financial_pilot.json, monitoring |

## Performance and uploaded sales

Build the release with `uv run python deploy/prepare.py` after running the notebooks. The bundle includes matched holdout predictions for LightGBM, Holt-Winters and Seasonal Naive, the cleaning audit and LightGBM input importance. Run `uv run python tools/demo.py --bundle` for the local research dashboard. Older ZIPs need rebuilding for the new views.

Open **Model Performance** to filter accuracy by series and horizon, **Demand Analysis → Seasonality & quality** for development diagnostics and **Model Monitoring → Upload CSV** to evaluate incoming observations. The [import guide](docs/monitoring.md) explains the required fields and session storage.

## Read the results

The weekly policy experiment runs 16 selection weeks and eight test weeks. Each group has 30 shared forecast, buffer and supply scenarios and one common-buffer control. Ten extra express-delivery scenarios for short-life items bring the totals to 31 for long-life and 41 for short-life items. Each period uses a matched starting ledger after 13 reference weeks. The [interactive planner](docs/dashboard.md) uses the frozen model at one historical decision date. It defaults to a 1× reserve and also supports the optimized store rule, custom settings and a plan subject to a setup budget. The modeled scenarios are illustrative. Category sales, shortage costs and stock records are synthetic. See the [data dictionary](docs/data-dictionary.md).

## Work by role

Use `uv run python tools/check_role.py TV1 --list` to see one person's notebooks, presentation parts and reviewer. Omit `--list` for role-specific tests. The five local role branches were integrated in dependency order. Before starting a new change, update the relevant role branch from the accepted main release. Review changes and merge with `--no-ff` into `role/ba-main`. The numbered feature branches preserve their tested milestones. The original `master` belongs to the separate reference history.

## Rebuild the deliverables

Run `uv run python reports/generate_results.py` after notebook 23 and compile with `tectonic reports/FMCG.tex`. The tracked TeX, result macros and report figures also allow recompilation without rerunning the notebooks. The slide builder requires Node.js and the bundled `@oai/artifact-tool` module. Set `RUNTIME_NODE_MODULES` to the containing node_modules directory and run `node reports/build_slides.mjs - artifacts/rebuilt.pptx`. See the source header for optional validation helpers.

### Beamer presentation

Use the [audience slides](reports/FMCG_Beamer.pdf) for the talk and the [presenter copy](reports/FMCG_Presenter.pdf) for rehearsal. The first 15 slides follow the PowerPoint speaking order. Footer links open eight supporting pages. Keep the [PowerPoint](reports/FMCG.pptx) for the course submission.

With TeX Live installed, run `latexmk -pdf -outdir=build FMCG_Beamer.tex FMCG_Presenter.tex` from `reports/`. Both files use the tracked `results.tex`, `FMCG_appendix.tex` and figures. For the local links on slides 11 and A8, start `uv run python tools/demo.py --bundle --api 18049 --ui 18549` from the repository root. The public demo has separate synthetic data.

## Deployment status

The private [daevt/fmcg](https://github.com/daevt/fmcg) repository contains the research history on `role/ba-main` and a separate [role/demo](https://github.com/daevt/fmcg/tree/role/demo) branch for Render. Follow [deployment instructions](docs/deployment.md) for the private release bundle, Docker, Nginx and Render. Keep raw Kaggle files, credentials, local execution logs and the research model archive private. The reviewed monitoring snapshot belongs only on the private research branch.
