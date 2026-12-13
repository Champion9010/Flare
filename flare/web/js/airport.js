// Flare — the airport panel: click an airport's ICAO on the map (or your plan's departure or arrival, or an
// add-on scenery mark) for its weather, your history and Flare's busiest pilots there, who's controlling it on
// VATSIM and IVAO, and the traffic flying in and out. Classic script: shares globals with the other files in js/.
const APT = { icao: null, tab: "stats", data: null, timer: null, clock: null, seq: 0 };
const APT_CAT_COLORS = { VFR: "#22c55e", MVFR: "#3b82f6", IFR: "#ef4444", LIFR: "#d946ef" };
const APT_GROUPS = [["enroute", "Centre"], ["approach", "Approach"], ["tower", "Tower and ground"], ["atis", "ATIS"]];
const APT_REFRESH_MS = 30000;

function aptCard() {
  let el = $("apt-card");
  if (!el) {
    el = document.createElement("div");
    el.id = "apt-card"; el.className = "apt-card";
    $("map-view").appendChild(el);
    if (typeof L !== "undefined") { L.DomEvent.disableClickPropagation(el); L.DomEvent.disableScrollPropagation(el); }
    el.addEventListener("click", aptClick);
  }
  return el;
}

async function openAirport(icao) {
  icao = String(icao || "").toUpperCase().replace(/[^A-Z0-9]/g, "").slice(0, 4);
  if (!icao) return;
  const fresh = icao !== APT.icao;
  APT.icao = icao;
  if (fresh) { APT.data = null; APT.tab = "stats"; }
  const el = aptCard();
  el.style.display = "flex";
  document.body.classList.add("apt-open");
  if (!APT.data) renderAirport();
  clearTimeout(APT.timer);
  const seq = ++APT.seq;
  try {
    const d = await fetch(`/api/airport/${encodeURIComponent(icao)}/details`).then((r) => r.json());
    if (seq !== APT.seq || APT.icao !== icao) return;          // another airport was opened meanwhile
    APT.data = d;
  } catch (e) {
    if (seq !== APT.seq) return;
    if (!APT.data) APT.data = { icao, error: t("Couldn't load this airport") };
  }
  renderAirport();
  APT.timer = setTimeout(() => { if (APT.icao === icao) openAirport(icao); }, APT_REFRESH_MS);
}

function closeAirport() {
  clearTimeout(APT.timer); clearInterval(APT.clock);
  APT.icao = null; APT.data = null; APT.seq++;
  const el = $("apt-card");
  if (el) el.style.display = "none";
  document.body.classList.remove("apt-open");
}

// ---- header: codes, name and the weather in one line
function aptWxLine(m) {
  if (!m) return "";
  if (!m.raw) return `<div class="ac-wx"><span class="sub">${t("No METAR")}</span></div>`;
  const parts = [];
  if (m.qnh_hpa !== null && m.qnh_hpa !== undefined)
    parts.push(m.qnh_unit === "inHg" ? `${m.qnh_inhg.toFixed(2)} inHg` : `${m.qnh_hpa} hPa`);
  if (m.temp !== null && m.temp !== undefined) parts.push(`${m.temp}°C`);
  const w = m.wind;
  if (w) parts.push(w.spd === 0 ? t("Calm") : `${w.dir === null ? "VRB" : String(w.dir).padStart(3, "0") + "°"} ${w.spd}${w.gust ? "G" + w.gust : ""} kt`);
  const cat = (m.category || "").toUpperCase();
  return `<div class="ac-wx" title="${esc(m.raw)}">${parts.map(esc).join(`<span class="dot">•</span>`)}
    ${cat ? `<span class="ac-cat" style="--c:${APT_CAT_COLORS[cat] || "#71717a"}">${esc(cat)}</span>` : ""}</div>`;
}

function renderAirport() {
  const el = aptCard(), d = APT.data, icao = APT.icao;
  const tabs = [["stats", "Statistics"], ["atc", "Online ATC"], ["traffic", "Live traffic"]];
  const nAtc = d ? aptAtcCount(d) : 0, nTr = d && d.traffic ? d.traffic.arrivals.length + d.traffic.departures.length : 0;
  const badge = (k) => k === "atc" && nAtc ? ` <b class="ac-n">${nAtc}</b>` : k === "traffic" && nTr ? ` <b class="ac-n">${nTr}</b>` : "";
  el.innerHTML = `<div class="ac-head">
      <button class="hbtn ac-x" data-act="close" title="${esc(t("Close"))}">✕</button>
      <div class="ac-codes">${esc(icao)}${d && d.iata ? `<span class="ac-iata">/${esc(d.iata)}</span>` : ""}</div>
      <div class="ac-name">${d ? esc(d.name || "") : `<span class="sub">${t("Loading…")}</span>`}</div>
      ${d ? d.metar ? aptWxLine(d.metar) : d.metar_error ? `<div class="ac-wx"><span class="sub">${esc(t(d.metar_error))}</span></div>` : "" : ""}
    </div>
    <div class="ac-tabs">${tabs.map(([k, label]) => `<button class="tab${APT.tab === k ? " sel" : ""}" data-tab="${k}">${t(label)}${badge(k)}</button>`).join("")}</div>
    <div class="ac-body">${!d ? `<div class="empty">${t("Loading…")}</div>` : d.error ? `<div class="empty">${esc(t(d.error))}</div>`
      : APT.tab === "atc" ? aptAtcHtml(d) : APT.tab === "traffic" ? aptTrafficHtml(d) : aptStatsHtml(d)}</div>`;
  clearInterval(APT.clock);
  if (d && !d.error && APT.tab === "stats") APT.clock = setInterval(aptTick, 10000);
}

