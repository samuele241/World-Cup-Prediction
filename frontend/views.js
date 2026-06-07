/* ============ ORACOLO 2026 — page views (i18n) ============ */
window.VIEWS = {};
const loc = () => (LANG === "en" ? "en-US" : "it-IT");

/* ---------- shared ---------- */
function hydrateSim() {
  if (!state.sim) { try { state.sim = JSON.parse(sessionStorage.getItem("sim")); } catch {} }
  return state.sim;
}
async function runSimulation(runs) {
  const d = await postJSON(`${API}/simulate`, { runs, seed: Math.floor(Math.random() * 1e6) });
  state.sim = { odds: d.odds, runs: d.runs, ts: Date.now() };
  try { sessionStorage.setItem("sim", JSON.stringify(state.sim)); } catch {}
  return state.sim;
}
const rankOdds = (odds) => Object.entries(odds).sort((a, b) => b[1].champion - a[1].champion);

function leaderboardHTML(ranked, n = 16) {
  const maxC = ranked[0][1].champion || 1;
  return ranked.slice(0, n).map(([tm, o], i) => `
    <div class="lb-row">
      <span class="lb-rank">${String(i + 1).padStart(2, "0")}</span>
      <div class="lb-cell">
        <span class="lb-name">${flag(tm)} ${tm} <span class="conf">${teamConf(tm)}</span></span>
        <div class="lb-track"><div class="lb-fill" data-w="${(o.champion / maxC) * 100}"></div></div>
        <div class="lb-sub"><span>${t("lb.final", { p: pct(o.final) })}</span><span>${t("lb.semi", { p: pct(o.sf) })}</span><span>${t("lb.groups", { p: pct(o.group_top2) })}</span></div>
      </div>
      <span class="lb-pct">${(o.champion * 100).toFixed(1)}%</span>
    </div>`).join("");
}
const podiumHTML = (ranked) => `<h3>${t("podium.title")}</h3>` + ranked.slice(0, 3).map(([tm, o], i) => `
    <div class="pod-item p${i + 1}"><div class="pr">${i + 1}°</div><div class="pn">${tm}</div>
      <div class="pp">${t("podium.line", { c: (o.champion * 100).toFixed(1), f: pct(o.final) })}</div></div>`).join("");

