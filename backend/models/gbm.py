"""XGBoost 3-class outcome classifier (home win / draw / away win)."""
import numpy as np
from xgboost import XGBClassifier

from ..features import FEATURE_COLS


class GBMClassifier:
    name = "xgboost"

    def __init__(self):
        self.clf = XGBClassifier(
            n_estimators=300,
            max_depth=4,
            learning_rate=0.05,
            subsample=0.8,
            colsample_bytree=0.8,
            reg_lambda=1.0,
            objective="multi:softprob",
            num_class=3,
            eval_metric="mlogloss",
            tree_method="hist",
            random_state=42,
        )

    def fit(self, df, weights=None):
        X = df[FEATURE_COLS].to_numpy(float)
        y = df["outcome"].to_numpy(int)  # 0 home, 1 draw, 2 away
        self.clf.fit(X, y, sample_weight=weights)
        return self

    def proba(self, feat):
        x = np.array([[feat[c] for c in FEATURE_COLS]], float)
        return self.clf.predict_proba(x)[0]

    def matrix(self, feat):
        return None  # classifier has no scoreline; simulation falls back to Dixon-Coles
