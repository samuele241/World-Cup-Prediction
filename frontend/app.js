/* ============ ORACOLO 2026 — core: data, router, fx ============ */
const API = (window.API_BASE ||
  (location.origin.startsWith("http") ? location.origin : "http://localhost:8000")) + "/api";

const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const pct = (x) => Math.round(x * 100);
const CONF_ORDER = { UEFA: 0, CONMEBOL: 1, CONCACAF: 2, CAF: 3, AFC: 4, OFC: 5 };

const state = {
  teams: {}, groups: {}, names: [], fixtures: [], metrics: null,
  bracket: null, sim: null, simRuns: 2000,
};

/* ---------- i18n ---------- */
let LANG = localStorage.getItem("lang") || "it";
const I18N = {
  it: {
    "nav.dashboard": "Dashboard", "nav.montecarlo": "Monte Carlo", "nav.partite": "Partite",
    "nav.bracket": "Tabellone", "nav.live": "Live",
    "nav.on": "engine online", "nav.off": "engine offline",
    "boot.loading": "Carico…",
    "err.engine": "Engine non raggiungibile. Avvia <code>uvicorn backend.api:app</code>.",
    "dash.kicker": "USA · Canada · Messico — 48 nazionali",
    "dash.title": "L'ORACOLO<br>DEL <span>MONDIALE</span>",
    "dash.lede": "Quattro modelli in ensemble fondono 134 anni di partite internazionali in una previsione calibrata. Simula il torneo, predici ogni match, segui la precisione in diretta.",
    "dash.ctaSim": "Simula il torneo", "dash.ctaPredict": "Predici un match",
    "dash.tMatches": "partite analizzate", "dash.tLogloss": "log-loss ensemble",
    "dash.tAcc": "accuratezza esiti", "dash.tModels": "modelli nel blend",
    "dash.favs": "Favorite al titolo", "dash.mc": "Monte Carlo →",
    "dash.favsProv": "stima provvisoria su Elo — simulazione in corso…",
    "dash.favsNote": "probabilità titolo · {n} simulazioni", "dash.favsErr": "simulazione non disponibile",
    "dash.finalLabel": "Finale attesa", "dash.finalChamp": "campione previsto",
    "dash.liveTitle": "Tracking live", "dash.details": "Dettagli →", "dash.liveLoading": "caricamento…",
    "dash.liveGames": "partite giocate", "dash.liveCorrect": "esiti azzeccati", "dash.liveLogloss": "log-loss live",
    "dash.liveState": "stato", "dash.livePre": "pre-torneo", "dash.liveReady": "predizioni pronte",
    "dash.liveKickoff": "calcio d'inizio", "dash.kickDate": "11 giu",
    "dash.marketTitle": "Modello vs Mercato", "dash.marketLegend": "prob. titolo · bookmaker de-vig",
    "dash.valTitle": "Validazione walk-forward", "dash.valSince": "match dal {d}",
    "mkt.team": "Nazionale", "mkt.model": "Modello", "mkt.market": "Mercato", "mkt.gap": "Scarto",
    "mkt.foot": "Scarto positivo = il modello assegna più probabilità del mercato (potenziale value).",
    "metrics.model": "Modello", "metrics.logloss": "Log-loss", "metrics.brier": "Brier", "metrics.acc": "Accuratezza",
    "model.elo_poisson": "Elo base", "model.mlp_goals": "Rete MLP", "model.xgboost": "XGBoost",
    "model.dixon_coles": "Dixon-Coles", "model.ENSEMBLE": "Ensemble",
    "mc.kicker": "Simulazione", "mc.title": "Monte Carlo",
    "mc.desc": "Migliaia di tornei dal primo fischio alla finale. Ogni partita campionata dalla distribuzione di punteggio dell'ensemble, bracket 2026 completo coi ripescaggi delle terze.",
    "mc.run": "Esegui simulazione", "mc.rerun": "Riesegui", "mc.running": "Gioco il torneo…",
    "mc.inProgress": "{n} tornei in corso", "mc.done": "{n} tornei{dt}", "mc.errApi": "errore API",
    "mc.placeholder": "Premi <b>Esegui</b> per giocare il torneo migliaia di volte.",
    "mc.titleProb": "Probabilità titolo", "mc.legend": "campione · finale · semifinale",
    "lb.final": "finale {p}%", "lb.semi": "semi {p}%", "lb.groups": "gironi {p}%",
    "podium.title": "Podio più probabile", "podium.line": "campione {c}% · finale {f}%",
    "partite.kicker": "Inferenza", "partite.title": "Confronto",
    "partite.desc": "Metti due nazionali una contro l'altra — anche sfide ipotetiche da tabellone (chi vince una finale Spagna–Brasile?). L'ensemble restituisce odds calibrate, gol attesi, marcatori attesi e il voto di ogni singolo modello. Sotto, il calendario dei gironi girone per girone.",
    "partite.home": "Casa", "partite.away": "Trasferta", "partite.neutral": "campo neutro",
    "partite.calc": "Calcola probabilità", "partite.calcing": "Calcolo…", "partite.same": "stessa squadra",
    "partite.outcomeTitle": "Esito più probabile", "partite.draw": "Pareggio",
    "partite.win": "Vittoria {t}", "partite.outcomeP": "{p}% di probabilità", "partite.xg": "gol attesi",
    "partite.heatTitle": "Mappa dei punteggi", "partite.heatAway": "gol trasferta →", "partite.heatHome": "↓ gol casa",
    "partite.modelsTitle": "Voto per modello", "partite.calTitle": "Calendario gironi",
    "partite.calLegend": "scegli un girone · clicca un match per analizzarlo", "partite.girone": "Girone {g}",
    "scorers.title": "Marcatori attesi",
    "scorers.note": "stima da frequenza-gol storica × gol attesi · non influenza le odds",
    "scorers.since": "bomber dal {y}", "scorers.pen": "{n} rig", "scorers.empty": "dati marcatori non disponibili",
    "scorers.squad": "rosa convocata",
    "scorers.min0": "min 0", "market.label": "Mercato", "market.vs": "vs modello", "market.devig": "bookmaker de-vig",
    "ctx.tag": "Contesto editoriale", "ctx.note": "sintesi news via Groq · non influenza le odds",
    "ctx.loading": "carico il contesto…",
    "mom.positivo": "positivo", "mom.neutro": "neutro", "mom.negativo": "negativo",
    "bracket.kicker": "Percorso atteso", "bracket.title": "Il tabellone",
    "bracket.desc": "Gironi risolti col risultato più probabile di ogni partita, fase a eliminazione decisa dalle odds dell'ensemble. Una proiezione rappresentativa — non una certezza.",
    "bracket.building": "Costruisco il tabellone…", "bracket.groupsProj": "Gironi (proiezione)",
    "bracket.koTitle": "Fase a eliminazione diretta",
    "round.R32": "Sedicesimi", "round.R16": "Ottavi", "round.QF": "Quarti", "round.SF": "Semifinali", "round.FINAL": "Finale",
    "live.kicker": "Tracking in diretta", "live.title": "Predizione vs realtà",
    "live.desc": "Ogni partita reale del Mondiale viene confrontata con la predizione fatta prima del fischio d'inizio. Accuratezza, log-loss e pareggi si aggiornano partita dopo partita; il modello si ricalibra a ogni giornata.",
    "live.checking": "Controllo i risultati…", "live.bigKick": "Calcio d'inizio<br>11 giugno",
    "live.emptyP": "{n} predizioni pre-partita già depositate. Qui comparirà la precisione reale, partita dopo partita.",
    "live.deposited": "Predizioni depositate", "live.tGames": "partite giocate", "live.tAcc": "esiti azzeccati",
    "live.tLogloss": "log-loss live", "live.tDraws": "pareggi prev/reali", "live.results": "Risultati",
    "live.scheduled": "In programma", "live.fav": "favorita {t} · {p}%", "live.prev": "prev {o} · {p}%",
    "live.groupsT": "Gironi — pronostico vs risultato", "live.koProj": "Fase a eliminazione (proiezione)",
    "live.pred": "pronostico", "live.kickTile": "calcio d'inizio",
    "foot.data": "Dati", "foot.range": "1872–2026",
  },
  en: {
    "nav.dashboard": "Dashboard", "nav.montecarlo": "Monte Carlo", "nav.partite": "Matches",
    "nav.bracket": "Bracket", "nav.live": "Live",
    "nav.on": "engine online", "nav.off": "engine offline",
    "boot.loading": "Loading…",
    "err.engine": "Engine unreachable. Start <code>uvicorn backend.api:app</code>.",
    "dash.kicker": "USA · Canada · Mexico — 48 teams",
    "dash.title": "THE<br>WORLD CUP <span>ORACLE</span>",
    "dash.lede": "Four ensembled models fuse 134 years of international matches into one calibrated forecast. Simulate the tournament, predict every match, track accuracy live.",
    "dash.ctaSim": "Simulate the tournament", "dash.ctaPredict": "Predict a match",
    "dash.tMatches": "matches analysed", "dash.tLogloss": "ensemble log-loss",
    "dash.tAcc": "outcome accuracy", "dash.tModels": "models in the blend",
    "dash.favs": "Title favourites", "dash.mc": "Monte Carlo →",
    "dash.favsProv": "provisional Elo estimate — simulation running…",
    "dash.favsNote": "title probability · {n} simulations", "dash.favsErr": "simulation unavailable",
    "dash.finalLabel": "Expected final", "dash.finalChamp": "predicted champion",
    "dash.liveTitle": "Live tracking", "dash.details": "Details →", "dash.liveLoading": "loading…",
    "dash.liveGames": "matches played", "dash.liveCorrect": "outcomes correct", "dash.liveLogloss": "live log-loss",
    "dash.liveState": "status", "dash.livePre": "pre-tournament", "dash.liveReady": "predictions ready",
    "dash.liveKickoff": "kick-off", "dash.kickDate": "Jun 11",
    "dash.marketTitle": "Model vs Market", "dash.marketLegend": "title prob · de-vigged bookmakers",
    "dash.valTitle": "Walk-forward validation", "dash.valSince": "matches since {d}",
    "mkt.team": "Team", "mkt.model": "Model", "mkt.market": "Market", "mkt.gap": "Edge",
    "mkt.foot": "Positive edge = the model assigns more probability than the market (potential value).",
    "metrics.model": "Model", "metrics.logloss": "Log-loss", "metrics.brier": "Brier", "metrics.acc": "Accuracy",
    "model.elo_poisson": "Elo baseline", "model.mlp_goals": "MLP net", "model.xgboost": "XGBoost",
    "model.dixon_coles": "Dixon-Coles", "model.ENSEMBLE": "Ensemble",
    "mc.kicker": "Simulation", "mc.title": "Monte Carlo",
    "mc.desc": "Thousands of tournaments from first whistle to final. Every match sampled from the ensemble's scoreline distribution, full 2026 bracket with best-third playoffs.",
    "mc.run": "Run simulation", "mc.rerun": "Re-run", "mc.running": "Playing the tournament…",
    "mc.inProgress": "{n} tournaments running", "mc.done": "{n} tournaments{dt}", "mc.errApi": "API error",
    "mc.placeholder": "Press <b>Run</b> to play the tournament thousands of times.",
    "mc.titleProb": "Title probability", "mc.legend": "champion · final · semifinal",
    "lb.final": "final {p}%", "lb.semi": "semi {p}%", "lb.groups": "groups {p}%",
    "podium.title": "Most likely podium", "podium.line": "champion {c}% · final {f}%",
    "partite.kicker": "Inference", "partite.title": "Head-to-head",
    "partite.desc": "Pit two teams against each other — even hypothetical bracket clashes (who wins a Spain–Brazil final?). The ensemble returns calibrated odds, expected goals, expected scorers and each model's vote. Below, the group calendar group by group.",
    "partite.home": "Home", "partite.away": "Away", "partite.neutral": "neutral venue",
    "partite.calc": "Compute probabilities", "partite.calcing": "Computing…", "partite.same": "same team",
    "partite.outcomeTitle": "Most likely outcome", "partite.draw": "Draw",
    "partite.win": "{t} win", "partite.outcomeP": "{p}% probability", "partite.xg": "expected goals",
    "partite.heatTitle": "Scoreline map", "partite.heatAway": "away goals →", "partite.heatHome": "↓ home goals",
    "partite.modelsTitle": "Per-model vote", "partite.calTitle": "Group calendar",
    "partite.calLegend": "pick a group · click a match to analyse", "partite.girone": "Group {g}",
    "scorers.title": "Expected scorers",
    "scorers.note": "estimate from historical goal frequency × expected goals · doesn't affect the odds",
    "scorers.since": "scorers since {y}", "scorers.pen": "{n} pen", "scorers.empty": "scorer data unavailable",
    "scorers.squad": "called-up squad",
    "scorers.min0": "min 0", "market.label": "Market", "market.vs": "vs model", "market.devig": "de-vigged bookmakers",
    "ctx.tag": "Editorial context", "ctx.note": "news summary via Groq · doesn't affect the odds",
    "ctx.loading": "loading context…",
    "mom.positivo": "positive", "mom.neutro": "neutral", "mom.negativo": "negative",
    "bracket.kicker": "Expected path", "bracket.title": "The bracket",
    "bracket.desc": "Groups resolved by each match's most likely result, knockout decided by the ensemble odds. A representative projection — not a certainty.",
    "bracket.building": "Building the bracket…", "bracket.groupsProj": "Groups (projection)",
    "bracket.koTitle": "Knockout stage",
    "round.R32": "Round of 32", "round.R16": "Round of 16", "round.QF": "Quarter-finals", "round.SF": "Semi-finals", "round.FINAL": "Final",
    "live.kicker": "Live tracking", "live.title": "Prediction vs reality",
    "live.desc": "Every real World Cup match is compared with the prediction made before kick-off. Accuracy, log-loss and draws update match after match; the model recalibrates each matchday.",
    "live.checking": "Checking results…", "live.bigKick": "Kick-off<br>June 11",
    "live.emptyP": "{n} pre-match predictions already locked in. Real accuracy will appear here, match after match.",
    "live.deposited": "Locked-in predictions", "live.tGames": "matches played", "live.tAcc": "outcomes correct",
    "live.tLogloss": "live log-loss", "live.tDraws": "draws pred/actual", "live.results": "Results",
    "live.scheduled": "Scheduled", "live.fav": "favourite {t} · {p}%", "live.prev": "pred {o} · {p}%",
    "live.groupsT": "Groups — prediction vs result", "live.koProj": "Knockout stage (projection)",
    "live.pred": "prediction", "live.kickTile": "kick-off",
    "foot.data": "Data", "foot.range": "1872–2026",
  },
};
function t(key, vars) {
  let s = (I18N[LANG] && I18N[LANG][key]) ?? I18N.it[key] ?? key;
  if (vars) for (const k in vars) s = s.replaceAll(`{${k}}`, vars[k]);
  return s;
}
function setLang(lang) {
  LANG = lang;
  localStorage.setItem("lang", lang);
  document.documentElement.lang = lang;
  render();
}

