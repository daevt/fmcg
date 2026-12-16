# Release checks for research and synthetic demo data

## Verified public release · 16 December 2026

[Dashboard](https://fmcg-planning-demo.onrender.com/) · [API explorer](https://fmcg-planning-demo.onrender.com/api/docs) · [Readiness](https://fmcg-planning-demo.onrender.com/api/health) · [Render deployment](https://dashboard.render.com/web/srv-dch9vv6tlv9c738g9vbg/deploys/dep-dcha006tlv9c738ga680) · [GitHub Actions](https://github.com/daevt/fmcg/actions/runs/49818920883)

| Item | Verified release |
|---|---|
| Render | Dat's workspace · fmcg-planning-demo · Singapore · Docker · Free 512 MB |
| Source | [daevt/fmcg](https://github.com/daevt/fmcg/commit/19005289804a804c1280c28d1366454c08a1cea1) · private · branch `role/demo` · commit `1900528` |
| Model | `c4bc9439ddc4df10` · demo · stores 9001–9020 |
| Published ZIP SHA-256 | `acee6b77c6ec63ded0bd6d8c0e0b291ceb1fff72b91d15ea79abb28421088edf` |
| Controls | Auto-deploy off · readiness `/api/health` · no external database |
| External checks | 21:30 and 21:33 UTC+7 · HTTP smoke and V2 example checks passed without login |

GitHub Actions built the runtime, started the packaged container with a 512 MB memory limit and checked the proxy on port 10081. Render reported Live. The first probes during Python startup returned 502 before readiness passed. A free instance can sleep when idle. Allow a minute or more for a cold start and wait for the readiness endpoint to return `ready` before presenting.

All seven views loaded in Edge through the public origin. A one-day view and a fourteen-day view both recommended 2,172 units for store 9001 on 17 July. Changing setup per store from 500 to 250 moved net savings from −2,579.56 to +1,670.44. In monitoring, Play and Pause advanced the replay, delayed labels left two observations unmatched on 20 June and a demand shock triggered review. All results are synthetic.

Run both checks from the research worktree with the locked dependencies. The second test pins the example values for this release and uses the public origin by default.

```powershell
uv run python deploy/smoke.py https://fmcg-planning-demo.onrender.com --profile demo
uv run python tools/check_demo_v2.py
```

For a new release, follow the [profile setup](PLATFORMS.md), export to a new directory and compare its manifest with the intended demo. Publish only the reviewed export to the private demo branch. Check the CI run before using Manual Deploy in Render. Verify both the public domain and the interactive views. If a future release fails, redeploy the last verified synthetic commit and repeat the checks. The private repository holds the analysis on `role/ba-main`. Keep raw data and the research archive on the local machine. Render tracks only `role/demo`.

## Choose the profile

Use the local research run for coursework results. Only the separately generated synthetic demo belongs in a public deployment. The packager checks both profiles, verifies the demo source hashes against the synthetic generator, and matches the issued forecasts and challenger review to the current model version.

Complete the analytical pipeline through notebook 23 in the intended environment. Use Python 3.12 and the committed lock file. For the local research archive, point `FMCG_ARTIFACTS` at the private output directory or leave it unset for the default `artifacts` path.

```sh
uv sync --locked
uv run pytest tests/test_api.py tests/test_dashboard.py tests/test_monitoring.py tests/test_deployment.py
uv run python deploy/prepare.py
docker build -t fmcg-ba .
docker run --rm -p 127.0.0.1:10000:10000 fmcg-ba
```

Use a second terminal to run `uv run python deploy/smoke.py --profile research`. Visit `http://127.0.0.1:10000` and `http://127.0.0.1:10000/api/docs`. Rehearse all views to test the Streamlit WebSocket and chart controls. The local research archive at `.release/bundle.zip` and its image contain derived data and stay private.

For a demo, set `FMCG_ARTIFACTS` to the independent synthetic output directory. Run `uv run python deploy/prepare.py --demo`. The command writes `.release/demo/bundle.zip` and prints the digest, profile and model version. Only the isolated demo export may stage this archive at its own `.release/bundle.zip`. Use the demo export directory as the Docker build context. The public package must exclude source CSVs, research results, local configuration and historical private archives.

## Runtime and cloud verification

Nginx forwards `/api/` to FastAPI on loopback port 8000 and the remaining paths to Streamlit on 8501. The supervisor stops all workers if one exits. The image uses one API worker, limits numerical threads and omits training-only graphics and scikit-learn packages. The released model uses a native LightGBM booster. The runtime needs no local virtual environment.

1. Build the synthetic export with Docker. For a constrained test, run `docker run --rm --memory=512m -e PORT=10081 -p 127.0.0.1:10081:10081 fmcg-demo` after building a local image tagged `fmcg-demo`.
2. Run `uv run python deploy/smoke.py http://127.0.0.1:10081 --profile demo`. Confirm the response version and the visible demo badge. The Linux CI workflow builds the source-only runtime and checks a full synthetic bundle when available.
3. Configure a Render Docker web service from the authorized synthetic export. Use its default container command and platform-provided `PORT`. Set readiness to `/api/health`. Verify the external origin using the same smoke command, then test 1-day and 14-day forecasts, what-if overrides, the three monitoring modes and the read-only model comparison from a signed-out browser.
4. Record the verified URL, check time, commit, model version and archive digest. Roll back to the prior verified image on a failed check. This historical replay has no persistent cloud ingestion or automatic retraining job.
