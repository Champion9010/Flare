// ------------------------------------------------------------------ another pilot's flight on the map
// Hover an aircraft for a card: a photo of the airframe, the Flare pilot's name and badge, callsign, route, type,
// altitude and network. Click a Flare pilot for their flight panel: who's flying (their name leads to their Flare
// profile), the photo, callsign, flight number, type and registration, off and on blocks times, and tabs for the
// flight plan (both airports with their weather), the flight's statistics and the screenshots they posted on this flight.
// Classic script: shares globals with the other files in js/ (networks.js draws the traffic and calls in here).
const PF = { p: null, key: null, tab: "plan", collapsed: false, photos: {}, apts: {}, trail: null, trailKey: null, shots: null,
  layer: null, addFriend: false };

/** The Flare pilot behind an aircraft on the map: itself, or the Flare twin of a VATSIM/IVAO pilot; else null. */
function pfFlare(p) {
  if (!p) return null;
  if (p.net === "flare") return p;
  if (p.twin && p.twin.net === "flare" && p.twin.id) {
    const f = (MAP.flareFeed || []).find((x) => String(x.fid) === String(p.twin.id));
    return f ? { ...f, net: "flare", color: p.color, friend: p.friend, team: p.team, alsoOn: p.net } : null;
  }
  return null;
}
/** Where else a Flare pilot is flying: the network their twin is on. */
const pfNetName = (p) => p.alsoOn ? NET_NAMES[p.alsoOn] || p.alsoOn
  : p.twin && p.twin.net && p.twin.net !== "flare" ? NET_NAMES[p.twin.net] || p.twin.net : NET_NAMES[p.net] || p.net;
const pfName = (p) => p.name || (p.net === "flare" ? t("Flare pilot") : "");
const pfAlt = (p) => p.on_ground ? t("On ground") : `${Math.round(p.alt || 0).toLocaleString()} ft`;
const pfHhmm = (u) => u ? new Date(u * 1000).toISOString().slice(11, 16) : "—";

