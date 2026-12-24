"""Private release allowlist and HTTP smoke checks with synthetic fixtures."""

import io
import json
import os
from zipfile import ZipFile

import pandas as pd
import pytest

from deploy.export_demo import check_runtime, copy_runtime
from deploy.prepare import PANEL, STATIC, prepare
from fmcg.demo_source import hashes


def test_export_runs_without_training_checkout(tmp_path):
    target = tmp_path / "demo"
    copy_runtime(target)
    check_runtime(target)
    assert not (target / "artifacts").exists()
    assert not (target / "local.yaml").exists()
    assert not (target / "data").exists()


def test_release_minimizes_data_and_rejects_wrong_version(tmp_path):
    version = "a4a090e5de450fff"
    artifact = tmp_path / "artifacts"
    for name in STATIC:
        path = artifact / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("fixture", encoding="utf-8")
    (artifact / "model_manifest.json").write_text(json.dumps({"version": version}), encoding="utf-8")
    (artifact / "source_manifest.json").write_text("{}", encoding="utf-8")
    (artifact / "model_comparison.json").write_text(
        json.dumps({"model_version": version}), encoding="utf-8"
    )
    pd.DataFrame(
        {
            "store": 1,
            "category": "long_life",
            "horizon": 1,
            "lag_1": [1, 2],
            "origin": pd.to_datetime(["2014-05-01", "2015-06-01"]),
        }
    ).to_parquet(artifact / "features.parquet")
    pd.DataFrame(
        {
            "model": ["lightgbm", "seasonal_naive", "ets"],
            "model_version": version,
            "store": 1,
            "category": "long_life",
            "date": pd.Timestamp("2015-06-02"),
            "origin": pd.Timestamp("2015-06-01"),
            "horizon": 1,
            "open": 1,
            "demand_units": 2,
            "target_observed": True,
            "prediction": [2, 1, 3],
        }
    ).to_parquet(artifact / "test_predictions.parquet", index=False)
    rule = {
        "store": 1,
        "category": "long_life",
        "model": "lightgbm",
        "scenario": "base",
        "multiplier": 1,
        "lead": 2,
    }
    pd.DataFrame([{**rule, "phase": "selection"}]).to_csv(artifact / "store_choices.csv", index=False)
    pd.DataFrame([{**rule, "phase": "test", "stress": "base", "policy": "store", "lost": 12}]).to_csv(
        artifact / "store_evaluation.csv", index=False
    )
    pd.DataFrame(
        {
            **rule,
            "phase": "test",
            "eligible": True,
            "origin": pd.Timestamp("2015-06-01"),
            "date": pd.date_range("2015-06-03", periods=3),
            "prediction": 9,
            "demand": [10, 12, 8],
            "lost": [3, 4, 5],
        }
    ).to_parquet(artifact / "inventory_ledger.parquet", index=False)
    (artifact / "extra_file.csv").write_text("must remain private", encoding="utf-8")
    monitor = artifact / "monitoring" / version
    monitor.mkdir(parents=True)
    pd.DataFrame({"model_version": [version], "origin": [pd.Timestamp("2015-06-01")]}).to_parquet(
        monitor / "issued.parquet", index=False
    )
    pd.DataFrame({"data": [1]}).to_parquet(monitor / "actuals.parquet", index=False)
    (monitor / "reference.csv").write_text("category,horizon,mae", encoding="utf-8")
    pd.DataFrame([{**dict.fromkeys(PANEL, 1), "raw_revenue": 1234}]).to_parquet(
        artifact / "cleaned_panel.parquet", index=False
    )
    output = tmp_path / ".release" / "bundle.zip"
    summary = prepare(artifact, output)
    assert len(summary["sha256"]) == 64 and summary["version"] == version
    os.utime(artifact / "model_manifest.json", (1609459200, 1609459200))
    repeat = output.with_name("rebuilt.zip")
    assert prepare(artifact, repeat) == summary
    assert repeat.read_bytes() == output.read_bytes()
    with ZipFile(output) as bundle:
        losses = pd.read_csv(io.BytesIO(bundle.read("shortages.csv"))).iloc[0]
        assert (losses.before_delivery, losses.above_forecast, losses.within_forecast) == (3, 4, 5)
        assert "inventory_ledger.parquet" not in bundle.namelist()
        assert "extra_file.csv" not in bundle.namelist()
        assert "best_model/model.joblib" in bundle.namelist()
        assert len(pd.read_parquet(io.BytesIO(bundle.read("performance.parquet")))) == 3
        panel = pd.read_parquet(io.BytesIO(bundle.read("cleaned_panel.parquet")))
        assert panel.columns.tolist() == PANEL
    with pytest.raises(ValueError, match="profiles"):
        prepare(artifact, output, demo=True)
    (artifact / "model_manifest.json").write_text(json.dumps({"version": version, "profile": "demo"}))
    with pytest.raises(ValueError, match="profiles"):
        prepare(artifact, output, demo=True)
    (artifact / "source_manifest.json").write_text(
        json.dumps({"profile": "demo", "source": "synthetic"})
    )
    with pytest.raises(ValueError, match="synthetic generator"):
        prepare(artifact, output, demo=True)
    (artifact / "source_manifest.json").write_text(json.dumps({"profile": "demo", "sha256": hashes()}))
    assert prepare(artifact, output, demo=True)["profile"] == "demo"
    with ZipFile(output) as bundle:
        assert f"monitoring/{version}/lag_sample.parquet" in bundle.namelist()
        assert "source_manifest.json" not in bundle.namelist()
        assert "features.parquet" not in bundle.namelist()
    pd.DataFrame({"model_version": ["wrong"], "origin": [pd.Timestamp("2015-06-01")]}).to_parquet(
        monitor / "issued.parquet", index=False
    )
    with pytest.raises(ValueError, match="do not match"):
        prepare(artifact, output, demo=True)
