"""Export a self-contained, synthetic-only deployment checkout into a NEW directory."""

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import pandas as pd

from deploy.prepare import prepare
from fmcg.paths import OUT, ROOT

STORES = set(range(9001, 9021))
PROJECT_FILES = [
    "Dockerfile",
    ".dockerignore",
    "pyproject.toml",
    "uv.lock",
    ".streamlit/config.toml",
    "config/base.yaml",
    "deploy/start.py",
    "deploy/nginx.conf",
    "deploy/smoke.py",
    ".github/workflows/demo-smoke.yml",
]
RUNTIME = [
    "__init__",
    "actuals",
    "budget",
    "collection",
    "performance",
    "shortages",
    "paths",
    "inventory",
    "features",
    "finance",
    "monitoring",
    "replay_inputs",
    "inference",
    "selection",
]


def copy_runtime(target: Path):
    """Copy just the application files used in the Docker build."""
    files = [ROOT / f for f in PROJECT_FILES] + [ROOT / f"src/fmcg/{name}.py" for name in RUNTIME]
    for pattern in ("api/*.py", "dashboard/*.py", "dashboard/theme.css"):
        files.extend(ROOT.glob(pattern))
    if not all(p.is_file() for p in files):
        raise ValueError("Incomplete runtime source")
    for file in files:
        dest = target / file.relative_to(ROOT)
        dest.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(file, dest)


def check_runtime(target: Path):
    """Fail on missing modules even if the checkout is installed in editable mode."""
    probe = """
import os
import sys
from pathlib import Path

root = Path.cwd()
sys.path[:0] = [str(root), str(root / 'src')]
os.environ['FMCG_ARTIFACTS'] = sys.argv[1]
for package in ('matplotlib', 'seaborn', 'sklearn'):
    sys.modules[package] = None

from api.main import app
from dashboard import business, monitor, performance, planning
from fmcg import budget, performance as metrics, shortages

assert '/api/monitoring/import' in app.openapi()['paths']
for name, module in list(sys.modules.items()):
    if name.split('.')[0] in ('api', 'dashboard', 'fmcg') and module is not None:
        if not Path(module.__file__).resolve().is_relative_to(root):
            raise RuntimeError(f'{name} came from outside the deployment')
"""
    with TemporaryDirectory() as scratch:
        subprocess.run([sys.executable, "-I", "-B", "-c", probe, scratch], cwd=target, check=True)


def export(source: Path, target: Path):
    if target.exists():
        raise FileExistsError("Choose a new export path")
    proof = prepare(source, demo=True)
    path = ROOT / ".release/demo/bundle.zip"
    with ZipFile(path) as bundle:
        manifest = json.loads(bundle.read("model_manifest.json"))
        if manifest.get("profile") != "demo" or manifest.get("champion") != "lightgbm":
            raise ValueError("Expected a synthetic booster release")
        for filename in bundle.namelist():
            if filename.endswith(".parquet"):
                with bundle.open(filename) as handle:
                    df = pd.read_parquet(handle)
            elif filename.endswith(".csv"):
                with bundle.open(filename) as handle:
                    df = pd.read_csv(handle)
            else:
                continue
            if "store" in df and (df.store.isna().any() or not set(df.store.unique()) <= STORES):
                raise ValueError(f"Unexpected store in {filename}")
            if (
                filename in ("cleaned_panel.parquet", "best_model/inputs.parquet", "store_choices.csv")
                and set(df.store) != STORES
            ):
                raise ValueError("Incomplete synthetic panel")
    copy_runtime(target)
    check_runtime(target)
    (target / ".release").mkdir()
    shutil.copyfile(path, target / ".release/bundle.zip")
    shutil.copyfile(ROOT / "deploy/DEMO_README.md", target / "README.md")
    (target / "demo.json").write_text(json.dumps(proof, indent=2) + "\n", encoding="utf-8")
    return proof


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("target", type=Path)
    print(json.dumps(export(OUT, cli.parse_args().target), indent=2))
