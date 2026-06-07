"""Chronological state machine: Elo + opponent-aware rolling form.

Walks every match in date order and, for each, emits the ante-match feature
vector (only past information -> no leakage), then updates team state with the
realized result. Also exposes the final per-team state used at inference time.
"""
from collections import defaultdict, deque
from datetime import date as Date

import pandas as pd

from .data_loader import iter_matches
from .wc_config import TEAMS_INFO

HISTORICAL_CONFS = {
    # UEFA
    "Germany": "UEFA", "France": "UEFA", "Spain": "UEFA", "England": "UEFA",
    "Portugal": "UEFA", "Italy": "UEFA", "Netherlands": "UEFA", "Belgium": "UEFA",
    "Croatia": "UEFA", "Denmark": "UEFA", "Switzerland": "UEFA", "Austria": "UEFA",
    "Sweden": "UEFA", "Norway": "UEFA", "Poland": "UEFA", "Ukraine": "UEFA",
    "Scotland": "UEFA", "Wales": "UEFA", "Northern Ireland": "UEFA", "Ireland": "UEFA",
    "Czech Republic": "UEFA", "Czechia": "UEFA", "Slovakia": "UEFA", "Hungary": "UEFA",
    "Romania": "UEFA", "Bulgaria": "UEFA", "Greece": "UEFA", "Turkey": "UEFA",
    "Russia": "UEFA", "Soviet Union": "UEFA", "Yugoslavia": "UEFA", "Czechoslovakia": "UEFA",
    "Serbia": "UEFA", "Slovenia": "UEFA", "Bosnia and Herzegovina": "UEFA",
    "Montenegro": "UEFA", "North Macedonia": "UEFA", "Albania": "UEFA", "Iceland": "UEFA",
    "Finland": "UEFA", "Georgia": "UEFA", "Israel": "UEFA",
    # CONMEBOL
    "Brazil": "CONMEBOL", "Argentina": "CONMEBOL", "Uruguay": "CONMEBOL",
    "Colombia": "CONMEBOL", "Paraguay": "CONMEBOL", "Ecuador": "CONMEBOL",
    "Chile": "CONMEBOL", "Peru": "CONMEBOL", "Bolivia": "CONMEBOL", "Venezuela": "CONMEBOL",
    # CONCACAF
    "United States": "CONCACAF", "Mexico": "CONCACAF", "Canada": "CONCACAF",
    "Costa Rica": "CONCACAF", "Panama": "CONCACAF", "Honduras": "CONCACAF",
    "Jamaica": "CONCACAF", "El Salvador": "CONCACAF", "Haiti": "CONCACAF",
    "Trinidad and Tobago": "CONCACAF", "Cuba": "CONCACAF", "Curacao": "CONCACAF",
    "Martinique": "CONCACAF", "Guadeloupe": "CONCACAF", "Grenada": "CONCACAF",
    "Guatemala": "CONCACAF",
    # CAF
    "Senegal": "CAF", "Morocco": "CAF", "Algeria": "CAF", "Tunisia": "CAF",
    "Egypt": "CAF", "Nigeria": "CAF", "Cameroon": "CAF", "Ghana": "CAF",
    "Ivory Coast": "CAF", "DR Congo": "CAF", "Congo": "CAF", "South Africa": "CAF",
    "Cape Verde": "CAF", "Mali": "CAF", "Burkina Faso": "CAF", "Guinea": "CAF",
    "Zambia": "CAF", "Angola": "CAF", "Gabon": "CAF", "Togo": "CAF",
    # AFC
    "Japan": "AFC", "South Korea": "AFC", "Iran": "AFC", "Saudi Arabia": "AFC",
    "Australia": "AFC", "Qatar": "AFC", "Iraq": "AFC", "Uzbekistan": "AFC",
    "Jordan": "AFC", "United Arab Emirates": "AFC", "Oman": "AFC", "Syria": "AFC",
    "China": "AFC", "Bahrain": "AFC", "Kuwait": "AFC", "Vietnam": "AFC",
    "Thailand": "AFC", "North Korea": "AFC",
    # OFC
    "New Zealand": "OFC", "Fiji": "OFC", "Solomon Islands": "OFC", "Tahiti": "OFC",
    "New Caledonia": "OFC", "Vanuatu": "OFC", "Samoa": "OFC", "Tonga": "OFC"
}

CONFS_ORDER = ["AFC", "CAF", "CONCACAF", "CONMEBOL", "OFC", "UEFA", "OTHER"]

def get_confederation(team_name: str) -> str:
    for info in TEAMS_INFO.values():
        if info[0] == team_name:
            return info[2]
    return HISTORICAL_CONFS.get(team_name, "OTHER")

def get_conf_onehot(team_name: str) -> dict[str, float]:
    conf = get_confederation(team_name)
    return {c: 1.0 if c == conf else 0.0 for c in CONFS_ORDER}

BASE_ELO = 1500.0
HOME_ADV_ELO = 100.0  # effective Elo bonus for playing at home (non-neutral)
FORM_N = 5            # rolling window length
MIN_HISTORY = 5      # both teams need this many prior matches to emit a row

# Feature columns consumed by the ML models (order matters).
FEATURE_COLS = [
    "elo_diff", "elo_home", "elo_away", "home_field", "importance",
    "form_h_gf", "form_h_ga", "form_a_gf", "form_a_ga",
    "form_h_opp", "form_a_opp", "ppg_h", "ppg_a", "rest_h", "rest_a",
] + [f"home_conf_{c}" for c in CONFS_ORDER] + [f"away_conf_{c}" for c in CONFS_ORDER]


