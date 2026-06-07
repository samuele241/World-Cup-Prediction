"""Inference + Monte Carlo tournament simulator.

Loads the trained ensemble and current team state, exposes single-match
prediction and a full-tournament simulator. The bracket logic (group standings,
best-third allocation, R32->final propagation) mirrors the 2026 format.
"""
import json
from pathlib import Path

import joblib
import numpy as np

from .features import FEATURE_COLS, HOME_ADV_ELO
from .models.common import MAX_GOALS
from .wc_config import EN_TO_IT, HOSTS_EN, TEAMS_INFO

ROOT = Path(__file__).resolve().parent.parent
ARTIFACTS = ROOT / "artifacts"
GRID = MAX_GOALS + 1

# Best-third slot allocation (group letters allowed per R32 slot) — 2026 format.
THIRD_SLOTS = [
    (74, ["A", "B", "C", "D", "F"]), (77, ["C", "D", "F", "G", "H"]),
    (79, ["C", "E", "F", "H", "I"]), (80, ["E", "H", "I", "J", "K"]),
    (81, ["B", "E", "F", "I", "J"]), (82, ["A", "E", "H", "I", "J"]),
    (85, ["E", "F", "G", "I", "J"]), (87, ["D", "E", "I", "J", "L"]),
]


class Engine:
    def __init__(self):
        self.ensemble = joblib.load(ARTIFACTS / "ensemble.joblib")
        self.team_state = json.loads((ARTIFACTS / "team_state.json").read_text())
        self.tournament = json.loads((ARTIFACTS / "tournament_data.json").read_text())
        self.groups = self.tournament["groups"]            # letter -> [italian names]
        self.fixtures = self.tournament["initial_matches"]  # 72 group matches
        self.it_to_en = {it: en for it, (en, _, _) in TEAMS_INFO.items()}
        self.elo_it = {it: self.team_state[self.it_to_en[it]]["elo"] for it in TEAMS_INFO}
        self.shoot_it = {it: self.team_state[self.it_to_en[it]].get("shootout", {}).get("rate", 0.5)
                         for it in TEAMS_INFO}
        self._cache = {}  # (en_home, en_away, neutral) -> (flat_cum, p_home_decisive)

    def _shootout_p_home(self, it_home, it_away):
        """P(home wins penalty shootout) from shrunk historical rates."""
        rh, ra = self.shoot_it[it_home], self.shoot_it[it_away]
        return rh / (rh + ra) if (rh + ra) > 0 else 0.5

    @staticmethod
    def _rep_score(p, rng):
        """Representative scoreline: winner = most-likely OUTCOME (1/X/2), score
        SAMPLED from the matrix restricted to that outcome. Returns (hg, ag, outcome).

        Picking the single modal cell gives 1-0 every time (Poisson mass sits on
        low scores); sampling the conditional distribution keeps realistic variety
        (1-0, 2-1, 3-1, 2-0 ...) while staying consistent with the winner. Score is
        cosmetic — it never decides who advances.
        """
        mat = p["score_matrix"]
        n = len(mat)
        outcome = max((p["prob_home"], "home"), (p["prob_draw"], "draw"),
                      (p["prob_away"], "away"))[1]
        cells, w = [], []
        for i in range(n):
            for j in range(n):
                ok = (i > j) if outcome == "home" else (i < j) if outcome == "away" else (i == j)
                if ok:
                    cells.append((i, j))
                    w.append(mat[i][j])
        w = np.array(w, float)
        if w.sum() <= 0:
            fb = {"home": (1, 0), "away": (0, 1), "draw": (1, 1)}[outcome]
            return fb[0], fb[1], outcome
        i, j = cells[int(rng.choice(len(cells), p=w / w.sum()))]
        return i, j, outcome

    # ---- feature assembly ----
    def _feat(self, en_home, en_away, neutral):
        h, a = self.team_state[en_home], self.team_state[en_away]
        eff_home = h["elo"] + (0.0 if neutral else HOME_ADV_ELO)
        feat = {
            "elo_diff": eff_home - a["elo"], "elo_home": h["elo"], "elo_away": a["elo"],
            "home_field": 0.0 if neutral else 1.0, "importance": 1.0,
            "form_h_gf": h["form_gf"], "form_h_ga": h["form_ga"],
            "form_a_gf": a["form_gf"], "form_a_ga": a["form_ga"],
            "form_h_opp": h["form_opp"], "form_a_opp": a["form_opp"],
            "ppg_h": h["ppg"], "ppg_a": a["ppg"], "rest_h": 7, "rest_a": 7,
        }
        from .features import get_conf_onehot, CONFS_ORDER
        conf_h = get_conf_onehot(en_home)
        conf_a = get_conf_onehot(en_away)
        for c in CONFS_ORDER:
            feat[f"home_conf_{c}"] = conf_h[c]
        for c in CONFS_ORDER:
            feat[f"away_conf_{c}"] = conf_a[c]

        assert set(FEATURE_COLS) <= set(feat)
        feat["home_en"], feat["away_en"], feat["neutral"] = en_home, en_away, neutral
        return feat

    # ---- single match prediction (Italian names in/out) ----
    def predict(self, it_home, it_away, neutral=True):
        en_h, en_a = self.it_to_en[it_home], self.it_to_en[it_away]
        out = self.ensemble.predict(self._feat(en_h, en_a, neutral))
        out["home"], out["away"], out["neutral"] = it_home, it_away, neutral
        return out

    # ---- sampling primitives (cached per matchup) ----
    def _sampler(self, en_home, en_away, neutral):
        key = (en_home, en_away, neutral)
        c = self._cache.get(key)
        if c is None:
            mat = self.ensemble.matrix(self._feat(en_home, en_away, neutral))
            flat = mat.flatten()
            cum = np.cumsum(flat)
            probs = self.ensemble.proba(self._feat(en_home, en_away, neutral))
            dec = probs[0] + probs[2]
            p_home_dec = probs[0] / dec if dec > 1e-9 else 0.5
            c = (cum / cum[-1], p_home_dec)
            self._cache[key] = c
        return c

    def _sample_score(self, it_home, it_away, neutral, rng):
        cum, _ = self._sampler(self.it_to_en[it_home], self.it_to_en[it_away], neutral)
        idx = int(np.searchsorted(cum, rng.random()))
        return divmod(idx, GRID)  # (home_goals, away_goals)

    def _ko_winner(self, it_home, it_away, rng):
        h, a = self._sample_score(it_home, it_away, True, rng)
        if h > a:
            return it_home
        if a > h:
            return it_away
        # regulation draw -> extra time (ensemble decisive prob) + penalties (shootout rate)
        _, p_home_dec = self._sampler(self.it_to_en[it_home], self.it_to_en[it_away], True)
        p_home = 0.5 * p_home_dec + 0.5 * self._shootout_p_home(it_home, it_away)
        return it_home if rng.random() < p_home else it_away

    # ---- Monte Carlo tournament ----
    def simulate(self, runs=2000, seed=0):
        rng = np.random.default_rng(seed)
        teams = list(TEAMS_INFO.keys())
        tally = {t: dict(group_top2=0, r16=0, qf=0, sf=0, final=0, champion=0)
                 for t in teams}

        for _ in range(runs):
            self._simulate_once(rng, tally)

        return {t: {k: v / runs for k, v in d.items()} for t, d in tally.items()}

    def _simulate_once(self, rng, tally):
        # --- group stage ---
        winners, runners, thirds = {}, {}, []
        for g, gteams in self.groups.items():
            table = {t: dict(pts=0, gd=0, gf=0, ga=0) for t in gteams}
            for fx in self.fixtures:
                if fx["group"] != g:
                    continue
                home, away = fx["home"], fx["away"]
                host_home = self.it_to_en[home] in HOSTS_EN
                hg, ag = self._sample_score(home, away, not host_home, rng)
                self._apply(table[home], table[away], hg, ag)
            ranked = self._rank(table)
            winners[g], runners[g] = ranked[0]["team"], ranked[1]["team"]
            thirds.append((g, ranked[2]))
            for t in (winners[g], runners[g]):
                tally[t]["group_top2"] += 1

        # --- best 8 thirds + allocation ---
        thirds_sorted = sorted(
            thirds, key=lambda x: (-x[1]["pts"], -x[1]["gd"], -x[1]["gf"], -self.elo_it[x[1]["team"]]))
        best = thirds_sorted[:8]
        alloc = self._allocate_thirds(best)  # slot_id -> team name

        # --- knockout ---
        w = self._ko_winner
        r32 = {
            73: w(runners["A"], runners["B"], rng),
            74: w(winners["E"], alloc.get(74), rng),
            75: w(winners["F"], runners["C"], rng),
            76: w(winners["C"], runners["F"], rng),
            77: w(winners["I"], alloc.get(77), rng),
            78: w(runners["E"], runners["I"], rng),
            79: w(winners["A"], alloc.get(79), rng),
            80: w(winners["L"], alloc.get(80), rng),
            81: w(winners["D"], alloc.get(81), rng),
            82: w(winners["G"], alloc.get(82), rng),
            83: w(runners["K"], runners["L"], rng),
            84: w(winners["H"], runners["J"], rng),
            85: w(winners["B"], alloc.get(85), rng),
            86: w(winners["J"], runners["H"], rng),
            87: w(winners["K"], alloc.get(87), rng),
            88: w(runners["D"], runners["G"], rng),
        }
        for t in r32.values():
            tally[t]["r16"] += 1

        r16_map = [(89, 74, 77), (90, 73, 75), (91, 76, 78), (92, 79, 80),
                   (93, 83, 84), (94, 81, 82), (95, 86, 88), (96, 85, 87)]
        r16 = {mid: w(r32[h], r32[a], rng) for mid, h, a in r16_map}
        for t in r16.values():
            tally[t]["qf"] += 1

        qf_map = [(97, 89, 90), (98, 91, 92), (99, 93, 94), (100, 95, 96)]
        qf = {mid: w(r16[h], r16[a], rng) for mid, h, a in qf_map}
        for t in qf.values():
            tally[t]["sf"] += 1

        sf = {101: w(qf[97], qf[98], rng), 102: w(qf[99], qf[100], rng)}
        for t in sf.values():
            tally[t]["final"] += 1

        champ = w(sf[101], sf[102], rng)
        tally[champ]["champion"] += 1

    # ---- helpers ----
    @staticmethod
    def _apply(th, ta, hg, ag):
        th["gf"] += hg; th["ga"] += ag; ta["gf"] += ag; ta["ga"] += hg
        th["gd"] = th["gf"] - th["ga"]; ta["gd"] = ta["gf"] - ta["ga"]
        if hg > ag:
            th["pts"] += 3
        elif ag > hg:
            ta["pts"] += 3
        else:
            th["pts"] += 1; ta["pts"] += 1

    def _rank(self, table):
        rows = [dict(team=t, **v) for t, v in table.items()]
        rows.sort(key=lambda r: (-r["pts"], -r["gd"], -r["gf"], -self.elo_it[r["team"]]))
        for g, gteams in self.groups.items():
            if set(table) == set(gteams):
                for r in rows:
                    r["group"] = g
        return rows

    def _allocate_thirds(self, best):
        """Backtracking assignment of the 8 best thirds to R32 slots."""
        assignment, used = {}, set()

        def bt(i):
            if i == len(THIRD_SLOTS):
                return True
            slot_id, allowed = THIRD_SLOTS[i]
            for j, (g, row) in enumerate(best):
                if j in used or g not in allowed:
                    continue
                used.add(j); assignment[slot_id] = row["team"]
                if bt(i + 1):
                    return True
                used.discard(j); assignment.pop(slot_id, None)
            return False

        if not bt(0):  # fallback: positional
            for (slot_id, _), (_, row) in zip(THIRD_SLOTS, best):
                assignment[slot_id] = row["team"]
        return assignment

    # ---- group-stage prediction snapshot (for live scoring) ----
    def snapshot_group_predictions(self):
        """Pre-match ensemble prediction for each of the 72 group fixtures."""
        out = []
        for fx in self.fixtures:
            home, away = fx["home"], fx["away"]
            host_home = self.it_to_en[home] in HOSTS_EN
            p = self.predict(home, away, neutral=not host_home)
            out.append({
                "id": fx["id"], "group": fx["group"],
                "home": home, "away": away,
                "home_en": self.it_to_en[home], "away_en": self.it_to_en[away],
                "prob_home": p["prob_home"], "prob_draw": p["prob_draw"],
                "prob_away": p["prob_away"],
                "likely": p["likely_score"], "neutral": not host_home,
            })
        return out

    # ---- single representative (most-likely) bracket ----
    def bracket(self):
        rng = np.random.default_rng(42)
        winners, runners, thirds = {}, {}, []
        group_tables = {}
        for g, gteams in self.groups.items():
            xp = {t: 0.0 for t in gteams}   # expected points
            egd = {t: 0.0 for t in gteams}  # expected goal difference
            for fx in self.fixtures:
                if fx["group"] != g:
                    continue
                host_home = self.it_to_en[fx["home"]] in HOSTS_EN
                p = self.predict(fx["home"], fx["away"], neutral=not host_home)
                h, a = fx["home"], fx["away"]
                xp[h] += 3 * p["prob_home"] + p["prob_draw"]
                xp[a] += 3 * p["prob_away"] + p["prob_draw"]
                gd = p["expected_home"] - p["expected_away"]
                egd[h] += gd
                egd[a] -= gd
            ranked = sorted(gteams, key=lambda t: (-xp[t], -egd[t], -self.elo_it[t]))
            group_tables[g] = [{"team": t, "pts": round(xp[t], 1), "gd": round(egd[t], 1),
                                "gf": 0, "ga": 0} for t in ranked]
            winners[g], runners[g] = ranked[0], ranked[1]
            third = ranked[2]
            thirds.append((g, {"team": third, "pts": round(xp[third], 1),
                               "gd": round(egd[third], 1), "gf": 0, "ga": 0}))
        
        thirds_sorted = sorted(thirds, key=lambda x: (-x[1]["pts"], -x[1]["gd"], -x[1]["gf"], -self.elo_it[x[1]["team"]]))
        best = thirds_sorted[:8]
        thirds_list = [{"group": g, "team": t["team"], "pts": t["pts"], "gd": t["gd"], "gf": t["gf"], "ga": t["ga"], "qualified": idx < 8} for idx, (g, t) in enumerate(thirds_sorted)]
        alloc = self._allocate_thirds(best)

        ko = []

        def play(mid, rnd, home, away):
            if not home or not away:
                ko.append({
                    "id": mid, "round": rnd, "home": home, "away": away, "winner": None,
                    "prob_home": None, "prob_draw": None, "prob_away": None,
                    "home_score": None, "away_score": None,
                    "shootout_score": None, "shootout_winner": None
                })
                return None
            p = self.predict(home, away, neutral=True)
            h_score, a_score, outcome = self._rep_score(p, rng)

            shootout_score = None
            shootout_winner = None

            if outcome == "draw":  # genuine toss-up -> extra time + penalties
                p_home_shootout = self._shootout_p_home(home, away)
                home_wins = rng.random() < p_home_shootout
                scores = [(4, 3), (5, 4), (5, 3), (4, 2), (3, 2), (3, 1), (6, 5)]
                raw_score = scores[rng.choice(len(scores))]
                shootout_score = raw_score if home_wins else (raw_score[1], raw_score[0])
                winner = home if home_wins else away
                shootout_winner = winner
            else:
                winner = home if outcome == "home" else away
                
            ko.append({
                "id": mid, "round": rnd, "home": home, "away": away, "winner": winner,
                "prob_home": p["prob_home"], "prob_draw": p["prob_draw"], "prob_away": p["prob_away"],
                "home_score": h_score, "away_score": a_score,
                "shootout_score": shootout_score, "shootout_winner": shootout_winner
            })
            return winner

        r32def = [(73, runners["A"], runners["B"]), (74, winners["E"], alloc.get(74)),
                  (75, winners["F"], runners["C"]), (76, winners["C"], runners["F"]),
                  (77, winners["I"], alloc.get(77)), (78, runners["E"], runners["I"]),
                  (79, winners["A"], alloc.get(79)), (80, winners["L"], alloc.get(80)),
                  (81, winners["D"], alloc.get(81)), (82, winners["G"], alloc.get(82)),
                  (83, runners["K"], runners["L"]), (84, winners["H"], runners["J"]),
                  (85, winners["B"], alloc.get(85)), (86, winners["J"], runners["H"]),
                  (87, winners["K"], alloc.get(87)), (88, runners["D"], runners["G"])]
        r32 = {mid: play(mid, "R32", h, a) for mid, h, a in r32def}
        r16m = [(89, 74, 77), (90, 73, 75), (91, 76, 78), (92, 79, 80),
                (93, 83, 84), (94, 81, 82), (95, 86, 88), (96, 85, 87)]
        r16 = {mid: play(mid, "R16", r32[h], r32[a]) for mid, h, a in r16m}
        qfm = [(97, 89, 90), (98, 91, 92), (99, 93, 94), (100, 95, 96)]
        qf = {mid: play(mid, "QF", r16[h], r16[a]) for mid, h, a in qfm}
        sf = {101: play(101, "SF", qf[97], qf[98]), 102: play(102, "SF", qf[99], qf[100])}
        play(104, "FINAL", sf[101], sf[102])
        return {"groups": group_tables, "thirds": thirds_list, "knockout": ko}


_engine = None


def get_engine() -> Engine:
    global _engine
    if _engine is None:
        _engine = Engine()
    return _engine
