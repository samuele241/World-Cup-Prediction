"""Shared scoreline helpers used by every model."""
import math

import numpy as np

MAX_GOALS = 8  # score matrix is (MAX_GOALS+1) x (MAX_GOALS+1)

_FACT = np.array([math.factorial(k) for k in range(MAX_GOALS + 1)], dtype=float)


def poisson_pmf(lmbda: float) -> np.ndarray:
    """Vector of P(X=k) for k in 0..MAX_GOALS."""
    lmbda = max(lmbda, 1e-6)
    k = np.arange(MAX_GOALS + 1)
    return np.exp(-lmbda) * np.power(lmbda, k) / _FACT


def independent_matrix(lambda_h: float, lambda_a: float) -> np.ndarray:
    """Score matrix assuming independent Poisson goals (no draw correction)."""
    return np.outer(poisson_pmf(lambda_h), poisson_pmf(lambda_a))


def outcome_probs(matrix: np.ndarray) -> tuple[float, float, float]:
    """Collapse a score matrix into (home_win, draw, away_win) probabilities."""
    total = matrix.sum()
    if total <= 0:
        return 1 / 3, 1 / 3, 1 / 3
    m = matrix / total
    home = np.tril(m, -1).sum()  # rows > cols => home goals > away goals
    draw = np.trace(m)
    away = np.triu(m, 1).sum()
    return float(home), float(draw), float(away)


def most_likely_score(matrix: np.ndarray, cap: int = 5) -> tuple[int, int]:
    sub = matrix[: cap + 1, : cap + 1]
    h, a = np.unravel_index(int(np.argmax(sub)), sub.shape)
    return int(h), int(a)
