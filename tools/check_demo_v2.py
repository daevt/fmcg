"""Reproduce the published synthetic V2 presentation examples over HTTP."""

import argparse
from datetime import datetime

import requests

VERSION = "c4bc9439ddc4df10"
PUBLIC = "https://fmcg-planning-demo.onrender.com"
SERIES = {"store": 9001, "category": "long_life"}
DAY = "2015-06-20"


def verify(origin):
    with requests.Session() as session:

        def read(path, **params):
            response = session.get(origin + "/api/" + path, params=params, timeout=120)
            response.raise_for_status()
            return response.json()

        def submit(path, **payload):
            response = session.post(origin + "/api/" + path, json=payload, timeout=60)
            response.raise_for_status()
            return response.json()

        health = read("health")
        assert health == {"profile": "demo", "status": "ready", "version": VERSION}, health
        keys = read("catalog")
        assert len(keys) == 2000
        assert {k["store"] for k in keys} == set(range(9001, 9021))
        assert {k["category"] for k in keys} == {"short_life", "long_life"}
        print(f"Demo {VERSION} · {len(keys)} planning keys across stores 9001–9020")

        for stock, expected in [(1167, 1452), (1287, 1332)]:
            for days in (1, 14):
                response = submit(
                    "forecast",
                    **SERIES,
                    days=days,
                    origin="2015-05-29",
                    stock=stock,
                    inbound=1880,
                    pack=12,
                )
                assert response["model_version"] == VERSION
                assert len(response["forecast"]) == days
                assert response["order"]["quantity"] == expected, response["order"]
            print(f"Stock {stock} · order {expected} at both display horizons")

        for investment, expected in [(250, 1670.44), (500, -2579.56)]:
            financial = submit("analysis/financial", policy="store", investment=investment)
            result = financial["summary"]
            assert financial["pilot"] == 9013
            assert (result["served"], result["cycles"], result["changed_stores"]) == (290, 320, 17)
            assert round(result["gross"], 2) == 5920.44 and round(result["net"], 2) == expected
            print(f"Setup {investment} · net {expected:+.2f} · ROI {result['roi']:+.1%}")

        for mode, state, pending in [
            ("normal", "stable", 0),
            ("late", "waiting", 2),
            ("shock", "alert", 0),
        ]:
            replay = read("monitoring", **SERIES, as_of=DAY, horizon=7, mode=mode)
            assert replay["profile"] == "demo" and replay["model_version"] == VERSION
            assert (replay["status"], replay["pending"]) == (state, pending), mode
            assert replay["drift"]["through"] <= DAY
            assert replay["daily"] and all(row["available_at"] <= DAY for row in replay["daily"])
            print(
                f"{DAY} · {mode} · {state} · pending {pending} · PSI through {replay['drift']['through']}"
            )
        early = read("models/comparison", as_of=DAY)
        assert early["status"] == "insufficient_data" and "challenger" not in early
        assert read("models/comparison")["status"] == "retain"
        print("V2 acceptance passed", datetime.now().astimezone().isoformat(timespec="seconds"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url", nargs="?", default=PUBLIC)
    verify(parser.parse_args().url.rstrip("/"))
