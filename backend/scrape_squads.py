"""Scrape the 2026 World Cup squads from Wikipedia into data/squads.json.

Re-runnable: fetches the page wikitext, parses one section per team, maps the
header to our canonical English name, extracts player names. Used to filter the
scorer stats down to actually called-up players.

Run:  python -m backend.scrape_squads
"""
import json
import re
import unicodedata
import urllib.request
from pathlib import Path

from .wc_config import english_names

URL = ("https://en.wikipedia.org/w/index.php?"
       "title=2026_FIFA_World_Cup_squads&action=raw")
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "squads.json"

ALIAS = {  # wikipedia header (normalized) -> our english name
    "turkiye": "Turkey", "cote divoire": "Ivory Coast", "czechia": "Czech Republic",
    "ir iran": "Iran", "korea republic": "South Korea",
    "democratic republic of the congo": "DR Congo", "congo dr": "DR Congo",
    "united states of america": "United States", "cabo verde": "Cape Verde",
}


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    s = "".join(c if (c.isalnum() or c.isspace()) else " " for c in s)
    return " ".join(s.split())


def _clean_name(raw: str) -> str:
    raw = raw.strip()
    raw = re.sub(r"\s*\(footballer[^)]*\)", "", raw)
    raw = re.sub(r"\s*\(born[^)]*\)", "", raw)
    return raw.strip()


def main():
    req = urllib.request.Request(URL, headers={"User-Agent": "wc2026-oracolo/1.0"})
    text = urllib.request.urlopen(req, timeout=20).read().decode("utf-8")

    wc = english_names()
    norm_to_en = {_norm(en): en for en in wc}

    # split into (header, body) blocks on level-3 headers
    parts = re.split(r"^===\s*(.+?)\s*===\s*$", text, flags=re.MULTILINE)
    squads, unmatched = {}, []
    for i in range(1, len(parts), 2):
        header = re.sub(r"\{\{[^}]*\|([^}|]+)\}\}", r"\1", parts[i]).strip()
        header = header.replace("[[", "").replace("]]", "")
        body = parts[i + 1]
        key = _norm(header)
        en = norm_to_en.get(key) or ALIAS.get(key)
        if not en:
            unmatched.append(header)
            continue
        names = [_clean_name(m) for m in re.findall(r"\|name=\[\[([^\]\|\n]+)", body)]
        names = [n for n in names if n]
        if names:
            squads[en] = sorted(set(names))

    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(squads, indent=2, ensure_ascii=False))
    covered = len(squads)
    total_players = sum(len(v) for v in squads.values())
    print(f"Squads: {covered}/{len(wc)} teams, {total_players} players -> {OUT}")
    missing = sorted(wc - set(squads))
    if missing:
        print("MISSING teams:", missing)
    if unmatched:
        print("UNMATCHED headers:", unmatched[:20])


if __name__ == "__main__":
    main()