/* ============ DASHBOARD ============ */
VIEWS[""] = async (view) => {
  const m = state.metrics, ens = m.validation.ENSEMBLE;
  const eloTop = orderedTeams().sort((a, b) => state.teams[b].elo - state.teams[a].elo).slice(0, 8);
  view.innerHTML = `
  <div class="page">
    <section class="dash-hero">
      <div>
        <p class="kicker reveal">${t("dash.kicker")}</p>
        <h1 class="reveal">${t("dash.title")}</h1>
        <p class="lede reveal">${t("dash.lede")}</p>
        <div class="dash-cta reveal">
          <a class="btn btn-primary" href="#/montecarlo">${t("dash.ctaSim")} <i>→</i></a>
          <a class="btn btn-ghost" href="#/partite">${t("dash.ctaPredict")}</a>
        </div>
      </div>
      <div class="hero-orb reveal">
        <div class="orb-scene">
          <svg class="trophy-svg" viewBox="0 0 120 150" aria-label="trophy">
            <defs><linearGradient id="gold" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0" stop-color="#fff0bd"/><stop offset=".35" stop-color="#ffce4d"/>
              <stop offset=".7" stop-color="#e6a52e"/><stop offset="1" stop-color="#a9741c"/></linearGradient></defs>
            <g fill="url(#gold)">
              <path d="M26 30 C4 30 6 70 36 70 L36 60 C20 58 20 40 30 40 Z"/>
              <path d="M94 30 C116 30 114 70 84 70 L84 60 C100 58 100 40 90 40 Z"/>
              <path d="M28 24 H92 V44 C92 76 76 92 60 92 C44 92 28 76 28 44 Z"/>
              <rect x="54" y="92" width="12" height="20"/>
              <path d="M38 112 H82 L86 126 H34 Z"/><rect x="28" y="126" width="64" height="11" rx="3"/>
            </g>
            <ellipse cx="47" cy="46" rx="6" ry="18" fill="rgba(255,255,255,.5)"/>
            <path d="M28 24 H92 V30 H28 Z" fill="rgba(255,255,255,.25)"/>
          </svg>
          <div class="orb-shadow"></div>
        </div>
      </div>
    </section>

    <section class="dash-tiles">
      <div class="tile reveal"><b id="t1" class="accent">0</b><span>${t("dash.tMatches")}</span></div>
      <div class="tile reveal"><b id="t2">0</b><span>${t("dash.tLogloss")}</span></div>
      <div class="tile reveal"><b id="t3">0</b><span>${t("dash.tAcc")}</span></div>
      <div class="tile reveal"><b>4</b><span>${t("dash.tModels")}</span></div>
    </section>

    <section class="dash-grid">
      <div class="card flood reveal">
        <div class="card-h"><h3>${t("dash.favs")}</h3><a href="#/montecarlo">${t("dash.mc")}</a></div>
        <div class="mini-board" id="favs">${eloTop.map((tm, i) => miniRow(tm, i, null)).join("")}</div>
        <p class="legend" id="favsNote" style="margin-top:14px">${t("dash.favsProv")}</p>
      </div>
      <div class="dash-col">
        <div class="card reveal final-card" id="finalCard">
          <span class="lab">${t("dash.finalLabel")}</span>
          <div class="vs2"><span>—</span><span class="legend">vs</span><span>—</span></div>
          <span class="lab">${t("dash.finalChamp")}</span><div class="champ">—</div>
        </div>
        <div class="card reveal" id="liveCard">
          <div class="card-h"><h3>${t("dash.liveTitle")}</h3><a href="#/live">${t("dash.details")}</a></div>
          <div class="dash-metrics" id="liveMini"><div class="dm-row">${t("dash.liveLoading")}</div></div>
        </div>
      </div>
    </section>

    <section class="card reveal" id="marketCard" hidden style="margin-top:var(--s3)">
      <div class="card-h"><h3>${t("dash.marketTitle")}</h3><span class="legend">${t("dash.marketLegend")}</span></div>
      <div id="marketCompare"></div>
    </section>

    <section class="card reveal" style="margin-top:var(--s3)">
      <div class="card-h"><h3>${t("dash.valTitle")}</h3><span class="legend">${t("dash.valSince", { d: m.val_start })}</span></div>
      <table class="metrics"><tbody>${metricsRows(m)}</tbody></table>
    </section>
  </div>`;

  revealAll(view);
  tilt($(".final-card", view), 6);
  countUp($("#t1"), m.n_rows, 1200, (v) => Math.round(v).toLocaleString(loc()));
  countUp($("#t2"), ens.log_loss, 1200, (v) => v.toFixed(3));
  countUp($("#t3"), ens.accuracy * 100, 1200, (v) => v.toFixed(1) + "%");
  fillBars(view);

  getBracket().then((b) => {
    const fin = b.knockout.find((x) => x.round === "FINAL");
    if (fin) $("#finalCard").querySelector(".vs2").innerHTML =
      `<span>${fin.home ?? "—"}</span><span class="legend">vs</span><span>${fin.away ?? "—"}</span>`;
    if (fin?.winner) $("#finalCard").querySelector(".champ").textContent = fin.winner;
  }).catch(() => {});

  getLive().then((lv) => {
    const s = lv.summary;
    $("#liveMini").innerHTML = s.played
      ? `<div class="dm-row">${t("dash.liveGames")} <b>${s.played}/${s.total_snapshot}</b></div>
         <div class="dm-row">${t("dash.liveCorrect")} <b>${s.correct} (${pct(s.accuracy)}%)</b></div>
         <div class="dm-row">${t("dash.liveLogloss")} <b>${s.log_loss.toFixed(3)}</b></div>`
      : `<div class="dm-row">${t("dash.liveState")} <b>${t("dash.livePre")}</b></div>
         <div class="dm-row">${t("dash.liveReady")} <b>${s.total_snapshot}</b></div>
         <div class="dm-row">${t("dash.liveKickoff")} <b>${t("dash.kickDate")}</b></div>`;
  }).catch(() => {});

  hydrateSim();
  const simProm = state.sim ? Promise.resolve(state.sim) : runSimulation(2000);
  simProm.then((sim) => {
    const ranked = rankOdds(sim.odds);
    const maxC = ranked[0][1].champion || 1;
    $("#favs").innerHTML = ranked.slice(0, 8).map(([tm, o], i) =>
      miniRow(tm, i, (o.champion / maxC) * 100, (o.champion * 100).toFixed(1) + "%")).join("");
    $("#favsNote").textContent = t("dash.favsNote", { n: sim.runs.toLocaleString(loc()) });
    fillBars($("#favs"));
    fillMarketCompare(sim);
  }).catch(() => { $("#favsNote").textContent = t("dash.favsErr"); });
};