def match_k(tournament: str) -> int:
    """Elo K-factor / match importance by competition tier."""
    t = tournament.lower()
    if "world cup" in t and "qualification" not in t:
        return 60
    if any(w in t for w in ("cup", "euro", "copa", "championship", "nations")):
        if "qualif" in t:
            return 40
        return 50
    if "qualif" in t:
        return 40
    if "friendly" in t:
        return 20
    return 30


def _gd_multiplier(gd: int) -> float:
    if gd <= 1:
        return 1.0
    if gd == 2:
        return 1.5
    if gd == 3:
        return 1.75
    return 1.75 + (gd - 3) / 8.0


def _parse(d: str) -> Date:
    y, m, day = d.split("-")
    return Date(int(y), int(m), int(day))


class _TeamState:
    __slots__ = ("elo", "max_elo", "form", "last_date", "mp", "w", "d", "l", "gf", "ga")

    def __init__(self):
        self.elo = BASE_ELO
        self.max_elo = BASE_ELO
        # each entry: (gf, ga, opp_elo, points)
        self.form = deque(maxlen=FORM_N)
        self.last_date = None
        self.mp = self.w = self.d = self.l = self.gf = self.ga = 0


def _form_features(st: _TeamState):
    """Mean goals for/against and mean opponent strength over the window."""
    if not st.form:
        return 1.35, 1.35, BASE_ELO, 1.0
    n = len(st.form)
    gf = sum(e[0] for e in st.form) / n
    ga = sum(e[1] for e in st.form) / n
    opp = sum(e[2] for e in st.form) / n
    ppg = sum(e[3] for e in st.form) / n
    return gf, ga, opp, ppg


def build(min_date: str | None = None):
    """Return (DataFrame of feature rows, dict of final _TeamState by team)."""
    states: dict[str, _TeamState] = defaultdict(_TeamState)
    rows = []

    for m in iter_matches(min_date=min_date):
        h, a = m["home"], m["away"]
        sh, sa = states[h], states[a]
        neutral = m["neutral"]
        d = _parse(m["date"])

        # --- ante-match feature extraction (past only) ---
        if len(sh.form) >= MIN_HISTORY and len(sa.form) >= MIN_HISTORY:
            home_field = 0.0 if neutral else 1.0
            eff_home = sh.elo + (HOME_ADV_ELO if not neutral else 0.0)
            fh_gf, fh_ga, fh_opp, ppg_h = _form_features(sh)
            fa_gf, fa_ga, fa_opp, ppg_a = _form_features(sa)
            rest_h = min((d - sh.last_date).days, 30) if sh.last_date else 30
            rest_a = min((d - sa.last_date).days, 30) if sa.last_date else 30
            conf_h = get_conf_onehot(h)
            conf_a = get_conf_onehot(a)
            row_data = {
                "date": m["date"], "home": h, "away": a,
                "elo_diff": eff_home - sa.elo,
                "elo_home": sh.elo, "elo_away": sa.elo,
                "home_field": home_field,
                "importance": match_k(m["tournament"]) / 60.0,
                "form_h_gf": fh_gf, "form_h_ga": fh_ga,
                "form_a_gf": fa_gf, "form_a_ga": fa_ga,
                "form_h_opp": fh_opp, "form_a_opp": fa_opp,
                "ppg_h": ppg_h, "ppg_a": ppg_a,
                "rest_h": rest_h, "rest_a": rest_a,
                "hg": m["hg"], "ag": m["ag"],
            }
            for c in CONFS_ORDER:
                row_data[f"home_conf_{c}"] = conf_h[c]
            for c in CONFS_ORDER:
                row_data[f"away_conf_{c}"] = conf_a[c]
            rows.append(row_data)

        # --- state update with realized result ---
        hg, ag = m["hg"], m["ag"]
        r_home_eff = sh.elo + (HOME_ADV_ELO if not neutral else 0.0)
        e_home = 1.0 / (1.0 + 10.0 ** ((sa.elo - r_home_eff) / 400.0))
        if hg > ag:
            s_home, p_h, p_a = 1.0, 3, 0
        elif ag > hg:
            s_home, p_h, p_a = 0.0, 0, 3
        else:
            s_home, p_h, p_a = 0.5, 1, 1
        k = match_k(m["tournament"]) * _gd_multiplier(abs(hg - ag))
        opp_elo_h, opp_elo_a = sa.elo, sh.elo
        sh.elo += k * (s_home - e_home)
        sa.elo += k * ((1.0 - s_home) - (1.0 - e_home))
        sh.max_elo = max(sh.max_elo, sh.elo)
        sa.max_elo = max(sa.max_elo, sa.elo)

        sh.form.append((hg, ag, opp_elo_h, p_h))
        sa.form.append((ag, hg, opp_elo_a, p_a))
        for st, gf_, ga_, pts in ((sh, hg, ag, p_h), (sa, ag, hg, p_a)):
            st.mp += 1
            st.gf += gf_
            st.ga += ga_
            st.w += pts == 3
            st.d += pts == 1
            st.l += pts == 0
            st.last_date = d

    df = pd.DataFrame(rows)
    df["outcome"] = df.apply(
        lambda r: 0 if r.hg > r.ag else (2 if r.hg < r.ag else 1), axis=1
    )  # 0 = home win, 1 = draw, 2 = away win
    return df, dict(states)
