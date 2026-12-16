# Local service and private deployment package

The dashboard and API share one externally visible port. Nginx forwards `/api/` to FastAPI on loopback port 8000 and the remaining paths, including the Streamlit WebSocket, to port 8501. In the Docker image the supervisor stops the other services if one process exits.

## Local checks

Use Python 3.12 and the committed dependency lock. After completing notebooks through 17, run the commands below from the checkout root.

```sh
uv sync --locked
uv run pytest tests/test_api.py tests/test_dashboard.py tests/test_monitoring.py tests/test_deployment.py
uv run python deploy/prepare.py
docker build -t fmcg-ba .
docker run --rm -p 127.0.0.1:10000:10000 fmcg-ba
```

In a second terminal run `uv run python deploy/smoke.py`. Open `http://127.0.0.1:10000` and `http://127.0.0.1:10000/api/docs`. Rehearse all five pages using the planner walkthrough in this folder. The HTTP checks alone verify only the dashboard shell.

## Release boundaries

The packaging step reads the current model manifest and checks the version on the issued forecasts. It exports a single ignored file, `.release/bundle.zip`, with the trained model, its input calendar, a reduced store panel, safety-stock table, locked choices, evaluation results and monitoring inputs. Record the printed SHA-256 and model version alongside the commit and release date. Only load model files produced by the trusted team workflow.

Raw Kaggle files, local configuration and full training tables are excluded from the Docker build. The package still contains derived data. Keep the archive and image private and review permissions for the intended audience before serving. An ordinary Git checkout has no release bundle. Build the image in the authorized local workspace. A source-only CI build can target the `runtime` stage with Docker BuildKit. Running that stage alone requires mounting the unpacked data at `/app/artifacts` with a writable figures directory.

## Cloud handoff when authorized

1. Confirm that the selected free service permits the private image and resource requirements. Use an immutable image tag with the model version in a private registry authorized by the team.
2. Configure a Render web service using the private image. Use the image's default command, the platform-provided `PORT` and health path `/api/health`. Service readiness includes a live prediction. The local default is port 10000.
3. Check the externally accessible URL from a signed-out browser. Run `uv run python deploy/smoke.py https://YOUR-SERVICE-HOST`. Test 1-day and 14-day forecasts, the same inventory override in both interfaces, and monitoring in both modes. Record the verified live URL, timestamp, version, bundle digest and screenshots for submission.
4. If readiness, parity or the interface fails, roll back to the previous verified private image, then investigate the failed release locally. The dashboard is a historical replay and has no persistent cloud ingestion job.

No public URL or cloud verification is implied by a local build.
