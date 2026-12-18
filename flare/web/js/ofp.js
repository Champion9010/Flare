// Flare — the SimBrief OFP drawer on the map. Classic script: shares globals with the other files in js/.
// "SimBrief OFP" at the top of the map's right-hand column slides the full plan in from the side: the OFP text,
// times, weights and fuel, the nav log (with where you are along it), winds, the ICAO flight plan, weather and NOTAMs.
const OFP = { id: null, data: null, open: false, tab: localStorage.getItem("flare-ofp-tab") || "ofp", timer: null, loading: null };
const OFP_TABS = [["ofp", "OFP"], ["times", "Times"], ["weights", "Weights"], ["log", "Flight Log"], ["winds", "Winds"],
  ["fpl", "ICAO FPL"], ["wx", "Weather"], ["notams", "NOTAMs"]];

function ofpHm(s) { if (s === null || s === undefined || isNaN(s)) return "—"; const m = Math.round(s / 60);
  return `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`; }
function ofpFl(ft) { return ft === null || ft === undefined ? "—" : ft >= 10000 ? "FL" + String(Math.round(ft / 100)).padStart(3, "0") : Math.round(ft).toLocaleString(); }
function ofpWind(dir, spd) { return spd === null || spd === undefined ? "—" : `${String(Math.round(dir || 0) % 360).padStart(3, "0")}/${Math.round(spd)}`; }
function ofpW(v) { return fmtW(v, (OFP.data && OFP.data.units) || "kg"); }

// the plan follows the flight Flare has: look again whenever it changes (renderApp calls this)
async function ofpSync() {
  const f = (typeof appInfo !== "undefined" && appInfo && appInfo.flight) || null, id = f && f.id ? String(f.id) : null;
  if (id === OFP.id) return;
  OFP.id = id; OFP.data = null;
  if (id) {
    const p = OFP.loading = fetch("/api/simbrief/ofp").then((r) => r.json()).catch(() => ({}));
    const r = await p;
    if (OFP.loading !== p || OFP.id !== id) return;          // a newer plan arrived meanwhile
    OFP.data = r.ofp || null;
  }
  const btn = $("ofp-btn");
  btn.style.display = OFP.data ? "" : "none";
  $("ofp-btn-id").textContent = OFP.data ? (OFP.data.flight || OFP.data.callsign || `${OFP.data.origin}–${OFP.data.destination}`) : "";
  if (!OFP.data) ofpShow(false); else if (OFP.open) ofpRender();
  $("sr-ofp").classList.toggle("off", !OFP.data);
  $("sr-ofp").title = OFP.data ? t("Your SimBrief OFP: the full plan, times, weights, nav log, winds, weather and NOTAMs")
    : t("No SimBrief OFP yet: pick a SimBrief plan for your flight to see it here");
}

function ofpShow(on) {
  OFP.open = !!on && !!OFP.data;
  const d = $("ofp-drawer");
  d.classList.toggle("open", OFP.open); d.setAttribute("aria-hidden", OFP.open ? "false" : "true");
  $("ofp-btn").classList.toggle("on", OFP.open);
  $("sr-ofp").classList.toggle("on", OFP.open);
  clearInterval(OFP.timer);
  if (OFP.open) { ofpRender(); OFP.timer = setInterval(() => { if (OFP.tab === "log") ofpBody(); }, 10000); }
}

