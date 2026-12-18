// Flare — EFB, runway/procedure choice, saves, notes, leaderboard. Classic script: shares globals with the other files in js/.
// ------------------------------------------------------------------ EFB
const CAT_COLORS = { VFR: "#16a34a", MVFR: "#2563eb", IFR: "#dc2626", LIFR: "#a21caf" };
function utcTime(unix) { return unix ? new Date(unix * 1000).toISOString().slice(11, 16) + "Z" : "—"; }
function num0(v, u = "") { return v === null || v === undefined || v === "" ? "—" : Math.round(v).toLocaleString() + (u ? " " + u : ""); }
const NETWORKS = { vatsim: "VATSIM", ivao: "IVAO", pilotedge: "PilotEdge" };
const PREFILE_PAGES = { vatsim: "https://my.vatsim.net/pilots/flightplan", ivao: "https://fpl.ivao.aero/flight-plans/create" };
function planText(f) {
  return [["Callsign", f.callsign], ["Aircraft", f.aircraft], ["Registration", f.registration], ["Departure", f.origin], ["Destination", f.destination],
    ["Alternate", f.alternate], ["Cruise", f.cruise_alt ? "FL" + String(Math.round(f.cruise_alt / 100)).padStart(3, "0") : ""], ["Route", f.route]]
    .filter((x) => x[1]).map(([k, v]) => `${k}: ${v}`).join("\n");
}
async function prefile(f, net, msgEl) {
  if ((f.prefile || {})[net]) { openUrl(f.prefile[net]); msgEl.textContent = t("Opening the prefile page with your plan filled in…"); return; }
  try { await navigator.clipboard.writeText(planText(f)); } catch (e) { /* clipboard blocked */ }
  if (PREFILE_PAGES[net]) openUrl(PREFILE_PAGES[net]);
  msgEl.textContent = t("Your flight details are copied — paste them into the prefile form that just opened.");
}
// ---- runways and procedures: departure runway + SID, arrival runway + STAR, when the plan doesn't have them
const RWYS = {};                                   // icao -> {runways, wind}, fetched once per airport
const SIDES = {
  dep: { apt: "origin", rwy: "origin_rwy", kind: "sid", label: "SID", rlabel: "Departure runway", eg: "MAXI1F" },
  arr: { apt: "destination", rwy: "destination_rwy", kind: "star", label: "STAR", rlabel: "Arrival runway", eg: "NISA8R" },
};
function procOf(f, kind) { const p = ((f && f.procedures) || []).find((x) => x.kind === kind); return p ? p.name : ""; }
function sidOf(f) { return procOf(f, "sid"); }
function procGuess(f, side) {             // a SID is usually the route's first word, a STAR its last
  const w = ((f && f.route) || "").trim().split(/\s+/).filter(Boolean), x = side === "dep" ? w[0] : w[w.length - 1];
  return /^[A-Z]{2,6}\d[A-Z]?$/.test(x || "") ? x : "";
}
function sideMissing(f, side) { const c = SIDES[side]; return !!(f && f[c.apt] && (!f[c.rwy] || !procOf(f, c.kind))); }
const ARR_EXTRA = { via: ["VIA", "BIG"], trans: ["TRANS", "ALESO"] };   // approach transition; the STAR's transition
// the arrival airport's STARs, their transitions and the approaches' VIAs, from the sim's AIRAC (or X-Plane's CIFP)
const PROCS = {};                                  // icao -> {source, stars, approaches, at}
function airacFor(icao) { const d = PROCS[icao]; return d && d.source && (d.stars.length || d.approaches.length) ? d : null; }
function rwyMatch(list, rwy) { return !rwy || !list.length || list.includes(rwy) || list.includes(rwy.slice(0, 2) + "B") || list.includes(rwy.slice(0, 2)); }
function arrLists(apt, dr) {   // the options for STAR, TRANS and VIA, for the runway and STAR picked so far
  const d = airacFor(apt);
  if (!d) return null;
  const rwy = dr.rwy || "", star = d.stars.find((x) => x.name === (dr.proc || "").toUpperCase());
  const apps = d.approaches.filter((a) => !rwy || a.runway === rwy);
  return { star: d.stars.filter((x) => rwyMatch(x.runways, rwy)).map((x) => x.name),
    trans: star ? star.trans : [], via: [...new Set(apps.flatMap((a) => a.vias))].sort() };
}
// a dropdown of the navdata's names; one you chose that isn't in it (typed earlier, another runway) stays listed
function selOpts(list, cur) {
  const xs = cur && !(list || []).includes(cur) ? [cur, ...(list || [])] : list || [];
  return `<option value="">${(list || []).length ? t("Choose…") : "—"}</option>` + xs.map((x) => `<option value="${esc(x)}" ${x === cur ? "selected" : ""}>${esc(x)}</option>`).join("");
}
function arrExtra(px, dr, key, lists) {
  const [label, eg] = ARR_EXTRA[key];
  if (lists) return `<label>${t(label)}<select class="wiz-input pe-sel" id="${px}-arr-${key}">${selOpts(lists[key], dr[key] || "")}</select></label>`;
  return `<label>${t(label)}<input class="wiz-input" id="${px}-arr-${key}" maxlength="7" style="width:90px" value="${esc(dr[key] || "")}" placeholder="${t("e.g.")} ${eg}" autocomplete="off"></label>`;
}
function procRow(f, px, side) {
  const c = SIDES[side], apt = f[c.apt], info = RWYS[apt], s = MAP.lastSample;
  const dr = (FC.procDraft && FC.procDraft.px === px && FC.procDraft[side]) || { rwy: f[c.rwy] || "", proc: procOf(f, c.kind), via: f.destination_via || "", trans: f.destination_trans || "" };
  // into wind: the end whose heading is closest to the wind, when you're on the ground at this airport
  let best = null;
  if (info && s && s.on_ground && s.wind_kt >= 3 && info.runways.some((r) => Math.hypot(r.lat - s.lat, r.lon - s.lon) < 0.08)) {
    best = info.runways.reduce((a, r) => { const d = Math.abs(((r.heading - s.wind_dir_deg + 540) % 360) - 180);
      return !a || d < a.d ? { id: r.ident, d } : a; }, null);
  }
  // the runways in use from the airport's online ATIS: marked, and chosen for you until you pick one
  const atis = typeof atisFor === "function" ? atisFor(side) : null, inUse = atis && atis.icao === apt ? atis.runways || [] : [];
  if (!dr.rwy && info && inUse.length) { const pick = inUse.find((x) => info.runways.some((r) => r.ident === x)); if (pick) dr.rwy = pick; }
  const opts = info ? info.runways.map((r) => `<option value="${esc(r.ident)}" ${r.ident === dr.rwy ? "selected" : ""}>${esc(r.ident)} · ${r.length_ft.toLocaleString()} ft${inUse.includes(r.ident) ? " · ATIS " + esc(atis.letter || "") : ""}${best && best.id === r.ident ? " · " + t("into wind") : ""}</option>`).join("")
    : (dr.rwy ? `<option selected>${esc(dr.rwy)}</option>` : "");
  const guess = procGuess(f, side), lists = side === "arr" ? arrLists(apt, dr) : null;
  return `<div class="pe-row" data-side="${side}"><b class="pe-apt">${esc(apt)}</b>
    <label>${t(c.rlabel)}<select class="wiz-input" id="${px}-${side}-rwy"><option value="">${info ? (info.runways.length ? t("Choose…") : t("No runways found")) : t("Loading…")}</option>${opts}</select></label>
    ${side === "arr" ? arrExtra(px, dr, "via", lists) : ""}
    <label>${t(c.label)}${lists ? `<select class="wiz-input pe-sel" id="${px}-${side}-proc">${selOpts(lists.star, dr.proc || "")}</select>`
      : `<input class="wiz-input" id="${px}-${side}-proc" maxlength="8" list="${px}-${side}-l" value="${esc(dr.proc)}" placeholder="${guess || t("e.g.") + " " + c.eg}" autocomplete="off">
      <datalist id="${px}-${side}-l">${guess ? `<option value="${esc(guess)}">` : ""}</datalist>`}</label>
    ${side === "arr" ? arrExtra(px, dr, "trans", lists) : ""}
    ${inUse.length ? `<div class="pe-atis">📻 ${esc(apt)} ${atisLine(side)}</div>` : ""}</div>`;
}
function procRows(f, side) {   // planned runway and procedure for one side (and VIA, TRANS on arrival)
  const c = SIDES[side], proc = procOf(f, c.kind), guess = proc ? "" : procGuess(f, side), dash = `<span class="sub">—</span>`;
  const rows = [["Runway", f[c.rwy] ? esc(f[c.rwy]) : dash]];
  if (side === "arr") rows.push(["VIA", f.destination_via ? esc(f.destination_via) : dash]);
  rows.push([c.label, proc ? esc(proc) : guess ? `${esc(guess)} <span class="sub">(${t("from route")})</span>` : dash]);
  if (side === "arr") rows.push(["TRANS", f.destination_trans ? esc(f.destination_trans) : dash]);
  const atis = typeof atisFor === "function" ? atisFor(side) : null;
  if (atis && atis.icao === f[c.apt]) rows.push(["ATIS", `${esc(atis.letter || "—")}${(atis.runways || []).length ? ` · ${esc(atis.runways.join(", "))}` : ""}${atis.approach ? ` · ${esc(atis.approach)}` : ""}`]);
  return `<div><div class="efb-sub">${t(side === "dep" ? "Departure" : "Arrival")} · ${esc(f[c.apt] || "")}</div>
    <div class="efb-kv">${rows.map(([k, v]) => `<span>${t(k)}</span><b>${v}</b>`).join("")}</div></div>`;
}
function procCard(f) {        // the EFB's Departure & arrival box
  return `<div class="efb-card"><h3>${t("Departure & arrival")}</h3><div class="efb-procs">${procRows(f, "dep")}${procRows(f, "arr")}</div>
    <div class="sub" style="margin-top:10px;font-size:12px">${t("Change these under Set up your flight below.")}</div></div>`;
}
function procEditor(f, px, sides) {
  return `<div class="dep-ed" data-px="${px}">${sides.map((sd) => procRow(f, px, sd)).join("")}
    <div class="pe-act"><button class="btn primary" id="${px}-pe-go">${t("Set")}</button>${px === "fc" ? `<button class="btn" id="fc-pe-later">${t("Later")}</button>` : ""}</div>
    <div class="msg" id="${px}-pe-msg" style="flex-basis:100%;margin:0">${procHint(f, sides)}</div></div>`;
}
function procHint(f, sides) {
  const d = sides.includes("arr") ? airacFor(f.destination) : null;
  if (d) return t("STAR, TRANS and VIA from {0}.")
    .replace("{0}", d.source === "Navigraph" ? `Navigraph${d.cycle ? " (AIRAC " + esc(d.cycle) + ")" : ""}` : d.source === "MSFS" ? "MSFS" : "X-Plane");
  const why = sides.includes("arr") && (PROCS[f.destination] || {}).why;
  return t("SIDs and STARs aren't in Flare's data: type them from your chart or ATC clearance.") + (why ? ` (${t("Navdata")}: ${esc(why)})` : "");
}
function wireProcEditor(f, px, sides, after) {
  for (const sd of sides) {
    const apt = f[SIDES[sd].apt];
    if (apt && !RWYS[apt] && !RWYS["_" + apt]) {
      RWYS["_" + apt] = true;
      fetch(`/api/airport/${encodeURIComponent(apt)}/runways`).then((r) => r.json()).then((d) => { RWYS[apt] = d; after(); }).catch(() => {});
    }
  }
  // the arrival's STARs and VIAs from the AIRAC; asked again after a minute when the sim had none (not running yet)
  const aa = sides.includes("arr") && f.destination, have = aa && PROCS[aa];
  if (aa && (!have || (!have.busy && !airacFor(aa) && Date.now() - have.at > 60000))) {
    PROCS[aa] = { stars: [], approaches: [], busy: true, at: Date.now() };
    fetch(`/api/procedures?icao=${encodeURIComponent(aa)}`).then((r) => r.json())
      .then((d) => { PROCS[aa] = { ...d, at: Date.now() }; if (airacFor(aa) || d.why) after(); })
      .catch(() => { PROCS[aa] = { stars: [], approaches: [], at: Date.now() }; });
  }
  const draft = () => { FC.procDraft = { px };
    for (const sd of sides) FC.procDraft[sd] = { rwy: $(`${px}-${sd}-rwy`).value, proc: $(`${px}-${sd}-proc`).value.toUpperCase().trim(),
      ...Object.fromEntries(Object.keys(ARR_EXTRA).map((k) => [k, sd === "arr" ? $(`${px}-arr-${k}`).value.toUpperCase().trim() : ""])) };
    // the dropdowns follow the runway (STARs, VIAs) and the STAR (its transitions)
    const dr = FC.procDraft.arr, lists = dr ? arrLists(f.destination, dr) : null;
    if (lists && $(`${px}-arr-proc`).tagName === "SELECT") {
      for (const k of ["trans", "via"]) if (dr[k] && !lists[k].includes(dr[k])) dr[k] = "";
      $(`${px}-arr-proc`).innerHTML = selOpts(lists.star, dr.proc);
      for (const k of Object.keys(ARR_EXTRA)) $(`${px}-arr-${k}`).innerHTML = selOpts(lists[k], dr[k]);
    } };
  for (const sd of sides) { $(`${px}-${sd}-rwy`).onchange = draft; $(`${px}-${sd}-proc`).oninput = $(`${px}-${sd}-proc`).onchange = draft;
    if (sd === "arr") for (const k of Object.keys(ARR_EXTRA)) $(`${px}-arr-${k}`).oninput = $(`${px}-arr-${k}`).onchange = draft; }
  if (px === "fc" && $("fc-pe-later")) $("fc-pe-later").onclick = () => {
    for (const sd of sides) FC.closed[sd] = f.id;
    FC.procEdit = false; FC.procDraft = null; after(); };
  $(`${px}-pe-go`).onclick = async () => {
    const body = {};
    for (const sd of sides) { const c = SIDES[sd]; body[c.rwy] = $(`${px}-${sd}-rwy`).value; body[c.kind] = $(`${px}-${sd}-proc`).value; if (sd === "arr") for (const k of Object.keys(ARR_EXTRA)) body[k] = $(`${px}-arr-${k}`).value; }
    const r = await post("/api/flight/procedures", body);
    if (r.error) { const m = $(`${px}-pe-msg`); m.classList.add("err"); m.textContent = t(r.error); return; }
    FC.procDraft = null; FC.procEdit = false; renderApp(r); after();
  };
}
function flightForm(f) {
  f = f || {};
  const v = (k) => esc(f[k] || "");
  const net = ((appInfo && appInfo.settings) || {}).network || "";
  return `<div class="efb-card" style="grid-column:1/-1"><h3>${t("Set up your flight")}</h3>
    <div class="row" style="flex-wrap:wrap;gap:8px">
      <input class="wiz-input" id="mf-callsign" style="width:120px" maxlength="10" placeholder="${t("Callsign")}" value="${v("callsign")}">
      <input class="wiz-input" id="mf-origin" style="width:90px" maxlength="4" placeholder="${t("From")}" value="${v("origin")}">
      <input class="wiz-input" id="mf-destination" style="width:90px" maxlength="4" placeholder="${t("To")}" value="${v("destination")}">
      <input class="wiz-input" id="mf-alternate" style="width:90px" maxlength="4" placeholder="${t("Alternate")}" value="${v("alternate")}">
      <input class="wiz-input" id="mf-aircraft" style="width:90px" maxlength="4" placeholder="${t("Type")} (A20N)" value="${v("aircraft")}">
      <input class="wiz-input" id="mf-registration" style="width:110px" maxlength="10" placeholder="${t("Registration")}" value="${v("registration")}">
      <input class="wiz-input" id="mf-cruise" style="width:100px" maxlength="5" placeholder="${t("Cruise")} (FL360)" value="${f.cruise_alt ? "FL" + Math.round(f.cruise_alt / 100) : ""}">
      <input class="wiz-input" id="mf-sched_out" style="width:150px" maxlength="5" placeholder="${t("Off blocks")} (UTC) 16:30" value="${f.sched_out ? new Date(f.sched_out * 1000).toISOString().slice(11, 16) : ""}">
      <input class="wiz-input" id="mf-sched_in" style="width:150px" maxlength="5" placeholder="${t("On blocks")} (UTC) 19:30" value="${f.sched_in ? new Date(f.sched_in * 1000).toISOString().slice(11, 16) : ""}"></div>
    <input class="wiz-input" id="mf-route" style="width:100%;margin-top:8px" placeholder="${t("Route (optional)")}" value="${v("route")}">
    ${f.origin && f.destination ? procEditor(f, "efb", ["dep", "arr"]) : ""}
    <div class="row" style="margin-top:8px;flex-wrap:wrap">
      <button class="btn primary" id="mf-save">${f.origin ? t("Update flight") : t("Set flight")}</button>
      <label class="row" style="margin:0">${t("Network")} <select id="mf-net" class="wiz-input" style="width:auto">
        <option value="">${t("Offline")}</option>${Object.entries(NETWORKS).map(([k, n]) => `<option value="${k}" ${net === k ? "selected" : ""}>${n}</option>`).join("")}</select></label>
      <button class="btn" id="mf-prefile" ${net && f.origin ? "" : "disabled"}>${t("Prefile")} ${net ? NETWORKS[net] : ""}</button></div>
    <div class="msg" id="mf-msg">${f.source === "manual" ? t("Flight set up in Flare.") : f.origin ? t("From your SimBrief plan — change anything here to override it.")
      : t("No SimBrief? Set your flight here: Flare uses it for tracking, the map, top-of-descent and your logbook.")}</div></div>`;
}
function wireFlightForm(f) {
  $("mf-save").onclick = async () => {
    const r = await post("/api/flight/manual", { callsign: $("mf-callsign").value, origin: $("mf-origin").value, destination: $("mf-destination").value,
      alternate: $("mf-alternate").value, aircraft: $("mf-aircraft").value, registration: $("mf-registration").value,
      cruise_alt: $("mf-cruise").value, route: $("mf-route").value, sched_out: $("mf-sched_out").value, sched_in: $("mf-sched_in").value });
    if (r.error) $("mf-msg").textContent = t(r.error); else renderEfb();
  };
  $("mf-net").onchange = async () => { renderApp(await post("/api/settings", { network: $("mf-net").value })); renderEfb(); };
  $("mf-prefile").onclick = () => f && prefile(f, $("mf-net").value, $("mf-msg"));
  if (f && $("efb-pe-go")) wireProcEditor(f, "efb", ["dep", "arr"], () => renderEfb());
}
function bookmarksCard() {
  const list = (((appInfo && appInfo.settings) || {}).bookmarks || "").split("\n").map((l) => l.split("|")).filter((x) => x.length === 2 && x[1].startsWith("https://"));
  return `<div class="efb-card"><h3>${t("Bookmarks")}</h3><div class="row" style="flex-wrap:wrap">${list.map(([n, u], i) =>
      `<span class="friend-chip" style="color:var(--text)"><a href="#" data-bm="${esc(u)}" style="color:inherit;text-decoration:none">${esc(n)}</a>
       <button data-bmdel="${i}" title="${t("Remove")}">✕</button></span>`).join("")}</div>
    <div class="row" style="margin-top:8px"><input class="wiz-input" id="bm-name" style="width:120px" placeholder="${t("Name")}">
      <input class="wiz-input" id="bm-url" style="flex:1" placeholder="https://…"><button class="btn" id="bm-add">${t("Add")}</button></div></div>`;
}
function wireBookmarks() {
  const raw = () => (((appInfo && appInfo.settings) || {}).bookmarks || "").split("\n").filter(Boolean);
  document.querySelectorAll("[data-bm]").forEach((a) => a.onclick = (e) => { e.preventDefault(); openUrl(a.dataset.bm); });
  document.querySelectorAll("[data-bmdel]").forEach((b) => b.onclick = async () => {
    const l = raw(); l.splice(+b.dataset.bmdel, 1); renderApp(await post("/api/settings", { bookmarks: l.join("\n") })); renderEfb(); });
  $("bm-add").onclick = async () => {
    const n = $("bm-name").value.replace(/[|\n]/g, "").trim(), u = $("bm-url").value.trim();
    if (!n || !/^https:\/\/[^\s|]+$/.test(u)) return;
    renderApp(await post("/api/settings", { bookmarks: [...raw(), `${n}|${u}`].join("\n") })); renderEfb();
  };
}
async function renderEfb() {
  const box = $("efb-view");
  let d;
  try { d = await (await fetch("/api/efb")).json(); } catch (e) { box.innerHTML = `<div class="msg">${t("Flare isn't responding.")}</div>`; return; }
  const f = d.flight, dv = d.diversion;
  const hangarHtml = `<div class="efb-card"><h3>${t("Hangar")}</h3>
    <div class="msg" style="margin:0 0 10px">${(d.hangar || []).length ? `${d.hangar.length} ${t("aircraft — see where each one is parked and its hours.")}`
      : t("Keep your aircraft in the hangar: Flare tracks where each one is and its flight hours.")}</div>
    <button class="btn" onclick="showView('hangar')">🛩 ${t("Open the hangar")}</button></div>`;
  if (!f) {
    box.innerHTML = `<div class="hello">EFB</div><div class="msg">${t("Import your SimBrief flight (Settings → SimBrief) to see your plan, fuel, weights, weather and prefiling here.")}</div>
      <div class="row" style="margin-top:10px"><button class="btn primary" id="efb-sb">${t("Open Settings")}</button>
      <button class="btn" id="efb-sync">${t("Sync sim time to real time")}</button></div><div class="msg" id="efb-msg"></div>
      <div class="efb-grid">${flightForm(null)}${bookmarksCard()}${hangarHtml}</div>`;
    $("efb-sb").onclick = () => { $("modal").classList.add("show"); loadApp(); };
    $("efb-sync").onclick = syncTime;
    wireFlightForm(null); wireBookmarks();
    return;
  }
  const fp = f.fuel_plan || {}, pu = planUnit(f.units), u = wShowUnit(pu);
  const w0 = (v) => num0(wConv(v, pu));          // plan weights in the unit you chose (⚙ Settings → Units)
  const kv = (rows) => `<div class="efb-kv">${rows.filter((r) => r[1] !== null && r[1] !== undefined && r[1] !== "").map(([k, v]) => `<span>${t(k)}</span><b>${v}</b>`).join("")}</div>`;
  const ap = [["origin", f.origin, f.origin_name], ["destination", f.destination, f.destination_name], ["alternate", f.alternate, f.alternate_name]].filter((x) => x[1]);
  const prefile = Object.entries(f.prefile || {});
  box.innerHTML = `<div class="flex" style="align-items:baseline;gap:12px;flex-wrap:wrap"><div class="hello" style="margin:0">${esc(f.callsign || f.flight || "EFB")}</div>
      <div style="font-size:20px;font-weight:700">${esc(f.origin)} → ${esc(f.destination)}${f.alternate ? `<span class="sub"> (${t("alt")} ${esc(f.alternate)})</span>` : ""}</div>
      <div class="sub">${esc([f.aircraft, f.registration].filter(Boolean).join(" · "))}</div></div>
    ${dv ? `<div class="notice-toast" style="max-width:none;margin-top:10px">✈ ${t("Diverting to")} <b>${esc(dv.icao)}</b> — ${t("the map and top-of-descent pause now use it.")}
      <button class="btn" id="dv-cancel" style="margin-left:8px">${t("Cancel diversion")}</button></div>` : ""}
    <div class="efb-grid">
      <div class="efb-card"><h3>${t("Flight")}</h3>${kv([["Scheduled out", f.sched_out ? utcTime(f.sched_out) : null], ["Scheduled in", f.sched_in ? utcTime(f.sched_in) : null],
        ["Block time", f.block_min ? fmtMin(f.block_min) : null], ["Air time", f.ete_min ? fmtMin(f.ete_min) : null],
        ["Distance", f.distance_nm ? num0(f.distance_nm, "nm") : null], ["Initial altitude", f.cruise_alt ? "FL" + String(Math.round(f.cruise_alt / 100)).padStart(3, "0") : null],
        ["Step climbs", f.step_climbs ? esc(f.step_climbs) : null], ["Cost index", f.cost_index ? esc(f.cost_index) : null],
        ["Average wind", f.avg_wind ? esc(f.avg_wind) + " kt" : null]])}
        ${f.route ? `<div class="efb-route">${esc(f.route)}</div>` : ""}</div>
      <div class="efb-card"><h3>${t("Fuel")} (${esc(u)})</h3>${kv([["Taxi", w0(fp.taxi)], ["Trip", w0(fp.enroute_burn)], ["Contingency", w0(fp.contingency)],
        ["Alternate", w0(fp.alternate_burn)], ["Reserve", w0(fp.reserve)], ["Extra", w0(fp.extra)], ["Minimum takeoff", w0(fp.min_takeoff)],
        ["Planned takeoff", w0(fp.plan_takeoff)], ["Block (ramp)", w0(fp.plan_ramp)], ["Planned landing", w0(fp.plan_landing)]])}</div>
      <div class="efb-card"><h3>${t("Weights")} (${esc(u)})</h3>${kv([["Passengers", f.pax !== null && f.pax !== undefined ? num0(f.pax) : null], ["Payload", w0(f.payload)],
        ["Zero fuel weight", w0(f.zfw)], ["Takeoff weight", w0(f.planned_tow)], ["Max takeoff weight", w0(f.max_tow)],
        ["Landing weight", w0(f.planned_ldw)], ["Max landing weight", w0(f.max_ldw)]])}</div>
      ${procCard(f)}
      <div class="efb-card" id="efb-net" style="display:none"></div>
      <div class="efb-card" style="grid-column:1/-1"><h3>${t("Weather")}</h3><div id="efb-wx">${ap.map(([k, icao, name]) =>
        `<div style="margin-top:8px"><b>${esc(icao)}</b> <span class="sub">${esc(name || "")} · ${t(k)}</span><span id="cat-${esc(icao)}"></span>
         <div class="metar" id="mt-${esc(icao)}">${esc((f.metar || {})[k] || "…")}</div></div>`).join("")}</div>
        <div class="msg" id="wx-msg">${t("Live METARs from aviationweather.gov, refreshed every 5 minutes.")}</div></div>
      ${flightForm(f)}
      <div class="efb-card"><h3>${t("Diversion")}</h3><div class="row"><input type="text" id="dv-icao" class="wiz-input" style="width:110px" maxlength="4"
          placeholder="ICAO" value="${esc(f.alternate || "")}"><button class="btn" id="dv-go">${t("Divert")}</button></div>
        <div class="msg" id="dv-msg">${t("Shows the way to the new airport on the map and uses it for the top-of-descent pause.")}</div></div>
      <div class="efb-card"><h3>${t("Simulator")}</h3><button class="btn" id="efb-sync">${t("Sync sim time to real time")}</button>
        <div class="msg" id="efb-msg">${t("Sets MSFS to today's real date and UTC time.")}</div></div>
      ${bookmarksCard()}${hangarHtml}</div>`;
  wireFlightForm(f); wireBookmarks(); renderNetMeCard(); if (netMeOn() && !NETME.data) pollNetMe();
  $("dv-go").onclick = async () => { const r = await post("/api/efb/divert", { icao: $("dv-icao").value });
    if (r.error) $("dv-msg").textContent = t(r.error); else renderEfb(); };
  if ($("dv-cancel")) $("dv-cancel").onclick = async () => { await post("/api/efb/divert", { icao: "" }); renderEfb(); };
  $("efb-sync").onclick = syncTime;
  try {
    const m = await (await fetch(`/api/efb/metar?ids=${ap.map((x) => x[1]).join(",")}`)).json();
    for (const [icao, v] of Object.entries(m.metars || {})) {
      if (v.raw && $("mt-" + icao)) $("mt-" + icao).textContent = v.raw;
      if (v.category && $("cat-" + icao)) $("cat-" + icao).innerHTML = `<span class="fltcat" style="background:${CAT_COLORS[v.category] || "#52525b"}">${esc(v.category)}</span>`;
    }
    if (m.error) $("wx-msg").textContent = t(m.error) + " — " + t("showing the METARs from your SimBrief plan.");
  } catch (e) { /* offline */ }
}
async function syncTime() {
  $("efb-msg").textContent = t("Syncing…");
  const r = await post("/api/efb/sync_time", {});
  $("efb-msg").textContent = r.error ? t(r.error) : `${t("Sim time set to")} ${r.time || ""}`;
}

