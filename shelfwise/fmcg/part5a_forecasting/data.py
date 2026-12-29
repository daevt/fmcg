"""What a model is allowed to see at a given forecast origin."""

from dataclasses import dataclass

import pandas as pd

from ..common.settings import SERIES


@dataclass
class ForecastData:
    panel: pd.DataFrame       # one row per series and day
    features: pd.DataFrame    # one row per origin, series and horizon

    def training_rows(self, cutoff) -> pd.DataFrame:
        """Rows whose TARGET day is already over at the cutoff. Closed days teach nothing."""
        rows = self.features
        return rows[(rows.date <= cutoff) & (rows.open == 1) & rows.level_28.gt(0)]

    def block(self, origin) -> pd.DataFrame:
        """The rows to forecast: every series and all 14 horizons."""
        return self.features[self.features.origin == origin].reset_index(drop=True)

    def history(self, origin, days):
        """Yield (series key, daily history) for the last `days` days up to the origin."""
        start = origin - pd.Timedelta(days=days - 1)
        recent = self.panel[self.panel.date.between(start, origin)]
        yield from recent.groupby(SERIES)
