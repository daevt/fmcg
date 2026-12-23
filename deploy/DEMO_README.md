# FMCG demand planning

[Open the dashboard](https://fmcg-planning-demo.onrender.com/) · [API documentation](https://fmcg-planning-demo.onrender.com/api/docs) · [Service health](https://fmcg-planning-demo.onrender.com/api/health)

## Choose a branch

| Branch | Contents |
|---|---|
| [role/ba-main](https://github.com/daevt/fmcg/tree/role/ba-main) | Integrated Business Analytics project with [24 notebooks](https://github.com/daevt/fmcg/tree/role/ba-main/notebooks), [report and slides](https://github.com/daevt/fmcg/tree/role/ba-main/reports), source code and tests |
| [role/demo](https://github.com/daevt/fmcg/tree/role/demo) | Independent Render application with synthetic data for stores 9001–9020 |
| [Five role branches](https://github.com/daevt/fmcg/blob/role/ba-main/docs/TEAM.md) | Data engineering, analysis, modeling, evaluation and MLOps |
| [Numbered branches](https://github.com/daevt/fmcg/blob/role/ba-main/docs/PROGRESS.md) | Implementation milestones 01–13 |

Clone the full analysis with `git clone --branch role/ba-main https://github.com/daevt/fmcg.git`. Follow the [setup instructions](https://github.com/daevt/fmcg/blob/role/ba-main/docs/PLATFORMS.md) to reproduce the research results. The raw Rossmann files and local research archive stay outside Git.

## Sprint 6 release

The eight views include model comparison, seasonality, shortage timing, a setup budget, weekly CSV orders and session-only sales uploads. The store numbers and model identifier describe the synthetic dataset. Check the deployed API routes to distinguish this application build from earlier builds on the same data.

## Run the synthetic demo

Render builds only `role/demo`. Keep its export separate from the research history. The demonstration uses simulated inputs, so its metrics differ from the report. Monitoring replays historical scenarios. The demand shock begins on open days from 6 June 2015 across all forecast horizons, which is day 2 in the 7-day replay.

```sh
docker build -t fmcg-demo .
docker run --rm -p 127.0.0.1:10000:10000 fmcg-demo
```

Run `python deploy/smoke.py http://127.0.0.1:10000 --profile demo` with requests installed. The check exercises all 18 API paths, including a synthetic upload that stays in the request and response.

Open the [local dashboard](http://127.0.0.1:10000/) or [local API](http://127.0.0.1:10000/api/docs).