// ------------------------------------------------------------------ flight saves (crash recovery)
function ago(ms) {
  const m = Math.round((Date.now() - ms) / 60000);
  return m < 1 ? t("just now") : m < 60 ? `${m} ${t("min ago")}` : m < 1440 ? `${Math.round(m / 60)} ${t("h ago")}` : new Date(ms).toLocaleString();
}
async function renderSaves() {
  const box = $("saves-body");
  let d;
  try { d = await (await fetch("/api/saves")).json(); } catch (e) { box.innerHTML = `<div class="msg">${t("Flare isn't responding.")}</div>`; return; }
  if (!d.premium) {
    box.innerHTML = `<div class="prem-card"><h4>${premiumBadge(22)} ${t("Autosave and crash recovery")}</h4>
      <div class="msg">${t("With Flare Premium, Flare saves your MSFS flight every few minutes and keeps copies in the cloud. If the sim crashes, start any flight, come back here and load your last save.")}</div>
      <div class="row" style="margin-top:10px"><button class="btn gold" id="saves-upgrade">${t("Get Flare Premium")}</button></div></div>`;
    $("saves-upgrade").onclick = () => { $("saves-modal").classList.remove("show"); $("modal").classList.add("show"); loadApp(); loadPremium(); };
    return;
  }
  const rows = (d.saves || []).map((m) => `<div class="save-row"><div class="grow">
      <b>${esc(m.dep && m.arr ? `${m.dep} → ${m.arr}` : m.title || "Flight")} ${m.callsign ? `<span class="sub">${esc(m.callsign)}</span>` : ""}</b>
      <div class="sub">${m.created ? ago(m.created) : ""} · ${m.on_ground ? t("on the ground") : `${Number(m.alt || 0).toLocaleString()} ft · ${m.gs || 0} kt`}
        ${m.aircraft ? " · " + esc(String(m.aircraft).slice(0, 40)) : ""}
        ${m.local ? `<span class="tag">${t("this PC")}</span>` : ""}${m.cloud ? `<span class="tag">☁ ${t("cloud")}</span>` : ""}
        ${m.reason === "manual" ? `<span class="tag">${t("manual")}</span>` : ""}</div></div>
      <button class="btn primary" data-load="${esc(m.sid)}">${t("Load into sim")}</button>
      <button class="btn" data-del="${esc(m.sid)}" title="${t("Delete")}">✕</button></div>`).join("");
  box.innerHTML = `<div class="msg">${t("After a crash: start MSFS, begin a free flight anywhere, then click Load into sim. Your aircraft, position, fuel and settings come back as they were saved.")}</div>
    <div class="row" style="margin-top:10px">
      <label class="row" style="margin:0"><input type="checkbox" id="as-on" ${d.enabled ? "checked" : ""}> ${t("Autosave every")}</label>
      <select id="as-every" class="wiz-input" style="width:auto">${[2, 5, 10, 15, 30].map((n) => `<option value="${n}" ${n === d.every ? "selected" : ""}>${n} min</option>`).join("")}</select>
      <button class="btn" id="as-now">${t("Save now")}</button></div>
    <div class="msg" id="as-msg">${esc(d.status || "")}${d.sim === "xplane" ? " " + t("Autosave works with MSFS only.") : ""}${d.cloud_error ? " · " + esc(t(d.cloud_error)) : ""}</div>
    ${rows || `<div class="msg" style="margin-top:12px">${t("No saves yet — they start once you're flying.")}</div>`}
    <div class="msg" style="margin-top:10px">${t("Some complex add-on aircraft don't restore every system from a save. Flare keeps several saves in case the newest one caught the problem.")}</div>`;
  $("as-on").onchange = async () => { renderApp(await post("/api/settings", { autosave: $("as-on").checked })); };
  $("as-every").onchange = async () => { renderApp(await post("/api/settings", { autosave_every: Number($("as-every").value) })); };
  $("as-now").onclick = async () => { $("as-msg").textContent = t("Saving…"); const r = await post("/api/saves/save", {});
    $("as-msg").textContent = r.error ? t(r.error) : t("Saved."); if (!r.error) renderSaves(); };
  box.querySelectorAll("[data-load]").forEach((b) => b.onclick = async () => {
    b.disabled = true; b.textContent = t("Loading…");
    const r = await post("/api/saves/load", { sid: b.dataset.load });
    $("as-msg").textContent = r.error ? t(r.error) : t("Loaded — the sim is restoring your flight.");
    b.disabled = false; b.textContent = t("Load into sim");
  });
  box.querySelectorAll("[data-del]").forEach((b) => b.onclick = async () => {
    if (!confirm(t("Delete this save?"))) return;
    await post("/api/saves/delete", { sid: b.dataset.del }); renderSaves();
  });
}
$("btn-saves").onclick = () => { $("saves-modal").classList.add("show"); renderSaves(); };
$("saves-close").onclick = () => $("saves-modal").classList.remove("show");

