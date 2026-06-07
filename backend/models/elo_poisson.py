"""Transparent Elo -> Poisson baseline. The floor every other model must beat."""
import numpy as np

from .common import independent_matrix, outcome_probs


class EloPoisson:
    name = "elo_poisson"

    def __init__(self):
        self.base_total = 2.6   # mean goals per match
        self.sup_per_elo = 0.0  # goal supremacy per Elo point (fit)

    def fit(self, df, weights=None):
        elo_diff = df["elo_diff"].to_numpy(float)
        sup = (df["hg"] - df["ag"]).to_numpy(float)
        # weighted least-squares slope through origin: sup ~ k * elo_diff
        w = np.ones_like(elo_diff) if weights is None else np.asarray(weights, float)
        denom = np.sum(w * elo_diff * elo_diff)
        self.sup_per_elo = float(np.sum(w * elo_diff * sup) / denom) if denom else 0.0
        self.base_total = float(np.average(df["hg"] + df["ag"], weights=w))
        return self

    def _lambdas(self, feat):
        sup = feat["elo_diff"] * self.sup_per_elo
        lh = max((self.base_total + sup) / 2.0, 0.05)
        la = max((self.base_total - sup) / 2.0, 0.05)
        return lh, la

    def matrix(self, feat):
        lh, la = self._lambdas(feat)
        return independent_matrix(lh, la)

    def proba(self, feat):
        return np.array(outcome_probs(self.matrix(feat)))

    def to_dict(self):
        return {"base_total": self.base_total, "sup_per_elo": self.sup_per_elo}

    @classmethod
    def from_dict(cls, d):
        m = cls()
        m.base_total = d["base_total"]
        m.sup_per_elo = d["sup_per_elo"]
        return m