function aptClick(e) {
  const tab = e.target.closest("[data-tab]");
  if (tab) { APT.tab = tab.dataset.tab; renderAirport(); return; }
  if (e.target.closest("[data-act=close]")) { closeAirport(); return; }
  const link = e.target.closest("[data-url]");            // a web address in an ATIS
  if (link) { e.preventDefault(); if (typeof openUrl === "function") openUrl(link.dataset.url); else window.open(link.dataset.url); return; }
  const row = e.target.closest("tr[data-cs]");
  if (row && typeof APTS !== "undefined") {             // a pilot flying in or out: show them on the map
    const p = (APTS.pilots || []).find((x) => x.callsign === row.dataset.cs && x.net === row.dataset.net);
    if (p && MAP.map) { MAP.map.panTo([p.lat, p.lon]); if (typeof showPilot === "function") showPilot(p); }
  }
}

// ---- Statistics: local time and country, you here, Flare's pilots here
function aptOffset(tz, at = new Date()) {
  try {
    const parts = new Intl.DateTimeFormat("en-US", { timeZone: tz, timeZoneName: "longOffset" }).formatToParts(at);
    const v = (parts.find((p) => p.type === "timeZoneName") || {}).value || "";
    return v === "GMT" ? "UTC+00:00" : v.replace("GMT", "UTC").replace("-", "−");
  } catch (e) { return ""; }
}
function aptLocalTime(tz) {
  try { return new Intl.DateTimeFormat(LANG, { timeZone: tz, hour: "2-digit", minute: "2-digit", hour12: false }).format(new Date()); }
  catch (e) { return null; }
}
function aptTick() {
  const d = APT.data, el = $("ac-clock");
  if (!d || !el) return;
  const now = new Date();
  el.textContent = d.tz ? aptLocalTime(d.tz) || "—" : String(now.getUTCHours()).padStart(2, "0") + ":" + String(now.getUTCMinutes()).padStart(2, "0");
}
function aptCountry(cc) {
  if (!cc) return "—";
  try { return `${new Intl.DisplayNames([LANG], { type: "region" }).of(cc)} (${cc})`; } catch (e) { return cc; }
}