/* ---------- data layer (cached) ---------- */
const getJSON = (url) => fetch(url).then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); });
const postJSON = (url, body) =>
  fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) })
    .then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); });

async function loadCore() {
  if (state.names.length) return;
  const [tour, metrics] = await Promise.all([getJSON(`${API}/tournament`), getJSON(`${API}/metrics`)]);
  state.teams = tour.teams; state.groups = tour.groups;
  state.names = Object.keys(tour.teams); state.fixtures = tour.initial_matches;
  state.metrics = metrics;
}
const getBracket = async () => {
  state.bracket = await getJSON(`${API}/bracket`);
  return state.bracket;
};
const getScorers = async () => (state.scorers ??= await getJSON(`${API}/scorers`));
const getOddsChampion = async () => (state.oddsChamp ??= await getJSON(`${API}/odds/champion`));
const getLive = () => getJSON(`${API}/live`); // always fresh

/* ---------- router ---------- */
const ROUTES = ["", "montecarlo", "partite", "bracket", "live"];
function route() {
  const r = location.hash.replace(/^#\/?/, "");
  return ROUTES.includes(r) ? r : "";
}
function applyChrome(r) {
  const navKey = { "": "nav.dashboard", montecarlo: "nav.montecarlo", partite: "nav.partite",
                   bracket: "nav.bracket", live: "nav.live" };
  $$("#navLinks a").forEach((a) => {
    a.classList.toggle("active", a.dataset.route === r);
    a.textContent = t(navKey[a.dataset.route] || "nav.dashboard");
  });
  $$("#langPick button").forEach((b) => b.classList.toggle("on", b.dataset.l === LANG));
  const foot = $(".foot");
  if (foot) foot.children[0].innerHTML =
    `${t("foot.data")} <a href="https://github.com/martj42/international_results" target="_blank" rel="noopener">martj42/international_results</a> · ${t("foot.range")}`;
}
async function render() {
  const r = route();
  applyChrome(r);
  const view = $("#view");
  view.innerHTML = `<div class="boot-load">${t("boot.loading")}</div>`;
  try {
    await loadCore();
    markApi(true);
    await window.VIEWS[r](view);
    window.scrollTo({ top: 0 });
  } catch (e) {
    console.error(e);
    markApi(false);
    view.innerHTML = `<div class="err">${t("err.engine")}<br>${e}</div>`;
  }
}

function markApi(ok) {
  const el = $("#apiStatus");
  el.classList.toggle("on", ok); el.classList.toggle("off", !ok);
  $("#apiLabel").textContent = ok ? t("nav.on") : t("nav.off");
}

/* ---------- fx ---------- */
function countUp(el, target, dur = 1100, fmt = (v) => v) {
  const t0 = performance.now();
  const step = (t) => {
    const k = Math.min((t - t0) / dur, 1), e = 1 - Math.pow(1 - k, 3);
    el.textContent = fmt(target * e);
    if (k < 1) requestAnimationFrame(step); else el.textContent = fmt(target);
  };
  requestAnimationFrame(step);
}
const animateNum = (el, target, suffix = "") => countUp(el, target, 700, (v) => Math.round(v) + suffix);

function fillBars(root = document) {
  requestAnimationFrame(() => $$(".lb-fill,.fill,.seg,.mb-track span,.wb-fill", root).forEach((f) => {
    if (f.dataset.w != null) f.style.width = f.dataset.w + "%";
  }));
}
function revealAll(root = document) {
  const obs = new IntersectionObserver(
    (en) => en.forEach((e) => e.isIntersecting && (e.target.classList.add("in"), obs.unobserve(e.target))),
    { threshold: 0.1 });
  $$(".reveal:not(.in)", root).forEach((el) => obs.observe(el));
}
function tilt(el, max = 9) {
  el.addEventListener("pointermove", (e) => {
    const r = el.getBoundingClientRect();
    const x = (e.clientX - r.left) / r.width, y = (e.clientY - r.top) / r.height;
    el.style.transform = `perspective(700px) rotateY(${(x - .5) * max}deg) rotateX(${(.5 - y) * max}deg) translateY(-4px)`;
  });
  el.addEventListener("pointerleave", () => (el.style.transform = ""));
}
function confetti() {
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  const c = document.createElement("canvas");
  c.style.cssText = "position:fixed;inset:0;pointer-events:none;z-index:70";
  c.width = innerWidth; c.height = innerHeight; document.body.appendChild(c);
  const ctx = c.getContext("2d"), cols = ["#2fe08a", "#ffce4d", "#ff9d2b", "#edf6ef"];
  const P = Array.from({ length: 130 }, () => ({
    x: innerWidth / 2 + (Math.random() - .5) * 220, y: innerHeight * .4,
    vx: (Math.random() - .5) * 12, vy: Math.random() * -14 - 4, s: Math.random() * 6 + 3,
    c: cols[(Math.random() * cols.length) | 0], a: Math.random() * 6, va: (Math.random() - .5) * .4,
  }));
  let t = 0;
  (function loop() {
    ctx.clearRect(0, 0, c.width, c.height);
    P.forEach((p) => { p.vy += .4; p.x += p.vx; p.y += p.vy; p.a += p.va;
      ctx.save(); ctx.translate(p.x, p.y); ctx.rotate(p.a); ctx.fillStyle = p.c;
      ctx.fillRect(-p.s / 2, -p.s / 2, p.s, p.s * .6); ctx.restore(); });
    if (++t < 120) requestAnimationFrame(loop); else c.remove();
  })();
}

/* ---------- flags (flagcdn, by english name -> ISO) ---------- */
const FLAG = {
  Mexico: "mx", "South Africa": "za", "South Korea": "kr", "Czech Republic": "cz",
  Canada: "ca", Switzerland: "ch", Qatar: "qa", "Bosnia and Herzegovina": "ba",
  Brazil: "br", Morocco: "ma", Haiti: "ht", Scotland: "gb-sct", "United States": "us",
  Paraguay: "py", Australia: "au", Turkey: "tr", Germany: "de", Curacao: "cw",
  "Ivory Coast": "ci", Ecuador: "ec", Netherlands: "nl", Japan: "jp", Tunisia: "tn",
  Sweden: "se", Belgium: "be", Egypt: "eg", Iran: "ir", "New Zealand": "nz", Spain: "es",
  "Cape Verde": "cv", "Saudi Arabia": "sa", Uruguay: "uy", France: "fr", Senegal: "sn",
  Norway: "no", Iraq: "iq", Argentina: "ar", Algeria: "dz", Austria: "at", Jordan: "jo",
  Portugal: "pt", Colombia: "co", Uzbekistan: "uz", "DR Congo": "cd", England: "gb-eng",
  Croatia: "hr", Panama: "pa", Ghana: "gh",
};
function flag(itName) {
  const iso = FLAG[state.teams[itName]?.english_name];
  return iso
    ? `<img class="flag" src="https://flagcdn.com/w40/${iso}.png" srcset="https://flagcdn.com/w80/${iso}.png 2x" alt="" loading="lazy">`
    : `<span class="flag flag-x"></span>`;
}

/* shared helpers for views */
function teamConf(t) { return state.teams[t]?.confederation ?? ""; }
function teamElo(t) { return state.teams[t]?.elo ?? "—"; }
function orderedTeams() {
  return [...state.names].sort((a, b) => {
    const c = CONF_ORDER[teamConf(a)] - CONF_ORDER[teamConf(b)];
    return c || state.teams[b].elo - state.teams[a].elo;
  });
}

window.addEventListener("hashchange", render);
window.addEventListener("DOMContentLoaded", () => {
  document.documentElement.lang = LANG;
  $$("#langPick button").forEach((b) => b.onclick = () => setLang(b.dataset.l));
  render();
});
