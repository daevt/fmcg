# One image runs the API or the dashboard.
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY config.yaml .
COPY .streamlit ./.streamlit
COPY fmcg ./fmcg
COPY bundle ./bundle
ENV PORT=8000
CMD ["sh", "-c", "uvicorn fmcg.part6_deployment.api:app --host 0.0.0.0 --port ${PORT}"]
