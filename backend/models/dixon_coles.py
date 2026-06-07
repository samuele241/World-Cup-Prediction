"""Dixon-Coles bivariate Poisson with low-score correction.

Maximum-likelihood attack/defense strength per team, a home-field term, and the
rho dependence parameter that fixes the under-prediction of draws and 0-0/1-1
scorelines in the independent-Poisson model. Time-decay weights are supplied by
the caller so recent matches dominate.
"""
import numpy as np
from scipy.optimize import minimize

from .common import MAX_GOALS, outcome_probs

MIN_MATCHES = 25  # teams below this share a pooled "OTHER" strength
OTHER = "__OTHER__"


def _tau(x, y, lh, la, rho):
    """Dixon-Coles low-score correction (vectorized over matches)."""
    t = np.ones_like(lh)
    m00 = (x == 0) & (y == 0)
    m01 = (x == 0) & (y == 1)
    m10 = (x == 1) & (y == 0)
    m11 = (x == 1) & (y == 1)
    t[m00] = 1 - lh[m00] * la[m00] * rho
    t[m01] = 1 + lh[m01] * rho
    t[m10] = 1 + la[m10] * rho
    t[m11] = 1 - rho
    return np.maximum(t, 1e-8)


class DixonColes:
    name = "dixon_coles"

    def __init__(self):
        self.teams: dict[str, int] = {}
        self.attack = None
        self.defense = None
        self.mu = 0.0
        self.home = 0.3
        self.rho = -0.05

    def _idx(self, name):
        return self.teams.get(name, self.teams[OTHER])

    def fit(self, df, weights=None):
        home_n = df["home"].to_numpy()
        away_n = df["away"].to_numpy()
        x = df["hg"].to_numpy(float)
        y = df["ag"].to_numpy(float)
        hf = df["home_field"].to_numpy(float)
        w = np.ones(len(df)) if weights is None else np.asarray(weights, float)

        counts: dict[str, int] = {}
        for n in np.concatenate([home_n, away_n]):
            counts[n] = counts.get(n, 0) + 1
        names = sorted([n for n, c in counts.items() if c >= MIN_MATCHES])
        self.teams = {n: i for i, n in enumerate(names)}
        self.teams[OTHER] = len(names)
        T = len(self.teams)

        hi = np.array([self._idx(n) for n in home_n])
        ai = np.array([self._idx(n) for n in away_n])

        mean_goals = float(np.average(np.concatenate([x, y]),
                                      weights=np.concatenate([w, w])))
        # params: [mu, home, rho, att(T), def(T)]
        p0 = np.concatenate([[np.log(max(mean_goals, 0.3)), 0.3, -0.05],
                             np.zeros(T), np.zeros(T)])

        def unpack(p):
            mu, home, rho = p[0], p[1], p[2]
            att = p[3:3 + T]
            dfn = p[3 + T:3 + 2 * T]
            return mu, home, rho, att, dfn

        def nll(p):
            mu, home, rho, att, dfn = unpack(p)
            lh = np.exp(mu + att[hi] - dfn[ai] + home * hf)
            la = np.exp(mu + att[ai] - dfn[hi])
            lh = np.clip(lh, 1e-3, 30)
            la = np.clip(la, 1e-3, 30)
            tau = _tau(x, y, lh, la, rho)
            ll = np.log(tau) + x * np.log(lh) - lh + y * np.log(la) - la
            # ridge anchors attack/defense (identifiability) + keeps rho sane
            pen = 1e-3 * (np.sum(att ** 2) + np.sum(dfn ** 2)) + 10.0 * max(0, abs(rho) - 0.4) ** 2
            return -np.sum(w * ll) + pen

        res = minimize(nll, p0, method="L-BFGS-B",
                       options={"maxiter": 200, "maxfun": 60000})
        mu, home, rho, att, dfn = unpack(res.x)
        # center attack/defense for interpretability (absorb into mu)
        att = att - att.mean()
        dfn = dfn - dfn.mean()
        self.mu, self.home, self.rho = float(mu), float(home), float(rho)
        self.attack, self.defense = att, dfn
        return self

    def _lambdas(self, feat):
        hi, ai = self._idx(feat["home_en"]), self._idx(feat["away_en"])
        hf = 0.0 if feat.get("neutral") else 1.0
        lh = np.exp(self.mu + self.attack[hi] - self.defense[ai] + self.home * hf)
        la = np.exp(self.mu + self.attack[ai] - self.defense[hi])
        return float(np.clip(lh, 0.05, 8)), float(np.clip(la, 0.05, 8))

    def matrix(self, feat):
        lh, la = self._lambdas(feat)
        k = np.arange(MAX_GOALS + 1)
        from .common import poisson_pmf
        ph, pa = poisson_pmf(lh), poisson_pmf(la)
        m = np.outer(ph, pa)
        # apply tau correction to the four low-score cells
        m[0, 0] *= 1 - lh * la * self.rho
        m[0, 1] *= 1 + lh * self.rho
        m[1, 0] *= 1 + la * self.rho
        m[1, 1] *= 1 - self.rho
        return np.maximum(m, 0) / np.maximum(m.sum(), 1e-12)

    def proba(self, feat):
        return np.array(outcome_probs(self.matrix(feat)))

    def to_dict(self):
        return {
            "teams": self.teams, "mu": self.mu, "home": self.home, "rho": self.rho,
            "attack": self.attack.tolist(), "defense": self.defense.tolist(),
        }

    @classmethod
    def from_dict(cls, d):
        m = cls()
        m.teams = d["teams"]
        m.mu, m.home, m.rho = d["mu"], d["home"], d["rho"]
        m.attack = np.array(d["attack"])
        m.defense = np.array(d["defense"])
        return m
