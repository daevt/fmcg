"""Part 4 entry point: clean panel -> supervised feature table and split summary."""

import pandas as pd

from ..common.settings import PROCESSED, TABLES
from .build_features import FEATURE_GROUPS, FEATURES, build_features
from .splits import forecast_origins, split_table, training_origins


def run():
    panel = pd.read_parquet(PROCESSED / "panel_clean.parquet")
    calendar = pd.read_parquet(PROCESSED / "calendar.parquet")
    info = pd.read_csv(PROCESSED / "series_info.csv")

    origins = training_origins().union(forecast_origins())
    table = build_features(panel, calendar, info, origins)
    table.to_parquet(PROCESSED / "features.parquet", index=False)

    split_table().to_csv(TABLES / "splits.csv", index=False)
    pd.DataFrame(
        [{"group": group, "count": len(names), "features": ", ".join(names), "available": when}
         for group, (names, when) in FEATURE_GROUPS.items()]
    ).to_csv(TABLES / "feature_groups.csv", index=False)
    print(f"  {len(table):,} rows, {len(FEATURES)} features, {len(origins)} origins")


if __name__ == "__main__":
    run()