function miniRow(tm, i, w, p) {
  return `<div class="mini-row"><span class="r">${i + 1}</span>
    <div class="lb-cell"><span class="n">${flag(tm)} ${tm} <span class="conf">${teamConf(tm)}</span></span>
      <div class="track"><div class="fill" ${w != null ? `data-w="${w}"` : ""}></div></div></div>
    <span class="p">${p ?? state.teams[tm].elo}</span></div>`;
}
function metricsRows(m) {
  const v = m.validation;
  const order = ["elo_poisson", "mlp_goals", "xgboost", "dixon_coles", "ENSEMBLE"];
  return `<tr><th>${t("metrics.model")}</th><th>${t("metrics.logloss")}</th><th>${t("metrics.brier")}</th><th>${t("metrics.acc")}</th></tr>` +
    order.filter((k) => v[k]).map((k) => `<tr class="${k === "ENSEMBLE" ? "best" : ""}">
      <td>${t("model." + k)}</td><td>${v[k].log_loss.toFixed(3)}</td><td>${v[k].brier.toFixed(3)}</td>
      <td>${(v[k].accuracy * 100).toFixed(1)}%</td></tr>`).join("");
}
async function fillMarketCompare(sim) {
  let od;
  try { od = await getOddsChampion(); } catch { return; }
  if (!od.available || !od.market) return;
  const model = {};
  Object.entries(sim.odds).forEach(([tm, o]) => (model[tm] = o.champion));
  const rows = Object.keys(od.market).filter((tm) => model[tm] != null)
    .map((tm) => ({ tm, mkt: od.market[tm], mod: model[tm] }))
    .sort((a, b) => b.mod - a.mod).slice(0, 12);
  if (!rows.length) return;
  $("#marketCompare").innerHTML = `<table class="metrics"><tbody>
    <tr><th>${t("mkt.team")}</th><th>${t("mkt.model")}</th><th>${t("mkt.market")}</th><th>${t("mkt.gap")}</th></tr>
    ${rows.map((r) => {
      const gap = Math.round((r.mod - r.mkt) * 100);
      const cls = gap > 0 ? "up" : gap < 0 ? "down" : "";
      return `<tr><td>${r.tm}</td><td>${(r.mod * 100).toFixed(1)}%</td>
        <td>${(r.mkt * 100).toFixed(1)}%</td><td class="gap ${cls}">${gap > 0 ? "+" : ""}${gap} pp</td></tr>`;
    }).join("")}</tbody></table>
    <p class="mk-foot">${t("mkt.foot")}</p>`;
  $("#marketCard").hidden = false;
}

/* ============ MONTE CARLO ============ */
VIEWS["montecarlo"] = async (view) => {
  view.innerHTML = `
  <div class="page">
    <div class="page-head"><p class="kicker">${t("mc.kicker")}</p><h1><span class="idx">01</span>${t("mc.title")}</h1>
      <p>${t("mc.desc")}</p></div>
    <div class="sim-bar">
      <div class="runs-pick" id="runsPick">
        <button data-r="2000" class="${state.simRuns === 2000 ? "on" : ""}">2 000</button>
        <button data-r="5000" class="${state.simRuns === 5000 ? "on" : ""}">5 000</button>
        <button data-r="10000" class="${state.simRuns === 10000 ? "on" : ""}">10 000</button>
      </div>
      <button class="btn btn-primary" id="runSim">${t("mc.run")} <i>⚡</i></button>
      <span class="sim-note" id="simNote"></span>
    </div>
    <div class="sim-results" id="simResults" hidden>
      <div class="card"><div class="card-h"><h3>${t("mc.titleProb")}</h3><span class="legend">${t("mc.legend")}</span></div>
        <div class="leaderboard" id="leaderboard"></div></div>
      <div class="card podium" id="podium"></div>
    </div>
    <div class="placeholder" id="simPlaceholder">${t("mc.placeholder")}</div>
  </div>`;

  $$("#runsPick button").forEach((b) => b.onclick = () => {
    $$("#runsPick button").forEach((x) => x.classList.remove("on"));
    b.classList.add("on"); state.simRuns = +b.dataset.r;
  });
  $("#runSim").onclick = async () => {
    const btn = $("#runSim"); btn.disabled = true; btn.innerHTML = t("mc.running");
    $("#simNote").textContent = t("mc.inProgress", { n: state.simRuns.toLocaleString(loc()) });
    const t0 = performance.now();
    try {
      const sim = await runSimulation(state.simRuns);
      paintSim(sim, ((performance.now() - t0) / 1000).toFixed(1)); confetti();
    } catch { $("#simNote").textContent = t("mc.errApi"); }
    btn.disabled = false; btn.innerHTML = `${t("mc.rerun")} <i>⚡</i>`;
  };
  if (hydrateSim()) paintSim(state.sim, null);
};
function paintSim(sim, dt) {
  $("#simPlaceholder").hidden = true; $("#simResults").hidden = false;
  $("#simNote").textContent = t("mc.done", { n: sim.runs.toLocaleString(loc()), dt: dt ? ` · ${dt}s` : "" });
  const ranked = rankOdds(sim.odds);
  $("#leaderboard").innerHTML = leaderboardHTML(ranked, 16);
  $("#podium").innerHTML = podiumHTML(ranked);
  fillBars($("#simResults"));
}