function ofpRender() {
  const o = OFP.data, s = o.summary || {}, d = $("ofp-drawer");
  const cell = (v, k) => `<div><b>${v}</b><span>${t(k)}</span></div>`;
  d.innerHTML = `<div class="ofp-head"><div class="grow"><h3>📄 ${esc(o.flight || o.callsign)} · ${esc(o.origin)} → ${esc(o.destination)}</h3>
      <div class="sub">${esc([o.origin_name, o.destination_name].filter(Boolean).join(" → "))}${o.aircraft ? " · " + esc(o.aircraft) : ""}${o.registration ? " · " + esc(o.registration) : ""}${o.alternate ? " · " + t("Alternate") + " " + esc(o.alternate) : ""}</div></div>
      ${o.pdf ? `<button class="btn" id="ofp-pdf" title="${esc(t("Open the OFP as a PDF from SimBrief"))}">PDF</button>` : ""}
      <button class="btn" id="ofp-x" title="${esc(t("Close"))}">✕</button></div>
    <div class="ofp-tabs">${OFP_TABS.map(([k, l]) => `<button data-ofp-tab="${k}" class="${OFP.tab === k ? "on" : ""}">${t(l)}</button>`).join("")}</div>
    <div class="ofp-sum">${cell(ofpW(s.zfw), "ZFW")}${cell(ofpW(s.payload), "Payload")}${cell(ofpW(s.fuel), "Fuel")}${cell(ofpW(s.tow), "TOW")}
      ${cell(ofpHm(s.ete), "Flight Time")}${cell(s.cruise_alt ? Math.round(s.cruise_alt).toLocaleString() + " ft" : "—", "Cruise Alt")}
      ${cell(esc(s.cost_index || "—"), "Cost Index")}${cell(s.distance ? Math.round(s.distance).toLocaleString() + " NM" : "—", "Distance")}</div>
    ${o.route ? `<div class="ofp-route" id="ofp-route" title="${esc(t("Click to copy the route"))}">${esc(o.route)}</div>` : ""}
    <div class="ofp-body" id="ofp-body"></div>`;
  $("ofp-x").onclick = () => ofpShow(false);
  if ($("ofp-pdf")) $("ofp-pdf").onclick = () => openUrl(o.pdf);
  if ($("ofp-route")) $("ofp-route").onclick = (e) => ofpCopy(o.route, e.currentTarget);
  d.querySelectorAll("[data-ofp-tab]").forEach((b) => b.onclick = () => {
    OFP.tab = b.dataset.ofpTab; localStorage.setItem("flare-ofp-tab", OFP.tab);
    d.querySelectorAll("[data-ofp-tab]").forEach((x) => x.classList.toggle("on", x === b));
    ofpBody(true);
  });
  ofpBody(true);
}

async function ofpCopy(text, el) {
  try { await navigator.clipboard.writeText(text); } catch (e) { return; }
  if (!el) return;
  const was = el.dataset.was || el.textContent; el.dataset.was = was; el.textContent = t("Copied ✓");
  setTimeout(() => { el.textContent = was; delete el.dataset.was; }, 1200);
}

// where you are along the nav log: the fix you're nearest to, and whether you've passed it
function ofpProgress(rows) {
  const s = typeof MAP !== "undefined" ? MAP.lastSample : null;
  if (!s || s.lat === undefined || s.on_ground) return -1;
  const cos = Math.cos(s.lat * Math.PI / 180), d2 = (r) => (r.lat - s.lat) ** 2 + ((r.lon - s.lon) * cos) ** 2;
  let best = -1, bd = Infinity;
  rows.forEach((r, i) => { if (r.lat === null || r.lon === null) return; const d = d2(r); if (d < bd) { bd = d; best = i; } });
  if (best < 0 || bd > 4) return -1;                         // more than ~120 NM off the route: don't guess
  const a = rows[best], b = rows[best + 1];                  // passed the nearest fix if we're closer to the one after it than it is
  if (b && b.lat !== null && d2(b) < (b.lat - a.lat) ** 2 + ((b.lon - a.lon) * cos) ** 2) return best + 1;
  return best;
}

function ofpBody(reset) {
  const o = OFP.data, box = $("ofp-body");
  if (!o || !box) return;
  const top = reset ? 0 : box.scrollTop;
  box.innerHTML = OFP_PAGES[OFP.tab] ? OFP_PAGES[OFP.tab](o) : "";
  box.scrollTop = top;
  box.querySelectorAll("[data-copy]").forEach((b) => b.onclick = () => ofpCopy(b.dataset.copy === "fpl" ? o.icao_fpl : "", b));
  const f = box.querySelector("#ofp-nf");
  if (f) f.oninput = () => { const q = f.value.trim().toUpperCase();
    box.querySelectorAll(".ofp-notam").forEach((n) => n.style.display = !q || n.textContent.toUpperCase().includes(q) ? "" : "none"); };
}

