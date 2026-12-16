"""Private release allowlist and HTTP smoke checks with synthetic fixtures."""

import io
import json
from zipfile import ZipFile

import pandas as pd
import pytest

from deploy.prepare import PANEL, STATIC, prepare


def test_release_minimizes_data_and_rejects_wrong_version(tmp_path):
    version = "a4a090e5de450fff"
    artifact = tmp_path / "artifacts"
    for name in STATIC:
        path = artifact / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("fixture", encoding="utf-8")
    (artifact / "model_manifest.json").write_text(json.dumps({"version": version}), encoding="utf-8")
    (artifact / "extra_file.csv").write_text("must remain private", encoding="utf-8")
    monitor = artifact / "monitoring" / version
    monitor.mkdir(parents=True)
    pd.DataFrame({"model_version": [version]}).to_parquet(monitor / "issued.parquet", index=False)
    pd.DataFrame({"data": [1]}).to_parquet(monitor / "actuals.parquet", index=False)
    (monitor / "reference.csv").write_text("category,horizon,mae", encoding="utf-8")
    pd.DataFrame([{**dict.fromkeys(PANEL, 1), "raw_revenue": 1234}]).to_parquet(
        artifact / "cleaned_panel.parquet", index=False
    )
    output = tmp_path / ".release" / "bundle.zip"
    summary = prepare(artifact, output)
    assert len(summary["sha256"]) == 64 and summary["version"] == version
    with ZipFile(output) as bundle:
        assert "extra_file.csv" not in bundle.namelist()
        assert "best_model/model.joblib" in bundle.namelist()
        panel = pd.read_parquet(io.BytesIO(bundle.read("cleaned_panel.parquet")))
        assert panel.columns.tolist() == PANEL
    pd.DataFrame({"model_version": ["wrong"]}).to_parquet(monitor / "issued.parquet", index=False)
    with pytest.raises(ValueError, match="do not match"):
        prepare(artifact, output)