/* ============ PARTITE ============ */
VIEWS["partite"] = async (view) => {
  getScorers().catch(() => {});
  const opts = orderedTeams().map((tm) => `<option value="${tm}">${tm}</option>`).join("");
  view.innerHTML = `
  <div class="page">
    <div class="page-head"><p class="kicker">${t("partite.kicker")}</p><h1><span class="idx">02</span>${t("partite.title")}</h1>
      <p>${t("partite.desc")}</p></div>
    <div class="card predict-wrap">
      <div class="vs">
        <div class="team-pick"><label>${t("partite.home")}</label><select id="teamHome">${opts}</select><div class="team-elo" id="eloHome"></div></div>
        <div class="vs-mid"><button id="swap" title="swap">⇄</button>
          <label class="neutral-toggle"><input type="checkbox" id="neutral" checked> ${t("partite.neutral")}</label></div>
        <div class="team-pick"><label>${t("partite.away")}</label><select id="teamAway">${opts}</select><div class="team-elo" id="eloAway"></div></div>
      </div>
      <button class="btn btn-primary btn-block" id="runPredict" style="margin-top:var(--s3)">${t("partite.calc")}</button>
      <div class="predict-out" id="predictOut" hidden>
        <div class="odds-row">
          <div class="odds-cell home"><span class="lab" id="labHome">${t("partite.home")}</span><b id="oHome">0%</b></div>
          <div class="odds-cell draw"><span class="lab">${t("partite.draw")}</span><b id="oDraw">0%</b></div>
          <div class="odds-cell away"><span class="lab" id="labAway">${t("partite.away")}</span><b id="oAway">0%</b></div>
        </div>
        <div class="odds-bar"><span class="seg s-home" id="barHome"></span><span class="seg s-draw" id="barDraw"></span><span class="seg s-away" id="barAway"></span></div>
        <div class="market-row" id="marketRow"></div>
        <div class="predict-grid">
          <div class="card-mini"><h4>${t("partite.outcomeTitle")}</h4><div class="outcome-line"><b id="topOutcome">—</b><span id="topOutcomeP"></span></div><div class="xg">${t("partite.xg")} <span id="xg">0.0 – 0.0</span></div></div>
          <div class="card-mini"><h4>${t("partite.heatTitle")}</h4><div class="heatmap" id="heatmap"></div><div class="heat-axis"><span>${t("partite.heatAway")}</span><span>${t("partite.heatHome")}</span></div></div>
          <div class="card-mini"><h4>${t("partite.modelsTitle")}</h4><div class="model-bars" id="modelBars"></div></div>
        </div>
        <div class="scorers-panel" id="scorersPanel"></div>
        <div class="context-panel" id="contextPanel"></div>
      </div>
    </div>
    <div class="fixtures">
      <div class="fix-head"><h3>${t("partite.calTitle")}</h3><span class="legend">${t("partite.calLegend")}</span></div>
      <div class="girone-tabs" id="gironeTabs"></div>
      <div class="fix-grid" id="fixGrid"></div>
    </div>
  </div>`;

  const syncElo = () => {
    const h = $("#teamHome").value, a = $("#teamAway").value;
    $("#eloHome").innerHTML = `Elo <b>${teamElo(h)}</b> · ${teamConf(h)}`;
    $("#eloAway").innerHTML = `Elo <b>${teamElo(a)}</b> · ${teamConf(a)}`;
  };
  $("#teamHome").value = "Spagna"; $("#teamAway").value = "Argentina"; syncElo();
  $("#teamHome").onchange = syncElo; $("#teamAway").onchange = syncElo;
  $("#swap").onclick = () => { const h = $("#teamHome").value; $("#teamHome").value = $("#teamAway").value; $("#teamAway").value = h; syncElo(); };
  $("#runPredict").onclick = () => doPredict($("#teamHome").value, $("#teamAway").value, $("#neutral").checked);

  const gironi = [...new Set(state.fixtures.map((f) => f.group))].sort();
  $("#gironeTabs").innerHTML = gironi.map((g, i) =>
    `<button data-g="${g}" class="${i === 0 ? "on" : ""}">${t("partite.girone", { g })}</button>`).join("");
  const showGirone = (g) => {
    $("#fixGrid").innerHTML = state.fixtures.filter((f) => f.group === g).map((f) => `
      <div class="fix" data-h="${f.home}" data-a="${f.away}">
        <div class="tt"><span>${f.home}</span><span class="gg">vs</span><span>${f.away}</span></div>
        <span class="fix-go">›</span></div>`).join("");
    $$("#fixGrid .fix").forEach((el) => el.onclick = () => {
      $("#teamHome").value = el.dataset.h; $("#teamAway").value = el.dataset.a; $("#neutral").checked = true;
      syncElo(); doPredict(el.dataset.h, el.dataset.a, true);
      $(".predict-wrap").scrollIntoView({ behavior: "smooth", block: "start" });
    });
  };
  $$("#gironeTabs button").forEach((b) => b.onclick = () => {
    $$("#gironeTabs button").forEach((x) => x.classList.remove("on"));
    b.classList.add("on"); showGirone(b.dataset.g);
  });
  showGirone(gironi[0]);
};
async function doPredict(home, away, neutral) {
  if (home === away) return;
  const btn = $("#runPredict"); if (btn) { btn.disabled = true; btn.textContent = t("partite.calcing"); }
  try {
    const d = await postJSON(`${API}/predict`, { home, away, neutral });
    $("#predictOut").hidden = false;
    $("#labHome").textContent = home; $("#labAway").textContent = away;
    animateNum($("#oHome"), pct(d.prob_home), "%"); animateNum($("#oDraw"), pct(d.prob_draw), "%"); animateNum($("#oAway"), pct(d.prob_away), "%");
    $("#barHome").dataset.w = d.prob_home * 100; $("#barDraw").dataset.w = d.prob_draw * 100; $("#barAway").dataset.w = d.prob_away * 100;
    fillBars($("#predictOut"));
    const probs = [d.prob_home, d.prob_draw, d.prob_away];
    const idx = probs.indexOf(Math.max(...probs));
    $("#topOutcome").textContent = idx === 0 ? t("partite.win", { t: home }) : idx === 1 ? t("partite.draw") : t("partite.win", { t: away });
    $("#topOutcomeP").textContent = t("partite.outcomeP", { p: pct(probs[idx]) });
    $("#xg").textContent = `${d.expected_home.toFixed(2)} – ${d.expected_away.toFixed(2)}`;
    renderHeatmap(d.score_matrix); renderModelBars(d.per_model);
    renderScorers(home, away, d.expected_home, d.expected_away);
    loadMarket(home, away, d);
    loadContext(home, away);
  } catch (e) { console.error(e); }
  if (btn) { btn.disabled = false; btn.textContent = t("partite.calc"); }
}
function renderHeatmap(mat) {
  const max = Math.max(...mat.flat()), hm = $("#heatmap"); hm.innerHTML = "";
  mat.forEach((row, i) => row.forEach((p, j) => {
    const cell = document.createElement("i"), val = p / max;
    cell.style.background = i === j ? "var(--flood)" : i > j ? "var(--grass)" : "var(--card-red)";
    cell.style.opacity = (0.08 + val * 0.92).toFixed(2);
    cell.title = `${i}–${j}: ${(p * 100).toFixed(1)}%`; hm.appendChild(cell);
  }));
}
function renderModelBars(pm) {
  $("#modelBars").innerHTML = Object.entries(pm).map(([k, v]) => `
    <div class="mb"><div class="mb-name"><span>${t("model." + k)}</span><b>${pct(v[0])}/${pct(v[1])}/${pct(v[2])}</b></div>
      <div class="mb-track"><span class="h" style="width:${v[0] * 100}%"></span><span class="d" style="width:${v[1] * 100}%"></span><span class="a" style="width:${v[2] * 100}%"></span></div></div>`).join("");
}