// ------------------------------------------------------------------ flight notes
let notesTimer = null;
$("btn-notes").onclick = () => { $("notes-modal").classList.add("show");
  $("notes-text").value = ((appInfo && appInfo.settings) || {}).flight_notes || ""; $("notes-text").focus(); };
$("notes-close").onclick = () => $("notes-modal").classList.remove("show");
$("notes-text").oninput = () => {
  clearTimeout(notesTimer);
  notesTimer = setTimeout(async () => { const v = $("notes-text").value.slice(0, 5000);
    renderApp(await post("/api/settings", { flight_notes: v })); $("notes-msg").textContent = t("Saved."); }, 600);
};

// ------------------------------------------------------------------ leaderboard
const LB = { board: "users", offset: 0 };
function fmtMin(m) { m = Math.round(m || 0); return `${Math.floor(m / 60)}h ${String(m % 60).padStart(2, "0")}m`; }
function lbValue(sort, r) {
  if (sort === "time") return fmtMin(r.value);
  if (sort === "distance") return `${Math.round(r.value).toLocaleString()} nm`;
  if (sort === "smooth") return `-${Math.round(r.value)} fpm`;
  if (sort === "score") return `${Math.round(r.value)}`;
  return `${r.value.toLocaleString()}`;
}
function avatar(name, seed, color) {
  const hue = Math.round(((Number(seed) || [...String(name)].reduce((a, c) => a * 31 + c.charCodeAt(0), 7)) * 137.508) % 360);
  const ini = String(name || "?").replace(/[^\p{L}\p{N} ]/gu, "").split(" ").filter(Boolean).map((w) => w[0]).join("").slice(0, 2).toUpperCase() || "✈";
  return `<div class="lb-av" style="background:${color ? esc(color) : `hsl(${hue} 32% 38%)`}">${esc(ini)}</div>`;
}
function pilotName(r) { return r.name || `${t("Flare pilot")} ${r.fid}`; }
// worst landings: a light-hearted word for how it went
function roughQuip(r, sort) {
  if (sort === "unstable") return r.value >= 10 ? t("Go-arounds are free, you know") : r.value >= 4 ? t("Wrestling it down") : t("A bit of a handful");
  if (sort === "bounces") return r.bounces >= 3 ? t("Full kangaroo 🦘") : r.bounces === 2 ? t("Skipping stones") : t("A little hop");
  const v = Math.abs(r.fpm || 0);
  return v >= 1000 ? t("Call the engineers 🔧") : v >= 700 ? t("Passengers applauded… nervously") : v >= 450 ? t("Firm. Very firm.")
    : v >= 250 ? t("Positive landing") : t("Honestly, not bad");
}
function roughRow(r, sort, mine, fr) {
  const rank = r.rank === 1 ? `<span title="${t("Wooden spoon")}">🥄</span>` : r.rank;
  const top = r.rank <= 3 ? ` rtop${r.rank}` : "";
  const who = `<span class="nm"${r.color ? ` style="color:${esc(r.color)}"` : ""}>${esc(pilotName(r))}</span>${r.premium ? premiumBadge() : ""}${fr ? '<span style="color:#22c55e">★</span>' : ""}${mine ? `<small>(${t("you")})</small>` : ""}`;
  let sub, val;
  if (sort === "unstable") {
    sub = `<small>${r.value}/${r.flights} ${t("approaches unstable at 1,000 or 500 ft")}</small>`;
    val = `${r.value}<small>${t(r.value === 1 ? "unstable approach" : "unstable approaches")}</small>`;
  } else {
    const where = [r.type, r.arr ? `${t("into")} ${r.arr}` : "", r.ended ? ago(r.ended) : ""].filter(Boolean).map(esc).join(" · ");
    const tags = [sort === "bounces" && r.fpm ? `${r.fpm} fpm` : "",
      sort === "hard" && r.bounces ? `${r.bounces} ${t(r.bounces === 1 ? "bounce" : "bounces")}` : "",
      r.unstable ? t("Unstable approach") : ""].filter(Boolean).map((x) => `<span class="lb-tag">${esc(x)}</span>`).join("");
    sub = `<small>${where}</small>${tags ? `<div class="lb-tags">${tags}</div>` : ""}`;
    val = sort === "bounces" ? `${r.bounces}<small>${t(r.bounces === 1 ? "bounce" : "bounces")}</small>` : `${r.fpm}<small>fpm</small>`;
  }
  return `<div class="lb-row rough${top}${mine ? " me" : ""}"><div class="lb-rank">${rank}</div>${avatar(pilotName(r), r.fid, r.color)}
    <div class="lb-name"><div><div class="lb-who">${who}</div>${sub}</div></div>
    <div class="lb-val rough"><div>${val}</div><em>${esc(roughQuip(r, sort))}</em></div></div>`;
}
async function renderLeaderboard() {
  if (LB.board === "teams" && ["score", "smooth"].includes($("lb-sort").value)) $("lb-sort").value = "time";
  const rough = LB.board === "rough";
  const period = $("lb-period").value, sort = rough ? $("lb-rough").value : $("lb-sort").value, limit = Number($("lb-limit").value);
  $("lb-sort-wrap").style.display = LB.board === "users" || LB.board === "teams" ? "" : "none";
  $("lb-rough-wrap").hidden = $("lb-rough-note").hidden = !rough;
  document.querySelectorAll('#lb-sort option[value="score"], #lb-sort option[value="smooth"]').forEach((o) => o.hidden = LB.board === "teams");
  document.querySelectorAll("#lb-tabs button").forEach((b) => b.classList.toggle("on", b.dataset.board === LB.board));
  $("lb-list").innerHTML = `<div class="lb-empty">${t("Loading…")}</div>`;
  const q = `board=${LB.board}&period=${period}&sort=${sort}&limit=${limit}&offset=${LB.offset}`;
  let d, me = null;
  try {
    [d, me] = await Promise.all([fetch(`/api/leaderboard?${q}`).then((r) => r.json()),
      LB.board === "users" ? fetch(`/api/leaderboard/me?period=${period}&sort=${sort}`).then((r) => r.json()).catch(() => null) : null]);
  } catch (e) { d = { error: "Leaderboard unreachable", rows: [] }; }
  const myFid = appInfo && appInfo.flare_id, friends = friendSet();
  if (me && !me.error) {
    $("lb-me").innerHTML = `<div class="lb-me">${avatar(pilotName(me), me.fid)}
      <div><div class="muted" style="font-size:11px;text-transform:uppercase;letter-spacing:.06em">${t("Your position")}</div>
        <div class="big">${me.opted_out ? "—" : me.rank ? "#" + me.rank : "—"}</div></div>
      <div><b>${esc(pilotName(me))}</b> ${me.premium ? premiumBadge(16) : ""}
        <div class="muted" style="font-size:12px">${me.opted_out ? t("You're hidden from the leaderboard (Settings → Leaderboard).")
          : me.name ? `${t("Flare ID")} ${me.fid}` : t("Set your pilot name in Settings → Leaderboard.")}</div></div>
      <div class="stats"><div><b>${fmtMin(me.totals.minutes)}</b><small>${t("Flight time")}</small></div>
        <div><b>${me.totals.flights}</b><small>${t("Flights")}</small></div>
        <div><b>${me.totals.distance_nm.toLocaleString()} nm</b><small>${t("Distance")}</small></div>
        <div><b>${me.totals.score ?? "—"}</b><small>${t("Avg landing")}</small></div></div></div>`;
  } else $("lb-me").innerHTML = "";
  if (d.error && !(d.rows || []).length) { $("lb-list").innerHTML = `<div class="lb-empty">${esc(t(d.error))}</div>`; }
  else if (!(d.rows || []).length) { $("lb-list").innerHTML = `<div class="lb-empty">${rough ? t("No rough landings in this period. Smooth operators, all of you.")
    : t("No flights in this period yet — be the first!")}</div>`; }
  else $("lb-list").innerHTML = d.rows.map((r) => {
    if (rough) return roughRow(r, sort, myFid && r.fid === myFid, friends.has(String(r.fid)));
    const top = r.rank <= 3 ? ` top${r.rank}` : "";
    const rank = r.rank <= 3 ? medal(r.rank) : r.rank;
    if (LB.board === "users") {
      const mine = myFid && r.fid === myFid, fr = friends.has(String(r.fid));
      return `<div class="lb-row${top}${mine ? " me" : ""}"><div class="lb-rank">${rank}</div>${avatar(pilotName(r), r.fid, r.color)}
        <div class="lb-name"><span class="nm"${r.color ? ` style="color:${esc(r.color)}"` : ""}>${esc(pilotName(r))}</span>${r.premium ? premiumBadge() : ""}${fr ? '<span style="color:#22c55e">★</span>' : ""}
          ${mine ? `<small>(${t("you")})</small>` : ""}</div>
        <div class="lb-val">${lbValue(sort, r)}</div></div>`;
    }
    if (LB.board === "teams") {
      const mine = typeof TM !== "undefined" && TM.mine && (TM.mine.teams || []).some((x) => x.id === r.team);
      return `<div class="lb-row${top}${mine ? " me" : ""}"><div class="lb-rank">${rank}</div><div class="tm-badge sm" style="--tc:${esc(r.color || "#ff7a00")}">${esc(r.tag)}</div>
        <div class="lb-name"><div><span class="nm">${esc(r.name)}</span>${mine ? ` <small>(${t("your team")})</small>` : ""}
          <small>${r.members} ${t(r.members === 1 ? "member" : "members")} · ${r.flights} ${t(r.flights === 1 ? "flight" : "flights")}</small></div></div>
        <div class="lb-val">${sort === "flights" ? `${r.value.toLocaleString()} ${t(r.value === 1 ? "flight" : "flights")}` : lbValue(sort, r)}</div></div>`;
    }
    const sub = LB.board === "aircraft" ? `<small>${fmtMin(r.minutes)}</small>` : "";
    return `<div class="lb-row${top}"><div class="lb-rank">${rank}</div><div class="lb-name"><div><span class="nm">${esc(r.name)}</span>${sub}</div></div>
      <div class="lb-val">${r.value.toLocaleString()} ${t(r.value === 1 ? "flight" : "flights")}</div></div>`;
  }).join("");
  const n = (d.rows || []).length;
  $("lb-prev").disabled = LB.offset === 0; $("lb-next").disabled = n < limit;
  $("lb-page").textContent = n ? `${LB.offset + 1}–${LB.offset + n}` : "";
}
document.querySelectorAll("#lb-tabs button").forEach((b) => b.onclick = () => { LB.board = b.dataset.board; LB.offset = 0; renderLeaderboard(); });
["lb-period", "lb-sort", "lb-rough", "lb-limit"].forEach((id) => $(id).onchange = () => { LB.offset = 0; renderLeaderboard(); });
$("lb-prev").onclick = () => { LB.offset = Math.max(0, LB.offset - Number($("lb-limit").value)); renderLeaderboard(); };
$("lb-next").onclick = () => { LB.offset += Number($("lb-limit").value); renderLeaderboard(); };
