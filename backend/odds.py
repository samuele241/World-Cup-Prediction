"""Bookmaker odds via The Odds API — "model vs market" comparison.

Fetches tournament-winner outrights and per-match 1X2 (h2h), averages across
bookmakers, removes the overround (de-vig) to get implied probabilities, and
maps team names onto our 48 WC nations. Long cache to respect the free tier.
Degrades gracefully when ODDS_API_KEY is absent.

Env: ODDS_API_KEY (the-odds-api.com), ODDS_REGION (default eu).
"""
import json
import os
import time
import urllib.request

from .wc_config import EN_TO_IT, TEAMS_INFO

SPORT_MATCH = "soccer_fifa_world_cup"          # per-match 1X2 (h2h)
SPORT_WINNER = "soccer_fifa_world_cup_winner"  # tournament outright winner
BASE = "https://api.the-odds-api.com/v4/sports"
_cache: dict[str, tuple[float, dict]] = {}
CHAMP_TTL = 12 * 3600
MATCH_TTL = 6 * 3600

# The Odds API spellings -> our canonical English names
ODDS_NAME_MAP = {
    "USA": "United States", "South Korea": "South Korea", "Czechia": "Czech Republic",
    "Ivory Coast": "Ivory Coast", "Cote d'Ivoire": "Ivory Coast",
    "DR Congo": "DR Congo", "Cape Verde": "Cape Verde", "Turkiye": "Turkey",
}
_EN_LOWER = {en.lower(): it for en, it in EN_TO_IT.items()}


def _to_it(name: str) -> str | None:
    canon = ODDS_NAME_MAP.get(name, name)
    return _EN_LOWER.get(canon.lower())


def _get(sport: str, market: str) -> list | None:
    key = os.environ.get("ODDS_API_KEY")
    if not key:
        return None
    region = os.environ.get("ODDS_REGION", "eu")
    url = (f"{BASE}/{sport}/odds?regions={region}&markets={market}"
           f"&oddsFormat=decimal&apiKey={key}")
    try:
        with urllib.request.urlopen(url, timeout=12) as r:
            return json.loads(r.read())
    except Exception:
        return None


def _devig(implied: dict[str, float]) -> dict[str, float]:
    s = sum(implied.values())
    return {k: v / s for k, v in implied.items()} if s > 0 else implied


def champion_odds() -> dict:
    if not os.environ.get("ODDS_API_KEY"):
        return {"available": False, "reason": "Imposta ODDS_API_KEY (the-odds-api.com)."}
    hit = _cache.get("champ")
    if hit and time.time() - hit[0] < CHAMP_TTL:
        return hit[1]

    events = _get(SPORT_WINNER, "outrights")
    prices: dict[str, list[float]] = {}
    if events:
        for ev in events:
            for bk in ev.get("bookmakers", []):
                for mk in bk.get("markets", []):
                    for oc in mk.get("outcomes", []):
                        it = _to_it(oc.get("name", ""))
                        if it and oc.get("price", 0) > 1:
                            prices.setdefault(it, []).append(oc["price"])
    if not prices:
        out = {"available": False, "reason": "Quote vincitore non ancora disponibili."}
        _cache["champ"] = (time.time(), out)
        return out

    implied = {it: 1.0 / (sum(p) / len(p)) for it, p in prices.items()}
    market = _devig(implied)
    out = {"available": True, "market": {it: round(p, 4) for it, p in market.items()},
           "n_teams": len(market)}
    _cache["champ"] = (time.time(), out)
    return out


def match_odds(home_it: str, away_it: str) -> dict:
    if not os.environ.get("ODDS_API_KEY"):
        return {"available": False, "reason": "Imposta ODDS_API_KEY (the-odds-api.com)."}
    ck = f"m:{home_it}:{away_it}"
    hit = _cache.get(ck)
    if hit and time.time() - hit[0] < MATCH_TTL:
        return hit[1]

    events = _get(SPORT_MATCH, "h2h") or []
    want = {home_it, away_it}
    for ev in events:
        h_it, a_it = _to_it(ev.get("home_team", "")), _to_it(ev.get("away_team", ""))
        if {h_it, a_it} != want:
            continue
        agg = {"home": [], "draw": [], "away": []}
        for bk in ev.get("bookmakers", []):
            for mk in bk.get("markets", []):
                if mk.get("key") != "h2h":
                    continue
                for oc in mk.get("outcomes", []):
                    nm, pr = _to_it(oc.get("name", "")), oc.get("price", 0)
                    if pr <= 1:
                        continue
                    if oc.get("name") == "Draw":
                        agg["draw"].append(pr)
                    elif nm == home_it:
                        agg["home"].append(pr)
                    elif nm == away_it:
                        agg["away"].append(pr)
        if not all(agg.values()):
            break
        implied = {k: 1.0 / (sum(v) / len(v)) for k, v in agg.items()}
        m = _devig(implied)
        out = {"available": True, "home": round(m["home"], 4),
               "draw": round(m["draw"], 4), "away": round(m["away"], 4),
               "oriented": ev.get("home_team") and _to_it(ev["home_team"]) == home_it}
        _cache[ck] = (time.time(), out)
        return out

    out = {"available": False, "reason": "Quote 1X2 non disponibili per questo match."}
    _cache[ck] = (time.time(), out)
    return out