function aptStatsHtml(d) {
  const you = d.you || { flights: 0, rank: { progress: 0 } }, r = you.rank || {};
  const time = d.tz ? aptLocalTime(d.tz) : null;
  const fl = d.flare || {}, top = fl.top || [], me = appInfo && appInfo.flare_id;
  const num = (v) => v === null || v === undefined ? "—" : Number(v).toLocaleString();
  const rankName = (n) => n ? t(n) : t("Not flown here yet");
  const flightsWord = (n) => `${Number(n).toLocaleString()} ${t(n === 1 ? "flight" : "flights")}`;
  const topRows = top.map((p) => `<div class="ac-top${p.rank === 1 ? " first" : ""}${String(p.fid) === String(me) ? " me" : ""}">
      <span class="ac-rk">${p.rank}</span><b style="${p.color ? `color:${esc(p.color)}` : ""}">${esc(p.name || t("Flare pilot"))}</b>
      ${p.premium ? `<span class="ac-prem" title="Flare Premium">★</span>` : ""}<span class="ac-fl">${flightsWord(p.flights)}</span></div>`).join("");
  return `<div class="ac-pair">
      <div><small>${t("Local time")}</small><div class="ac-clock" id="ac-clock">${esc(time || "—")}</div>
        <div class="sub">${d.tz ? esc(aptOffset(d.tz)) : t("Time zone unknown")}</div></div>
      <div><small>${t("Country")}</small><div class="ac-country">${esc(aptCountry(d.country))}</div>
        ${d.lat !== null && d.lat !== undefined ? `<div class="sub">${Math.abs(d.lat).toFixed(2)}°${d.lat >= 0 ? "N" : "S"} ${Math.abs(d.lon).toFixed(2)}°${d.lon >= 0 ? "E" : "W"}</div>` : ""}</div>
    </div>
    <div class="ac-sec"><h3>${t("Your rank here")}</h3>
      <div class="ac-rank">
        <div><b>${esc(rankName(r.name))}</b><small>${flightsWord(you.flights)}</small></div>
        <div class="ac-prog"><i style="width:${Math.round((r.progress || 0) * 100)}%"></i></div>
        <div class="r">${r.next ? `<b>${esc(t(r.next.name))}</b><small>${flightsWord(r.next.at)}</small>` : `<b>${t("Top rank")}</b><small>&nbsp;</small>`}</div>
      </div>
      ${you.last ? `<div class="sub ac-last">${t("Last here")} ${esc(new Date(you.last).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" }))}</div>` : ""}
    </div>
    <div class="ac-sec"><h3>${t("Top Flare pilots this month")}</h3>
      ${fl.error ? `<div class="sub">${esc(t(fl.error))}</div>` : topRows || `<div class="sub">${t("No Flare flights here this month yet.")}</div>`}
    </div>
    <div class="ac-sec"><h3>${t("Airport statistics")}</h3>
      <div class="ac-nums">
        <div><b>${num(you.flights)}</b><small>${t("Your flights")}</small></div>
        <div><b>${fl.error ? "—" : num(fl.week)}</b><small>${t("Flare flights this week")}</small></div>
        <div><b>${fl.error ? "—" : num(fl.today)}</b><small>${t("Flare flights today")}</small></div>
      </div>
    </div>`;
}

// ---- Online ATC: centre and approach covering the airport, its tower/ground/delivery, its ATIS; per network
function aptAtcCount(d) {
  return Object.values(d.atc || {}).reduce((s, g) => s + APT_GROUPS.reduce((n, [k]) => n + ((g || {})[k] || []).length, 0), 0);
}
function aptAtcHtml(d) {
  const nets = Object.entries(d.atc || {}).filter(([, g]) => g && APT_GROUPS.some(([k]) => (g[k] || []).length));
  const errs = Object.entries(d.errors || {}).map(([, e]) => `<div class="sub ac-err">${esc(t(e))}</div>`).join("");
  if (!nets.length) return `${errs}<div class="empty">${t("No ATC online here on VATSIM or IVAO.")}</div>`;
  return errs + nets.map(([net, g]) => `<div class="ac-sec"><h3><span class="ndot" style="background:${netColor(net)}"></span> ${esc(NET_NAMES[net] || net)}</h3>
    <table class="ac-tbl">${APT_GROUPS.map(([k, label]) => {
      const list = g[k] || [];
      return `<tr class="grp"><th colspan="3">${t(label)} <span class="sub">(${list.length})</span></th></tr>` + list.map((a) => `
        <tr><td class="cs">${esc(a.callsign)}</td><td>${esc(a.facility || t(FACILITY[a.kind] || a.kind))}${a.controller ? `<div class="sub">${esc(a.controller)}${a.rating ? ` · ${esc(a.rating)}` : ""}</div>` : ""}</td>
          <td class="fq">${esc(a.freq || "—")}${a.kind === "ATIS" && a.code ? `<div class="sub">${t("Info")} ${esc(a.code)}</div>` : ""}</td></tr>
        ${a.kind === "ATIS" && (a.info || []).length ? `<tr class="atis"><td colspan="3">${a.info.map(linkify).join("<br>")}</td></tr>` : ""}`).join("");
    }).join("")}</table></div>`).join("");
}

// ---- Live traffic: arrivals and departures on every network
function aptStatus(r) {
  switch (r.status) {
    case "landed": return t("Landed");
    case "dep": return t("On the ground");
    case "local": return t("Local flight");
    case "prefile": return t("Prefiled");
    default: return r.nm !== null && r.nm !== undefined ? `${Number(r.nm).toLocaleString()} nm` : t("En route");
  }
}
function aptTrafficTable(title, rows, otherLabel) {
  const live = new Set(((typeof APTS !== "undefined" && APTS.pilots) || []).map((p) => p.net + ":" + p.callsign));
  const body = rows.map((r) => `<tr${live.has(r.net + ":" + r.cs) ? ` class="go" data-cs="${esc(r.cs)}" data-net="${esc(r.net)}"` : ""}>
      <td class="cs">${esc(r.cs || "—")}${r.ac ? `<div class="sub">${esc(r.ac)}</div>` : ""}</td>
      <td class="who">${esc(r.name || (r.net === "flare" ? t("Flare pilot") : String(r.cid || "")))}</td>
      <td><span class="ac-net"><span class="ndot" style="background:${netColor(r.net)}"></span>${esc(NET_NAMES[r.net] || r.net)}</span>${r.flare ? `<div class="ac-fx" title="${esc(t("Also on Flare"))}">+ Flare</div>` : ""}</td>
      <td>${esc(r.other || "—")}</td><td class="st">${esc(aptStatus(r))}</td></tr>`).join("");
  return `<div class="ac-sec"><h3>${t(title)} <span class="sub">(${rows.length})</span></h3>
    ${rows.length ? `<table class="ac-tbl ac-traffic"><tr><th>${t("Callsign")}</th><th>${t("Pilot")}</th><th>${t("Network")}</th><th>${t(otherLabel)}</th><th></th></tr>${body}</table>`
      : `<div class="sub">${t("None right now.")}</div>`}</div>`;
}
function aptTrafficHtml(d) {
  const tr = d.traffic || { arrivals: [], departures: [] };
  return aptTrafficTable("Arrivals", tr.arrivals, "From") + aptTrafficTable("Departures", tr.departures, "To");
}
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && APT.icao && !(typeof OFP !== "undefined" && OFP.open) && !FC.menuOpen) closeAirport();
});
