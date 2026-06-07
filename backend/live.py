"""Live tracking: score pre-match predictions against real 2026 World Cup results.

Reads the group-stage prediction snapshot written at training time, pulls the
latest results from martj42 (refreshed on a short TTL), and reports rolling
accuracy / log-loss / calibration as the tournament unfolds. Before kickoff it
simply surfaces the upcoming predictions.
"""
import json
import math
import time
from pathlib import Path

from .data_loader import CSV_PATH, clean_name, download, iter_matches

ROOT = Path(__file__).resolve().parent.parent
ARTIFACTS = ROOT / "artifacts"
WC_TOURNAMENT = "FIFA World Cup"
WC_FROM = "2026-06-01"
_TTL = 600  # seconds between result refreshes
_last_fetch = 0.0


def _refresh_results(force=False):
    global _last_fetch
    if force or not CSV_PATH.exists() or (time.time() - _last_fetch) > _TTL:
        try:
            download(force=True)
            _last_fetch = time.time()
        except Exception:
            pass  # keep whatever cache we have


def _wc_results():
    """Played 2026 World Cup matches: (home_en, away_en, hg, ag, date)."""
    rows = []
    for m in iter_matches(min_date=WC_FROM):
        if m["tournament"] == WC_TOURNAMENT:
            rows.append(m)
    return rows


def _outcome(hg, ag):
    return 0 if hg > ag else (2 if hg < ag else 1)


def compute_live():
    _refresh_results()
    snap_path = ARTIFACTS / "predictions.json"
    snapshot = json.loads(snap_path.read_text()) if snap_path.exists() else []
    by_pair = {}
    for s in snapshot:
        by_pair[frozenset((s["home_en"], s["away_en"]))] = s

    results = _wc_results()
    scored, used = [], set()
    for r in results:
        key = frozenset((r["home"], r["away"]))
        snap = by_pair.get(key)
        if not snap or key in used:
            continue
        used.add(key)
        # align actual scores to the snapshot's home/away orientation
        if r["home"] == snap["home_en"]:
            hg, ag = r["hg"], r["ag"]
        else:
            hg, ag = r["ag"], r["hg"]
        probs = [snap["prob_home"], snap["prob_draw"], snap["prob_away"]]
        actual = _outcome(hg, ag)
        pred = max(range(3), key=lambda i: probs[i])
        scored.append({
            "id": snap["id"], "group": snap["group"],
            "home": snap["home"], "away": snap["away"],
            "actual": [hg, ag], "actual_outcome": actual,
            "pred_outcome": pred, "probs": probs,
            "likely": snap["likely"], "correct": actual == pred,
            "logloss": -math.log(max(probs[actual], 1e-12)),
        })

    n = len(scored)
    summary = {
        "played": n,
        "total_snapshot": len(snapshot),
        "correct": sum(s["correct"] for s in scored),
        "accuracy": (sum(s["correct"] for s in scored) / n) if n else None,
        "log_loss": (sum(s["logloss"] for s in scored) / n) if n else None,
        "draws_actual": sum(s["actual_outcome"] == 1 for s in scored),
        "draws_predicted": sum(s["pred_outcome"] == 1 for s in scored),
    }
    upcoming = [s for s in snapshot if frozenset((s["home_en"], s["away_en"])) not in used]
    return {"summary": summary, "scored": scored, "upcoming": upcoming}
