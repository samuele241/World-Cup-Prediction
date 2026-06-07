"""FastAPI service: tournament data, single-match prediction, Monte Carlo.

Run:  uvicorn backend.api:app --reload
"""
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parent.parent


def _load_dotenv():
    """Load KEY=VALUE pairs from a project-root .env into the environment."""
    p = ROOT / ".env"
    if not p.exists():
        return
    for line in p.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_dotenv()

from .engine import get_engine  # noqa: E402  (after .env load)
app = FastAPI(title="World Cup 2026 Predictor")
app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
)

from fastapi import Request

@app.middleware("http")
async def add_no_cache_headers(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/api"):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
    return response


class PredictReq(BaseModel):
    home: str
    away: str
    neutral: bool = True


class SimulateReq(BaseModel):
    runs: int = 2000
    seed: int = 0


@app.get("/api/tournament")
def tournament():
    return get_engine().tournament


@app.get("/api/metrics")
def metrics():
    import json
    p = ROOT / "artifacts" / "metrics.json"
    return json.loads(p.read_text())


@app.post("/api/predict")
def predict(req: PredictReq):
    eng = get_engine()
    if req.home not in eng.it_to_en or req.away not in eng.it_to_en:
        raise HTTPException(404, "unknown team")
    return eng.predict(req.home, req.away, req.neutral)


@app.post("/api/simulate")
def simulate(req: SimulateReq):
    runs = max(100, min(req.runs, 20000))
    return {"runs": runs, "odds": get_engine().simulate(runs=runs, seed=req.seed)}


@app.get("/api/bracket")
def bracket():
    return get_engine().bracket()


@app.get("/api/live")
def live():
    from .live import compute_live
    return compute_live()


@app.get("/api/scorers")
def scorers():
    import json
    p = ROOT / "artifacts" / "scorers.json"
    return json.loads(p.read_text()) if p.exists() else {}


@app.get("/api/odds/champion")
def odds_champion():
    from .odds import champion_odds
    return champion_odds()


@app.get("/api/odds/match")
def odds_match(home: str, away: str):
    eng = get_engine()
    if home not in eng.it_to_en or away not in eng.it_to_en:
        raise HTTPException(404, "unknown team")
    from .odds import match_odds
    return match_odds(home, away)


@app.get("/api/context")
def context(home: str, away: str, lang: str = "it"):
    eng = get_engine()
    if home not in eng.it_to_en or away not in eng.it_to_en:
        raise HTTPException(404, "unknown team")
    from .context import compute_context
    return compute_context(home, away, eng.it_to_en[home], eng.it_to_en[away], lang)


# Serve the static frontend (index.html, app.js, style.css) at the root.
_frontend = ROOT / "frontend"
if (_frontend / "index.html").exists():
    app.mount("/", StaticFiles(directory=_frontend, html=True), name="frontend")
