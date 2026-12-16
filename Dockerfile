FROM ghcr.io/astral-sh/uv:0.12.23 AS uv
FROM python:3.12-slim AS private_data
COPY .release/bundle.zip /bundle.zip
RUN python -m zipfile -e /bundle.zip /release && mkdir -p /release/figures

FROM python:3.12-slim AS runtime
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app:/app/src \
    PATH="/app/.venv/bin:$PATH" OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 \
    MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 MALLOC_ARENA_MAX=2 ARROW_DEFAULT_MEMORY_POOL=system
RUN apt-get update && apt-get install -y --no-install-recommends nginx libgomp1 \
    && rm -rf /var/lib/apt/lists/* && useradd --create-home planner
COPY --from=uv /uv /usr/local/bin/uv
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project --no-cache --no-managed-python \
    --no-install-package matplotlib --no-install-package seaborn --no-install-package scikit-learn
COPY src/fmcg/ src/fmcg/
COPY api/ api/
COPY dashboard/ dashboard/
COPY config/ config/
COPY .streamlit/ .streamlit/
COPY deploy/start.py deploy/nginx.conf deploy/
EXPOSE 10000
HEALTHCHECK --start-period=60s --interval=30s --timeout=10s --retries=3 CMD python -c "from urllib.request import urlopen; urlopen('http://127.0.0.1:8000/api/health', timeout=5); urlopen('http://127.0.0.1:8501/_stcore/health', timeout=4)"
USER planner
CMD ["python", "deploy/start.py"]

FROM runtime AS release
COPY --from=private_data --chown=planner:planner /release/ /app/artifacts/
