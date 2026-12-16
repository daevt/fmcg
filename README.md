# FMCG demand planning

A weekly replenishment study using store turnover and a simulated supply chain.
Independent reference implementation with AI assistance. The assignment requires
team-authored code. Keep this distinction explicit in any submission.

## Getting started

Use Python 3.12, uv and a Jupyter kernel in the project environment. Run
`uv sync --frozen`. Place the two Rossmann CSVs under `data/raw`, set the
environment variable `FMCG_RAW`, or use a private `local.yaml` with a `raw`
key pointing at the input directory. Use only data you are entitled to access.

Run `uv run python tools/run_notebooks.py` for sequential execution, or append
two notebook numbers to limit the run. Every notebook starts in a fresh kernel.
Executed copies and figures remain under `artifacts/`. Run
`uv run pytest -q` for automated checks. See [progress](docs/PROGRESS.md).

Each feature branch starts at the latest tested merge on `codex/ba-main`.
Review the named changes, run the affected notebooks, and merge with
`--no-ff` only after the checks pass. Never commit raw inputs or private outputs.