const OFP_PAGES = {
  ofp: (o) => o.text ? `<pre class="ofp-pre">${esc(o.text)}</pre>` : `<div class="ofp-empty">${t("SimBrief didn't send the OFP text for this plan.")}</div>`,
  times(o) {
    const x = o.times || {}, diff = (a, b) => a && b ? Math.round((b - a) / 60) : null;
    const row = (k, a, b) => { const m = diff(a, b);
      return `<tr><td>${t(k)}</td><td class="r">${utcTime(a)}</td><td class="r">${utcTime(b)}</td>
        <td class="r ${m === null ? "" : m > 15 ? "ofp-bad" : "ofp-ok"}">${m === null ? "—" : (m > 0 ? "+" : "") + m + " min"}</td></tr>`; };
    return `<table><tr><th></th><th class="r">${t("Scheduled")}</th><th class="r">${t("Estimated")}</th><th class="r">${t("Difference")}</th></tr>
      ${row("Out (off blocks)", x.sched_out, x.est_out)}${row("Off (take-off)", x.sched_off, x.est_off)}${row("On (landing)", x.sched_on, x.est_on)}${row("In (on blocks)", x.sched_in, x.est_in)}</table>
      <table><tr><th></th><th class="r">${t("Scheduled")}</th><th class="r">${t("Estimated")}</th></tr>
      <tr><td>${t("Block time")}</td><td class="r">${ofpHm(x.sched_block)}</td><td class="r">${ofpHm(x.est_block)}</td></tr>
      <tr><td>${t("Flight time")}</td><td class="r">${ofpHm(x.sched_time_enroute)}</td><td class="r">${ofpHm(x.est_time_enroute)}</td></tr>
      <tr><td>${t("Taxi out")}</td><td class="r"></td><td class="r">${ofpHm(x.taxi_out)}</td></tr>
      <tr><td>${t("Taxi in")}</td><td class="r"></td><td class="r">${ofpHm(x.taxi_in)}</td></tr></table>
      <div class="map-sub">${t("All times UTC.")}</div>`;
  },
  weights(o) {
    const w = o.weights || {}, f = o.fuel || {};
    const lim = (k, est, max) => { const m = est !== null && max !== null && max !== undefined ? max - est : null;
      return `<tr><td>${t(k)}</td><td class="r">${ofpW(est)}</td><td class="r">${ofpW(max)}</td>
        <td class="r ${m === null ? "" : m < 0 ? "ofp-bad" : "ofp-ok"}">${m === null ? "—" : fmtW(m, o.units, true)}</td></tr>`; };
    const kv = (rows) => rows.filter((r) => r[1] !== null && r[1] !== undefined).map(([k, v]) => `<tr><td>${t(k)}</td><td class="r">${v}</td></tr>`).join("");
    return `<div class="ofp-h">${t("Load")}</div><table>${kv([["Passengers", w.pax_count !== null ? Math.round(w.pax_count) : null],
        ["Bags", w.bag_count !== null ? Math.round(w.bag_count) : null], ["Cargo", w.cargo !== null ? ofpW(w.cargo) : null],
        ["Payload", w.payload !== null ? ofpW(w.payload) : null], ["Empty weight (OEW)", w.oew !== null ? ofpW(w.oew) : null]])}</table>
      <div class="ofp-h">${t("Weights")}</div>
      <table><tr><th></th><th class="r">${t("Planned")}</th><th class="r">${t("Max")}</th><th class="r">${t("Margin")}</th></tr>
        ${lim("Zero fuel", w.est_zfw, w.max_zfw)}${lim("Take-off", w.est_tow, w.max_tow)}${lim("Landing", w.est_ldw, w.max_ldw)}
        ${w.est_ramp !== null ? `<tr><td>${t("Ramp")}</td><td class="r">${ofpW(w.est_ramp)}</td><td></td><td></td></tr>` : ""}</table>
      <div class="ofp-h">${t("Fuel")}</div><table>${kv([["Taxi", f.taxi], ["Trip", f.enroute_burn], ["Contingency", f.contingency],
        ["Alternate", f.alternate_burn], ["Final reserve", f.reserve], ["ETOPS", f.etops || null], ["Extra", f.extra],
        ["Minimum take-off", f.min_takeoff], ["Planned take-off", f.plan_takeoff], ["Block (ramp)", f.plan_ramp],
        ["At landing", f.plan_landing]].map(([k, v]) => [k, v === null || v === undefined ? null : ofpW(v)]))}</table>`;
  },
  log(o) {
    const rows = o.navlog || [];
    if (!rows.length) return `<div class="ofp-empty">${t("No nav log in this plan.")}</div>`;
    const at = ofpProgress(rows), off = (o.times || {}).est_off;
    return `<table><tr><th>${t("Fix")}</th><th>${t("Via")}</th><th class="r">${t("Alt")}</th><th class="r">${t("Dist")}</th>
        <th class="r">${t("Time")}</th><th class="r">${off ? t("ETA") : ""}</th><th class="r">${t("Fuel rem")}</th><th class="r">${t("Wind")}</th><th class="r">GS</th></tr>
      ${rows.map((r, i) => `<tr class="${at < 0 ? "" : i < at ? "passed" : i === at ? "next" : ""}">
        <td class="fix"><b>${esc(r.ident)}</b>${r.name && r.name !== r.ident ? `<small>${esc(r.name)}</small>` : ""}</td><td>${esc(r.via)}</td>
        <td class="r">${ofpFl(r.alt)}</td><td class="r">${r.dist === null ? "—" : Math.round(r.dist)}</td>
        <td class="r">${ofpHm(r.time_total)}</td><td class="r">${off && r.time_total !== null ? utcTime(off + r.time_total) : ""}</td>
        <td class="r">${r.fuel_rem === null ? "—" : ofpW(r.fuel_rem)}</td><td class="r">${ofpWind(r.wind_dir, r.wind_spd)}</td>
        <td class="r">${r.gs === null ? "—" : Math.round(r.gs)}</td></tr>`).join("")}</table>
      ${at >= 0 ? `<div class="map-sub">${t("Fixes you've passed are dimmed; the next one is highlighted.")}</div>` : ""}`;
  },
  winds(o) {
    const rows = o.winds || [];
    if (!rows.length) return `<div class="ofp-empty">${t("No winds in this plan.")}</div>`;
    const lv = rows.find((r) => r.levels && r.levels.length);
    const alts = lv ? lv.levels.map((l) => l.alt) : [];
    return `<table><tr><th>${t("Fix")}</th><th class="r">${t("Planned")}</th><th class="r">${t("Wind")}</th><th class="r">OAT</th><th class="r">ISA</th>
        ${alts.map((a) => `<th class="r">${ofpFl(a)}</th>`).join("")}</tr>
      ${rows.map((r) => `<tr><td><b>${esc(r.ident)}</b></td><td class="r">${ofpFl(r.alt)}</td><td class="r">${ofpWind(r.dir, r.spd)}</td>
        <td class="r">${r.oat === null ? "—" : Math.round(r.oat) + "°"}</td><td class="r">${r.isa === null ? "—" : (r.isa > 0 ? "+" : "") + Math.round(r.isa)}</td>
        ${alts.map((a) => { const l = (r.levels || []).find((x) => x.alt === a); return `<td class="r">${l ? ofpWind(l.dir, l.spd) : "—"}</td>`; }).join("")}</tr>`).join("")}</table>`;
  },
  fpl: (o) => o.icao_fpl ? `<div class="row" style="margin-top:10px"><button class="btn" data-copy="fpl">${t("Copy")}</button></div>
      <pre class="ofp-pre wrap">${esc(o.icao_fpl)}</pre>` : `<div class="ofp-empty">${t("No ICAO flight plan in this plan.")}</div>`,
  wx(o) {
    const list = o.weather || [];
    if (!list.length) return `<div class="ofp-empty">${t("No weather in this plan.")}</div>`;
    const role = { origin: "Departure", destination: "Arrival", alternate: "Alternate" };
    return list.map((w) => `<div class="ofp-wx"><b>${esc(w.icao)}</b> <span class="map-sub">${t(role[w.role] || "")}${w.name ? " · " + esc(w.name) : ""}</span>
      ${w.metar ? `<div class="ofp-h">METAR</div><pre class="ofp-pre wrap">${esc(w.metar)}</pre>` : ""}
      ${w.taf ? `<div class="ofp-h">TAF</div><pre class="ofp-pre wrap">${esc(w.taf)}</pre>` : ""}</div>`).join("")
      + `<div class="map-sub">${t("Weather as it was when the plan was made in SimBrief.")}</div>`;
  },
  notams(o) {
    const list = o.notams || [];
    if (!list.length) return `<div class="ofp-empty">${t("No NOTAMs in this plan.")}</div>`;
    let last = null;
    return `<input type="text" id="ofp-nf" class="wiz-input" style="width:100%;margin-top:10px" placeholder="${esc(t("Filter NOTAMs, e.g. RWY 27L or ILS"))}">`
      + list.map((n) => { const h = n.icao !== last ? `<div class="ofp-h">${esc(n.icao)}</div>` : ""; last = n.icao;
        return `${h}<div class="ofp-notam">${n.id ? `<b>${esc(n.id)}</b>` : ""}<pre class="ofp-pre wrap" style="margin:2px 0">${esc(n.text)}</pre></div>`; }).join("");
  },
};

$("ofp-btn").onclick = () => ofpShow(!OFP.open);
$("sr-ofp").onclick = () => {
  if (OFP.data) { ofpShow(!OFP.open); return; }
  const n = document.createElement("div");                  // no plan: say how to get one
  n.className = "notice-toast";
  n.innerHTML = `<b>📄 ${esc(t("No SimBrief OFP yet"))}</b><div class="sub">${esc(t("Pick a SimBrief plan for your flight (on the flight card or in the EFB) to see its OFP here."))}</div>`;
  n.onclick = () => n.remove(); $("btoast").appendChild(n); setTimeout(() => n.remove(), 8000);
};
document.addEventListener("keydown", (e) => { if (e.key === "Escape" && OFP.open) ofpShow(false); });
