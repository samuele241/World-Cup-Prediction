"""Weighted blend of the member models.

Headline W/D/L odds = weighted average of each member's probabilities.
Scoreline matrix (used by the tournament simulator) = the Dixon-Coles matrix,
its three outcome blocks rescaled so its marginals match the blended odds. This
keeps simulated tournaments coherent with the displayed odds.
"""
import numpy as np

from .common import most_likely_score, outcome_probs


class Ensemble:
    def __init__(self, members, weights, score_source="dixon_coles"):
        self.members = members  # list of model objects
        self.weights = weights  # dict name -> float (sum 1)
        self.score_source = score_source

    def _score_model(self):
        for m in self.members:
            if m.name == self.score_source:
                return m
        return self.members[0]

    def breakdown(self, feat):
        """Per-model (home, draw, away) probabilities."""
        return {m.name: m.proba(feat).tolist() for m in self.members}

    def proba(self, feat):
        out = np.zeros(3)
        for m in self.members:
            out += self.weights.get(m.name, 0.0) * m.proba(feat)
        return out / out.sum()

    def matrix(self, feat):
        """Scoreline matrix rescaled to the blended outcome probabilities."""
        base = self._score_model().matrix(feat)
        if base is None:
            base = self.members[0].matrix(feat)
        target = self.proba(feat)
        cur = np.array(outcome_probs(base))
        m = base.copy()
        n = m.shape[0]
        iu = np.triu_indices(n, 1)   # away win (cols > rows)
        il = np.tril_indices(n, -1)  # home win
        for cur_p, tgt_p, sel in ((cur[0], target[0], il),
                                  (cur[2], target[2], iu)):
            if cur_p > 1e-9:
                m[sel] *= tgt_p / cur_p
        diag = np.diag_indices(n)
        if cur[1] > 1e-9:
            m[diag] *= target[1] / cur[1]
        return m / m.sum()

    def predict(self, feat):
        """Full prediction payload for the API."""
        probs = self.proba(feat)
        mat = self.matrix(feat)
        h, a = most_likely_score(mat)
        eg = (float((np.arange(mat.shape[0])[:, None] * mat).sum()),
              float((np.arange(mat.shape[1])[None, :] * mat).sum()))
        return {
            "prob_home": float(probs[0]),
            "prob_draw": float(probs[1]),
            "prob_away": float(probs[2]),
            "expected_home": eg[0],
            "expected_away": eg[1],
            "likely_score": [h, a],
            "score_matrix": mat[:6, :6].round(4).tolist(),  # P(home=i, away=j)
            "per_model": self.breakdown(feat),
        }
