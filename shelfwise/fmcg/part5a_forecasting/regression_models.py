"""Global regression models: one model learns from all stores and both categories.

Both predict demand / level_28 (how busy is this day compared with a normal day?)
and multiply back by level_28 to obtain units.
"""

import lightgbm as lgb
import numpy as np
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression as OLS
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from ..common.settings import SEED
from ..part4_features.build_features import CATEGORICAL, FEATURES

DEFAULT_PARAMS = {"num_leaves": 31, "min_child_samples": 50, "learning_rate": 0.05, "n_estimators": 400}


class LinearRegression:
    """Ordinary least squares with one-hot categories and scaled numeric features."""

    name = "Linear regression"

    def fit(self, data, cutoff):
        rows = data.training_rows(cutoff)
        one_hot = [*CATEGORICAL, "weekday", "month"]
        numeric = [f for f in FEATURES if f not in one_hot]
        # Imputation, scaling and encoding are fitted on training rows only.
        prepare = ColumnTransformer([
            ("numeric", make_pipeline(SimpleImputer(strategy="median"), StandardScaler()), numeric),
            ("one_hot", OneHotEncoder(handle_unknown="ignore", drop="first"), one_hot),
        ])
        self.model = make_pipeline(prepare, OLS())
        self.model.fit(rows[FEATURES], rows.demand / rows.level_28)
        return self

    def predict(self, data, origin):
        return self.predict_block(data.block(origin))

    def predict_block(self, block):
        return self.model.predict(block[FEATURES]) * block.level_28.to_numpy()


class LightGBM:
    """Gradient-boosted trees: captures interactions such as promotion x weekday."""

    name = "LightGBM"

    def __init__(self, params=None):
        self.params = {**DEFAULT_PARAMS, **(params or {})}

    def _matrix(self, rows):
        matrix = rows[FEATURES].copy()
        for column in CATEGORICAL:
            matrix[column] = matrix[column].astype("category").cat.set_categories(self.levels[column])
        return matrix

    def fit(self, data, cutoff):
        rows = data.training_rows(cutoff)
        self.levels = {column: sorted(rows[column].unique()) for column in CATEGORICAL}
        self.model = lgb.LGBMRegressor(
            objective="l1", random_state=SEED, n_jobs=4, deterministic=True, force_col_wise=True,
            subsample=0.8, subsample_freq=1, colsample_bytree=0.8, verbose=-1, **self.params,
        )
        # Weighting by the level makes the loss equal to absolute error in units.
        self.model.fit(self._matrix(rows), rows.demand / rows.level_28, sample_weight=rows.level_28)
        return self

    def predict(self, data, origin):
        return self.predict_block(data.block(origin))

    def predict_block(self, block):
        return self.model.predict(self._matrix(block)) * block.level_28.to_numpy()

    def importance(self):
        gain = self.model.booster_.feature_importance("gain")
        return dict(zip(FEATURES, gain / np.sum(gain)))