async function loadMarket(home, away, d) {
  const el = $("#marketRow"); if (!el) return; el.innerHTML = "";
  let m;
  try { m = await getJSON(`${API}/odds/match?home=${encodeURIComponent(home)}&away=${encodeURIComponent(away)}`); }
  catch { return; }
  if (!m.available) return;
  const cell = (lab, mkt, mod) => {
    const dg = Math.round((mod - mkt) * 100), sign = dg > 0 ? `+${dg}` : `${dg}`;
    const cls = dg > 1 ? "up" : dg < -1 ? "down" : "flat";
    return `<span class="mk-cell"><b>${lab} ${pct(mkt)}%</b><i class="${cls}">${sign} ${t("market.vs")}</i></span>`;
  };
  el.innerHTML = `<span class="mk-lab">${t("market.label")}</span>
    ${cell("1", m.home, d.prob_home)}${cell("X", m.draw, d.prob_draw)}${cell("2", m.away, d.prob_away)}
    <span class="mk-note">${t("market.devig")}</span>`;
}

const MIN_BUCKETS = ["0-15", "16-30", "31-45", "46-60", "61-75", "76-90", "90+"];
function scorerTeamHTML(itName, xg) {
  const en = state.teams[itName]?.english_name;
  const s = state.scorers?.[en];
  if (!s || !s.top_scorers.length)
    return `<div class="sc-team"><h4>${itName}</h4><p class="sc-empty">${t("scorers.empty")}</p></div>`;
  const total = s.total_goals || 1;
  const rows = s.top_scorers.slice(0, 4).map((p) => {
    const exp = ((p.goals / total) * xg).toFixed(2);
    return `<div class="sc-row"><span class="sc-name">${p.name}${p.pens ? ` <span class="sc-pen">${t("scorers.pen", { n: p.pens })}</span>` : ""}</span>
      <span class="sc-x">${exp} <small>xG</small></span></div>`;
  }).join("");
  const mn = MIN_BUCKETS.map((b, i) => {
    const f = s.by_minute[b] || 0, hue = `hsl(${150 - i * 14} 70% 50%)`;
    return f > 0 ? `<span style="flex:${f};background:${hue}" title="${b}': ${Math.round(f * 100)}%"></span>` : "";
  }).join("");
  const tag = s.squad ? ` · ${t("scorers.squad")}` : "";
  return `<div class="sc-team"><h4>${itName} <small>· ${t("scorers.since", { y: s.since })}${tag}</small></h4>${rows}
    <div class="sc-minute">${mn}</div>
    <div class="sc-axis"><span>${t("scorers.min0")}</span><span>90+</span></div></div>`;
}
function renderScorers(home, away, xgH, xgA) {
  const el = $("#scorersPanel"); if (!el) return;
  el.innerHTML = `<div class="sc-head"><h4>${t("scorers.title")}</h4><span class="sc-note">${t("scorers.note")}</span></div>
    <div class="sc-grid">${scorerTeamHTML(home, xgH)}${scorerTeamHTML(away, xgA)}</div>`;
}

