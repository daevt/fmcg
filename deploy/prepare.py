"""Build one release at a time, isolating synthetic demo and research outputs."""

import argparse
import hashlib
import json
import re
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import pandas as pd

from fmcg.paths import OUT, ROOT
from fmcg.performance import comparison_points
from fmcg.replay_inputs import feature_sample
from fmcg.shortages import shortage_breakdown

STATIC = (
    "model_manifest.json",
    "best_model/model.joblib",
    "best_model/inputs.parquet",
    "safety_stock.csv",
    "policies.csv",
    "choices.csv",
    "recommendations.csv",
    "model_comparison.json",
    "store_grid.csv",
    "store_choices.csv",
    "store_evaluation.csv",
    "store_policy_summary.csv",
    "interval_audit.csv",
    "finance.csv",
    "importance.csv",
    "cleaning.json",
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


def add_entry(bundle: ZipFile, name: str, content: bytes | str):
    """Keep ZIP timestamps and permissions independent of the build host."""
    entry = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
    entry.create_system = 3
    entry.external_attr = 0o100644 << 16
    bundle.writestr(entry, content, compress_type=ZIP_DEFLATED)


def prepare(source: Path = OUT, target: Path | None = None, *, demo=False):
    profile = "demo" if demo else "research"
    target = target or ROOT / ".release" / ("demo/bundle.zip" if demo else "bundle.zip")
    model = json.loads((source / "model_manifest.json").read_text(encoding="utf-8"))
    provenance = json.loads((source / "source_manifest.json").read_text(encoding="utf-8"))
    if any(doc.get("profile", "research") != profile for doc in (model, provenance)):
        raise ValueError(f"Source and model profiles must both match {profile}")
    if demo:
        from fmcg.demo_source import hashes

        if provenance.get("sha256") != hashes():
            raise ValueError("Demo inputs must match the independent synthetic generator")
    version = model["version"]
    if not re.fullmatch(r"[0-9a-f]{16}", version):
        raise ValueError("Invalid model release identifier")
    monitoring = [
        f"monitoring/{version}/{name}" for name in ("issued.parquet", "actuals.parquet", "reference.csv")
    ]
    issued = pd.read_parquet(source / monitoring[0], columns=["model_version", "origin"])
    if set(issued.model_version) != {version}:
        raise ValueError("Monitoring records do not match the model")
    comparison = json.loads((source / "model_comparison.json").read_text(encoding="utf-8"))
    if comparison["model_version"] != version:
        raise ValueError("Comparison does not match the model")
    panel = pd.read_parquet(source / "cleaned_panel.parquet", columns=PANEL)
    sample = feature_sample(source, issued.origin.min(), issued.origin.max())
    if sample.empty or not sample.training.any() or sample.training.all():
        raise ValueError("PSI requires both reference and replay observations")
    performance = comparison_points(source, version)
    losses = shortage_breakdown(source)
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_suffix(".part")
    with ZipFile(partial, "w", compression=ZIP_DEFLATED) as bundle:
        for path in (*STATIC, *monitoring):
            add_entry(bundle, path, (source / path).read_bytes())
        add_entry(bundle, "cleaned_panel.parquet", panel.to_parquet(index=False))
        add_entry(bundle, "performance.parquet", performance.to_parquet(index=False))
        add_entry(bundle, "shortages.csv", losses.to_csv(index=False, lineterminator="\n"))
        add_entry(bundle, f"monitoring/{version}/lag_sample.parquet", sample.to_parquet(index=False))
    partial.replace(target)
    return {
        "version": version,
        "profile": profile,
        "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
        "size_bytes": target.stat().st_size,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--demo", action="store_true", help="Require both manifests to identify synthetic demo data."
    )
    print(json.dumps(prepare(demo=parser.parse_args().demo), indent=2))
