"""Runs against the release in bundle/ and is skipped before the first pipeline run."""

import pytest
from fastapi.testclient import TestClient

from fmcg.part6_deployment.service import BUNDLE

pytestmark = pytest.mark.skipif(not (BUNDLE / "history.parquet").exists(), reason="run the pipeline first")


@pytest.fixture(scope="module")
def client():
    from fmcg.part6_deployment.api import app
    return TestClient(app)


def test_forecast_and_reorder(client):
    series = client.get("/series").json()[0]
    query = {"store": series["store"], "category": series["category"]}
    rows = client.get("/forecast", params={**query, "days": 7}).json()["forecast"]
    assert len(rows) == 7 and all(r["lower"] <= r["forecast"] <= r["upper"] for r in rows)
    empty = client.post("/reorder", json={**query, "on_hand": 0}).json()["order_quantity"]
    stocked = client.post("/reorder", json={**query, "on_hand": 500}).json()["order_quantity"]
    assert empty > stocked >= 0


def test_invalid_requests_are_explained(client):
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/forecast", params={"store": 999999, "category": "fresh"}).status_code == 404
    assert client.get("/forecast", params={"store": 1, "category": "toys"}).status_code == 422
