"""Run the private local dashboard and API together, optionally checking the release ZIP."""

import argparse
import os
import subprocess
import sys
import tempfile
import time
from contextlib import ExitStack, contextmanager
from pathlib import Path
from zipfile import ZipFile

import requests

ROOT = Path(__file__).resolve().parents[1]


@contextmanager
def managed(cmd, env):
    child = subprocess.Popen([sys.executable, "-m", *cmd], cwd=ROOT, env=env)
    try:
        yield child
    finally:
        if child.poll() is None:
            child.terminate()
            try:
                child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()


def ready(url, child):
    for _ in range(100):
        if child.poll() is not None:
            raise RuntimeError(f"Service exited with code {child.returncode}")
        try:
            r = requests.get(url, timeout=10)
            if r.ok:
                return r
        except requests.ConnectionError:
            pass
        time.sleep(0.5)
    raise RuntimeError(f"Service readiness failed at {url}")


def run(args):
    host = "127.0.0.1"
    endpoint = f"http://{host}:{args.api}/api"
    ui = f"http://{host}:{args.ui}"
    env = dict(
        os.environ, FMCG_API_URL=endpoint, PYTHONPATH=os.pathsep.join([str(ROOT), str(ROOT / "src")])
    )
    with ExitStack() as stack:
        if args.bundle:
            target = stack.enter_context(tempfile.TemporaryDirectory(dir=ROOT / ".release"))
            bundle = ROOT / ".release" / ("demo/bundle.zip" if args.demo else "bundle.zip")
            with ZipFile(bundle) as package:
                package.extractall(target)
            env["FMCG_ARTIFACTS"] = target
        api = stack.enter_context(
            managed(
                ["uvicorn", "api.main:app", "--host", host, "--port", str(args.api), "--no-access-log"],
                env,
            )
        )
        status = ready(endpoint + "/health", api).json()
        app = stack.enter_context(
            managed(
                [
                    "streamlit",
                    "run",
                    "dashboard/app.py",
                    "--server.headless=true",
                    "--server.address=" + host,
                    "--server.port=" + str(args.ui),
                    "--server.fileWatcherType=none",
                    "--browser.gatherUsageStats=false",
                ],
                env,
            )
        )
        ready(ui + "/_stcore/health", app)
        print("Dashboard", ui, "API", endpoint + "/docs", "Version", status["version"], flush=True)
        if args.check:
            test(env, endpoint, ui)
            return
        try:
            while api.poll() is None and app.poll() is None:
                time.sleep(1)
        except KeyboardInterrupt:
            return
        raise RuntimeError("A local service stopped unexpectedly")


def test(env, endpoint, ui):
    requests.get(ui, timeout=20).raise_for_status()
    catalog = requests.get(endpoint + "/catalog", timeout=20).json()
    assert len(catalog) == 2000
    for key in (catalog[0], catalog[-1]):
        orders = []
        for days in (1, 14):
            response = requests.post(endpoint + "/forecast", json={**key, "days": days}, timeout=20)
            response.raise_for_status()
            assert len(response.json()["forecast"]) == days
            orders.append(response.json()["order"])
        assert orders[0] == orders[1]
    for route in ("analysis/policies", "analysis/summary", "analysis/store", "docs"):
        requests.get(f"{endpoint}/{route}", timeout=20).raise_for_status()
    for extra in ("analysis/store-policies", "models/comparison"):
        requests.get(f"{endpoint}/{extra}", timeout=15).raise_for_status()
    for mode in ("normal", "late", "shock"):
        response = requests.get(
            endpoint + "/monitoring", params={**catalog[0], "mode": mode}, timeout=20
        )
        response.raise_for_status()
        assert response.json()["daily"]
    subprocess.run([sys.executable, str(ROOT / "tools/check_views.py")], cwd=ROOT, env=env, check=True)
    print("HTTP checks and seven dashboard views passed.", flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--api", type=int, default=8000)
    cli.add_argument("--ui", type=int, default=8501)
    cli.add_argument("--check", action="store_true")
    cli.add_argument("--bundle", action="store_true")
    cli.add_argument("--demo", action="store_true", help="Load the independent synthetic release")
    args = cli.parse_args()
    if args.demo:
        args.bundle = True
    run(args)