const MOM = { positivo: "pos", neutro: "neu", negativo: "neg" };
async function loadContext(home, away) {
  const el = $("#contextPanel"); if (!el) return;
  el.innerHTML = `<div class="ctx-card"><div class="ctx-load">${t("ctx.loading")}</div></div>`;
  let d;
  try { d = await getJSON(`${API}/context?home=${encodeURIComponent(home)}&away=${encodeURIComponent(away)}&lang=${LANG}`); }
  catch { el.innerHTML = ""; return; }
  if (!d.available) {
    el.innerHTML = `<div class="ctx-card ctx-off"><span class="ctx-tag">${t("ctx.tag")}</span><p>${d.reason || ""}</p></div>`;
    return;
  }
  const team = (name, side) => `<div class="ctx-team">
    <div class="ctx-team-h"><b>${name}</b><span class="mom ${MOM[d[side].momentum]}">${t("mom." + d[side].momentum)}</span></div>
    <p>${d[side].note}</p></div>`;
  el.innerHTML = `<div class="ctx-card">
    <div class="ctx-h"><span class="ctx-tag">${t("ctx.tag")}</span><span class="ctx-note">${t("ctx.note")}</span></div>
    <p class="ctx-preview">${d.preview}</p>
    <div class="ctx-teams">${team(home, "home")}${team(away, "away")}</div>
    <p class="ctx-story">${d.storyline}</p></div>`;
}

