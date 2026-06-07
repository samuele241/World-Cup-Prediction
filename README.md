# ⚽ Oracolo Mondiale 2026 — World Cup 2026 Predictor

An ensemble match-outcome predictor and Monte Carlo tournament simulator for the
2026 FIFA World Cup, wrapped in a distinctive bilingual (IT/EN) web app.

Four models fuse **134 years** of international matches (1872–2026) into a single
calibrated forecast. Simulate the whole tournament, predict any matchup, compare
the model against the betting market, follow real-time accuracy as the tournament
unfolds — and read an LLM-generated editorial brief for each game.

> **Honest framing:** the value here is *probability quality* (calibration), not
> beating Vegas. The ensemble's edge over a plain Elo baseline is small on raw
> accuracy (~+0.6pp) but meaningful on log-loss/Brier — and unlike the original
> single model, it actually predicts draws.

---

## Features

- **Monte Carlo** — thousands of full tournaments (group stage → best-third
  playoffs → 2026 bracket), title/final/semifinal probabilities per nation.
- **Head-to-head** — predict any pair (incl. hypothetical knockout clashes):
  W/D/L odds, expected goals, scoreline heatmap, **per-model vote** (transparency),
  expected scorers from the *real called-up squad*, and bookmaker 1X2 side-by-side.
- **Model vs Market** — Monte Carlo title odds vs de-vigged bookmaker odds, edge
  highlighted.
- **Bracket** — representative expected path, group tables + knockout columns.
- **Live tracking** — every real match scored against the *pre-match* prediction;
  rolling accuracy / log-loss / draws, grouped by group and bracket.
- **Editorial context** — per-match brief (form, injuries, call-ups) summarized by
  an LLM from recent headlines. Clearly labeled *non-predictive*.
- **Bilingual** IT/EN, football "stadium night" design, flags, animated trophy.

## The models

A chronological, leak-free feature pipeline (Elo + opponent-aware rolling form,
1990 cutoff, exponential time decay) feeds four members, blended by validation
log-loss:

| Model        | Role                                           |
|--------------|------------------------------------------------|
| Elo-Poisson  | transparent baseline (the floor to beat)       |
| MLP          | neural goals-regression                         |
| XGBoost      | gradient-boosted W/D/L classifier               |
| Dixon-Coles  | bivariate Poisson + draw correction + decay     |
| **Ensemble** | weighted blend (softmax of −log-loss)           |

### Walk-forward validation (matches since 2023-06)

| model        | log-loss | Brier | accuracy |
|--------------|----------|-------|----------|
| Elo-Poisson  | 0.870    | 0.511 | 60.2%    |
| MLP          | 0.903    | 0.526 | 58.9%    |
| XGBoost      | 0.867    | 0.511 | 60.4%    |
| Dixon-Coles  | 0.860    | 0.505 | 59.6%    |
| **Ensemble** | **0.848**| **0.499** | **60.8%** |

Knockout draws are resolved with a penalty-shootout model (historical shootout
win-rates), not a coin flip.

## Data sources

- [martj42/international_results](https://github.com/martj42/international_results)
  — results, goalscorers, shootouts (auto-refreshed daily from GitHub raw).
- Wikipedia *2026 FIFA World Cup squads* — call-up rosters (`backend/scrape_squads.py`).
- [The Odds API](https://the-odds-api.com) — bookmaker odds (optional key).
- [Groq](https://console.groq.com) — LLM for editorial context (optional key).
- [NewsAPI](https://newsapi.org) — fresh headlines for context (optional key).

## Architecture

```
backend/
  data_loader.py   download + normalize the dataset
  features.py      chronological state machine (Elo + form, anti-leakage)
  models/          elo_poisson · mlp · gbm · dixon_coles · ensemble
  evaluate.py      walk-forward validation + blend weights
  stats.py         shootout rates + squad-filtered scorer stats
  scrape_squads.py Wikipedia squads -> data/squads.json
  engine.py        inference + Monte Carlo + expected bracket
  context.py       Groq editorial context
  odds.py          The Odds API (de-vig)
  live.py          score predictions vs real results
  train.py         orchestrate training -> artifacts/
  api.py           FastAPI (serves API + static frontend)
frontend/          index.html · app.js (router + i18n) · views.js · style.css
artifacts/         ensemble.joblib, team_state.json, predictions.json, scorers.json, …
data/squads.json   call-up rosters
```

API: `/api/tournament · /predict · /simulate · /bracket · /live · /metrics ·
/scorers · /odds/champion · /odds/match · /context`.

## Run locally

```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
python -m backend.train          # build artifacts/ (~2 min, downloads data)
cp .env.example .env             # optional: add API keys
uvicorn backend.api:app --port 8000
# open http://localhost:8000
```

Refresh during the tournament:

```bash
python -m backend.scrape_squads  # update rosters
python -m backend.train          # recalibrate the model
# restart uvicorn (engine loads artifacts at startup)
```

## Deploy (Docker)

The image bundles the app + pre-computed artifacts; the frontend is served by
FastAPI on the same origin (no extra config).

```bash
docker build -t oracolo .
docker run -p 8000:8000 -e GROQ_API_KEY=... -e ODDS_API_KEY=... oracolo
```

**Render**: connect the repo, runtime *Docker*, then set `GROQ_API_KEY`,
`ODDS_API_KEY` (and optionally `NEWS_API_KEY`) as environment secrets in the
dashboard. A `render.yaml` blueprint is included. Works the same on Railway / Fly.io.

> Never commit `.env` — keys go in the host's environment settings.

## License & credits

Data © their respective sources (see above). Built as a portfolio project.
Not affiliated with FIFA; the trophy graphic is a generic gold cup, not the
trademarked World Cup Trophy.
