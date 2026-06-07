"""Improved MLP goals-regression: predicts (home_goals, away_goals)."""
import numpy as np
from sklearn.neural_network import MLPRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from ..features import FEATURE_COLS
from .common import independent_matrix, outcome_probs


class MLPGoals:
    name = "mlp_goals"

    def __init__(self):
        self.pipe = make_pipeline(
            StandardScaler(),
            MLPRegressor(
                hidden_layer_sizes=(32, 16),
                activation="relu",
                solver="adam",
                alpha=1e-3,
                max_iter=600,
                random_state=42,
                batch_size=128,
            ),
        )

    def fit(self, df, weights=None):
        # MLPRegressor has no sample_weight; emulate recency via weighted resampling.
        X = df[FEATURE_COLS].to_numpy(float)
        y = df[["hg", "ag"]].to_numpy(float)
        if weights is not None:
            w = np.asarray(weights, float)
            p = w / w.sum()
            rng = np.random.default_rng(42)
            idx = rng.choice(len(X), size=len(X), replace=True, p=p)
            X, y = X[idx], y[idx]
        self.pipe.fit(X, y)
        return self

    def _lambdas(self, feat):
        x = np.array([[feat[c] for c in FEATURE_COLS]], float)
        out = self.pipe.predict(x)[0]
        return max(out[0], 0.05), max(out[1], 0.05)

    def matrix(self, feat):
        lh, la = self._lambdas(feat)
        return independent_matrix(lh, la)

    def proba(self, feat):
        return np.array(outcome_probs(self.matrix(feat)))
