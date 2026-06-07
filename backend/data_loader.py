"""Download and normalize the martj42/international_results dataset."""
import csv
import os
import urllib.request
from pathlib import Path

BASE_URL = "https://raw.githubusercontent.com/martj42/international_results/master"
DATA_URL = f"{BASE_URL}/results.csv"
ROOT = Path(__file__).resolve().parent.parent
CSV_PATH = ROOT / "results.csv"
SHOOTOUTS_PATH = ROOT / "shootouts.csv"
GOALSCORERS_PATH = ROOT / "goalscorers.csv"

# Normalize spelling variants to a single canonical English name.
NAME_MAP = {
    "Democratic Republic of the Congo": "DR Congo",
    "Congo DR": "DR Congo",
    "Curaçao": "Curacao",
    "Côte d'Ivoire": "Ivory Coast",
    "Turkiye": "Turkey",
    "Türkiye": "Turkey",
    "Czechia": "Czech Republic",
    "Bosnia-Herzegovina": "Bosnia and Herzegovina",
}


def clean_name(name: str) -> str:
    name = name.strip()
    return NAME_MAP.get(name, name)


def download(force: bool = False) -> Path:
    """Fetch results.csv if missing. Returns the local path."""
    if force or not CSV_PATH.exists():
        print(f"Downloading dataset -> {CSV_PATH.name}")
        urllib.request.urlretrieve(DATA_URL, CSV_PATH)
    return CSV_PATH


def _ensure(path: Path, name: str, force: bool = False) -> Path:
    if force or not path.exists():
        print(f"Downloading {name} ...")
        urllib.request.urlretrieve(f"{BASE_URL}/{name}", path)
    return path


def iter_shootouts(force: bool = False):
    """Yield penalty-shootout records: date, home, away, winner (normalized)."""
    _ensure(SHOOTOUTS_PATH, "shootouts.csv", force)
    with open(SHOOTOUTS_PATH, "r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            yield {
                "date": row["date"],
                "home": clean_name(row["home_team"]),
                "away": clean_name(row["away_team"]),
                "winner": clean_name(row["winner"]),
            }


def iter_goalscorers(min_date: str | None = None, force: bool = False):
    """Yield goal records: date, team (scoring), scorer, minute, penalty, own_goal."""
    _ensure(GOALSCORERS_PATH, "goalscorers.csv", force)
    with open(GOALSCORERS_PATH, "r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            date = row["date"]
            if min_date and date < min_date:
                continue
            scorer = (row.get("scorer") or "").strip()
            if not scorer:
                continue
            try:
                minute = int(row["minute"]) if row.get("minute") else None
            except (ValueError, TypeError):
                minute = None
            yield {
                "date": date,
                "team": clean_name(row["team"]),
                "scorer": scorer,
                "minute": minute,
                "penalty": (row.get("penalty") or "").strip().lower() == "true",
                "own_goal": (row.get("own_goal") or "").strip().lower() == "true",
            }


def iter_matches(min_date: str | None = None):
    """Yield normalized match dicts in chronological file order.

    Each row: date, home, away, hg, ag, neutral(bool), tournament.
    Rows with non-integer scores are skipped.
    """
    download()
    with open(CSV_PATH, "r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            date = row["date"]
            if min_date and date < min_date:
                continue
            try:
                hg = int(row["home_score"])
                ag = int(row["away_score"])
            except (ValueError, TypeError):
                continue
            yield {
                "date": date,
                "home": clean_name(row["home_team"]),
                "away": clean_name(row["away_team"]),
                "hg": hg,
                "ag": ag,
                "neutral": row["neutral"].strip().lower() == "true",
                "tournament": row["tournament"],
            }
