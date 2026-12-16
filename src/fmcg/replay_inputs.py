"""Create a compact, dated PSI reference without target labels."""

import pandas as pd

from .paths import CONFIG


def feature_sample(source, first_origin, last_origin):
    """One example per store/group/issue date, covering reference and deployed periods."""
    lag = pd.read_parquet(
        source / "features.parquet",
        columns=["store", "category", "origin", "lag_1"],
        filters=[("horizon", "==", 1)],
    )
    lag = lag.drop_duplicates(["store", "category", "origin"])
    lag["training"] = lag.origin.le(pd.Timestamp(CONFIG["train_end"]))
    return lag.loc[
        lag.training | lag.origin.between(first_origin, last_origin),
        ["category", "origin", "lag_1", "training"],
    ]
