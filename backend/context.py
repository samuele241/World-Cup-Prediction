"""Per-match editorial context via Groq (OpenAI-compatible, fast Llama inference).

Pure context layer — NEVER fed to the prediction ensemble. Two modes:
  - knowledge-only (default): the model writes from its knowledge of the teams.
  - NewsAPI headlines: set NEWS_API_KEY — real titles fetched and summarized.

Groq has no web search, so "live news" requires NewsAPI. Degrades gracefully
when GROQ_API_KEY is absent.

Env: GROQ_API_KEY (required), GROQ_MODEL (default llama-3.3-70b-versatile), NEWS_API_KEY (optional).
"""
import json
import os
import time
import urllib.parse
import urllib.request

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
DEFAULT_MODEL = "llama-3.3-70b-versatile"
CACHE_TTL = 6 * 3600
_cache: dict[tuple[str, str], tuple[float, dict]] = {}

_SCHEMA_HINT = (
    'Rispondi SOLO con JSON valido in questo schema: {"preview": string, '
    '"storyline": string, "home": {"note": string, "momentum": M}, '
    '"away": {"note": string, "momentum": M}}, dove M e SEMPRE uno dei token '
    'letterali "positivo" | "neutro" | "negativo" (mai tradotti).'
)
SYSTEM_IT = (
    "Sei un analista calcistico. Produci un contesto sintetico in ITALIANO alla "
    "vigilia di una partita del Mondiale 2026 tra due nazionali. Se ti vengono "
    "forniti titoli di news, CITA fatti concreti e attuali da quelli (forma, "
    "infortuni, convocati, allenatore, dichiarazioni); ignora i titoli non "
    "pertinenti (calendario generico, altre squadre, gossip). Niente frasi vuote "
    "tipo 'partita attesa tra due grandi'. Se i titoli non bastano, usa la tua "
    "conoscenza. NON inventare risultati o infortuni non verificati. Tono "
    "giornalistico, specifico. " + _SCHEMA_HINT
)
SYSTEM_EN = (
    "You are a football analyst. Produce a concise context in ENGLISH ahead of a "
    "2026 World Cup match between two national teams. If headlines are provided, "
    "CITE concrete, current facts from them (form, injuries, call-ups, coach, "
    "statements); ignore irrelevant titles (generic schedule, other teams, gossip). "
    "No empty filler like 'a much-anticipated clash between two giants'. If the "
    "headlines are thin, use your knowledge. Do NOT invent results or unverified "
    "injuries. Journalistic, specific. Write preview/storyline/note in English. " + _SCHEMA_HINT
)


def _newsapi_headlines(team_en: str, key: str) -> list[str]:
    q = urllib.parse.quote(f'"{team_en}" (football OR "World Cup" OR squad OR coach OR injury)')
    url = (f"https://newsapi.org/v2/everything?q={q}&searchIn=title,description&language=en"
           f"&sortBy=publishedAt&pageSize=8&apiKey={key}")
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "wc2026-oracolo/1.0"})
        with urllib.request.urlopen(req, timeout=8) as r:
            data = json.loads(r.read())
        return [a["title"] for a in data.get("articles", []) if a.get("title")][:6]
    except Exception:
        return []


def _groq(messages: list[dict]) -> str:
    body = {
        "model": os.environ.get("GROQ_MODEL", DEFAULT_MODEL),
        "messages": messages,
        "temperature": 0.4,
        "response_format": {"type": "json_object"},
        "stream": False,
    }
    req = urllib.request.Request(
        GROQ_URL, data=json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {os.environ['GROQ_API_KEY']}",
                 "Content-Type": "application/json",
                 "User-Agent": "wc2026-oracolo/1.0"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.loads(r.read())
    return data["choices"][0]["message"]["content"]


def compute_context(home_it: str, away_it: str, home_en: str, away_en: str, lang: str = "it") -> dict:
    if not os.environ.get("GROQ_API_KEY"):
        reason = ("Set GROQ_API_KEY (console.groq.com) for editorial context." if lang == "en"
                  else "Imposta GROQ_API_KEY (console.groq.com) per il contesto editoriale.")
        return {"available": False, "reason": reason}

    ck = (home_it, away_it, lang)
    hit = _cache.get(ck)
    if hit and time.time() - hit[0] < CACHE_TTL:
        return hit[1]

    news_key = os.environ.get("NEWS_API_KEY")
    n_sources = {"home": 0, "away": 0}

    hn, an = (home_en, away_en) if lang == "en" else (home_it, away_it)
    user = (f"Match: {hn} (home) vs {an} (away)." if lang == "en"
            else f"Partita: {hn} (casa) vs {an} (trasferta).")
    if news_key:
        h, a = _newsapi_headlines(home_en, news_key), _newsapi_headlines(away_en, news_key)
        n_sources = {"home": len(h), "away": len(a)}
        if h or a:
            lab = ("Headlines on" if lang == "en" else "Titoli su")
            user += (f"\n\n{lab} {hn}:\n" + "\n".join(f"- {t}" for t in h) +
                     f"\n\n{lab} {an}:\n" + "\n".join(f"- {t}" for t in a))
    else:
        user += ("\n\nNo headlines provided: use your general knowledge of the two teams."
                 if lang == "en" else
                 "\n\nNessun titolo fornito: usa la tua conoscenza generale delle due nazionali.")

    system = SYSTEM_EN if lang == "en" else SYSTEM_IT
    try:
        text = _groq([{"role": "system", "content": system}, {"role": "user", "content": user}])
        parsed = json.loads(text)
        out = {"available": True, "home": home_it, "away": away_it,
               "mode": "news" if news_key else "knowledge",
               "sources": n_sources, **parsed}
    except Exception as e:
        return {"available": False, "reason": f"Generazione contesto non riuscita: {e}"}

    _cache[ck] = (time.time(), out)
    return out
