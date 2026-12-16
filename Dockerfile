FROM ghcr.io/astral-sh/uv:0.12.23 AS uv
FROM python:3.12-slim AS private_data
COPY .release/bundle.zip /bundle.zip
RUN python -m zipfile -e /bundle.zip /release

FROM python:3.12-slim AS runtime
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app:/app/src \
    PATH="/app/.venv/bin:$PATH" OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
RUN apt-get update && apt-get install -y --no-install-recommends nginx-light libgomp1 \
    && rm -rf /var/lib/apt/lists/* && useradd --create-home planner
COPY --from=uv /uv /usr/local/bin/uv
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project --no-cache --no-managed-python
COPY src/fmcg/ src/fmcg/
COPY api/ api/
COPY dashboard/ dashboard/
COPY config/ config/
COPY .streamlit/ .streamlit/
COPY deploy/start.py deploy/nginx.conf deploy/
EXPOSE 10000
USER planner
CMD ["python", "deploy/start.py"]

FROM runtime AS release
COPY --from=private_data --chown=planner:planner /release/ /app/artifacts/
