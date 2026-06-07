"""Train all models, validate, blend, and write deployment artifacts.

Run:  python -m backend.train
Outputs (in artifacts/):
  ensemble.joblib       fitted ensemble for the API
  team_state.json       current Elo/form per WC team (inference inputs)
  metrics.json          walk-forward validation report
  tournament_data.json  teams + groups + group-stage fixtures for the frontend
"""
import json
from datetime import date
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from . import features
from .evaluate import (blend_weights, ensemble_metrics, evaluate_members)
from .features import _form_features
from .models.dixon_coles import DixonColes
from .models.elo_poisson import EloPoisson
from .models.ensemble import Ensemble
from .models.gbm import GBMClassifier
from .models.mlp import MLPGoals
from .wc_config import TEAMS_INFO

ROOT = Path(__file__).resolve().parent.parent
ARTIFACTS = ROOT / "artifacts"
MIN_DATE = "1990-01-01"
VAL_START = "2023-06-01"
HALF_LIFE_DAYS = 3 * 365


def decay_weights(dates: pd.Series, ref: date) -> np.ndarray:
    ages = np.array([(ref - features._parse(d)).days for d in dates])
    return 0.5 ** (ages / HALF_LIFE_DAYS)


def new_members():
    return [EloPoisson(), MLPGoals(), GBMClassifier(), DixonColes()]


def fit_all(members, df, weights):
    for m in members:
        print(f"  fitting {m.name} ...")
        m.fit(df, weights)
    return members


def main():
    ARTIFACTS.mkdir(exist_ok=True)
    print("Building chronological features ...")
    df, states = features.build(min_date=MIN_DATE)
    print(f"  {len(df)} ante-match rows, {df.date.min()}..{df.date.max()}")

    ref = features._parse(df.date.max())
    df = df.reset_index(drop=True)
    w_all = decay_weights(df.date, ref)

    # --- validation pass (walk-forward holdout) ---
    tr = df.date < VAL_START
    train_df, val_df = df[tr], df[~tr]
    print(f"Validation: train<{VAL_START} ({tr.sum()}), val ({(~tr).sum()})")
    members = fit_all(new_members(), train_df, w_all[tr.to_numpy()])
    report, probs, y = evaluate_members(members, val_df)
    weights = blend_weights(report)
    ens_metrics = report.copy()
    ens_metrics["ENSEMBLE"] = ensemble_metrics(probs, weights, y)

    print("\n--- Validation metrics (lower log-loss/brier better) ---")
    for name, r in ens_metrics.items():
        print(f"  {name:14s} logloss={r['log_loss']:.4f} "
              f"brier={r['brier']:.4f} acc={r['accuracy']*100:.2f}%")
    print(f"  blend weights: {weights}")

    # --- refit on ALL data for deployment ---
    print("\nRefitting on full dataset for deployment ...")
    members = fit_all(new_members(), df, w_all)
    ensemble = Ensemble(members, weights)
    joblib.dump(ensemble, ARTIFACTS / "ensemble.joblib")

    # --- team inference state ---
    team_state = {}
    for it_name, (en, group, conf) in TEAMS_INFO.items():
        st = states.get(en)
        if st is None:
            team_state[en] = {"elo": 1500, "max_elo": 1500, "form_gf": 1.35,
                              "form_ga": 1.35, "form_opp": 1500, "ppg": 1.0,
                              "mp": 0, "w": 0, "d": 0, "l": 0, "gf": 0, "ga": 0}
            continue
        fgf, fga, fopp, ppg = _form_features(st)
        team_state[en] = {
            "elo": round(st.elo), "max_elo": round(st.max_elo),
            "form_gf": fgf, "form_ga": fga, "form_opp": fopp, "ppg": ppg,
            "mp": st.mp, "w": st.w, "d": st.d, "l": st.l, "gf": st.gf, "ga": st.ga,
        }
    # shootout rates (knockout calibration) merged into team state
    from .stats import scorer_stats, shootout_rates
    shoot = shootout_rates()
    for en, s in team_state.items():
        s["shootout"] = shoot.get(en, {"w": 0, "l": 0, "rate": 0.5})
    (ARTIFACTS / "team_state.json").write_text(json.dumps(team_state, indent=2))

    # recent scorer stats for "marcatori attesi" panel
    scorers = scorer_stats()
    (ARTIFACTS / "scorers.json").write_text(json.dumps(scorers, indent=2, ensure_ascii=False))
    print(f"Computed shootout rates + scorers for {len(scorers)} teams.")

    # --- metrics + tournament data ---
    (ARTIFACTS / "metrics.json").write_text(json.dumps(
        {"validation": ens_metrics, "blend_weights": weights,
         "val_start": VAL_START, "min_date": MIN_DATE,
         "half_life_days": HALF_LIFE_DAYS, "n_rows": len(df)}, indent=2))
    write_tournament_data(team_state)

    # snapshot pre-match group predictions for live tracking
    from .engine import Engine
    snap = Engine().snapshot_group_predictions()
    (ARTIFACTS / "predictions.json").write_text(json.dumps(snap, indent=2, ensure_ascii=False))
    print(f"Snapshotted {len(snap)} group predictions.")
    print("\nDone. Artifacts in", ARTIFACTS)


def write_tournament_data(team_state):
    teams, groups = {}, {chr(65 + i): [] for i in range(12)}
    for it_name, (en, group, conf) in TEAMS_INFO.items():
        s = team_state[en]
        teams[it_name] = {
            "name": it_name, "english_name": en, "group": group,
            "confederation": conf, "elo": s["elo"],
            "historical_stats": {
                "matches_played": s["mp"], "wins": s["w"], "draws": s["d"],
                "losses": s["l"], "goals_scored": s["gf"],
                "goals_conceded": s["ga"], "max_elo": s["max_elo"],
            },
        }
        groups[group].append(it_name)
    for g in groups:
        groups[g].sort()

    matches, mid = [], 1
    for g in sorted(groups):
        t = groups[g]
        fixtures = [(t[0], t[1]), (t[2], t[3]), (t[0], t[2]),
                    (t[1], t[3]), (t[0], t[3]), (t[1], t[2])]
        for home, away in fixtures:
            matches.append({"id": mid, "group": g, "home": home, "away": away,
                            "played": False, "home_score": None, "away_score": None,
                            "predicted_home_score": None, "predicted_away_score": None,
                            "predicted_home_win_pct": None, "predicted_draw_pct": None,
                            "predicted_away_win_pct": None})
            mid += 1
    out = {"teams": teams, "groups": groups, "initial_matches": matches}
    (ARTIFACTS / "tournament_data.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
