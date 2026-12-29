"""Two rules a store manager could apply without any software."""

import numpy as np


class MovingAverage:
    """Tomorrow looks like the average open day of the last four weeks."""

    name = "Moving average"

    def fit(self, data, cutoff):
        return self

    def predict(self, data, origin):
        return data.block(origin).level_28.to_numpy()


class SeasonalNaive:
    """Repeat the same weekday two weeks ago.

    EDA shows a stronger autocorrelation at lag 14 than at lag 7, because Rossmann
    promotions alternate between weeks. Two weeks ago has the same promotion status.
    """

    name = "Seasonal naive"

    def fit(self, data, cutoff):
        return self

    def predict(self, data, origin):
        block = data.block(origin)
        return np.where(block.lag_14_ratio.notna(), block.lag_14_ratio, 1.0) * block.level_28