/* ============ BRACKET ============ */
VIEWS["bracket"] = async (view) => {
  view.innerHTML = `<div class="page"><div class="page-head"><p class="kicker">${t("bracket.kicker")}</p>
    <h1><span class="idx">03</span>${t("bracket.title")}</h1>
    <p>${t("bracket.desc")}</p></div>
    <div id="brk"><div class="boot-load">${t("bracket.building")}</div></div></div>`;
  const b = await getBracket() || {};
  const groups = b.groups || {};
  const thirds = b.thirds || [];
  const knockout = b.knockout || [];

  const groupsHTML = Object.keys(groups).sort().map((g) => {
    const rows = (groups[g] || []).map((r, i) => `<div class="gr ${i < 2 ? "adv" : ""}">
      <span class="rk">${i + 1}</span><span>${r.team}</span><span class="gd">${r.gd > 0 ? "+" : ""}${r.gd}</span><span class="pt">${r.pts}</span></div>`).join("");
    return `<div class="gtbl"><h4>${g}</h4>${rows}</div>`;
  }).join("");
  const rounds = ["R32", "R16", "QF", "SF", "FINAL"];
  const colHTML = rounds.map((code) => {
    const ms = knockout.filter((m) => m.round === code);
    return `<div class="bcol"><h4>${t("round." + code)}</h4>${ms.map(bmatch).join("")}</div>`;
  }).join("");

  const thirdsHTML = `
    <div class="thirds-card card">
      <div class="card-h">
        <h3>${LANG === "en" ? "3rd Placed Standings" : "Classifica 3° Classificate"}</h3>
        <span class="legend">${LANG === "en" ? "top 8 qualify" : "le prime 8 si qualificano"}</span>
      </div>
      <table class="metrics thirds-tbl">
        <thead>
          <tr>
            <th>Pos</th>
            <th>${LANG === "en" ? "Grp" : "Gir"}</th>
            <th style="text-align:left">${LANG === "en" ? "Team" : "Squadra"}</th>
            <th>Pt</th>
            <th>DR</th>
            <th>GF</th>
          </tr>
        </thead>
        <tbody>
          ${thirds.map((t, idx) => `
            <tr class="${t.qualified ? 'qualified-row' : 'eliminated-row'}">
              <td>${String(idx + 1).padStart(2, "0")}</td>
              <td style="font-family:var(--mono);text-align:center">${t.group}</td>
              <td class="team-cell" style="text-align:left">${flag(t.team)} ${t.team}</td>
              <td><b>${t.pts}</b></td>
              <td>${t.gd > 0 ? '+' + t.gd : t.gd}</td>
              <td>${t.gf}</td>
            </tr>
          `).join("")}
        </tbody>
      </table>
    </div>`;

  $("#brk").innerHTML = `
    <h3 class="sub-h">${t("bracket.groupsProj")}</h3>
    <div class="groups-layout">
      <div class="groups-tables">${groupsHTML}</div>
      ${thirdsHTML}
    </div>
    <h3 class="sub-h">${t("bracket.koTitle")}</h3>
    <div class="bracket-scroll"><div class="bracket">${colHTML}</div></div>`;
};
function bmatch(m) {
  const isDraw = m.home_score != null && m.home_score === m.away_score;
  const shootoutStr = (isDraw && m.shootout_score && m.shootout_winner)
    ? `<div class="dcr-label">(${m.shootout_score[0]}-${m.shootout_score[1]} d.c.r. ${m.shootout_winner})</div>`
    : "";

  const row = (team, isHome, win, p) => {
    const scoreVal = isHome ? m.home_score : m.away_score;
    const hasScore = scoreVal != null;
    return `
      <div class="brow ${win ? "win" : ""}">
        <span class="nm">${team ? flag(team) + " " : ""}${team ?? "—"}</span>
        <span class="sc-val">${hasScore ? scoreVal : ""}</span>
        <span class="od">${p != null ? pct(p) + "%" : ""}</span>
      </div>`;
  };

  return `
    <div class="bmatch">
      ${row(m.home, true, m.winner === m.home, m.prob_home)}
      ${row(m.away, false, m.winner === m.away, m.prob_away)}
      ${shootoutStr}
    </div>`;
}

