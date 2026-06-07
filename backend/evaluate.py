"""Metrics and the validation pass that fits members and derives blend weights."""
import numpy as np

from .features import FEATURE_COLS

EPS = 1e-12


def _row_feat(row):
    """Feature dict for a single match row (covers ML + Dixon-Coles needs)."""
    feat = {c: row[c] for c in FEATURE_COLS}
    feat["home_en"] = row["home"]
    feat["away_en"] = row["away"]
    feat["neutral"] = row["home_field"] == 0
    return feat


def _probs_for(model, df):
    return np.array([model.proba(_row_feat(r)) for _, r in df.iterrows()])


def log_loss(y, p):
    p = np.clip(p, EPS, 1)
    return float(-np.mean(np.log(p[np.arange(len(y)), y])))


def brier(y, p):
    onehot = np.zeros_like(p)
    onehot[np.arange(len(y)), y] = 1
    return float(np.mean(np.sum((p - onehot) ** 2, axis=1)))


def accuracy(y, p):
    return float(np.mean(p.argmax(axis=1) == y))


def evaluate_members(members, val_df):
    """Per-model metrics on the validation fold."""
    y = val_df["outcome"].to_numpy(int)
    report, probs = {}, {}
    for m in members:
        p = _probs_for(m, val_df)
        probs[m.name] = p
        report[m.name] = {
            "log_loss": log_loss(y, p),
            "brier": brier(y, p),
            "accuracy": accuracy(y, p),
        }
    return report, probs, y


def blend_weights(report, exclude=("elo_poisson",)):
    """Weights inversely proportional to validation log-loss (softmax of -logloss)."""
    names = [n for n in report if n not in exclude]
    ll = np.array([report[n]["log_loss"] for n in names])
    w = np.exp(-(ll - ll.min()) / 0.02)  # temperature sharpens toward the best
    w = w / w.sum()
    return {n: float(wi) for n, wi in zip(names, w)}


def ensemble_metrics(probs, weights, y):
    p = sum(weights.get(n, 0) * probs[n] for n in probs if n in weights)
    p = p / p.sum(axis=1, keepdims=True)
    return {"log_loss": log_loss(y, p), "brier": brier(y, p), "accuracy": accuracy(y, p)}
