"""Verify the dashboard shell and backend contract across the same ingress."""

import argparse
import time

import requests


def check_planning(base, fetch, key, version):
    """Exercise lazy imports, the optimizer and stateless upload through the proxy."""

    def post(path, **body):
        response = requests.post(base + "/api/" + path, json=body, timeout=60)
        response.raise_for_status()
        return response.json()

    series = {k: key[k] for k in ("store", "category")}
    query = f"?store={key['store']}&category={key['category']}"
    scores = fetch("/api/analysis/performance" + query).json()["scores"]
    assert {row["model"] for row in scores} == {"lightgbm", "ets", "seasonal_naive"}
    assert fetch("/api/analysis/seasonality" + query).json()["components"]
    losses = fetch("/api/analysis/shortages").json()
    assert len(losses) == 40
    for row in losses:
        assert row["lost"] == sum(
            row[k] for k in ("before_delivery", "above_forecast", "within_forecast")
        )

    budget = {"budget": 10000, "max_stores": 20, "investment": 500}
    plan = post("analysis/budget", **budget)
    assert len(plan["rules"]) == 40 and plan["test"]["invested"] <= budget["budget"]
    orders = post("orders/weekly", model_version=version, selected=key, budget=budget)
    assert len(orders) == len({(r["store"], r["category"]) for r in orders}) == 40
    assert all(r["policy"] == "budget" and r["model_version"] == version for r in orders)

    daily = fetch("/api/monitoring" + query + "&horizon=1").json()["daily"][:14]
    text = "store,category,date,sales_units\n" + "".join(
        f"{key['store']},{key['category']},{row['date']},100000\n" for row in daily
    )
    merged = post("monitoring/import", model_version=version, csv_text=text)
    assert merged["rows"] == 14
    scored = post(
        "monitoring/actuals", model_version=version, csv_text=merged["csv_text"], horizon=1, **series
    )
    assert scored["review"] and scored["basis"] == "sales" and len(scored["daily"]) == 14


def check(base, profile=None):
    def fetch(path):
        result = requests.get(base + path, timeout=90)
        result.raise_for_status()
        return result

    # The HTTP proxy can accept connections before both Python workers are ready.
    for attempt in range(30):
        try:
            status = fetch("/api/health").json()
            fetch("/_stcore/health")
            break
        except requests.RequestException as exc:
            if attempt == 29 or (exc.response is not None and exc.response.status_code < 500):
                raise
            time.sleep(2)
    assert status["status"] == "ready"
    assert "text/html" in fetch("/").headers["Content-Type"]
    assert "text/html" in fetch("/api/docs").headers["Content-Type"]
    assert fetch("/_stcore/health").text.strip() == "ok"
    key = fetch("/api/catalog").json()[0]
    responses = []
    for n in (1, 14):
        reply = requests.post(base + "/api/forecast", json={**key, "days": n}, timeout=30)
        reply.raise_for_status()
        data = reply.json()
        assert data["model_version"] == status["version"] and len(data["forecast"]) == n
        responses.append(data)
    assert responses[0]["order"] == responses[1]["order"]
    for path in ("summary", "policies", "store"):
        assert fetch("/api/analysis/" + path).json()
    assert fetch("/api/analysis/store-policies").json()["test"]
    finance = requests.post(base + "/api/analysis/financial", json={"investment": 500}, timeout=30)
    finance.raise_for_status()
    assert finance.json()["summary"]["cycles"] == 320
    trial = requests.post(
        base + "/api/what-if", json={**key, "mode": "order", "multiplier": 1}, timeout=30
    )
    trial.raise_for_status()
    assert trial.json()["delta_quantity"] == 0
    suffix = f"?store={key['store']}&category={key['category']}&horizon=7"
    for mode in ("normal", "late", "shock"):
        replay = fetch("/api/monitoring" + suffix + "&mode=" + mode).json()
        assert replay["daily"] and replay["model_version"] == status["version"]
        assert replay["drift"] and replay["drift"]["recent_n"] > 0
        if profile is not None:
            assert replay["profile"] == profile
    decision = fetch("/api/models/comparison").json()
    assert decision["model_version"] == status["version"]
    assert decision["status"] in {"retain", "pending_approval", "insufficient_data"}
    invalid = requests.post(base + "/api/forecast", json={**key, "days": 15}, timeout=30)
    assert invalid.status_code == 422
    check_planning(base, fetch, key, status["version"])
    print(f"Planning release {status['version']} passed the HTTP checks.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url", nargs="?", default="http://127.0.0.1:10000")
    parser.add_argument("--profile", choices=("research", "demo"))
    args = parser.parse_args()
    check(args.url.rstrip("/"), args.profile)