/* ============ LIVE ============ */
VIEWS["live"] = async (view) => {
  view.innerHTML = `<div class="page"><div class="page-head"><p class="kicker">${t("live.kicker")}</p>
    <h1><span class="idx">04</span>${t("live.title")}</h1>
    <p>${t("live.desc")}</p></div>
    <div id="liveBody"><div class="boot-load">${t("live.checking")}</div></div></div>`;
  const [lv, br] = await Promise.all([getLive(), getBracket().catch(() => null)]);
  const s = lv.summary, dash = "—";

  const band = `<div class="live-tiles">
    <div class="tile"><b class="accent">${t("dash.kickDate")}</b><span>${t("live.kickTile")}</span></div>
    <div class="tile"><b>${s.played}<span style="font-size:.5em">/${s.total_snapshot}</span></b><span>${t("live.tGames")}</span></div>
    <div class="tile"><b>${s.accuracy != null ? pct(s.accuracy) + "%" : dash}</b><span>${t("live.tAcc")}</span></div>
    <div class="tile"><b>${s.log_loss != null ? s.log_loss.toFixed(3) : dash}</b><span>${t("live.tLogloss")}</span></div>
  </div>`;

  const entries = [
    ...lv.scored.map((e) => ({ ...e, played: true, P: e.probs })),
    ...lv.upcoming.map((e) => ({ ...e, played: false, P: [e.prob_home, e.prob_draw, e.prob_away] })),
  ].sort((a, b) => a.id - b.id);
  const byGroup = {};
  entries.forEach((e) => (byGroup[e.group] = byGroup[e.group] || []).push(e));
  const gironi = Object.keys(byGroup).sort();

  const koCols = br ? ["R32", "R16", "QF", "SF", "FINAL"].map((code) => {
    const ms = br.knockout.filter((m) => m.round === code);
    return `<div class="bcol"><h4>${t("round." + code)}</h4>${ms.map(bmatch).join("")}</div>`;
  }).join("") : "";

  $("#liveBody").innerHTML = `${band}
    ${!s.played ? `<div class="card flood live-empty" style="margin:var(--s3) 0"><div class="big">${t("live.bigKick")}</div>
      <p>${t("live.emptyP", { n: s.total_snapshot })}</p></div>` : ""}
    <h3 class="sub-h">${t("live.groupsT")}</h3>
    <div class="girone-tabs" id="liveTabs"></div>
    <div id="liveGroup"></div>
    ${koCols ? `<h3 class="sub-h">${t("live.koProj")}</h3><div class="bracket-scroll"><div class="bracket">${koCols}</div></div>` : ""}`;

  $("#liveTabs").innerHTML = gironi.map((g, i) =>
    `<button data-g="${g}" class="${i === 0 ? "on" : ""}">${t("partite.girone", { g })}</button>`).join("");
  const showG = (g) => { $("#liveGroup").innerHTML = byGroup[g].map(liveRow).join(""); };
  $$("#liveTabs button").forEach((b) => b.onclick = () => {
    $$("#liveTabs button").forEach((x) => x.classList.remove("on"));
    b.classList.add("on"); showG(b.dataset.g);
  });
  showG(gironi[0]);
};
function liveRow(e) {
  const idx = e.P.indexOf(Math.max(...e.P));
  const fav = idx === 0 ? e.home : idx === 2 ? e.away : null;
  const favLabel = fav ?? t("partite.draw");
  const res = e.played ? `${e.actual[0]}–${e.actual[1]}` : "vs";
  const cls = e.played ? (e.correct ? "ok" : "no") : "pending";
  const badge = e.played ? (e.correct ? "✓" : "✗") : "·";
  return `<div class="lmatch ${cls}">
    <div class="lm-row">
      <span class="lm-team">${flag(e.home)}<span>${e.home}</span></span>
      <span class="lm-score ${e.played ? "done" : ""}">${res}</span>
      <span class="lm-team r"><span>${e.away}</span>${flag(e.away)}</span>
    </div>
    <div class="lm-foot">
      <span class="lm-pred"><i>${t("live.pred")}</i> ${fav ? flag(fav) : ""}<b>${favLabel}</b> <em>${pct(e.P[idx])}%</em></span>
      <span class="lm-bar"><span style="width:${e.P[idx] * 100}%"></span></span>
      <span class="badge">${badge}</span>
    </div>
  </div>`;
}