// ---- photos of the airframe: the one the pilot shows in their hangar (sent with their position), else one from
// Planespotters.net by registration, asked through Flare and, if Planespotters turns Flare away, by the window itself
const PS_HOST = /^https:\/\/([a-z0-9-]+\.)*(plnspttrs|planespotters)\.net\//;
function pfPhotoOf(x, done) {
  if (x && /^https:\/\//.test(x.photo || "")) return { src: x.photo, credit: x.photo_by || "", link: x.photo_link || "" };
  return x && x.reg ? pfPhoto(x.reg, done) : null;
}
function pfPhoto(reg, done) {
  reg = String(reg || "").toUpperCase();
  if (!reg) return null;
  const hit = PF.photos[reg];
  if (hit !== undefined) return hit === "busy" ? null : hit;
  PF.photos[reg] = "busy";
  const got = (ph) => { PF.photos[reg] = ph || null; if (ph && done) done(); };
  fetch(`/api/net/photo?reg=${encodeURIComponent(reg)}`).then((r) => r.json())
    .then((d) => d.photo ? got(d.photo) : pfPhotoFromWindow(reg).then(got))
    .catch(() => pfPhotoFromWindow(reg).then(got));
  return null;
}
async function pfPhotoFromWindow(reg) {
  try {
    const r = await fetch(`https://api.planespotters.net/pub/photos/reg/${encodeURIComponent(reg)}`, { credentials: "omit" });
    if (!r.ok) return null;
    for (const ph of (await r.json()).photos || []) {
      const v = ph.thumbnail_large || ph.thumbnail, src = String((v && v.src) || v || "");
      if (!PS_HOST.test(src)) continue;
      const link = PS_HOST.test(String(ph.link || "")) ? ph.link : `https://www.planespotters.net/photos/reg/${encodeURIComponent(reg)}`;
      return { src, credit: String(ph.photographer || "").slice(0, 80), link };
    }
  } catch (e) { /* offline or blocked */ }
  return null;
}
const pfImg = (ph) => ph && /^https:\/\//.test(ph.src) ? `background-image:url('${esc(ph.src).replace(/'/g, "%27")}')` : "";
const pfKt = (x) => x.on_ground && (x.gs || 0) < 1 ? "" : `${Math.round(x.gs || 0)} kt`;

// ---- the hover card
function tipCard({ ph, type, color, premium, who, callsign, friend, line, hint }) {
  return `<div class="ptip-img${ph ? "" : " none"}" style="${pfImg(ph)}">${ph ? "" : acSvg(type || "A320", 45, color || "#ff7a00", 54)}</div>
    <div class="ptip-who">${premium ? premiumBadge(18) : ""}${who ? `<b>${esc(who)}</b>${callsign ? `<span class="ptip-cs">• ${esc(callsign)}</span>` : ""}`
      : `<b>${esc(callsign || "")}</b>`}${friend ? ` <span class="ptip-fr" title="${t("Friend")}">★</span>` : ""}</div>
    <div class="ptip-line">${line}</div>
    <div class="ptip-hint">${hint}</div>`;
}
function pilotTip(p) {
  const f = pfFlare(p), x = f || p;
  const ph = pfPhotoOf(x, () => { const tr = MAP.traffic; if (tr && tr._tip && tr._tipKey === trailKey(p)) tr._tip.setContent(pilotTip(p)); });
  const line = [x.dep || x.arr ? `${esc(x.dep || "?")} - ${esc(x.arr || "?")}` : "", esc(x.type || ""), pfAlt(x), pfKt(x), esc(pfNetName(x))]
    .filter(Boolean).join(" • ");
  return tipCard({ ph, type: x.type, color: p.color, premium: x.premium, who: f ? pfName(f) : p.name || "", callsign: x.callsign,
    friend: p.friend, line, hint: f ? t("Click to view flight") : t("Click for details") });
}
/** The same card for your own aircraft: your name, your plan and the photo your hangar shows for it. */
function myTip(s) {
  const f = (appInfo && appInfo.flight) || {}, st = (appInfo && appInfo.settings) || {};
  if (typeof loadHangar === "function" && (!HG.list || Date.now() - HG.at > 60000)) loadHangar().then(() => { if (MAP.me) MAP.me.setTooltipContent(myTip(MAP.lastSample || s)); });
  const act = HG.active || {}, list = HG.list || [];
  const reg = String(f.registration || act.active_reg || "").toUpperCase();
  const a = list.find((x) => f.hangar_id && x.id === f.hangar_id) || list.find((x) => reg && String(x.registration || "").toUpperCase() === reg)
    || list.find((x) => act.active_id && x.id === act.active_id);
  const ph = a && /^https:\/\//.test(a.photo || "") ? { src: a.photo } : null;
  const type = myAcType(s), cs = f.callsign || f.flight || st.callsign || "";
  const me = { on_ground: s.on_ground, alt: s.alt_ft, gs: s.gs_kt };
  const line = [f.origin || f.destination ? `${esc(f.origin || "?")} - ${esc(f.destination || "?")}` : "", esc(type || ""), pfAlt(me), pfKt(me)]
    .filter(Boolean).join(" • ");
  return tipCard({ ph, type, color: "#ff8a1f", premium: typeof PREM !== "undefined" && PREM.active, who: st.pilot_name || t("You"),
    callsign: cs, line, hint: t("Your aircraft · click to show your route") });
}

// ---- the flight panel
function pfCard() {
  let el = $("pf-card");
  if (!el) {
    el = document.createElement("div");
    el.id = "pf-card"; el.className = "pf-card";
    $("map-view").appendChild(el);
    if (typeof L !== "undefined") { L.DomEvent.disableClickPropagation(el); L.DomEvent.disableScrollPropagation(el); }
    el.addEventListener("click", pfClick);
  }
  return el;
}
/** Open the flight panel for a Flare pilot (or a network pilot who's also flying with Flare). */
function openPilotFlight(p) {
  const f = pfFlare(p);
  if (!f) { showPilot(p); return; }
  const key = trailKey(f);
  if (key !== PF.key) { PF.tab = "plan"; PF.collapsed = false; PF.trail = null; PF.addFriend = false; }
  PF.p = f; PF.key = key;
  clearAtcSel();
  if (typeof closeAirport === "function") closeAirport();
  showSelectedTrail(f);
  pfCard().style.display = "flex";
  document.body.classList.add("pf-open");
  for (const icao of [f.dep, f.arr]) pfAirport(icao);
  pfLoadTrail(f);
  if (PF.tab === "shots") pfLoadShots();
  renderPilotFlight();
}
function closePilotFlight() {
  PF.p = null; PF.key = null;
  const el = $("pf-card"); if (el) el.style.display = "none";
  document.body.classList.remove("pf-open");
  routeSelect(null);
  if (MAP.selTrail) { MAP.selTrail.clearLayers(); MAP.selWho = null; }
}
/** New traffic came in: keep the open panel up to date, or say the pilot has gone. */
function pfRefresh(all) {
  if (!PF.p) return;
  const p = all.find((x) => x.net === "flare" && x.uid === PF.p.uid) || all.find((x) => x.twin && x.twin.net === "flare" && x.twin.id === String(PF.p.fid));
  if (!p) { PF.p = { ...PF.p, gone: true }; renderPilotFlight(); return; }
  const f = pfFlare(p);
  if (f) { PF.p = f; renderPilotFlight(); }
}

// airports: name, IATA, position and weather (Flare's own METARs), cached for 5 minutes
function pfAirport(icao) {
  if (!icao) return;
  const hit = PF.apts[icao];
  if (hit && (hit.busy || Date.now() - hit.at < 300000)) return;
  PF.apts[icao] = { ...(hit || {}), busy: true, at: Date.now() };
  fetch(`/api/airport/${encodeURIComponent(icao)}/brief`).then((r) => r.json())
    .then((d) => { PF.apts[icao] = { ...d, at: Date.now() }; if (PF.p && (PF.p.dep === icao || PF.p.arr === icao)) renderPilotFlight(); })
    .catch(() => { PF.apts[icao] = { icao, error: true, at: Date.now() }; });
}
const pfApt = (icao) => { const a = PF.apts[icao]; return a && !a.busy ? a : null; };
const pfPos = (icao) => { const a = pfApt(icao); return a && Number.isFinite(a.lat) && Number.isFinite(a.lon) ? [a.lat, a.lon] : null; };

// the flight so far, for the distance flown (the same path as the trail drawn on the map)
async function pfLoadTrail(p) {
  const k = trailKey(p);
  if (PF.trailKey === k && PF.trail && Date.now() - PF.trail.at < 60000) return;
  PF.trailKey = k;
  try {
    const pts = await fetchTrail(p);
    if (PF.trailKey !== k) return;
    let nm = 0;
    for (let i = 1; i < pts.length; i++) nm += nmBetween(pts[i - 1], pts[i]);
    PF.trail = { nm, at: Date.now() };
    if (PF.p && PF.tab === "stats") renderPilotFlight();
  } catch (e) { /* no path yet */ }
}

async function pfLoadShots() {
  if (PF.shots && Date.now() - PF.shots.at < 60000) return;
  if (typeof SHOTS !== "undefined" && SHOTS.list.length) { PF.shots = { at: Date.now() }; return; }
  PF.shots = { at: Date.now() };
  try {
    const d = await (await fetch("/api/map/shots")).json();
    if (typeof SHOTS !== "undefined" && !SHOTS.list.length) SHOTS.list = (d.shots || []).filter((s) => Number.isFinite(s.lat) && Number.isFinite(s.lon));
  } catch (e) { return; }
  if (PF.p && PF.tab === "shots") renderPilotFlight();
}
const pfShots = (p) => (typeof SHOTS !== "undefined" ? SHOTS.list : []).filter((s) => p.fid && Number(s.fid) === Number(p.fid));

// how far there is still to go, and when they'll be on blocks
function pfToGo(p) {
  const to = pfPos(p.arr);
  return to ? nmBetween([p.lat, p.lon], to) : null;
}
function pfOnEst(p) {
  const now = Date.now() / 1000, toGo = pfToGo(p);
  if (!p.on_ground && toGo !== null && p.gs > 80) return now + toGo / p.gs * 3600 + 5 * 60;
  const plan = p.sched_in && p.sched_out ? p.sched_in - p.sched_out : null;
  if (plan && p.off) return p.off + plan;
  return p.sched_in || null;
}
function pfTimes(p) {
  if (!p.off && !p.sched_out && !p.sched_in && pfOnEst(p) === null) return "";
  const on = pfOnEst(p), now = Date.now() / 1000;
  const delay = on && p.sched_in ? Math.round((on - p.sched_in) / 60) : null;
  const st = delay === null || Math.abs(delay) > 24 * 60 ? null : delay < -5 ? ["Early", "good"] : delay <= 15 ? ["On time", "good"] : ["Late", "bad"];
  const offEst = p.off ? null : p.sched_out && p.sched_out > now ? p.sched_out : null;
  const side = (label, actual, est, sched) => `<div class="pfc-side"><small>${t(label)} (UTC)</small>
    <b>${actual ? pfHhmm(actual) : est ? `<span class="est">${t("est")}</span> ${pfHhmm(est)}` : "—"}</b>
    <small class="pfc-sched">${t("Scheduled")}: ${pfHhmm(sched)}</small></div>`;
  return `<div class="pfc-times">${side("Off blocks", p.off, offEst, p.sched_out)}
    <div class="pfc-mid">${acSvg(p.type || "A320", 90, "#e4e4e7", 30)}${st ? `<span class="fct-st ${st[1]}"><i></i>${t(st[0])}</span>` : ""}</div>
    <div style="text-align:right">${side("On blocks", null, on, p.sched_in)}</div></div>`;
}

function pfWx(m) {
  if (!m) return "";
  if (!m.raw) return `<span class="sub">${t("No METAR")}</span>`;
  const parts = [];
  if (m.qnh_hpa !== null && m.qnh_hpa !== undefined) parts.push(m.qnh_unit === "inHg" ? `${m.qnh_inhg.toFixed(2)} inHg` : `${m.qnh_hpa} hPa`);
  if (m.temp !== null && m.temp !== undefined) parts.push(`${m.temp}°C`);
  const w = m.wind;
  if (w) parts.push(w.spd === 0 ? t("Calm") : `${w.dir === null ? "VRB" : String(w.dir).padStart(3, "0") + "°"} ${w.spd}${w.gust ? "G" + w.gust : ""} kt`);
  const cat = (m.category || "").toUpperCase();
  if (cat) parts.push(`<span style="color:${APT_CAT_COLORS[cat] || "inherit"}">${esc(cat)}</span>`);
  return `<span title="${esc(m.raw)}">${parts.map((x) => x.startsWith("<span") ? x : esc(x)).join(" • ")}</span>`;
}
function pfPlanHtml(p) {
  if (!p.dep && !p.arr) return `<div class="empty">${esc(pfName(p))} ${t("hasn't shared a flight plan.")}</div>`;
  const row = (icao, end) => {
    const a = pfApt(icao);
    return `<div class="pfc-apt ${end}" data-apt-open="${esc(icao || "")}"><i class="pfc-pin"></i><div>
      <div class="pfc-apt-name">${icao ? a && a.name ? esc(a.name) : esc(icao) : `<span class="sub">${t("Not filed")}</span>`}</div>
      ${icao ? `<div class="pfc-apt-code">${esc(icao)}${a && a.iata ? "/" + esc(a.iata) : ""}</div>` : ""}
      <div class="pfc-apt-wx">${a ? pfWx(a.metar) : icao ? `<span class="sub">${t("Loading…")}</span>` : ""}</div></div></div>`;
  };
  return `<div class="pfc-route">${row(p.dep, "dep")}${row(p.arr, "arr")}</div>`;
}
function pfStatsHtml(p) {
  const toGo = pfToGo(p), flown = PF.trail ? PF.trail.nm : null;
  const total = toGo !== null && flown !== null ? toGo + flown : null;
  const now = Date.now() / 1000;
  const tile = (v, l) => `<div><b>${v}</b><small>${t(l)}</small></div>`;
  const mins = p.off ? Math.max(0, Math.round((now - p.off) / 60)) : null;
  const hm = (m) => `${Math.floor(m / 60)}h ${String(m % 60).padStart(2, "0")}m`;
  return `${total ? `<div class="pfc-prog"><div class="ac-prog"><i style="width:${Math.round(100 * flown / Math.max(1, total))}%"></i></div>
      <div class="pfc-prog-l"><span>${Math.round(flown).toLocaleString()} nm ${t("flown")}</span><span>${Math.round(toGo).toLocaleString()} nm ${t("to go")}</span></div></div>` : ""}
    <div class="pfc-grid">
      ${tile(pfAlt(p), "Altitude")}${tile(`${Math.round(p.gs || 0)} kt`, "Ground speed")}${tile(`${String(Math.round(p.hdg || 0)).padStart(3, "0")}°`, "Heading")}
      ${tile(flown !== null ? `${Math.round(flown).toLocaleString()} nm` : "—", "Distance flown")}
      ${tile(toGo !== null ? `${Math.round(toGo).toLocaleString()} nm` : "—", "Distance to go")}
      ${tile(mins !== null ? hm(mins) : "—", "Since off blocks")}
      ${tile(esc(SIM_NAMES[p.sim] || (p.sim ? p.sim : "—")), "Simulator")}${tile(esc(pfNetName(p)), "Network")}
      ${tile(p.fid ? esc(String(p.fid)) : "—", "Flare ID")}
    </div>`;
}
function pfShotsHtml(p) {
  const list = pfShots(p);
  if (!PF.shots) return `<div class="empty">${t("Loading…")}</div>`;
  if (!list.length) return `<div class="empty">${esc(pfName(p))} ${t("hasn't posted any screenshots on this flight.")}</div>`;
  const items = list.map((s) => ({ url: `/api/map/shot/${s.id}/full`, caption: s.caption, likes: s.likes || 0, key: s.id }));
  const rest = list.slice(3);
  return `${pfMosaic(items, "pf-shot")}${rest.length ? `<div class="pfc-more">${rest.map((s) => `<button data-pf-shot="${esc(s.id)}"
      style="background-image:url(/api/map/shot/${s.id}/thumb)" title="${esc(s.caption || "")}"></button>`).join("")}</div>` : ""}`;
}

function renderPilotFlight() {
  const p = PF.p, el = pfCard();
  if (!p) return;
  const body = el.querySelector(".pfc-tab"), scroll = body ? body.scrollTop : 0;
  const ph = pfPhotoOf(p, () => { if (PF.p && PF.p.reg === p.reg) renderPilotFlight(); });
  const isFriend = p.fid && friendSet().has(String(p.fid));
  const nShots = pfShots(p).length;
  const sub = [p.flight && p.flight !== p.callsign ? p.flight : "", p.type, p.reg].filter(Boolean).map(esc).join(" • ");
  const tabs = [["plan", "Flight plan"], ["stats", "Statistics"], ["shots", "Screenshots"]];
  el.classList.toggle("folded", PF.collapsed);
  el.innerHTML = `<div class="pfc-head">
      <button class="pfc-btn" data-act="back" title="${t("Close")}">‹ ${t("Back")}</button>
      <button class="pfc-who" data-act="profile" title="${t("View profile")}">${PERSON_SVG}<span>${esc(pfName(p))}</span>${p.premium ? premiumBadge(16) : ""}</button>
      <span class="pfc-tools"><button class="pfc-btn ic" data-act="locate" title="${t("Show on map")}">⌖</button>
        <button class="pfc-btn ic" data-act="fold" title="${PF.collapsed ? t("Show more") : t("Show less")}">${PF.collapsed ? "▾" : "▴"}</button></span>
    </div>
    ${PF.addFriend && !isFriend ? `<div class="pfc-note">${esc(pfName(p))} ${t("isn't your friend yet. Add them, and once they add you back you'll see their profile and flights.")}
      <button class="btn primary" data-act="add-friend">☆ ${t("Add friend")}</button></div>` : ""}
    ${p.gone ? `<div class="pfc-note">${t("This pilot is no longer on the map.")}</div>` : ""}
    <div class="pfc-hero${ph ? "" : " none"}" style="${pfImg(ph)}">${ph ? "" : `<span class="pfc-sil">${acSvg(p.type || "A320", 45, p.color || "#ff7a00", 120)}</span>`}
      <div class="pfc-id"><div class="pfc-cs">${esc(p.callsign || "")}</div>${sub ? `<div class="pfc-sub">${sub}</div>` : ""}</div>
      ${ph && ph.credit ? `<a class="pfc-credit" href="#" data-url="${esc(ph.link || "https://www.planespotters.net/")}">Planespotters © ${esc(ph.credit)}</a>` : ""}
    </div>
    <div class="pfc-more-wrap">
      ${pfTimes(p)}
      <div class="pfc-tabs">${tabs.map(([k, l]) => `<button class="${PF.tab === k ? "sel" : ""}" data-tab="${k}">${t(l)}${k === "shots" && nShots ? ` <b class="ac-n">${nShots}</b>` : ""}</button>`).join("")}</div>
      <div class="pfc-tab">${PF.tab === "stats" ? pfStatsHtml(p) : PF.tab === "shots" ? pfShotsHtml(p) : pfPlanHtml(p)}</div>
    </div>`;
  const nb = el.querySelector(".pfc-tab"); if (nb) nb.scrollTop = scroll;
  pfDrawToGo(p);
}
const PERSON_SVG = `<svg viewBox="0 0 24 24" width="17" height="17" aria-hidden="true"><path fill="none" stroke="currentColor" stroke-width="1.7"
  d="M12 12.2a4.2 4.2 0 1 0 0-8.4 4.2 4.2 0 0 0 0 8.4zM4 20.5c.8-3.6 4-5.8 8-5.8s7.2 2.2 8 5.8"/></svg>`;

// ---- the way they're going: their filed route from where they are now to the destination, dashed
// Shown while you hover an aircraft, and for the aircraft whose flight is open. The points come from the filed route
// and the AIRAC navdata on this PC (routeplan.py); without a route, a great circle to the destination.
const ROUTES = new Map();                              // trailKey -> {at, d}, kept two minutes
const RA = { hover: null, sel: null, layer: null, seq: 0 };
async function fetchRoute(p) {
  const k = trailKey(p);
  if (!k) return null;
  const who = k.slice(k.indexOf(":") + 1);
  const d = await (await fetch(`/api/net/${encodeURIComponent(p.net)}/route/${encodeURIComponent(who)}`)).json();
  ROUTES.set(k, { at: Date.now(), d });
  if (ROUTES.size > 300) ROUTES.delete(ROUTES.keys().next().value);
  return d;
}
/** The rest of the route from the aircraft: [[lat, lon, ident], ...], starting where it is. */
function routeAhead(p, pts) {
  const here = [p.lat, p.lon, ""];
  if (pts.length < 2) return pts.length ? [here, pts[pts.length - 1]] : [];
  const at = rgAlong(pts.map((q) => [q[0], q[1]]), here);
  return [here, ...(at && at.off <= RG_OFF_ROUTE_NM ? pts.slice(at.i + 1) : pts.slice(-1))];
}
/** pts joined by great circles (long oceanic legs curve as they're flown), longitudes kept continuous near ref. */
function routeLine(pts, ref) {
  const out = [];
  let lon = ref;
  const push = (q) => { lon = lngNear(q[1], lon); out.push([q[0], lon]); };
  pts.forEach((b, j) => {
    if (!j) { push(b); return; }
    const a = pts[j - 1], nm = rgDist(a, b), n = Math.min(64, Math.ceil(nm / 60));
    let c = [a[0], a[1]];
    for (let i = 1; i < n; i++) { c = rgDest(c, rgBearing(c, b), rgDist(c, b) / (n - i + 1)); push(c); }
    push(b);
  });
  return out;
}
function drawRoute(group, p, d) {
  group.clearLayers();
  let pts = routeAhead(p, (d && d.points) || []);
  if (pts.length < 2 && PF.p && trailKey(PF.p) === trailKey(p)) {          // the airport's position from its brief
    const to = pfPos(p.arr);
    if (to) pts = [[p.lat, p.lon, ""], [to[0], to[1], p.arr]];
  }
  if (pts.length < 2 || pts.length === 2 && rgDist(pts[0], pts[1]) < 1) return;
  const color = p.color || "#ff7a00", ref = lngNear(p.lon, MAP.map.getCenter().lng);
  L.polyline(routeLine(pts, ref), { color, weight: 2.2, opacity: .85, dashArray: "6 7", interactive: false }).addTo(group);
  const labels = MAP.map.getZoom() >= 5;
  let lon = ref;
  pts.forEach((q, j) => {
    lon = lngNear(q[1], lon);
    if (!j) return;
    const last = j === pts.length - 1;
    L.circleMarker([q[0], lon], { radius: last ? 4 : 2.6, color, weight: last ? 2 : 1.2, fillColor: last ? color : "#fff",
      fillOpacity: 1, interactive: false }).addTo(group);
    if (q[2] && (labels || last)) L.marker([q[0], lon], { icon: L.divIcon({ className: "rt-fix" + (last ? " end" : ""),
      html: esc(q[2]), iconSize: null }), interactive: false, keyboard: false }).addTo(group);
  });
}
/** Draw the hovered aircraft's route, else the open flight's (or nothing). */
function routeShow() {
  if (!MAP.map) return;
  if (!RA.layer) RA.layer = L.layerGroup().addTo(MAP.map);
  const p = RA.hover || RA.sel, seq = ++RA.seq;
  if (!p || p.gone) { RA.layer.clearLayers(); return; }
  const hit = ROUTES.get(trailKey(p));
  if (hit) drawRoute(RA.layer, p, hit.d); else RA.layer.clearLayers();
  if (!hit || Date.now() - hit.at > 120000) {
    fetchRoute(p).then((d) => { if (seq === RA.seq) drawRoute(RA.layer, p, d); }).catch(() => { /* no route */ });
  }
}
function routeHover(p) { if (RA.hover !== p) { RA.hover = p; routeShow(); } }
function routeSelect(p) { RA.sel = p; routeShow(); }
function pfDrawToGo(p) { routeSelect(p); }

async function pfClick(e) {
  const p = PF.p;
  if (!p) return;
  const tab = e.target.closest("[data-tab]");
  if (tab) { PF.tab = tab.dataset.tab; if (PF.tab === "shots") pfLoadShots(); if (PF.tab === "stats") pfLoadTrail(p); renderPilotFlight(); return; }
  const shot = e.target.closest("[data-pf-shot]");
  if (shot) { openMapShot(shot.dataset.pfShot); return; }
  const link = e.target.closest("[data-url]");
  if (link) { e.preventDefault(); if (typeof openUrl === "function") openUrl(link.dataset.url); else window.open(link.dataset.url); return; }
  const apt = e.target.closest("[data-apt-open]");
  if (apt && apt.dataset.aptOpen) { openAirport(apt.dataset.aptOpen); return; }
  const act = (e.target.closest("[data-act]") || {}).dataset;
  if (!act) return;
  if (act.act === "back") closePilotFlight();
  else if (act.act === "fold") { PF.collapsed = !PF.collapsed; renderPilotFlight(); }
  else if (act.act === "locate" && MAP.map && !p.gone) MAP.map.flyTo([p.lat, p.lon], Math.max(MAP.map.getZoom(), 8), { duration: .8 });
  else if (act.act === "profile") {
    if (!p.fid) return;
    if (friendSet().has(String(p.fid))) openFriend(Number(p.fid), p.name || "");
    else { PF.addFriend = !PF.addFriend; renderPilotFlight(); }
  } else if (act.act === "add-friend" && p.fid) {
    await setFriend(p.fid, true);
    PF.addFriend = false; renderPilotFlight();
  }
}
document.addEventListener("keydown", (e) => {
  if (e.key !== "Escape" || !PF.p || e.target.matches("input, textarea, select")) return;
  if ($("shot-view-modal").classList.contains("show") || document.body.classList.contains("apt-open")) return;
  closePilotFlight();
}, true);                                              // before the airport panel's own Esc closes it
