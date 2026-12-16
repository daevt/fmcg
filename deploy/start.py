"""Run the API and Streamlit behind one public port. Exit on any child failure."""

import os
import signal
import subprocess
import sys
import time
from pathlib import Path


def main():
    port = int(os.environ.get("PORT", "10000"))
    if not 1024 <= port <= 65535 or port in (8000, 8501):
        raise ValueError("Set PORT to a nonprivileged port distinct from 8000 and 8501")
    conf = Path("/tmp/planning.conf")
    template = Path(__file__).with_name("nginx.conf").read_text(encoding="utf-8")
    conf.write_text(template.replace("__PORT__", str(port)), encoding="utf-8")
    services = [
        [sys.executable, "-m", "uvicorn", "api.main:app", "--host", "127.0.0.1", "--port", "8000"],
        [
            sys.executable,
            "-m",
            "streamlit",
            "run",
            "dashboard/app.py",
            "--server.headless=true",
            "--server.address=127.0.0.1",
            "--server.port=8501",
            "--server.fileWatcherType=none",
        ],
        ["nginx", "-e", "stderr", "-c", str(conf), "-g", "daemon off;"],
    ]
    children = []
    stopping = False

    def stop(*_):
        nonlocal stopping
        stopping = True

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    try:
        for command in services:
            children.append(subprocess.Popen(command))
        while not stopping:
            if any(child.poll() is not None for child in children):
                raise SystemExit("Planning service stopped unexpectedly")
            time.sleep(1)
    finally:
        for child in reversed(children):
            if child.poll() is None:
                child.terminate()
        for child in children:
            try:
                child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()


if __name__ == "__main__":
    main()
