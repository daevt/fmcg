"""Verify the dashboard shell and backend contract across the same ingress."""

import argparse

import requests


def check(base):
    def fetch(path):
        result = requests.get(base + path, timeout=90)
        result.raise_for_status()
        return result

    status = fetch("/api/health").json()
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
    suffix = f"?store={key['store']}&category={key['category']}&horizon=7"
    assert fetch("/api/monitoring" + suffix).json()["daily"]
    print(f"Planning release {status['version']} passed the HTTP checks.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url", nargs="?", default="http://127.0.0.1:10000")
    check(parser.parse_args().url.rstrip("/"))
