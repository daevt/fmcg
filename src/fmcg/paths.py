"""File locations, with local overrides kept outside Git."""

import os
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
CFG = ROOT / "config"
CONFIG = yaml.safe_load((CFG / "base.yaml").read_text(encoding="utf-8"))
local = ROOT / "local.yaml"
settings = yaml.safe_load(local.read_text(encoding="utf-8")) if local.is_file() else {}
RAW = Path(os.environ.get("FMCG_RAW", settings.get("raw", ROOT / "data/raw")))
OUT = Path(os.environ.get("FMCG_ARTIFACTS", ROOT / "artifacts")).resolve()
FIG = OUT / "figures"
FIG.mkdir(exist_ok=True, parents=True)
