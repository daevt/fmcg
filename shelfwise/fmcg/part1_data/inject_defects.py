"""Damage the simulated point-of-sale export the way real exports are damaged.

Kaggle data are already tidy, so the cleaning step would have nothing to prove.
Every defect below is synthetic, counted here, and checked again after cleaning.
"""

import numpy as np
import pandas as pd

from ..common.settings import CONFIG, KEY, SEED

MESSY_LABELS = {"fresh": ["Fresh", " fresh", "FRESH "], "packaged": ["Packaged", "PACKAGED", " packaged "]}


def inject_defects(pos: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Return the damaged export and the number of rows affected by each defect."""
    rates = CONFIG["defects"]
    rng = np.random.default_rng([SEED, 99])
    damaged = pos.sort_values(KEY).reset_index(drop=True)

    def pick(rate):
        return rng.choice(damaged.index, size=round(rate * len(damaged)), replace=False)

    damaged = damaged.drop(index=pick(rates["missing_rows"])).reset_index(drop=True)
    n_missing = len(pos) - len(damaged)

    negative = pick(rates["negative_units"])
    damaged.loc[negative, "units_sold"] = -damaged.loc[negative, "units_sold"].clip(lower=1)

    messy = pick(rates["messy_labels"])
    damaged.loc[messy, "category"] = [
        rng.choice(MESSY_LABELS[label]) for label in damaged.loc[messy, "category"]
    ]

    copies = damaged.loc[pick(rates["duplicate_rows"])]
    damaged = pd.concat([damaged, copies]).sort_values(KEY, kind="stable").reset_index(drop=True)
    counts = {
        "missing_rows": n_missing, "duplicate_rows": len(copies),
        "messy_labels": len(messy), "negative_units": len(negative),
    }
    return damaged, counts
