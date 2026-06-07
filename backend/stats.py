"""Derived stats from the martj42 shootouts + goalscorers files.

Both feed the UI / knockout model but NOT the trained ensemble:
- shootout rates calibrate penalty-shootout resolution in the knockout sim.
- scorer stats power the "marcatori attesi" panel and per-team top scorers.
"""
import json
import unicodedata
from collections import defaultdict
from pathlib import Path

from .data_loader import iter_goalscorers, iter_shootouts
from .wc_config import english_names

ROOT = Path(__file__).resolve().parent.parent
SQUADS_PATH = ROOT / "data" / "squads.json"
SHOOTOUT_PRIOR = 4.0        # shrinkage toward a 0.5 coin-flip
SCORERS_SINCE = "2018-01-01"  # "current" players window
MINUTE_BUCKETS = ["0-15", "16-30", "31-45", "46-60", "61-75", "76-90", "90+"]


def _norm(name: str) -> str:
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    s = "".join(c if (c.isalnum() or c.isspace()) else " " for c in s)
    return " ".join(s.split())


def load_squads() -> dict[str, dict]:
    """english team -> {'full': set(normalized full names), 'last': {lastname: fullnorm}}."""
    if not SQUADS_PATH.exists():
        return {}
    raw = json.loads(SQUADS_PATH.read_text())
    out = {}
    for team, players in raw.items():
        full, last = set(), {}
        for p in players:
            n = _norm(p)
            if not n:
                continue
            full.add(n)
            ln = n.split()[-1]
            last.setdefault(ln, n)
        out[team] = {"full": full, "last": last}
    return out


def _in_squad(scorer: str, sq: dict) -> bool:
    n = _norm(scorer)
    if not n:
        return False
    if n in sq["full"]:
        return True
    toks = n.split()
    # last-name match (handles "Vini Jr" vs full names, short forms)
    return toks[-1] in sq["last"] or (toks and toks[0] in sq["last"])


def _bucket(minute: int | None) -> str | None:
    if minute is None:
        return None
    if minute > 90:
        return "90+"
    idx = min((minute - 1) // 15, 5) if minute > 0 else 0
    return MINUTE_BUCKETS[idx]


def shootout_rates() -> dict[str, dict]:
    """Per WC team: shootout wins, appearances, shrunk win rate."""
    wc = english_names()
    w = defaultdict(int)
    n = defaultdict(int)
    for s in iter_shootouts():
        for t in (s["home"], s["away"]):
            if t in wc:
                n[t] += 1
        if s["winner"] in wc:
            w[s["winner"]] += 1
    out = {}
    for t in wc:
        games, wins = n[t], w[t]
        rate = (wins + SHOOTOUT_PRIOR * 0.5) / (games + SHOOTOUT_PRIOR)
        out[t] = {"w": wins, "l": games - wins, "rate": round(rate, 4)}
    return out


def scorer_stats(since: str = SCORERS_SINCE) -> dict[str, dict]:
    """Per WC team: recent top scorers, penalty share, goals-by-minute shape."""
    wc = english_names()
    goals = defaultdict(lambda: defaultdict(lambda: {"goals": 0, "pens": 0}))
    minutes = defaultdict(lambda: defaultdict(int))
    totals = defaultdict(int)

    for g in iter_goalscorers(min_date=since):
        t = g["team"]
        if t not in wc or g["own_goal"]:
            continue
        rec = goals[t][g["scorer"]]
        rec["goals"] += 1
        rec["pens"] += int(g["penalty"])
        totals[t] += 1
        b = _bucket(g["minute"])
        if b:
            minutes[t][b] += 1

    squads = load_squads()
    out = {}
    for t in wc:
        sq = squads.get(t)
        cands = goals[t].items()
        if sq:  # keep only actually called-up players
            cands = [(n, v) for n, v in cands if _in_squad(n, sq)]
        players = sorted(
            ({"name": n, **v} for n, v in cands),
            key=lambda r: -r["goals"],
        )[:6]
        mtotal = sum(minutes[t].values()) or 1
        by_minute = {b: round(minutes[t].get(b, 0) / mtotal, 3) for b in MINUTE_BUCKETS}
        out[t] = {
            "top_scorers": players,
            "total_goals": totals[t],
            "by_minute": by_minute,
            "since": since[:4],
            "squad": bool(sq),
        }
    return out
