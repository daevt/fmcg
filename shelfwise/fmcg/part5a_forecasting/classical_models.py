"""Classical time-series models, one per store and category.

Parameters are estimated in `fit`. Between two refits, `predict` keeps the parameters
and only updates the state with the newest observations.
"""

import warnings

import numpy as np
from joblib import Parallel, delayed
from statsmodels.tsa.holtwinters import ExponentialSmoothing
from statsmodels.tsa.statespace.sarimax import SARIMAX

from ..common.settings import HORIZON, SERIES


class SeriesModel:
    """Loop over the 40 series. Subclasses describe a single series."""

    history_days = 364

    def fit(self, data, cutoff):
        histories = list(data.history(cutoff, self.history_days))
        fitted = Parallel(n_jobs=-1)(delayed(self.fit_one)(days) for _, days in histories)
        self.params = {key: params for (key, _), params in zip(histories, fitted)}
        return self

    def predict(self, data, origin):
        block = data.block(origin)
        future = dict(list(block.groupby(SERIES)))
        paths = [self.predict_one(days, future[key], self.params[key])
                 for key, days in data.history(origin, self.history_days)]
        return np.concatenate(paths)    # same order as the block: store, category, horizon


class HoltWinters(SeriesModel):
    """Exponential smoothing with a 14-day additive season and a damped trend."""

    name = "Holt-Winters"
    history_days = 168      # 12 seasonal cycles, best of 84 to 364 days on the tuning window

    @staticmethod
    def _series(days):
        return days.demand.to_numpy(float)

    @staticmethod
    def _model(values):
        return ExponentialSmoothing(values, trend="add", damped_trend=True, seasonal="add",
                                    seasonal_periods=HORIZON, initialization_method="heuristic")

    def fit_one(self, days):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            fit = self._model(self._series(days)).fit()
        names = ("smoothing_level", "smoothing_trend", "smoothing_seasonal", "damping_trend")
        return {name: fit.params[name] for name in names}

    def predict_one(self, days, future, params):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            fit = self._model(self._series(days)).fit(optimized=False, **params)
        return fit.forecast(HORIZON)


class Sarimax(SeriesModel):
    """Regression on the planned calendar with seasonal ARMA errors.

    Orders (1,0,1)(1,0,0)[7]. The regressors give this classical model the same promotion
    and discount plan as the machine-learning models, so the comparison is fair.
    Closed days are missing values: the Kalman filter skips them.
    """

    name = "SARIMAX"

    @staticmethod
    def _exog(rows, discount):
        weekday = rows.date.dt.dayofweek.to_numpy()
        return np.column_stack([
            rows.promo, discount, weekday == 0, weekday == 5, rows.date.dt.month == 12,
        ]).astype(float)

    def _model(self, days):
        scale = days.demand[days.open == 1].mean()
        values = (days.demand / scale).where(days.open == 1).to_numpy()
        model = SARIMAX(values, exog=self._exog(days, days.discount_depth), trend="c",
                        order=(1, 0, 1), seasonal_order=(1, 0, 0, 7))
        return model, scale

    def fit_one(self, days):
        model, _ = self._model(days)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            return model.fit(disp=False, maxiter=40, method="lbfgs").params

    def predict_one(self, days, future, params):
        model, scale = self._model(days)
        exog = self._exog(future, future.discount_depth)
        return model.filter(params).forecast(HORIZON, exog=exog) * scale
