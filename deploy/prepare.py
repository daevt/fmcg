"""Create a private allowlisted release from the completed analytical run."""

import hashlib
import json
import re
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import pandas as pd

from fmcg.paths import OUT, ROOT

STATIC = (
    "model_manifest.json",
    "best_model/model.joblib",
    "best_model/inputs.parquet",
    "safety_stock.csv",
    "policies.csv",
    "choices.csv",
    "recommendations.csv",
)
PANEL = [
    "store",
    "category",
    "date",
    "open",
    "promo_plan",
    "target_observed",
    "sales_units",
    "demand_units",
    "lost_units",
    "closing_stock",
    "order_units",
    "lead_time_days",
    "shelf_life_days",
]


def prepare(source: Path = OUT, target: Path = ROOT / ".release" / "bundle.zip"):
    model = json.loads((source / "model_manifest.json").read_text(encoding="utf-8"))
    version = model["version"]
    if not re.fullmatch(r"[0-9a-f]{16}", version):
        raise ValueError("Invalid model release identifier")
    monitoring = [
        f"monitoring/{version}/{name}" for name in ("issued.parquet", "actuals.parquet", "reference.csv")
    ]
    issued = pd.read_parquet(source / monitoring[0], columns=["model_version"])
    if set(issued.model_version) != {version}:
        raise ValueError("Monitoring records do not match the model")
    panel = pd.read_parquet(source / "cleaned_panel.parquet", columns=PANEL)
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_suffix(".part")
    with ZipFile(partial, "w", compression=ZIP_DEFLATED) as bundle:
        for path in (*STATIC, *monitoring):
            bundle.write(source / path, arcname=path)
        bundle.writestr("cleaned_panel.parquet", panel.to_parquet(index=False))
    partial.replace(target)
    return {
        "version": version,
        "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
        "size_bytes": target.stat().st_size,
    }


if __name__ == "__main__":
    print(json.dumps(prepare(), indent=2))
