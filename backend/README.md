# World Cup 2026 — Prediction Engine (backend)

Ensemble match-outcome predictor + Monte Carlo tournament simulator over the
[martj42/international_results](https://github.com/martj42/international_results)
dataset (men's internationals, 1872–today).

## Pipeline

1. **`data_loader.py`** — downloads & name-normalizes `results.csv`.
2. **`features.py`** — chronological state machine. Walks every match in date
   order; for each, emits the *ante-match* feature vector (past data only — no
   leakage), then updates Elo + opponent-aware rolling form. Window from 1990.
3. **`models/`** — four members, common `proba` / `matrix` interface:
   - `elo_poisson` — transparent Elo→Poisson baseline (the floor to beat).
   - `mlp_goals` — MLP regressor on (home, away) goals; recency via weighted resample.
   - `xgboost` — gradient-boosted 3-class W/D/L classifier, recency `sample_weight`.
   - `dixon_coles` — bivariate Poisson with low-score (draw) correction + time decay.
4. **`evaluate.py`** — walk-forward holdout (train < 2023-06, validate after).
   Metrics: log-loss, Brier, accuracy. Blend weights ∝ softmax(−log-loss).
5. **`ensemble.py`** — weighted W/D/L blend; scoreline matrix = Dixon-Coles
   rescaled to the blended marginals (keeps simulated tournaments coherent).
6. **`engine.py`** — single-match prediction + Monte Carlo simulator (group
   stage, best-third allocation, R32→final, 2026 bracket).
7. **`api.py`** — FastAPI: `/api/tournament`, `/api/predict`, `/api/simulate`,
   `/api/metrics`.

Recency handled three ways: 1990 cutoff, exponential date decay (half-life 3y),
and a short rolling-form window.

## Run

```bash
pip install -r ../requirements.txt
python -m backend.train          # builds artifacts/ (~2 min)
uvicorn backend.api:app --reload # serves API on :8000
```

`artifacts/`: `ensemble.joblib`, `team_state.json`, `metrics.json`,
`tournament_data.json`.

## Validation (matches since 2023-06)

| model         | log-loss | Brier | acc |
|---------------|----------|-------|-----|
| elo_poisson   | 0.870    | 0.511 | 60.2% |
| mlp_goals     | 0.903    | 0.526 | 58.9% |
| xgboost       | 0.867    | 0.511 | 60.4% |
| dixon_coles   | 0.860    | 0.505 | 59.6% |
| **ensemble**  | **0.848**| **0.499** | **60.8%** |

The ensemble wins on probability quality (log-loss / Brier), not just accuracy —
and unlike the original single-MLP model it predicts draws.
