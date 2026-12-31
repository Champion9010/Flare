// Flare — live map, logged-flight playback, flight card, hangar. Classic script: shares globals with the other files in js/.
// ------------------------------------------------------------------ map: live tracking, flights, playback, networks
const MAP = { map: null, tiles: null, me: null, trail: null, trailPts: [], lastT: null, plan: null, flight: null,
              fl: null, play: null, nets: {}, netTimer: null, liveTimer: null };
function loadLeaflet() {
  if (window.L) return Promise.resolve();
  return new Promise((res, rej) => {
    const css = document.createElement("link"); css.rel = "stylesheet"; css.href = "/vendor/leaflet/leaflet.css"; document.head.appendChild(css);
    const js = document.createElement("script"); js.src = "/vendor/leaflet/leaflet.js"; js.onload = res; js.onerror = rej; document.head.appendChild(js);
  });
}
const OSM_ATTR = '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors';
const MAPBOX_ATTR = '<a href="https://www.mapbox.com/about/maps/" class="mbx-logo">mapbox</a> &copy; <a href="https://www.mapbox.com/about/maps/">Mapbox</a> ' +
  '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> <a href="https://www.mapbox.com/map-feedback/" target="_blank"><b>Improve this map</b></a>';
const MAPBOX_STYLES = { dark: "mapbox/dark-v11", light: "mapbox/light-v11", streets: "mapbox/streets-v12", satellite: "mapbox/satellite-streets-v12" };
let mapboxFailed = false;
const OSM_TILES = "https://tile.openstreetmap.org/{z}/{x}/{y}.png";
const TILES = { dark: [OSM_TILES, OSM_ATTR, "tiles-dark"], light: [OSM_TILES, OSM_ATTR, "tiles-grey"], osm: [OSM_TILES, OSM_ATTR, ""] };
function mapTiles() {
  const st = ((appInfo && appInfo.settings) || {}).map_style || "auto";
  let key = st === "auto" ? (isDark() ? "dark" : "light") : st;
  const token = ((appInfo && appInfo.map) || {}).mapbox_token;
  document.querySelectorAll("#map-style .mbx").forEach((o) => o.disabled = !token || mapboxFailed);
  if (MAP.tiles) MAP.map.removeLayer(MAP.tiles);
  $("map-tiles-msg").textContent = "";
  if (token && !mapboxFailed && MAPBOX_STYLES[key]) {
    // Mapbox raster tiles (512px tiles, so zoomOffset -1)
    MAP.tiles = L.tileLayer(`https://api.mapbox.com/styles/v1/${MAPBOX_STYLES[key]}/tiles/512/{z}/{x}/{y}@2x?access_token=${encodeURIComponent(token)}`,
      { attribution: MAPBOX_ATTR, tileSize: 512, zoomOffset: -1, maxZoom: 20, updateWhenZooming: false, keepBuffer: 4 }).addTo(MAP.map);
    let errors = 0, loaded = 0;
    MAP.tiles.on("tileload", () => loaded++);
    MAP.tiles.on("tileerror", () => {
      if (++errors >= 6 && loaded === 0 && !mapboxFailed) {           // token rejected / no access: fall back
        mapboxFailed = true; mapTiles();
        $("map-tiles-msg").textContent = t("Mapbox didn't accept the map token — showing the free map instead.");
      }
    });
  } else {
    if (key === "streets" || key === "satellite") key = isDark() ? "dark" : "light";
    MAP.tiles = L.tileLayer(TILES[key][0], { attribution: TILES[key][1], maxZoom: 20, maxNativeZoom: 19, updateWhenZooming: false, keepBuffer: 4,
      className: TILES[key][2] }).addTo(MAP.map);
  }
  MAP.tiles.bringToBack();
}
// altitude colour scale, ground (green) to 40,000 ft+ (purple)
const ALT_STOPS = [[0, [34, 197, 94]], [5000, [132, 204, 22]], [10000, [234, 179, 8]], [18000, [249, 115, 22]],
                   [25000, [239, 68, 68]], [32000, [217, 70, 239]], [40000, [168, 85, 247]]];
function altColor(a) {
  a = Math.max(0, a || 0);
  for (let i = 1; i < ALT_STOPS.length; i++) {
    const [a1, c1] = ALT_STOPS[i], [a0, c0] = ALT_STOPS[i - 1];
    if (a <= a1) { const f = (a - a0) / (a1 - a0); return `rgb(${c0.map((v, k) => Math.round(v + (c1[k] - v) * f)).join(",")})`; }
  }
  return "rgb(168,85,247)";
}
// an aircraft marker: the silhouette for its type (when known), sized by type, rotated to its heading
function planeIcon(hdg, color = "#fff", size = 26, type = "", onGround = false) {
  if (type && typeof acSvg === "function") {
    const px = Math.round(size * Math.max(0.6, Math.min(1.6, acMapScale(type, onGround))));
    return L.divIcon({ className: "ac-icon", iconSize: [px, px], iconAnchor: [px / 2, px / 2], html: acSvg(type, hdg, color, px) });
  }
  return L.divIcon({ className: "ac-icon", iconSize: [size, size], iconAnchor: [size / 2, size / 2],
    html: `<svg width="${size}" height="${size}" viewBox="0 0 24 24" style="transform:rotate(${hdg || 0}deg)"><path fill="${color}" stroke="rgba(0,0,0,.55)" stroke-width=".8"
      d="M12 1.5c.8 0 1.3.9 1.3 2v5.6l8.2 4.6v2l-8.2-2.4v4.9l2.3 1.7V21L12 20l-3.6 1v-1.6l2.3-1.7v-4.9l-8.2 2.4v-2l8.2-4.6V3.5c0-1.1.5-2 1.3-2z"/></svg>` });
}
// your own aircraft's type: the plan's, else a guess from the simulator's aircraft title
function myAcType(s) {
  const f = (appInfo && appInfo.flight) || {};
  if (f.aircraft) return f.aircraft;
  const title = (s && s.aircraft) || "";
  if (MAP.myTitle !== title) { MAP.myTitle = title; MAP.myType = acTypeFromTitle(title); }
  return MAP.myType;
}
// landing markers on the live map: where you touched down, how it went, click for the report
function landingTip(l) {
  const row = (k, v) => `<div><small>${t(k)}</small><b>${v}</b></div>`;
  return `<div class="td-tip"><div class="td-tip-h"><span>${t(l.kind === "touch_and_go" ? "Touch and go" : "Landing")}</span>
      ${l.score != null ? `<b style="color:${scoreColor(l.score)}">${esc(l.grade || "")} ${l.score}</b>` : ""}</div>
    <div class="td-tip-vs" style="color:${vsColor(l.vs_fpm || 0)}">${fmt(l.vs_fpm)} <small>fpm</small></div>
    <div class="td-tip-g">${row("Speed", `${fmt(l.ias_kt)} kt`)}${row("G", fmt(l.g, 2))}
      ${row("Wind", `${fmt(l.wind_dir).padStart(3, "0")}° / ${fmt(l.wind_kt)} kt`)}${row("Bounces", l.bounces || 0)}</div>
    ${l.runway ? `<div class="sub" style="margin-top:4px">${t("Runway")} ${esc(l.runway)}</div>` : ""}
    <div class="td-tip-f">${t("Click for the landing report")}</div></div>`;
}
function drawLandings(list) {
  if (!MAP.map) return;
  const sig = JSON.stringify(list.map((l) => [l.id, l.lat, l.lon]));
  if (sig === MAP.tdSig) return;
  MAP.tdSig = sig; MAP.landings = list;
  if (!MAP.td) MAP.td = L.layerGroup().addTo(MAP.map);
  MAP.td.clearLayers();
  for (const l of list) {
    const col = l.score != null ? scoreColor(l.score) : vsColor(l.vs_fpm || 0);
    const m = L.marker([l.lat, l.lon], { zIndexOffset: 500, keyboard: false, title: "", icon: L.divIcon({ className: "td-pin", iconSize: [30, 30], iconAnchor: [15, 15],
      html: `<div class="td-dot" style="--c:${col}"><svg viewBox="0 0 24 24" width="16" height="16"><path fill="#fff" d="M3 20h18v2H3zm.6-8.5 1.5-.4 2.2 2 4.4-1.2L8.2 5.7l1.9-.5 6.3 6 4.2-1.2a1.6 1.6 0 0 1 .8 3.1L6 17.2l-3.2-3z"/></svg></div>` }) });
    m.bindTooltip(landingTip(l), { direction: "top", offset: [0, -14], className: "td-tooltip", opacity: 1 });
    if (l.id) m.on("click", () => openLanding(l.id));
    m.addTo(MAP.td);
  }
}
// a trail as altitude-coloured segments; null entries break the line (slews)
function drawTrail(group, pts, altIdx = 3, style = {}) {
  group.clearLayers();
  let seg = [], col = null;
  const flush = () => { if (seg.length > 1) L.polyline(seg, { weight: 3.5, opacity: .95, ...style, color: col }).addTo(group); };
  for (let i = 0; i < pts.length; i++) {
    const p = pts[i];
    if (!p) { flush(); seg = []; col = null; continue; }
    const c = altColor(p[altIdx]), ll = [p[1], p[2]];
    if (c !== col && seg.length) { flush(); seg = [seg[seg.length - 1]]; }
    col = c; seg.push(ll);
  }
  flush();
}
const PROC_COLORS = { sid: "#2dd4bf", star: "#e879f9", app: "#fb923c" };
// the live flight's route stays out of the way: it shows while you hover your aircraft, stays on after you click it
// (click the map to hide it again), and always shows for a logged flight or when there's no aircraft to hover
function syncPlan() {
  if (!MAP.plan) return;
  const show = !!MAP.flight || !MAP.me || MAP.planPinned || MAP.planHover;
  if (show && !MAP.map.hasLayer(MAP.plan)) MAP.plan.addTo(MAP.map);
  else if (!show && MAP.map.hasLayer(MAP.plan)) MAP.map.removeLayer(MAP.plan);
}
// ---- the plan's route. Simple: straight lines and dots, as it always was. Detailed: curved turns (fly-by and
// fly-over), SIDs from the runway and STARs onto final, waypoint/VOR/NDB icons, frequencies, planned altitudes and
// the ILS feather. Custom: pick from those.
const ROUTE_PARTS = ["curves", "icons", "freq", "alt", "ils"];
function routeOpts() {
  const st = (appInfo && appInfo.settings) || {}, style = st.route_style || "detailed";
  if (style === "simple") return { style };
  if (style === "custom") { const on = String(st.route_custom ?? "curves,icons").split(","); return Object.fromEntries([["style", style], ...ROUTE_PARTS.map((k) => [k, on.includes(k)])]); }
  return { style, curves: true, icons: true, freq: true, alt: true, ils: true };
}
function routeStyleSync() {
  if (!$("ml-rstyle")) return;
  const o = routeOpts();
  $("ml-rstyle").value = o.style; $("ml-rcustom").style.display = o.style === "custom" ? "" : "none";
  document.querySelectorAll("[data-rs]").forEach((c) => c.checked = !!o[c.dataset.rs]);
}
function wireRouteStyle() {
  const save = async (changes) => { renderApp(await post("/api/settings", changes)); routeStyleSync(); redrawPlan(); };
  $("ml-rstyle").onchange = () => save({ route_style: $("ml-rstyle").value });
  document.querySelectorAll("[data-rs]").forEach((c) => c.onchange = () =>
    save({ route_custom: [...document.querySelectorAll("[data-rs]")].filter((x) => x.checked).map((x) => x.dataset.rs).join(",") }));
  routeStyleSync();
}
function redrawPlan() { if (MAP.planArgs) drawPlan(...MAP.planArgs); }
// runway ends from Flare's runway database, fetched once per airport; the plan is redrawn when they arrive
function planRunway(icao, ident) {
  if (!icao || !ident) return null;
  MAP.rwys = MAP.rwys || {};
  const have = MAP.rwys[icao];
  if (have === undefined) {
    MAP.rwys[icao] = null;
    fetch(`/api/airport/${encodeURIComponent(icao)}/runways`).then((r) => r.json())
      .then((d) => { MAP.rwys[icao] = d.runways || []; if ((d.runways || []).length) redrawPlan(); })
      .catch(() => { delete MAP.rwys[icao]; });
    return null;
  }
  return (have || []).find((e) => e.ident === String(ident).toUpperCase()) || null;
}
const FIX_SVG = {        // nose-up 16×16 symbols: VOR hexagon, NDB dotted ring, waypoint triangle, airport ring, lat/lon cross
  vor: `<path d="M5 1.5h6l3.5 6.5L11 14.5H5L1.5 8z" fill="none" stroke="#38bdf8" stroke-width="1.6"/><circle cx="8" cy="8" r="1.4" fill="#38bdf8"/>`,
  ndb: `<circle cx="8" cy="8" r="6" fill="none" stroke="#c084fc" stroke-width="1.6" stroke-dasharray="1.3 1.6"/><circle cx="8" cy="8" r="2" fill="#c084fc"/>`,
  wpt: `<path d="M8 2.2l5.6 10H2.4z" fill="none" stroke="#cbd5e1" stroke-width="1.6"/>`,
  apt: `<circle cx="8" cy="8" r="5" fill="none" stroke="#ff8a1f" stroke-width="2"/>`,
  ll: `<path d="M3.5 3.5l9 9M12.5 3.5l-9 9" stroke="#cbd5e1" stroke-width="1.6"/>`,
};
function fixIcon(kind) {
  return L.divIcon({ className: "fix-ic", iconSize: [14, 14], iconAnchor: [7, 7], html: `<svg width="14" height="14" viewBox="0 0 16 16">${FIX_SVG[kind] || FIX_SVG.wpt}</svg>` });
}
const altLabel = (ft) => ft >= 18000 ? "FL" + String(Math.round(ft / 100)).padStart(3, "0") : Math.round(ft / 100) * 100 + "";
// where a procedure's join point sits in the full route (by name and position), to draw the en-route part between them
function routeIndex(points, p) {
  if (!p) return -1;
  const i = points.findIndex((q) => q[0] === p[0] && Math.abs(q[1] - p[1]) < 1e-4 && Math.abs(q[2] - p[2]) < 1e-4);
  if (i >= 0 || !p[0]) return i;
  // a procedure from the AIRAC: the same fix by name, within a few miles of where the route has it
  return points.findIndex((q) => q[0] === p[0] && q[1] !== null && Math.abs(q[1] - p[1]) < 0.1 && Math.abs(q[2] - p[2]) < 0.1);
}
// the published missed-approach (go-around) altitude at the arrival airport, from the sim's or X-Plane's approach data
function missedFor(icao, rwy) {
  if (!icao) return null;
  MAP.missed = MAP.missed || {};
  const key = `${icao}|${rwy || ""}`, have = MAP.missed[key];
  if (have && (have.d || Date.now() - have.at < 120000)) return have.d;
  if (!have || !have.busy) {
    MAP.missed[key] = { d: null, at: Date.now(), busy: true };
    fetch(`/api/missed?icao=${encodeURIComponent(icao)}&rwy=${encodeURIComponent(rwy || "")}`).then((r) => r.json())
      .then((d) => { const ok = d.pick || d.da_ft != null; MAP.missed[key] = { d: ok ? d : null, at: Date.now() }; if (ok) { redrawPlan(); renderFlightCard(); } })
      .catch(() => { MAP.missed[key] = { d: null, at: Date.now() }; });
  }
  return null;
}
function missedLabel(d) {
  const p = d.pick, ft = (v) => Number(v).toLocaleString() + " ft";
  const rows = (d.approaches || []).filter((a) => a.alt_ft && (!p.runway || a.runway === p.runway)).map((a) => `${a.name}: ${ft(a.alt_ft)}`);
  return { text: `${t("Go-around")} ${ft(p.alt_ft)}`,
    tip: [`${t("Missed approach altitude")} · ${d.icao}`, ...rows, `${t("Published missed approach")} (${d.source || ""}). ${t("Check the chart.")}`].join("\n") };
}
function drawPlan(points, procs, flight) {
  MAP.planArgs = [points, procs, flight];
  if (MAP.plan) { MAP.map.removeLayer(MAP.plan); MAP.plan = null; }
  // a plan with no route of its own can still have an arrival drawn from the AIRAC
  if (!$("ml-plan").checked || ((!points || points.length < 2) && !(procs || []).some((pr) => (pr.points || []).length >= 2))) return;
  points = points && points.length >= 2 ? points : [];
  const o = routeOpts(), f = flight || {};
  MAP.plan = L.layerGroup();
  const shown = $("ml-procs").checked ? (procs || []).filter((pr) => (pr.points || []).length >= 2) : [];
  // SIDs and STARs: solid coloured legs under the waypoints, named where they start (SID) or begin (STAR)
  // an approach from the AIRAC (the VIA and the final approach) flies to the runway itself: the STAR then stops at its last fix
  const hasApp = shown.some((pr) => pr.kind === "app");
  shown.forEach((pr) => {
    let ll;
    const plain = pr.kind === "app" || (pr.kind === "star" && hasApp);
    if (o.curves) {
      const rwy = plain ? null : pr.kind === "sid" ? planRunway(f.origin, f.origin_rwy) : planRunway(f.destination, f.destination_rwy);
      const { fixes, course } = procedureFixes(pr, rwy, pr.kind === "sid" ? f.origin : f.destination);
      ll = smoothPath(fixes, { radius: pr.kind === "app" ? 1 : 1.6, course });
    } else ll = pr.points.filter((p) => p && p[1] !== null && p[2] !== null).map((p) => [p[1], p[2]]);
    if (ll.length < 2) return;
    const col = PROC_COLORS[pr.kind] || "#2dd4bf";
    const name = pr.kind === "app" ? pr.name || t("Approach") : `${pr.name || ""} ${pr.kind === "sid" ? "SID" : "STAR"}${pr.trans ? " · " + pr.trans : ""}`.trim();
    L.polyline(ll, { color: "#000", weight: 6, opacity: .35, interactive: false }).addTo(MAP.plan);
    L.polyline(ll, { color: col, weight: 3.5, opacity: .95 }).bindTooltip(esc(name), { sticky: true }).addTo(MAP.plan);
    const k = Math.floor(ll.length * (pr.kind === "sid" ? 0.25 : pr.kind === "app" ? 0.4 : 0.7)), at = ll[Math.min(ll.length - 1, k)];
    L.tooltip({ permanent: true, direction: "right", className: "proc-label", offset: [8, 0] })
      .setLatLng(at).setContent(`<span style="color:${col}">●</span> ${esc(name)}`).addTo(MAP.plan);
  });
  // the en-route part: between the SID's last fix and the STAR's first (all of it when there are none)
  let from = 0, to = points.length - 1;
  if (o.curves) {
    const sid = shown.find((p) => p.kind === "sid"), star = shown.find((p) => p.kind === "star");
    const a = sid ? routeIndex(points, sid.points[sid.points.length - 1]) : -1, b = star ? routeIndex(points, star.points[0]) : -1;
    if (a >= 0) from = a;
    if (b >= 0 && b >= from) to = b;
  }
  // nothing between a SID and a STAR that meet at the same fix
  let enroute = (to > from ? points.slice(from, to + 1) : []).filter((p) => p[1] !== null && p[2] !== null);
  // a STAR from the AIRAC that the route doesn't reach by name: the route ends at the STAR's first fix, not the airport
  const airacStar = o.curves && shown.find((p) => p.kind === "star" && p.src === "airac");
  if (airacStar && routeIndex(points, airacStar.points[0]) < 0 && enroute.length >= 2) enroute = [...enroute.slice(0, -1), airacStar.points[0]];
  const line = o.curves ? smoothPath(enroute.map((p) => ({ lat: p[1], lon: p[2], flyover: !!(p[3] && p[3].fo) })), { radius: 4 })
    : enroute.map((p) => [p[1], p[2]]);
  if (line.length > 1) L.polyline(line, { color: isDark() ? "#9b9ba3" : "#6b6b74", weight: 1.5, dashArray: "6 6", opacity: .8 }).addTo(MAP.plan);
  // the ILS feather on the arrival runway
  const arr = o.ils ? planRunway(f.destination, f.destination_rwy) : null;
  if (arr) L.polygon(ilsFeather(arr, 10, 2.5), { color: "#facc15", weight: 1.2, fillColor: "#facc15", fillOpacity: .18, interactive: false }).addTo(MAP.plan);
  // the fixes: dots and names, or icons with frequencies and planned altitudes
  points.forEach((p, i) => {
    if (p[1] === null || p[2] === null) return;
    const meta = p[3] || {}, end = i === 0 || i === points.length - 1;
    const kind = end ? "apt" : meta.t || "wpt";
    const m = o.icons ? L.marker([p[1], p[2]], { icon: fixIcon(kind), interactive: !!p[0], keyboard: false })
      : L.circleMarker([p[1], p[2]], { radius: end ? 4 : 2, color: "#9b9ba3", weight: 1, fillOpacity: .9 });
    m.addTo(MAP.plan);
    if (!p[0]) return;
    if (end) m.on("click", (e) => { L.DomEvent.stopPropagation(e); openAirport(p[0]); });     // the airport panel (airport.js)
    const freq = o.freq && meta.f ? `<span class="wf">${esc(meta.f)}</span>` : "";
    const alt = o.alt && meta.a && !end ? `<span class="wa">${altLabel(meta.a)}</span>` : "";
    m.bindTooltip(`${esc(p[0])}${freq}${alt}`, { permanent: true, direction: "right", className: "wpt-label", offset: [o.icons ? 7 : 4, 0] });
  });
  // the AIRAC procedures' own fixes that the route doesn't list (the STAR's runway part, the VIA, the final approach)
  const named = new Set(points.map((p) => p[0]));
  shown.filter((pr) => pr.src === "airac").forEach((pr) => pr.points.forEach((p) => {
    if (!p[0] || named.has(p[0]) || /^RW\d/.test(p[0]) || p[1] === null || p[2] === null) return;
    named.add(p[0]);
    const m = o.icons ? L.marker([p[1], p[2]], { icon: fixIcon("wpt"), keyboard: false })
      : L.circleMarker([p[1], p[2]], { radius: 2, color: "#9b9ba3", weight: 1, fillOpacity: .9 });
    m.bindTooltip(esc(p[0]), { permanent: true, direction: "right", className: "wpt-label", offset: [o.icons ? 7 : 4, 0] }).addTo(MAP.plan);
  }));
  // the go-around altitude, under the arrival airport
  const last = points[points.length - 1], ma = f.destination ? missedFor(f.destination, f.destination_rwy) : null;
  if (ma && ma.pick && last && last[1] !== null && last[2] !== null) {
    const rw = planRunway(f.destination, f.destination_rwy), lab = missedLabel(ma);
    L.circleMarker(rw ? [rw.lat, rw.lon] : [last[1], last[2]], { radius: 1, opacity: 0, fillOpacity: 0, interactive: false })
      .bindTooltip(`<span title="${esc(lab.tip)}">↻ ${esc(lab.text)}</span>`, { permanent: true, interactive: true, direction: "bottom",
        className: "proc-label ga-label", offset: [0, 10] }).addTo(MAP.plan);
  }
  syncPlan();
}
async function openMap() {
  try { await loadLeaflet(); } catch (e) { $("map").innerHTML = `<div class="empty">${t("The map couldn't load.")}</div>`; return; }
  if (!MAP.map) {
    // the world repeats east and west, so dragging never hits an edge (worldCopyJump brings the view back onto the
    // middle copy once its centre crosses 180°, where the markers are); north and south stop at the poles, and you
    // can't zoom out past the point where the world fills the window
    MAP.map = L.map("map", { zoomControl: false, worldCopyJump: true, maxZoom: 20, maxBounds: [[-85, -1e5], [85, 1e5]],
      maxBoundsViscosity: 1, preferCanvas: true, zoomSnap: 0.5, zoomDelta: 0.5, wheelPxPerZoomLevel: 110,
      wheelDebounceTime: 25 }).setView([51.5, -0.1], 5);
    wrapMapLayers(MAP.map);
    MAP.traffic = new (trafficLayerClass())().addTo(MAP.map);
    MAP.selTrail = L.layerGroup().addTo(MAP.map);
    MAP.hoverTrail = L.layerGroup().addTo(MAP.map);
    $("ml-radar").onchange = () => { saveMapOptions(); radarLayer(); };
    radarLayer();
    MAP.routes = L.layerGroup().addTo(MAP.map);
    MAP.busy = L.layerGroup().addTo(MAP.map);
    MAP.scenery = L.layerGroup().addTo(MAP.map);
    $("ml-scenery").onchange = () => { saveMapOptions(); sceneryLayerSync(); };
    for (const id of ["ml-routes", "ml-busy"]) {
      $(id).onchange = () => { saveMapOptions(); id === "ml-routes" ? drawMyRoutes() : pollNetworks(); };
    }
    drawMyRoutes();
    MAP.traffic.trails = $("ml-trails").checked;                                // off: only the aircraft you click
    $("ml-trails").onchange = () => { saveMapOptions(); MAP.traffic.trails = $("ml-trails").checked; MAP.traffic._redraw(); };
    MAP.map.on("resize", fitMinZoom);
    MAP.map.on("click", (e) => { if (!MAP.traffic.find(e.containerPoint)) clearAtcSel();
      if (MAP.planPinned) { MAP.planPinned = false; syncPlan(); } });
    MAP.ground = L.layerGroup().addTo(MAP.map);
    MAP.groundTiles = {};
    MAP.map.on("moveend", drawGround);
    wireTaxiBar();
    wireRouteAtc();
    $("ml-ground").onchange = () => { saveMapOptions(); drawGround(); };
    L.control.zoom({ position: "bottomright" }).addTo(MAP.map);
    mapTiles();
    MAP.trail = L.layerGroup().addTo(MAP.map);
    MAP.fl = L.layerGroup().addTo(MAP.map);
    MAP.map.on("zoomend", () => $("map").classList.toggle("hide-wpt", MAP.map.getZoom() < 6));
    MAP.map.on("dragstart", () => { if (!MAP.flight) $("ml-follow").checked = false; });
    $("map").classList.toggle("hide-wpt", MAP.map.getZoom() < 6);
    $("map-panel-head").onclick = () => { $("map-panel").classList.toggle("collapsed");
      $("map-collapse").textContent = $("map-panel").classList.contains("collapsed") ? "▾" : "▴"; };
    $("map-style").onchange = async () => { renderApp(await post("/api/settings", { map_style: $("map-style").value })); mapTiles(); };
    for (const id of ["ml-plan", "ml-procs"]) $(id).onchange = () => { saveMapOptions(); redrawPlan(); };
    wireRouteStyle();
    document.querySelectorAll("[data-net]").forEach((cb) => cb.onchange = () => { saveLayers(); pollNetworks(true); });
    $("mp-live").onclick = () => { MAP.flight = null; stopPlayback(); liveMode(); };
    restoreLayers();
    wireShots();
  }
  $("map-style").value = ((appInfo && appInfo.settings) || {}).map_style || "auto";
  fitMapHeight();
  setTimeout(() => { MAP.map.invalidateSize(); fitMinZoom(); }, 50);
  loadPremium().then(() => pollNetworks(true));
  if (typeof loadShots === "function") loadShots();
  if (MAP.flight) showFlightOnMap(MAP.flight); else liveMode();
}
function saveLayers() {
  const on = [...document.querySelectorAll("[data-net]")].filter((c) => c.checked).map((c) => c.dataset.net + ":" + c.dataset.what);
  post("/api/settings", { map_layers: on.join(",") });
}
// the Layers boxes, kept in Flare's settings so they come back after a restart ("Follow my aircraft" always starts on)
const MAP_OPTS = ["ml-plan", "ml-procs", "ml-ground", "ml-trails", "ml-radar", "ml-routes", "ml-busy", "ml-scenery", "ml-shots"];
const MAP_OPTS_OLD = { "ml-procs": "flare.procs", "ml-ground": "flare.ground", "ml-trails": "flare.trails", "ml-radar": "flare.radar",
  "ml-routes": "flare.ml-routes", "ml-busy": "flare.ml-busy" };        // where older versions kept them (browser storage)
function saveMapOptions() {
  post("/api/settings", { map_options: MAP_OPTS.map((id) => `${id.slice(3)}:${$(id).checked ? 1 : 0}`).join(",") });
}
function restoreLayers() {
  // Flare opens on the map before its settings have loaded: wait for them (renderApp calls this again), or
  // every box would come back at its default
  if (!appInfo || !MAP.map) return;
  const st = appInfo.settings || {}, on = (st.map_layers || "").split(",");
  document.querySelectorAll("[data-net]").forEach((c) => c.checked = on.includes(c.dataset.net + ":" + c.dataset.what));
  const saved = Object.fromEntries((st.map_options || "").split(",").filter(Boolean).map((x) => x.split(":")));
  for (const id of MAP_OPTS) {
    const v = id.slice(3) in saved ? saved[id.slice(3)] : lsGet(MAP_OPTS_OLD[id]);
    if (v === "1" || v === "0") $(id).checked = v === "1";
  }
  MAP.layersRestored = true;
  routeStyleSync();
  MAP.traffic.trails = $("ml-trails").checked; MAP.traffic._redraw();
  radarLayer(); drawMyRoutes(); drawGround(); pollNetworks(true);
  redrawPlan(); sceneryLayerSync();
  if (typeof drawShots === "function") { drawShots(); loadShots(); }
}
// ---- live
function liveMode() {
  stopPlayback();                     // a logged flight's playback aircraft must not stay on the live map
  $("map-title").textContent = t("Layers"); $("map-play").style.display = "none";
  $("flight-card").style.display = ""; renderFlightCard();
  MAP.fl.clearLayers(); MAP.trailPts = []; MAP.lastT = null; MAP.trail.clearLayers();
  clearInterval(MAP.liveTimer); pollLive(true); MAP.liveTimer = setInterval(pollLive, 3000);
}
async function pollLive(first) {
  if (MAP.flight || !document.body.classList.contains("view-map")) return;
  let d;
  try { d = await (await fetch("/api/live" + (MAP.lastT !== null ? `?since=${MAP.lastT}` : ""))).json(); } catch (e) { return; }
  const pts = d.trail || [];
  const restarted = (MAP.lastT !== null && pts.length && pts[0] && pts[0][0] < MAP.lastT)                 // new flight
    || (d.trail_gen !== undefined && MAP.trailGen !== undefined && d.trail_gen !== MAP.trailGen);       // trail restarted or restored
  MAP.trailGen = d.trail_gen;
  if (restarted && MAP.lastT !== null) {
    // we only asked for the points after our last one: a restored trail (Flare restarted mid-flight) has older ones too,
    // so start again from the whole trail
    MAP.trailPts = []; MAP.lastT = null;
    return pollLive(first);
  }
  if (restarted) MAP.trailPts = [];
  MAP.trailPts.push(...pts);
  const lastReal = [...MAP.trailPts].reverse().find(Boolean);
  if (lastReal) MAP.lastT = lastReal[0];
  drawTrail(MAP.trail, MAP.trailPts);
  const fl = (appInfo || {}).flight || {}, rw = [fl.origin, fl.origin_rwy, fl.destination, fl.destination_rwy].join("|");
  if (JSON.stringify([d.plan || null, d.procedures || null, rw]) !== JSON.stringify([MAP.livePlan || null, MAP.liveProcs || null, MAP.liveRw]) || first) {
    MAP.livePlan = d.plan; MAP.liveProcs = d.procedures; MAP.liveRw = rw; drawPlan(d.plan, d.procedures, fl); }
  MAP.paused = !!d.paused;
  drawLandings(d.landings || []);
  const s = d.sample;
  MAP.lastSample = s; MAP.lastStatus = d.status; MAP.lastDiversion = d.diversion; MAP.lastBlock = d.block || null;
  if (typeof syncShotBtn === "function") syncShotBtn();
  renderFlightCard();
  if (!MAP.divert) MAP.divert = L.layerGroup().addTo(MAP.map);
  MAP.divert.clearLayers();
  if (d.diversion && s) {
    const to = [d.diversion.lat, d.diversion.lon];
    L.polyline([[s.lat, s.lon], to], { color: "#f59e0b", weight: 3, dashArray: "8 8", interactive: false }).addTo(MAP.divert);
    L.circleMarker(to, { radius: 6, color: "#f59e0b", fillOpacity: 1 }).bindTooltip(`✈ ${t("Diverting to")} ${esc(d.diversion.icao)}`, { permanent: true, direction: "right" }).addTo(MAP.divert);
  }
  $("map-sub").textContent = s ? `${t(d.status)} · ${s.on_ground ? "GND" : Math.round(s.alt_ft).toLocaleString() + " ft"} · ${Math.round(s.gs_kt)} kt` : t(d.status || "Waiting for the simulator…");
  if (s) {
    const ll = [s.lat, s.lon];
    if (!MAP.me) {
      MAP.me = L.marker(ll, { icon: planeIcon(s.heading_deg, "#ff8a1f", 30, myAcType(s), !!s.on_ground), zIndexOffset: 1000 }).addTo(MAP.map);
      MAP.me.on("mouseover", () => { MAP.planHover = true; syncPlan(); });
      MAP.me.on("mouseout", () => { MAP.planHover = false; syncPlan(); });
      MAP.me.on("click", (e) => { L.DomEvent.stopPropagation(e); MAP.planPinned = !MAP.planPinned; syncPlan(); });
      syncPlan();
    }
    MAP.me.setLatLng(ll); MAP.me.setIcon(planeIcon(s.heading_deg, "#ff8a1f", 30, myAcType(s), !!s.on_ground));
    // the same card as other pilots' (pilot.js): your name, plan, photo, altitude and speed
    if (!MAP.me.getTooltip()) MAP.me.bindTooltip("", { direction: "top", offset: [0, -16], className: "ptip", opacity: 1 });
    if (MAP.me.isTooltipOpen() || !MAP.meTipAt || Date.now() - MAP.meTipAt > 5000) { MAP.meTipAt = Date.now(); MAP.me.setTooltipContent(myTip(s)); }
    if ($("ml-follow").checked) MAP.map.setView(ll, first ? Math.max(MAP.map.getZoom(), 8) : MAP.map.getZoom(), { animate: !first });
  }
}
// ---- a logged flight, with playback
async function showFlightOnMap(f) {
  MAP.flight = f; clearInterval(MAP.liveTimer);
  if (MAP.me) { MAP.map.removeLayer(MAP.me); MAP.me = null; }
  MAP.planPinned = MAP.planHover = false;
  MAP.trail.clearLayers(); MAP.fl.clearLayers();
  $("map-title").textContent = `${f.origin || "—"} → ${f.destination || "—"}`;
  $("flight-card").style.display = "none";
  $("map-sub").textContent = `${esc((f.flight && f.flight.flight) || f.aircraft || "")} · ${hm(f.times.block_min)} · ${fmt(f.distance.flown_nm)} nm`;
  const tr = (f.track || []).filter((p) => p && p[1] !== undefined);
  drawTrail(MAP.fl, tr.map((p) => p[3] === null ? null : p));
  drawPlan(f.flight && f.flight.route_points, f.flight && f.flight.procedures,
    { ...(f.flight || {}), origin_rwy: (f.flight || {}).origin_rwy || f.origin_rwy, destination_rwy: f.destination_rwy || (f.flight || {}).destination_rwy });
  if (tr.length) MAP.map.fitBounds(L.latLngBounds(tr.map((p) => [p[1], p[2]])).pad(0.15));
  // departure & landing markers with their stats
  const pin = (ll, label, html) => L.marker(ll, { icon: L.divIcon({ className: "", iconSize: [14, 14],
    html: `<div style="width:14px;height:14px;border-radius:50%;background:#ff8a1f;border:2px solid #fff;box-shadow:0 0 0 2px rgba(0,0,0,.3)" title="${label}"></div>` }) })
    .bindPopup(html).addTo(MAP.fl);
  if (f.departure_id) {
    const d = await (await fetch(`/api/departures/${f.departure_id}`)).json();
    if (d.liftoff) pin([d.liftoff.lat, d.liftoff.lon], "departure", `<b>${t("Departure")}</b> ${esc([d.runway && d.runway.airport, d.runway && d.runway.ident].filter(Boolean).join(" "))}<br>
      ${t("Rotation")} ${fmt(d.rotation.rotation_rate_dps, 1)}°/s · Vr ${fmt(d.rotation.vr_kt)} kt<br>${t("Score")} <b>${d.score.grade}</b> ${d.score.total}<br>
      <a href="#" onclick="openDeparture(${d.id});return false">${t("View analysis")}</a>`);
  }
  if (f.landing_id) {
    const l = await (await fetch(`/api/landings/${f.landing_id}`)).json();
    if (l.touchdown) pin([l.touchdown.lat, l.touchdown.lon], "landing", `<b>${t("Landing")}</b> ${esc([l.runway && l.runway.airport, l.runway && l.runway.ident].filter(Boolean).join(" "))}<br>
      <b style="color:${vsColor(l.touchdown.vs_fpm)}">${l.touchdown.vs_fpm} fpm</b> at ${fmt(l.touchdown.ias_kt)} kt<br>
      ${t("Wind")} ${fmt(l.touchdown.wind_dir_deg).padStart(3, "0")}° ${fmt(l.touchdown.wind_kt)} kt<br>${fmt(l.touchdown.g_peak, 2)} G · ${t("Score")} <b>${l.score.grade}</b> ${l.score.total}<br>
      <a href="#" onclick="openLanding(${l.id});return false">${t("View analysis")}</a>`);
  }
  setupPlayback(tr);
}
function setupPlayback(tr) {
  stopPlayback();
  const pts = tr.filter((p) => p[3] !== null);
  if (pts.length < 2) { $("map-play").style.display = "none"; return; }
  MAP.play = { pts, t0: pts[0][0], t1: pts.at(-1)[0], t: pts[0][0], on: false, last: 0, marker: null, dist: [0] };
  for (let i = 1; i < pts.length; i++) {
    const a = pts[i - 1], b = pts[i];
    MAP.play.dist.push(MAP.play.dist[i - 1] + MAP.map.distance([a[1], a[2]], [b[1], b[2]]) / 1852);
  }
  $("map-play").style.display = "";
  $("mp-scrub").oninput = () => { const P = MAP.play; P.t = P.t0 + (P.t1 - P.t0) * $("mp-scrub").value / 1000; drawPlayback(); };
  $("mp-play").onclick = () => {
    const P = MAP.play; if (!P) return;
    if (!P.on && P.t >= P.t1) P.t = P.t0;
    P.on = !P.on; $("mp-play").textContent = P.on ? "❚❚" : "▶";
    if (P.on) { P.last = performance.now(); requestAnimationFrame(playLoop); }
  };
  drawPlayback();
}
function stopPlayback() {
  if (MAP.play) { MAP.play.on = false; if (MAP.play.marker) MAP.play.marker.remove(); }
  MAP.play = null; $("mp-play").textContent = "▶";
}
function playLoop(now) {
  const P = MAP.play; if (!P || !P.on) return;
  P.t = Math.min(P.t1, P.t + (now - P.last) / 1000 * +$("mp-speed").value); P.last = now;
  if (P.t >= P.t1) { P.on = false; $("mp-play").textContent = "↺"; }
  drawPlayback();
  if (P.on) requestAnimationFrame(playLoop);
}
function drawPlayback() {
  const P = MAP.play; if (!P) return;
  let i = P.pts.findIndex((p) => p[0] >= P.t); if (i < 1) i = Math.max(1, i === -1 ? P.pts.length - 1 : 1);
  const a = P.pts[i - 1], b = P.pts[i], f = Math.max(0, Math.min(1, (P.t - a[0]) / ((b[0] - a[0]) || 1)));
  const lerp = (k) => a[k] === null || b[k] === null ? (a[k] ?? b[k]) : a[k] + (b[k] - a[k]) * f;
  const ll = [lerp(1), lerp(2)];
  const hdg = (Math.atan2((b[2] - a[2]) * Math.cos(a[1] * Math.PI / 180), b[1] - a[1]) * 180 / Math.PI + 360) % 360;
  const ptype = MAP.flight ? (MAP.flight.flight || {}).aircraft || acTypeFromTitle(MAP.flight.aircraft) : "";
  if (!P.marker) P.marker = L.marker(ll, { icon: planeIcon(hdg, "#ff8a1f", 28, ptype), zIndexOffset: 1000 }).addTo(MAP.fl);   // cleared with the flight
  P.marker.setLatLng(ll); P.marker.setIcon(planeIcon(hdg, "#ff8a1f", 28, ptype));
  const el = P.t - P.t0, dist = P.dist[i - 1] + (P.dist[i] - P.dist[i - 1]) * f, fuel = lerp(5);
  $("mp-read").innerHTML = [[t("Elapsed"), hm(el / 60)], [t("Altitude"), `${Math.round(lerp(3)).toLocaleString()} ft`], ["GS", `${Math.round(lerp(4))} kt`],
    [t("Distance"), `${Math.round(dist)} nm`], fuel ? [t("Fuel"), fmtW(fuel)] : null].filter(Boolean)
    .map(([k, v]) => `<div><small>${k}</small><b>${v}</b></div>`).join("");
  $("mp-scrub").value = Math.round(1000 * el / ((P.t1 - P.t0) || 1));
}
async function openFlightMap(id) {
  const f = await (await fetch(`/api/flights/${id}`)).json();
  MAP.flight = f; showView("map");
}
// ---- flight deck (start a flight / follow it)
const FC = { mode: null, wx: { key: "", at: 0, data: {} } };
// mini METARs on the flight card: wind, QNH and temperature for the performance page (departure while you're on the
// ground, the destination always), from the EFB's live METARs, refreshed every 5 minutes
function fcWx(f, s, dest) {
  const ids = [s && s.on_ground && f.origin && f.origin !== dest ? f.origin : null, dest].filter(Boolean);
  if (!ids.length) return "";
  const key = ids.join(",");
  if ((key !== FC.wx.key || Date.now() - FC.wx.at > 300000) && !FC.wx.busy) {
    FC.wx.busy = true; FC.wx.key = key; FC.wx.at = Date.now();
    fetch(`/api/efb/metar?ids=${key}`).then((r) => r.json()).then((d) => { FC.wx.data = { ...FC.wx.data, ...(d.metars || {}) }; renderFlightCard(); })
      .catch(() => {}).finally(() => { FC.wx.busy = false; });
  }
  const rows = ids.map((icao) => {
    const m = FC.wx.data[icao];
    if (!m) return "";
    if (!m.raw) return `<div class="fc-wx"><b>${esc(icao)}</b><span class="sub">${t("No METAR")}</span></div>`;
    const w = m.wind, pad3 = (n) => String(n).padStart(3, "0");
    const wind = !w ? "—" : w.spd === 0 ? t("Calm") : `${w.dir === null ? "VRB" : pad3(w.dir) + "°"}/${w.spd}${w.gust ? "G" + w.gust : ""} kt`;
    const hasQ = m.qnh_hpa !== null && m.qnh_hpa !== undefined;
    // the QNH in the unit the airport reports it (hPa, or inHg in North America); the other unit and the dew point on hover
    const qnh = !hasQ ? "—" : m.qnh_unit === "inHg" ? m.qnh_inhg.toFixed(2) : String(m.qnh_hpa);
    const temp = m.temp === null || m.temp === undefined ? "—" : `${m.temp}°C`;
    const more = [hasQ ? (m.qnh_unit === "inHg" ? `QNH ${m.qnh_hpa} hPa` : `QNH ${m.qnh_inhg.toFixed(2)} inHg`) : "",
      m.dew !== null && m.dew !== undefined ? `${t("Dew point")} ${m.dew}°C` : ""].filter(Boolean).join(" · ");
    return `<div class="fc-wx" title="${esc(m.raw + (more ? "\n" + more : ""))}"><b>${esc(icao)}</b>
      <span><small>${t("Wind")}</small>${wind}</span><span><small>QNH${hasQ && m.qnh_unit === "inHg" ? " inHg" : ""}</small>${qnh}</span>
      <span><small>${t("Temp")}</small>${temp}</span></div>`;
  }).join("");
  return rows ? `<div class="fc-wxs">${rows}</div>` : "";
}
const lsGet = (k) => { try { return localStorage.getItem(k); } catch (e) { return null; } };
const lsSet = (k, v) => { try { localStorage.setItem(k, v); } catch (e) {} };
function nmBetween(a, b) {
  const R = Math.PI / 180, dLa = (b[0] - a[0]) * R, dLo = (b[1] - a[1]) * R;
  const h = Math.sin(dLa / 2) ** 2 + Math.cos(a[0] * R) * Math.cos(b[0] * R) * Math.sin(dLo / 2) ** 2;
  return 2 * 3440.065 * Math.asin(Math.sqrt(Math.min(1, h)));
}
// the card's live numbers, also refreshed from every telemetry sample so they match the top bar
const fcAlt = (s) => s ? (s.on_ground ? "GND" : Math.round(s.alt_ft).toLocaleString() + " ft") : "—";
const fcGs = (s) => s ? Math.round(s.gs_kt) + " kt" : "—";
const fcVs = (s) => s ? Math.round(s.vs_fpm) + " fpm" : "—";
// a small "add-on scenery installed" mark next to an airport
function scBadge(icao) { return sceneryFor(icao) ? `<span class="sc-badge" title="${esc(sceneryTitle(icao))}">${t("SCN")}</span>` : ""; }
// airports you have add-on scenery for, on the map
function sceneryLayerSync() {
  if (!MAP.map || !MAP.scenery) return;
  MAP.scenery.clearLayers();
  if (!$("ml-scenery").checked) return;
  for (const [icao, pk] of Object.entries(SCENERY.airports || {})) {
    const p = pk.find((x) => x.lat != null && x.lon != null);
    if (!p) continue;
    L.circleMarker([p.lat, p.lon], { radius: 4.5, color: "#16a34a", weight: 2, fillColor: "#4ade80", fillOpacity: .85, pane: "markerPane" })
      .bindTooltip(`<b>${esc(icao)}</b> · ${esc(pk.map((x) => x.title).join(", "))}<br><span class="sub">${esc([...new Set(pk.map((x) => x.sim))].join(", "))}</span>`,
        { direction: "top", offset: [0, -4] }).on("click", (e) => { L.DomEvent.stopPropagation(e); openAirport(icao); }).addTo(MAP.scenery);
  }
}
// how often you've flown this route before: "3rd time on this route · last 12 Nov · best A 92"
// a seasonal event you're working towards: how far you are, and whether this destination would count
function fcEvent(dest) {
  const e = ((typeof badges !== "undefined" && badges.events) || []).find((x) => x.running && !x.unlocked_at);
  if (!e) return "";
  const d = (dest || "").toUpperCase(), fresh = d && !e.airports.list.includes(d);
  return `<div class="fc-hist fc-ev" title="${esc(tEvent(e).desc)}"><span>${e.icon} ${esc(tEvent(e).name)}</span>
    <span class="sub">· ${Math.min(e.airports.have, e.airports.need)}/${e.airports.need} ${t("airports")} · ${Math.min(e.countries.have, e.countries.need)}/${e.countries.need} ${t("countries")}</span>
    ${d ? `<span class="${fresh ? "ok" : "sub"}">· ${esc(d)} ${fresh ? t("counts") : t("already visited")}</span>` : ""}</div>`;
}
function fcRouteHist(f, dest) {
  const o = (f.origin || "").toUpperCase(), d = (dest || "").toUpperCase();
  if (!o || !d || o === d) return "";
  const key = o + "-" + d;
  if (!FC.rh || FC.rh.key !== key || Date.now() - FC.rh.at > 600000) {
    FC.rh = { key, at: Date.now(), data: FC.rh && FC.rh.key === key ? FC.rh.data : null };
    fetch(`/api/flights/route-history?from=${encodeURIComponent(o)}&to=${encodeURIComponent(d)}`).then((r) => r.json())
      .then((h) => { if (FC.rh && FC.rh.key === key) { FC.rh.data = h; renderFlightCard(); } }).catch(() => {});
  }
  const h = FC.rh.data;
  if (!h) return "";
  const n = h.count;
  if (!n) return `<div class="fc-hist"><span>✨ ${t("Your first time on this route")}</span>${h.back ? `<span class="sub">· ${t("flown the other way")} ${h.back}×</span>` : ""}</div>`;
  const nth = n + 1;
  const ord = (LANG || "en") === "en" ? nth + (nth % 100 >= 11 && nth % 100 <= 13 ? "th" : ["th", "st", "nd", "rd"][nth % 10] || "th") : nth + ".";
  const last = h.last ? new Date(h.last).toLocaleDateString(undefined, { day: "numeric", month: "short", year: new Date(h.last).getFullYear() !== new Date().getFullYear() ? "numeric" : undefined }) : "";
  return `<div class="fc-hist" data-route-hist="${esc(o)}:${esc(d)}" title="${t("Show these flights in your logbook")}">
    <span>🔁 ${(LANG || "en") === "en" ? `${ord} ${t("time on this route")}` : `${t("Flown before")}: ${n}×`}</span>
    ${last ? `<span class="sub">· ${t("last")} ${esc(last)}</span>` : ""}
    ${h.best_grade ? `<span class="sub">· ${t("best")} <b style="color:${scoreColor(h.best_score)}">${esc(h.best_grade)}</b> ${h.best_score}</span>` : ""}
    ${h.avg_block_min ? `<span class="sub">· ${t("avg")} ${fmtMin(h.avg_block_min)}</span>` : ""}</div>`;
}
function renderFlightCard(force) {
  if (typeof ratcShow === "function" && $("ratc")) ratcShow();
  const card = $("flight-card");
  if (!card || MAP.flight) return;
  if (FC.menuOpen && !force) return;                       // keep the options menu steady while it's open
  if (FC.holding) return;                                  // you're holding End flight: don't swap the button out
  const ae = document.activeElement;
  if (!force && ae && ae.closest && ae.closest("#flight-card .dep-ed")) return;   // you're choosing a runway or typing a SID
  const f = (appInfo || {}).flight, s = MAP.lastSample, connected = !!s && /Connected|Demo/.test(MAP.lastStatus || "");
  const free = lsGet("flare.free") === "1";
  const mode = FC.mode === "plan" ? "plan" : f ? "active" : free ? "free" : "start";
  if (mode === "active" && fcAcEditing(f) && $("fa-go") && !force) return;    // you're changing the aircraft
  if (mode === "plan" && $("fp-go") && !force) return;    // don't wipe the form you're typing in (the map polls every 3 s)
  if (mode === "start" && FC.textOpen && $("fc-text-go") && !force) return;   // nor the route you're typing
  if (mode !== "start") fcSbStop();                        // a plan arrived (or you chose another way): stop waiting
  card.classList.toggle("mini", lsGet("flare.fcmin") === "1" && mode !== "start" && mode !== "plan");
  const head = (title, sub) => `<div class="fc-head"><span class="fc-dot ${connected ? "on" : ""}" title="${esc(t(MAP.lastStatus || "Waiting for the simulator…"))}"></span>
    <div class="grow"><b>${title}</b>${sub ? `<div class="sub" style="font-size:12px">${sub}</div>` : ""}</div>
    ${mode !== "plan" ? `<button class="hbtn" id="fc-opts" title="${t("Flight options")}" aria-haspopup="menu">⋯</button>` : ""}
    ${mode === "active" || mode === "free" ? `<button class="hbtn" id="fc-min" title="${t("Minimise")}">${card.classList.contains("mini") ? "▾" : "▴"}</button>` : ""}</div>`;
  if (mode === "start") {
    const sb = ((appInfo || {}).settings || {}).simbrief_user, sbs = (appInfo || {}).simbrief_status || "idle";
    const sbErr = sbs.startsWith("error") ? sbs.replace(/^error: /, "") : "";
    const opt = (id, ic, title, sub, cls = "") => `<button class="fc-opt${cls}" id="${id}"><span class="ic">${ic}</span><span><b>${title}</b><small>${sub}</small></span></button>`;
    card.innerHTML = head(t("New flight"), connected ? t("Simulator connected") : t(MAP.lastStatus || "Waiting for the simulator…")) + `<div class="fc-body">
      <p class="fc-intro">${t("Flare starts tracking by itself the moment you move — choose how you'd like to fly:")}</p>
      ${opt("fc-sb", "📄", t("Import from SimBrief"), sbs === "fetching" ? t("Importing from SimBrief…")
        : sbErr ? `<span class="bad">${esc(t(sbErr))}</span> · ${t("Try again?")}`
        : sb ? `${t("Import the latest plan for")} ${esc(sb)}` : t("Add your SimBrief username to import plans"))}
      ${FC.sbWait ? `<div class="fc-wait"><span class="spin"></span><div class="grow"><b>${t("Waiting for your SimBrief plan…")}</b>
          <small>${t("Generate it on SimBrief: Flare imports it as soon as it's ready.")}</small></div>
          <button class="btn" id="fc-sb-now">${t("Check now")}</button><button class="btn" id="fc-sb-stop">${t("Stop")}</button></div>`
        : opt("fc-sbplan", "🧭", t("Plan on SimBrief"), t("Build a new plan on SimBrief.com — Flare picks it up when it's done"))}
      <div class="fc-or"><span>${t("or")}</span></div>
      <div class="fc-opt-pair">
        ${opt("fc-file", "📁", t("Import a file"), ".pln, .fms, .lnmpln…")}
        ${opt("fc-text", "⌨️", t("Enter a text route"), t("Paste or type it"))}</div>
      <input type="file" id="fc-file-in" accept=".pln,.fms,.lnmpln,.flp,.fpl,.txt,.rte,.xml" style="display:none">
      <div id="fc-text-box" class="fc-text-box" style="${FC.textOpen ? "" : "display:none"}">
        <textarea id="fc-text-in" class="wiz-input" rows="3" spellcheck="false" placeholder="EGLL CPT3F CPT UL9 KONAN UL607 ... EIDW">${esc(FC.textVal || "")}</textarea>
        <div class="row"><button class="btn primary" id="fc-text-go">${t("Use this route")}</button><button class="btn" id="fc-text-no">${t("Cancel")}</button></div></div>
      ${opt("fc-plan", "✏️", t("Plan it here"), t("Callsign, aircraft, airports and route"))}
      ${opt("fc-free", "🛫", t("Just fly"), t("Track the flight without a plan"))}
      ${opt("fc-party", "👥", t("Join a flight party"), t("Fly together using a party code"))}
      <div id="fc-party-box" style="display:none" class="row"><input id="fc-code" class="wiz-input" maxlength="6" placeholder="${t("Code")}" style="flex:1">
        <button class="btn primary" id="fc-join">${t("Join")}</button></div>
      <div class="msg" id="fc-msg">${FC.msg ? esc(FC.msg) : ""}</div></div>`;
    $("fc-sb").onclick = async () => {
      if (!sb) { $("modal").classList.add("show"); loadApp(); return; }
      FC.msg = ""; $("fc-msg").textContent = t("Importing from SimBrief…"); renderApp(await post("/api/simbrief/fetch", {}));
    };
    if ($("fc-sbplan")) $("fc-sbplan").onclick = () => sbPlan(null);
    if ($("fc-sb-now")) $("fc-sb-now").onclick = () => fcSbPoll();
    if ($("fc-sb-stop")) $("fc-sb-stop").onclick = () => { fcSbStop(); renderFlightCard(true); };
    $("fc-file").onclick = () => $("fc-file-in").click();
    $("fc-file-in").onchange = () => {
      const file = $("fc-file-in").files[0]; if (!file) return;
      if (file.size > 2000000) { $("fc-msg").textContent = t("That file is too big for a flight plan"); return; }
      const rd = new FileReader();
      rd.onload = async () => fcUsePlan(await post("/api/plan/parse", { name: file.name, text: String(rd.result || "") }), file.name);
      rd.readAsText(file);
    };
    $("fc-text").onclick = () => { FC.textOpen = true; $("fc-text-box").style.display = ""; $("fc-text-in").focus(); };
    $("fc-text-in").oninput = () => { FC.textVal = $("fc-text-in").value; };
    $("fc-text-no").onclick = () => { FC.textOpen = false; renderFlightCard(true); };
    $("fc-text-go").onclick = async () => fcUsePlan(await post("/api/plan/parse", { text: $("fc-text-in").value }), "");
    $("fc-text-in").onkeydown = (e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) $("fc-text-go").click(); };
    $("fc-plan").onclick = () => { FC.mode = "plan"; renderFlightCard(); };
    wireFcMenu(null, connected, false);
    $("fc-free").onclick = () => { lsSet("flare.free", "1"); renderFlightCard(); };
    $("fc-party").onclick = () => { $("fc-party-box").style.display = ""; $("fc-code").focus(); };
    $("fc-join").onclick = async () => { const r = await post("/api/premium/party", { action: "join", code: $("fc-code").value });
      $("fc-msg").textContent = r.error ? t(r.error) : `${t("You've joined")} ${r.party && r.party.name}`; if (!r.error) { PREM = r; renderParty(); pollNetworks(); } };
    return;
  }
  if (mode === "plan") {
    const g = FC.prefill || f || {};
    if (FC.acId === undefined) FC.acId = g.hangar_id || null;
    const from = FC.prefill && FC.prefill.format ? `<div class="fc-from">${FC.prefill.file ? "📁 " + esc(FC.prefill.file) : "⌨️ " + t("Your route")}
      ${FC.prefill.waypoints && FC.prefill.waypoints.length ? ` · ${FC.prefill.waypoints.length} ${t("waypoints")}` : ""}
      ${!g.origin || !g.destination ? ` · <span class="bad">${t("Add the airports it doesn't say")}</span>` : ""}</div>` : "";
    card.innerHTML = head(t("Plan your flight"), "") + `<div class="fc-body">${from}${acPicker()}<div class="fc-form">
      <input class="wiz-input" id="fp-callsign" placeholder="${t("Callsign")}" maxlength="10" value="${esc(g.callsign || "")}">
      <input class="wiz-input" id="fp-aircraft" placeholder="${t("Type")} (A20N)" maxlength="4" value="${esc(g.aircraft || "")}">
      <input class="wiz-input" id="fp-origin" placeholder="${t("From")} (EGJJ)" maxlength="4" value="${esc(g.origin || "")}">
      <input class="wiz-input" id="fp-destination" placeholder="${t("To")} (EGLL)" maxlength="4" value="${esc(g.destination || "")}">
      <input class="wiz-input" id="fp-alternate" placeholder="${t("Alternate")}" maxlength="4" value="${esc(g.alternate || "")}">
      <input class="wiz-input" id="fp-cruise" placeholder="${t("Cruise")} (FL360)" maxlength="5" value="${g.cruise_alt ? "FL" + Math.round(g.cruise_alt / 100) : ""}">
      <input class="wiz-input" id="fp-registration" placeholder="${t("Registration")}" maxlength="10" value="${esc(g.registration || "")}">
      <input class="wiz-input" id="fp-sched_out" placeholder="${t("Off blocks")} (UTC) 16:30" maxlength="5" value="${g.sched_out ? new Date(g.sched_out * 1000).toISOString().slice(11, 16) : ""}">
      <input class="wiz-input" id="fp-sched_in" placeholder="${t("On blocks")} (UTC) 19:30" maxlength="5" value="${g.sched_in ? new Date(g.sched_in * 1000).toISOString().slice(11, 16) : ""}">
      <select class="wiz-input" id="fp-net"><option value="">${t("Offline")}</option>${Object.entries(NETWORKS).map(([k, n]) =>
        `<option value="${k}" ${(g.net || ((appInfo || {}).settings || {}).network || "") === k ? "selected" : ""}>${n}</option>`).join("")}</select>
      <input class="wiz-input full" id="fp-route" placeholder="${t("Route (optional)")}" value="${esc(g.route || "")}"></div>
      <div class="fc-actions" style="margin-top:12px"><button class="btn primary" id="fp-go">${t("Start flight")}</button>
        <button class="btn" id="fp-sb" title="${t("Open these details on SimBrief to build a full plan")}">🧭 ${t("Plan on SimBrief")}</button>
        <button class="btn" id="fp-back">${t("Back")}</button></div>
      <div class="msg" id="fp-msg"></div></div>`;
    $("fp-back").onclick = () => { FC.mode = null; FC.prefill = null; FC.acId = undefined; renderFlightCard(); };
    $("fp-go").onclick = async () => {
      const val = (id) => $("fp-" + id).value;
      await post("/api/settings", { network: val("net") });
      const r = await post("/api/flight/manual", { callsign: val("callsign"), aircraft: val("aircraft"), origin: val("origin"), destination: val("destination"),
        alternate: val("alternate"), cruise_alt: val("cruise"), registration: val("registration"), route: val("route"), hangar_id: FC.acId || null,
        sched_out: val("sched_out"), sched_in: val("sched_in"), waypoints: fpWaypoints(val("origin"), val("destination")) });
      if (r.error) { $("fp-msg").textContent = t(r.error); return; }
      FC.mode = null; FC.prefill = null; FC.acId = undefined; lsSet("flare.free", "0"); loadApp();
    };
    $("fp-sb").onclick = () => {
      const val = (id) => $("fp-" + id).value.trim();
      sbPlan({ orig: val("origin"), dest: val("destination"), type: val("aircraft"), altn: val("alternate"), route: val("route"),
        reg: val("registration"), callsign: val("callsign"), fl: (val("cruise").replace(/\D/g, "") || "") });
    };
    wireAcPicker();
    return;
  }
  // a flight in progress (with a plan, or "just fly")
  const dv = MAP.lastDiversion, pts = (f && f.route_points) || [];
  const dest = dv ? [dv.lat, dv.lon] : pts.length ? [pts[pts.length - 1][1], pts[pts.length - 1][2]] : null;
  const orig = pts.length ? [pts[0][1], pts[0][2]] : null;
  const here = s ? [s.lat, s.lon] : null;
  // along the planned route (and, with a SimBrief plan, its planned times) rather than straight to the destination
  const ofpLog = f && typeof OFP !== "undefined" && OFP.data && OFP.id === String(f.id) ? OFP.data.navlog : null;
  const ttg = dest && here ? rgTimeToGo({ here, dest, gs: s && s.gs_kt, alt: s && s.alt_ft,
    route: pts.map((p) => [p[1], p[2]]), navlog: ofpLog }) : null;
  const toGo = ttg ? ttg.nm : dest && here ? nmBetween(here, dest) : null;
  const total = pts.length > 1 && !dv ? pts.reduce((n, p, i) => i ? n + nmBetween([pts[i - 1][1], pts[i - 1][2]], [p[1], p[2]]) : 0, 0)
    : orig && dest ? nmBetween(orig, dest) : null;
  const pct = toGo !== null && total ? Math.max(0, Math.min(100, 100 * (1 - toGo / total))) : 0;
  const ete = ttg && s && s.gs_kt > 50 ? ttg.secs / 60 : null;
  const tod = toGo !== null && s && !s.on_ground ? toGo - ((s.alt_ft / 1000) * 3 + 5) : null;
  const destId = dv ? dv.icao : f ? f.destination : "";
  const title = f ? esc(f.callsign || f.flight || t("Your flight")) : t("Free flight");
  const sub = f ? `<button class="fc-ac" id="fc-ac" title="${t("Change aircraft")}">${esc([f.aircraft, f.registration].filter(Boolean).join(" · ")) || t("Add aircraft")} ✎</button>`
    : t("Tracking without a plan");
  const stat = (k, v, id) => `<div><b${id ? ` id="${id}"` : ""}>${v}</b><small>${t(k)}</small></div>`;
  const net = ((appInfo || {}).settings || {}).network;
  const landed = (MAP.landings || []).length > 0;                    // touched down on this trail: there's a flight to log
  const notStarted = !connected || (s.on_ground && s.gs_kt < 30 && !landed);   // still at the gate (or the sim isn't running)
  const procs = f ? planProcs(f) : [];
  // which rows the card asks for: departure while you're still on the ground, arrival as you get near
  // (within 250 nm, or descending); ✎ opens both
  const preDeparture = !s || (s.on_ground && s.gs_kt < 40);
  const nearArrival = s && !s.on_ground && ((toGo !== null && toGo < 250) || s.vs_fpm < -800);
  FC.closed = FC.closed || {};
  const peSides = !f || !f.origin ? [] : FC.procEdit ? ["dep", "arr"]
    : [preDeparture && FC.closed.dep !== f.id && sideMissing(f, "dep") ? "dep" : null,
       nearArrival && FC.closed.arr !== f.id && sideMissing(f, "arr") ? "arr" : null].filter(Boolean);
  // your aircraft's photo across the top of the card (from the hangar)
  const acPh = f ? (HG.list || []).find((a) => (f.hangar_id && a.id === f.hangar_id) || (f.registration && a.registration === f.registration)) : null;
  // load the hangar once, then look again while the photo is still being fetched: every 3 s while the aircraft has
  // only just been added (or Flare hasn't looked it up yet), every 15 s after that
  const acPending = !acPh || (!acPh.photo && !acPh.photo_note && !acPh.photo_checked);
  if (f && (f.hangar_id || f.registration) && !FC.hgLoading
      && (!HG.list || (!(acPh && acPh.photo) && Date.now() - HG.at > (acPending ? 3000 : 15000)))) {
    FC.hgLoading = true;
    loadHangar(true).then(async () => {
      // Planespotters turned Flare away: ask from the window here too, as the hangar page does, so the photo
      // shows on the map straight away instead of only after a visit to the hangar
      const a = (HG.list || []).find((x) => (f.hangar_id && x.id === f.hangar_id) || (f.registration && x.registration === f.registration));
      if (a && !a.photo && !a.image && a.registration && psBlocked(a) && !PS_TRIED.has(a.id)) {
        const b = await photoFromWindow(a);
        if (b && b.photo && HG.list) HG.list = HG.list.map((x) => (x.id === b.id ? { ...x, ...b } : x));
      }
      FC.hgLoading = false; renderFlightCard();
    }); }
  const photo = acPh && acPh.photo && !card.classList.contains("mini")
    ? `<div class="fc-photo" style="${hgImage(acPh)}">${photoCredit(acPh)}</div>` : "";
  card.innerHTML = photo + head(title, sub) + `<div class="fc-body">
    ${MAP.paused ? `<div class="fc-paused">⏸ ${t("Tracking is paused — nothing is being logged. Resume it from the ⋯ menu.")}</div>` : ""}
    ${fcAcEditing(f) ? fcAcEditor(f) : ""}
    ${f ? `<div class="fc-route"><div class="ap">${esc(f.origin || "—")}${scBadge(f.origin)}<small>${esc((f.origin_name || "").slice(0, 18))}</small></div>
      <div class="fc-track"><div class="line"></div><div class="done" style="width:${pct}%"></div><div class="pl" style="left:${pct}%">✈</div></div>
      <div class="ap" style="text-align:right">${scBadge(destId)}${esc(destId || "—")}<small>${dv ? t("Diversion") : esc((f.destination_name || "").slice(0, 18))}</small></div></div>` : ""}
    ${f ? fcTimes(f, ete, s) : ""}
    ${f ? fcRouteHist(f, destId) : ""}
    ${fcEvent(destId)}
    ${f && f.origin ? `<div class="fc-procs">${fcProcChips(f, procs)}
      ${peSides.length ? "" : `<button class="fc-depbtn" id="fc-pe-edit" title="${t("Choose runways, SID and STAR")}">${sideMissing(f, "dep") || sideMissing(f, "arr") ? "+ " + t("Runways & procedures") : "✎"}</button>`}</div>` : ""}
    ${f && f.destination && !dv ? fcMinimums(f) : ""}
    ${peSides.length ? procEditor(f, "fc", peSides) : ""}
    ${f ? fcNetLine() : ""}
    ${f ? fcWx(f, s, destId) : ""}
    <div class="fc-stats">
      ${stat("Altitude (MSL)", fcAlt(s), "fc-alt")}
      ${stat("Ground speed", fcGs(s), "fc-gs")}
      ${stat("V/S", fcVs(s), "fc-vs")}
      ${stat("To go", toGo !== null ? Math.round(toGo).toLocaleString() + " nm" : "—")}
      ${stat("Time to go", ete !== null ? fmtMin(ete) : "—")}
      ${stat("Top of descent", tod === null ? "—" : tod > 0 ? Math.round(tod) + " nm" : t("Descend"))}</div>
    <div class="fc-actions">
      ${f ? `<button class="btn" id="fc-efb">📋 EFB</button><button class="btn" id="fc-divert">${t("Divert")}</button>` : `<button class="btn primary" id="fc-addplan">${t("Add a plan")}</button>`}
      ${f && net ? `<button class="btn" id="fc-prefile">${t("Prefile")} ${NETWORKS[net]}</button>` : ""}
      <button class="btn" id="fc-notes">📝 ${t("Notes")}</button>
      <button class="btn${((appInfo || {}).settings || {}).hold_to_end === false ? "" : " hold-btn"}" id="fc-end" title="${t("Hold to end")}"><span>${notStarted ? "✕ " + t("Cancel flight") : t("End flight")}</span></button></div>
    <div class="msg" id="fc-msg">${connected ? "" : t("Waiting for the simulator — your flight is logged automatically from block-off to block-on.")}</div></div>`;
  if ($("fc-min")) $("fc-min").onclick = () => { lsSet("flare.fcmin", card.classList.contains("mini") ? "0" : "1"); renderFlightCard(); };
  wireFcMenu(f, connected, notStarted);
  if ($("fc-ac")) $("fc-ac").onclick = () => fcAcOpen(f);
  if ($("fa-go")) wireFcAcEditor();
  if ($("fc-efb")) $("fc-efb").onclick = () => showView("efb");
  if ($("fc-divert")) $("fc-divert").onclick = async () => {
    const icao = prompt(t("Divert to which airport? (ICAO)"), (f && f.alternate) || "");
    if (!icao) return;
    const r = await post("/api/efb/divert", { icao });
    $("fc-msg").textContent = r.error ? t(r.error) : `${t("Diverting to")} ${r.diversion.icao}`;
  };
  if ($("fc-prefile")) $("fc-prefile").onclick = () => prefile(f, net, $("fc-msg"));
  if ($("fc-addplan")) $("fc-addplan").onclick = () => { FC.mode = "plan"; renderFlightCard(); };
  $("fc-notes").onclick = () => $("btn-notes").click();
  card.querySelectorAll(".fct-sched").forEach((el) => el.onclick = () => { FC.schedEdit = true; renderFlightCard(true); $("fs-out").focus(); });
  if ($("fs-go")) {
    $("fs-cancel").onclick = () => { FC.schedEdit = false; renderFlightCard(true); };
    $("fs-go").onclick = async () => {
      const r = await post("/api/flight/schedule", { sched_out: $("fs-out").value, sched_in: $("fs-in").value });
      if (r.error) { $("fs-msg").textContent = t(r.error); return; }
      FC.schedEdit = false; renderApp(r); renderFlightCard(true);
    };
  }
  const rh = card.querySelector("[data-route-hist]");
  if (rh) rh.onclick = () => { const [o, d] = rh.dataset.routeHist.split(":"); showView("home"); if (logTab !== "flights") showLogTab("flights");
    setLogQuery(`from:${o} to:${d}`); $("log-q").scrollIntoView({ block: "center" }); };
  if ($("fc-pe-edit")) $("fc-pe-edit").onclick = () => { FC.procEdit = true; renderFlightCard(true); };
  if ($("fc-pe-go")) wireProcEditor(f, "fc", peSides, () => renderFlightCard(true));
  const endNow = async () => {
    lsSet("flare.free", "0"); FC.mode = null;
    try { renderApp(await post("/api/flight/end", {})); } catch (e) { /* Flare stopped: nothing to end */ }
    renderFlightCard();
  };
  // End flight is held for 0.8 s, so a stray click can't end a flight; a short click says how.
  // Settings → In flight can turn the hold off: then one click ends it.
  if (((appInfo || {}).settings || {}).hold_to_end === false) {
    $("fc-end").title = ""; $("fc-end").onclick = endNow;
  } else holdToConfirm($("fc-end"), HOLD_END_MS, endNow, () => {
    $("fc-msg").textContent = notStarted ? t("Hold the button to cancel the flight.")
      : landed ? t("Hold the button to end the flight. Flare logs it and clears the plan.")
      : t("Hold the button to end the flight. You haven't landed yet, so it won't be logged.");
  });
  FC.endConfirm = async () => {                              // from the ⋯ menu: ask instead
    if (!confirm(notStarted ? t("Cancel this flight? Flare clears the plan.")
      : landed ? t("End this flight? Flare logs it now and clears the plan.")
      : t("End this flight? You haven't landed yet, so it won't be logged. Flare clears the plan."))) return;
    endNow();
  };
}

// ---- change the aircraft of the flight in progress (its registration and type); the rest of the plan stays
const fcAcEditing = (f) => !!f && FC.acEdit === (f.id || "-");
function fcAcOpen(f) {
  FC.acEdit = f.id || "-"; lsSet("flare.fcmin", "0"); renderFlightCard(true);
  if ($("fa-reg")) { $("fa-reg").focus(); $("fa-reg").select(); }
}
function fcAcEditor(f) {
  return `<div class="dep-ed"><b style="flex-basis:100%">${t("Change aircraft")}</b>
    <label>${t("Registration")}<input class="wiz-input" id="fa-reg" maxlength="10" list="fa-list" autocomplete="off" spellcheck="false" value="${esc(f.registration || "")}"></label>
    <label>${t("Aircraft type")}<input class="wiz-input" id="fa-type" maxlength="4" style="width:80px" autocomplete="off" spellcheck="false" placeholder="A20N" value="${esc(f.aircraft || "")}"></label>
    <datalist id="fa-list">${(HG.list || []).map((a) => `<option value="${esc(a.registration)}">${esc(acLine(a))}</option>`).join("")}</datalist>
    <div class="pe-act"><button class="btn primary" id="fa-go">${t("Set")}</button><button class="btn" id="fa-cancel">${t("Cancel")}</button></div>
    <div class="msg" id="fa-msg" style="flex-basis:100%;margin:0"></div></div>`;
}
function wireFcAcEditor() {
  const reg = $("fa-reg"), type = $("fa-type");
  const close = () => { FC.acEdit = null; renderFlightCard(true); };
  reg.oninput = () => {                                     // one from your hangar brings its type along
    const a = (HG.list || []).find((x) => x.registration === reg.value.trim().toUpperCase());
    if (a && a.type) type.value = a.type;
  };
  $("fa-cancel").onclick = close;
  $("fa-go").onclick = async () => {
    const r = await post("/api/flight/aircraft", { registration: reg.value, aircraft: type.value });
    if (r.error) { $("fa-msg").textContent = t(r.error); return; }
    HG.list = null; renderApp(r); close();
  };
  for (const el of [reg, type]) el.onkeydown = (e) => { if (e.key === "Enter") $("fa-go").click(); else if (e.key === "Escape") close(); };
}

// ---- other ways in to a plan: a flight plan file, a typed route, or one built on SimBrief now
// the file's own waypoints go with the plan only while its airports are still the ones you start with
function fpWaypoints(o, d) {
  const p = FC.prefill;
  if (!p || !p.waypoints || !p.waypoints.length) return null;
  return (p.origin || "").toUpperCase() === o.trim().toUpperCase() && (p.destination || "").toUpperCase() === d.trim().toUpperCase() ? p.waypoints : null;
}
function fcUsePlan(r, file) {
  if (!r || r.error) { FC.msg = ""; $("fc-msg").textContent = t((r && r.error) || "Couldn't read that flight plan"); return; }
  FC.prefill = { ...r, file, cruise_alt: r.cruise_alt || null };
  FC.textOpen = false; FC.textVal = ""; FC.mode = "plan"; renderFlightCard(true);
}
// SimBrief's own planner, with what you've typed so far filled in (its Dispatch Redirect address)
function sbPlan(fields) {
  const q = new URLSearchParams();
  for (const [k, v] of Object.entries(fields || {})) if (v) q.set(k, String(v).toUpperCase());
  if (q.get("fl") && +q.get("fl") < 1000) q.set("fl", +q.get("fl") * 100);
  const url = "https://dispatch.simbrief.com/options/custom" + (q.toString() ? "?" + q : "");
  if (webNative()) { webAdd(url, false); webToggle(true); } else post("/api/open", { url });
  const sb = ((appInfo || {}).settings || {}).simbrief_user;
  FC.mode = null;
  if (!sb) { FC.msg = t("Add your SimBrief username in Settings so Flare can import the plan when it's ready."); renderFlightCard(true); return; }
  fcSbStop(); FC.msg = "";
  FC.sbWait = { since: Math.floor(Date.now() / 1000) - 5, until: Date.now() + 45 * 60000 };
  FC.sbTimer = setInterval(fcSbPoll, 15000);
  renderFlightCard(true);
}
async function fcSbPoll() {
  const w = FC.sbWait; if (!w) return;
  if (Date.now() > w.until) { fcSbStop(); FC.msg = t("Stopped waiting for SimBrief. Import the plan when it's ready."); renderFlightCard(true); return; }
  try { renderApp(await post("/api/simbrief/fetch", { newer_than: w.since })); } catch (e) { /* try again next time */ }
}
function fcSbStop() {
  if (FC.sbTimer) clearInterval(FC.sbTimer);
  FC.sbTimer = null; FC.sbWait = null;
}

// off blocks and on blocks in real (UTC) time, against the schedule: actual once it's happened, estimated before
// (in the air: the time to go along the plan, ete in minutes, plus the taxi in)
function fcTimes(f, ete, s) {
  const b = MAP.lastBlock || {}, now = Date.now() / 1000;
  const hhmm = (u) => u ? new Date(u * 1000).toISOString().slice(11, 16) : "—";
  const planBlock = f.sched_in && f.sched_out ? f.sched_in - f.sched_out : f.block_min ? f.block_min * 60 : null;
  const off = b.off || null;
  const offEst = off ? null : f.sched_out && f.sched_out > now ? f.sched_out : now;
  let on = b.on || null, onEst = null;
  if (!on) {
    if (b.airborne && ete !== null && s && s.gs_kt > 80) onEst = now + ete * 60 + (f.taxi_in_min || 5) * 60;
    else if (planBlock) onEst = (off || offEst) + planBlock;
  }
  if (FC.schedEdit) return `<div class="fc-times-ed dep-ed"><b>${t("Scheduled times (UTC)")}</b>
    <label>${t("Off blocks")}<input class="wiz-input" id="fs-out" maxlength="5" placeholder="16:30" value="${f.sched_out ? hhmm(f.sched_out) : ""}"></label>
    <label>${t("On blocks")}<input class="wiz-input" id="fs-in" maxlength="5" placeholder="19:30" value="${f.sched_in ? hhmm(f.sched_in) : ""}"></label>
    <div class="pe-act"><button class="btn primary" id="fs-go">${t("Set")}</button><button class="btn" id="fs-cancel">${t("Cancel")}</button></div>
    <div class="msg" id="fs-msg" style="flex-basis:100%;margin:0"></div></div>`;
  const arr = on || onEst;
  const delay = arr && f.sched_in ? Math.round((arr - f.sched_in) / 60) : null;
  const st = delay === null || Math.abs(delay) > 24 * 60 ? null : delay < -5 ? ["Early", "good"] : delay <= 15 ? ["On time", "good"] : ["Late", "bad"];
  const side = (label, actual, est, sched) => `<div class="fct-side"><small>${t(label)} (UTC)</small>
    <b>${actual ? hhmm(actual) : `<span class="est">${t("est")}</span> ${hhmm(est)}`}</b>
    <small class="fct-sched" title="${t("Set scheduled times")}">${t("Scheduled")}: ${f[sched] ? hhmm(f[sched]) : `<u>${t("add")}</u>`}</small></div>`;
  return `<div class="fc-times">${side("Off blocks", off, offEst, "sched_out")}
    <div class="fct-mid"><span class="pl">✈</span>${st ? `<span class="fct-st ${st[1]}"><i></i>${t(st[0])}</span>` : ""}</div>
    <div style="text-align:right">${side("On blocks", on, onEst, "sched_in")}</div></div>`;
}
// the arrival's go-around (published missed-approach) altitude and decision altitude
function fcMinimums(f) {
  const d = missedFor(f.destination, f.destination_rwy);
  if (!d) return "";
  const ft = (v) => Number(v).toLocaleString() + " ft", out = [];
  if (d.pick) out.push(`<span class="ga" title="${esc(missedLabel(d).tip)}">↻ ${t("Go-around")} ${ft(d.pick.alt_ft)}</span>`);
  if (d.da_ft != null) out.push(`<span class="da" title="${esc(t("Decision altitude: runway {0} threshold elevation ({1}) + 200 ft, the standard CAT I decision height. The chart's published minimums can be higher: check it.")
    .replace("{0}", d.runway || d.icao).replace("{1}", ft(d.thr_elev_ft)))}">DA ${ft(d.da_ft)} <small>(DH 200)</small></span>`);
  return out.length ? `<div class="fc-procs fc-mins">${out.join("")}</div>` : "";
}
// the flight card's runway and procedure chips: departure, then a dash, then the arrival in the order you fly it
function fcProcChips(f, procs) {
  const chip = (cls, title, text) => `<span class="${cls}" title="${t(title)}">${esc(text)}</span>`;
  const sid = procs.find((p) => p.kind === "sid"), star = procs.find((p) => p.kind === "star"), app = procs.find((p) => p.kind === "app");
  const dep = [f.origin_rwy && chip("rwy", "Departure runway", "RWY " + f.origin_rwy), sid && chip("sid", "Departure procedure (SID)", "SID " + sid.name)].filter(Boolean);
  const arr = [f.destination_trans && chip("star alt", "STAR transition", "TRANS " + f.destination_trans),
    star && chip("star", "Arrival procedure (STAR)", "STAR " + star.name), f.destination_via && chip("star alt", "Approach transition (VIA)", "VIA " + f.destination_via),
    app && chip("app", "Approach", app.name.replace(/ via .*$/, "")),
    f.destination_rwy && chip("rwy", "Arrival runway", "RWY " + f.destination_rwy)].filter(Boolean);
  return dep.join("") + (dep.length && arr.length ? `<span class="sep">–</span>` : "") + arr.join("");
}
// SIDs and STARs named in a plan: from SimBrief's navlog, or guessed from the first/last word of a typed route
function planProcs(f) {
  if ((f.procedures || []).length) return f.procedures.filter((p) => p.name).map((p) => ({ kind: p.kind, name: p.name }));
  const w = (f.route || "").trim().split(/\s+/).filter(Boolean), isProc = (x) => /^[A-Z]{2,5}\d[A-Z]?$/.test(x || "");
  const out = [];
  if (w.length > 1 && isProc(w[0])) out.push({ kind: "sid", name: w[0] });
  if (w.length > 1 && isProc(w[w.length - 1])) out.push({ kind: "star", name: w[w.length - 1] });
  return out;
}

// ---- flight options menu (⋯ on the flight card)
function wireFcMenu(f, connected, notStarted) {
  const btn = $("fc-opts");
  if (!btn) return;
  btn.onclick = (e) => { e.stopPropagation(); FC.menuOpen ? closeFcMenu() : openFcMenu(f, connected, notStarted); };
}
// a button that acts only once it's been held down for ms (mouse, touch, or Enter/Space); a short press calls short()
const HOLD_END_MS = 800;
function holdToConfirm(btn, ms, done, short) {
  if (!btn) return;
  let timer = null, fired = false;
  btn.style.setProperty("--hold", ms / 1000 + "s");
  const start = (e) => {
    if (timer || (e.button !== undefined && e.button !== 0)) return;
    fired = false; FC.holding = true; btn.classList.add("holding");
    timer = setTimeout(() => { timer = null; fired = true; FC.holding = false; btn.classList.remove("holding"); done(); }, ms);
  };
  const stop = () => {
    if (!timer) return;
    clearTimeout(timer); timer = null; FC.holding = false; btn.classList.remove("holding");
    if (!fired && short) short();
  };
  btn.onpointerdown = (e) => { btn.setPointerCapture && e.pointerId !== undefined && btn.setPointerCapture(e.pointerId); start(e); };
  btn.onpointerup = stop; btn.onpointercancel = stop; btn.onlostpointercapture = stop;
  btn.onkeydown = (e) => { if ((e.key === "Enter" || e.key === " ") && !e.repeat) { e.preventDefault(); start(e); } };
  btn.onkeyup = (e) => { if (e.key === "Enter" || e.key === " ") stop(); };
  btn.onblur = stop;
  btn.onclick = (e) => e.preventDefault();
}
function closeFcMenu() { FC.menuOpen = false; $("flight-card").classList.remove("menu-open"); const m = $("fc-menu"); if (m) m.remove(); renderFlightCard(true); }
document.addEventListener("click", (e) => { if (FC.menuOpen && !e.target.closest("#fc-menu")) closeFcMenu(); });
document.addEventListener("keydown", (e) => { if (e.key === "Escape" && FC.menuOpen) closeFcMenu(); });
function openFcMenu(f, connected, notStarted) {
  FC.menuOpen = true; $("flight-card").classList.add("menu-open");
  const st = (appInfo || {}).settings || {}, prem = !!(PREM && PREM.active);
  const chk = (on) => `<span class="chk ${on ? "on" : ""}">${on ? "✓" : ""}</span>`;
  const simOff = connected ? "" : ` <small>${t("sim not running")}</small>`;
  const m = document.createElement("div");
  m.className = "fc-menu"; m.id = "fc-menu"; m.setAttribute("role", "menu");
  m.innerHTML = `${f ? `<div class="grp">${t("Flight")}</div>
      <button data-a="divert">${t("Report diversion")}</button>
      <button data-a="aircraft">${t("Change aircraft")}</button>
      <button data-a="edit">${t("Edit route")}</button>
      <button data-a="copy">${t("Copy flight plan")}</button>
      <button data-a="end">${notStarted ? t("Cancel flight") : t("End flight")}</button>` : `<div class="grp">${t("Flight")}</div>
      <button data-a="plan">${t("Plan a flight")}</button><button data-a="hangar">${t("Open the hangar")}</button>`}
    <div class="grp">${t("Tracking")}</div>
    <button data-a="pause">${t("Pause tracking")}${chk(MAP.paused)}</button>
    <button data-a="clearmap" title="${t("Remove the trail and landing markers from the live map (your logbook keeps them)")}">${t("Clear map")}</button>
    <div class="grp">${t("Autosave")}</div>
    <button data-a="autosave">${t("Enabled")}${chk(st.autosave !== false)}</button>
    <button data-a="load">${t("Load a flight")}</button>
    <button data-a="save" ${connected && prem ? "" : "disabled"}>${t("Save flight")}${!prem ? ` <small>${t("Premium")}</small>` : simOff}</button>
    <button data-a="settings">${t("Change settings")}</button>
    <div class="grp">${t("Real time sync")}</div>
    <button data-a="sync" ${connected ? "" : "disabled"}>${t("Sync sim to real time")}${simOff}</button>
    <div class="msg" id="fcm-msg" style="padding:0 16px 6px;font-size:12px;color:var(--muted)"></div>`;
  $("flight-card").appendChild(m);
  const msg = (x) => { $("fcm-msg").textContent = x; };
  m.querySelectorAll("button[data-a]").forEach((b) => b.onclick = async (e) => {
    e.stopPropagation();
    const a = b.dataset.a;
    if (a === "divert") {
      const icao = prompt(t("Divert to which airport? (ICAO)"), (f && f.alternate) || "");
      if (!icao) return;
      const r = await post("/api/efb/divert", { icao });
      if (r.error) return msg(t(r.error));
      closeFcMenu(); return;
    }
    if (a === "edit" || a === "plan") { FC.mode = "plan"; FC.prefill = f; FC.acId = f ? f.hangar_id || null : undefined; closeFcMenu(); return; }
    if (a === "aircraft") { closeFcMenu(); fcAcOpen(f); return; }
    if (a === "hangar") { closeFcMenu(); showView("hangar"); return; }
    if (a === "copy") { try { await navigator.clipboard.writeText(planText(f)); msg(t("Copied.")); } catch (err) { msg(t("Couldn't copy.")); } return; }
    if (a === "end") { closeFcMenu(); if (FC.endConfirm) FC.endConfirm(); return; }
    if (a === "clearmap") { await post("/api/live/clear", {}); MAP.trailPts = []; MAP.lastT = null; MAP.tdSig = null; drawTrail(MAP.trail, []);
      drawLandings([]); closeFcMenu(); pollLive(true); return; }
    if (a === "pause") { const r = await post("/api/tracking", { paused: !MAP.paused }); MAP.paused = !!r.paused; closeFcMenu(); return; }
    if (a === "autosave") { renderApp(await post("/api/settings", { autosave: st.autosave === false })); closeFcMenu(); return; }
    if (a === "load") { closeFcMenu(); $("btn-saves").click(); return; }
    if (a === "save") { const r = await post("/api/saves/save", {}); msg(r.error ? t(r.error) : t("Flight saved.")); return; }
    if (a === "settings") { closeFcMenu(); $("btn-settings").click(); return; }
    if (a === "sync") { const r = await post("/api/efb/sync_time", {}); msg(r.error ? t(r.error) : t("Simulator time synced to real time.")); return; }
  });
}

// ---- aircraft picker (plan form) — your hangar, searchable, with "Create new"
const HG = { list: null, at: 0, q: "", sort: lsGet("flare.hgsort") || "reg", active: null };
async function loadHangar(force) {
  if (!force && HG.list && Date.now() - HG.at < 5000) return HG.list;
  try { const d = await (await fetch("/api/hangar")).json(); HG.list = d.aircraft || []; HG.active = d; HG.at = Date.now(); }
  catch (e) { HG.list = HG.list || []; }
  return HG.list;
}
function acLine(a) { return [a.type, a.airline || a.name].filter(Boolean).join(" - "); }
function acPicker() {
  const a = (HG.list || []).find((x) => x.id === FC.acId);
  return `<div class="ac-pick"><button class="ac-btn ${a ? "set" : ""}" id="ac-btn" type="button"><span class="ic">✈</span>
    <span class="grow">${a ? `<b>${esc(a.registration)}</b><small>${esc(acLine(a))}${a.location ? ` · ${t("at")} ${esc(a.location)}` : ""}</small>`
      : `<b>${t("Add aircraft")}</b><small>${t("Choose one from your hangar")}</small>`}</span><span style="color:var(--muted)">▾</span></button>
    <div class="ac-drop" id="ac-drop" style="display:none"></div></div>`;
}
function wireAcPicker() {
  if (!HG.list) { loadHangar().then(() => { if (FC.mode === "plan" && $("ac-btn")) { const keep = $("ac-drop").style.display; refreshAcBtn(); $("ac-drop").style.display = keep; } }); }
  $("ac-btn").onclick = (e) => { e.stopPropagation(); const d = $("ac-drop");
    if (d.style.display === "none") { d.style.display = ""; drawAcDrop(""); } else d.style.display = "none"; };
}
function refreshAcBtn() {
  const wrap = $("ac-btn").parentElement, tmp = document.createElement("div");
  tmp.innerHTML = acPicker(); wrap.replaceWith(tmp.firstElementChild); wireAcPicker();
}
function drawAcDrop(q) {
  const d = $("ac-drop");
  const ql = q.trim().toLowerCase();
  const list = (HG.list || []).filter((a) => !ql || [a.registration, a.type, a.airline, a.name, a.location].join(" ").toLowerCase().includes(ql));
  d.innerHTML = `<input class="wiz-input" id="ac-q" placeholder="${t("Search")}" value="${esc(q)}">
    <button class="it" data-new="1">＋ ${t("Create new")}</button>
    ${FC.acId ? `<button class="it" data-none="1">${t("No aircraft")}</button>` : ""}
    <div class="grp">${t("All aircraft")}</div>
    ${list.map((a) => `<button class="it" data-id="${a.id}"><b>${esc(a.registration)}</b><small>${esc(acLine(a) || "—")}${a.location ? ` · ${esc(a.location)}` : ""}</small></button>`).join("")
      || `<div class="sub" style="padding:8px 14px">${HG.list && HG.list.length ? t("No match.") : t("Your hangar is empty — create your first aircraft.")}</div>`}`;
  d.onclick = (e) => e.stopPropagation();
  const qi = $("ac-q"); qi.oninput = () => { const pos = qi.selectionStart; drawAcDrop(qi.value); $("ac-q").focus(); $("ac-q").setSelectionRange(pos, pos); };
  if (!q) qi.focus();
  d.querySelectorAll(".it").forEach((b) => b.onclick = (e) => {
    e.stopPropagation();
    if (b.dataset.new) { openAircraft(null, (a) => { HG.list = null; loadHangar(true).then(() => pickAircraft(a)); }); return; }
    if (b.dataset.none) { FC.acId = null; refreshAcBtn(); return; }
    pickAircraft((HG.list || []).find((x) => x.id === +b.dataset.id));
  });
}
function pickAircraft(a) {
  if (!a) return;
  FC.acId = a.id;
  if ($("fp-aircraft")) $("fp-aircraft").value = a.type || $("fp-aircraft").value;
  if ($("fp-registration")) $("fp-registration").value = a.registration;
  if ($("fp-origin") && a.location) $("fp-origin").value = a.location;     // it's parked there
  if ($("ac-btn")) refreshAcBtn();
}

// ---- hangar page
function fmtHours(min) { const m = Math.max(0, Math.round(min || 0)); return m >= 600 ? `${Math.round(m / 60)}h` : `${Math.floor(m / 60)}h ${String(m % 60).padStart(2, "0")}m`; }
function hgImage(a) { const u = a.photo || a.image; return u && /^https:\/\//.test(u) ? `background-image:url('${esc(u).replace(/'/g, "%27")}')` : ""; }
// automatic photos come from Planespotters.net and must name the photographer, linked to the photo's page
function photoCredit(a, cls = "ph-credit") {
  const by = a && a.photo_by;
  return by ? `<span class="${cls}" data-photo-link="${esc(by.link)}" title="${t("Photo from Planespotters.net")}">📷 ${esc(by.name || t("Photographer"))} · Planespotters.net</span>` : "";
}
// Planespotters.net turns Flare's own requests away (HTTP 403) but answers a normal browser, which Flare's window
// is: so when Flare couldn't get through, the window asks and hands Flare the answer to check and keep
const PS_TRIED = new Set();
const psBlocked = (a) => /^Couldn't reach Planespotters/.test(a.photo_note || "");
async function photoFromWindow(a) {
  PS_TRIED.add(a.id);
  let body;
  try {
    const r = await fetch(`https://api.planespotters.net/pub/photos/reg/${encodeURIComponent(a.registration)}`, { credentials: "omit" });
    body = r.ok ? { reply: await r.json() } : { browser_error: `HTTP ${r.status}` };
  } catch (e) { body = { browser_error: String(e.message || e) }; }
  try { const r = await post(`/api/hangar/${a.id}/photo`, body); return r.aircraft || a; } catch (e) { return a; }
}
async function fillPhotosFromWindow() {           // hangar page: aircraft Flare couldn't find a photo for, one at a time
  let changed = false;
  for (const a of (HG.list || []).filter((x) => !x.photo && !x.image && psBlocked(x) && !PS_TRIED.has(x.id))) {
    const b = await photoFromWindow(a);
    changed = changed || !!b.photo;
  }
  if (changed && document.body.classList.contains("view-hangar")) { HG.list = null; renderHangar(); }
}
// what happened when Flare looked for this aircraft's photo (shown on its page, with "Look again")
function photoNote(a) {
  if (a.photo_by) return `${t("Automatic photo by")} ${a.photo_by.name || t("a photographer")} ${t("from Planespotters.net")}`;
  if (a.photo_note && a.photo_note !== "found") return t(a.photo_note);
  return a.photo_checked ? t("No automatic photo yet.") : t("Flare will look for a photo of this aircraft on Planespotters.net.");
}
document.addEventListener("click", (e) => {
  const c = e.target.closest && e.target.closest("[data-photo-link]");
  if (c && c.dataset.photoLink) { e.preventDefault(); e.stopPropagation(); openUrl(c.dataset.photoLink); }
}, true);
function isFlying(a) { const d = HG.active || {}; return (d.active_id && d.active_id === a.id) || (d.active_reg && d.active_reg === a.registration); }
async function renderHangar() {
  await loadHangar(true);
  const all = HG.list || [];
  setTimeout(fillPhotosFromWindow, 0);
  $("hg-count").textContent = all.length ? `${t("You have")} ${all.length} ${all.length === 1 ? t("aircraft") : t("aircraft")} ${t("in your hangar.")} · ${fmtHours(all.reduce((s, a) => s + (a.minutes || 0), 0))} ${t("in total")}`
    : t("Your aircraft, where you left them and their hours.");
  $("hg-sort").value = HG.sort;
  const ql = HG.q.trim().toLowerCase();
  const list = all.filter((a) => !ql || [a.registration, a.type, a.airline, a.name, a.location, a.home_base].join(" ").toLowerCase().includes(ql));
  const by = { reg: (a, b) => a.registration.localeCompare(b.registration), hours: (a, b) => b.minutes - a.minutes, flights: (a, b) => b.flights - a.flights,
    recent: (a, b) => (b.last_flown || "").localeCompare(a.last_flown || ""), loc: (a, b) => (a.location || "~").localeCompare(b.location || "~") }[HG.sort];
  list.sort(by);
  $("hg-list").innerHTML = list.map((a) => `<button class="hg-card" data-id="${a.id}" style="${hgImage(a)}">
      ${a.photo ? "" : `<span class="sil">${a.type ? acSvg(a.type, -12, "currentColor", 76) : "✈"}</span>`}<span class="shade"></span>${photoCredit(a)}
      ${isFlying(a) ? `<span class="hg-flag">${t("Flying now")}</span>` : ""}
      <span class="txt"><span><span class="reg">${esc(a.registration)}</span>
        <span class="meta" style="display:block">${esc([a.type || "—", fmtHours(a.minutes), `${a.flights} ${a.flights === 1 ? t("flight") : t("flights")}`].join(" • "))}</span></span>
        <span class="loc"><small>${a.location && a.location === a.home_base ? "⌂ " + t("Home") : t("Parked at")}</small>${esc(a.location || "—")}</span></span></button>`).join("")
    || `<div class="empty" style="grid-column:1/-1">${all.length ? t("No aircraft match your search.")
      : t("Your hangar is empty. Add an aircraft — or just fly: any flight with a registration parks its aircraft here automatically.")}</div>`;
  $("hg-list").querySelectorAll(".hg-card").forEach((c) => c.onclick = () => openAircraft(+c.dataset.id));
}
$("hg-add").onclick = () => openAircraft(null);
$("hg-icons").onclick = () => openIconBrowser();
// the aircraft icons on the map: every family with the ICAO type codes that use it, and a box to look a code up
function iconPreview(type, px = 22) {
  const ic = acIconFor(type);
  return `<span class="hg-type-ic">${acSvg(type || "A320", 0, getComputedStyle(document.body).getPropertyValue("--brand").trim() || "#ff8a1f", px)}
    ${type ? (ic.model ? `${t("Map icon")}: ${esc(AC_MODELS[ic.model][0])}` : ic.known ? `${t("Map icon")}: ${t(AC_FAMILY_NAMES[ic.family])}`
      : t("Not a type Flare knows: shown as a jet")) : ""}</span>`;
}
function openIconBrowser(q = "") {
  const fams = Object.keys(AC_SHAPES), brand = getComputedStyle(document.body).getPropertyValue("--brand").trim() || "#ff8a1f";
  const codes = (f) => [...new Set(AC_FAMILIES[f].split(/\s+/).filter((c) => AC_FAMILY[c] === f))].sort();
  $("hg-sheet").innerHTML = `<div class="hg-body"><div class="flex"><h2 class="grow" style="margin:0">✈ ${t("Aircraft icons on the map")}</h2>
      <button class="hbtn" id="ic-close">✕</button></div>
    <p class="sub" style="margin:6px 0 10px">${t("Flare picks each aircraft's icon from its ICAO type code (from your plan, the network's flight plan, or your simulator's aircraft name), and draws bigger aircraft bigger. Codes Flare doesn't know are shown as a jet.")}</p>
    <div class="ic-search"><input class="wiz-input" id="ic-q" maxlength="12" placeholder="${t("ICAO code, e.g. B738")}" value="${esc(q)}"><span class="ic-hit" id="ic-hit"></span></div>
    <div class="ic-grid">${fams.map((f) => `<div class="ic-fam" data-fam="${f}"><div class="ic-pic">${acSvg(codes(f)[0] || "", 0, brand, Math.round(44 * Math.min(1.15, AC_SIZES[f] + 0.15)))}</div>
      <div style="min-width:0"><b>${t(AC_FAMILY_NAMES[f])}</b><div class="ic-codes">${codes(f).join(" ")}</div></div></div>`).join("")}</div>
    <h3 class="ic-h">${t("Aircraft with their own icon")}</h3>
    <div class="ic-models">${Object.keys(AC_MODELS).sort().map((c) => `<div class="ic-model" data-model="${c}" title="${esc(AC_MODELS[c][0])}">
      <div class="ic-pic">${acSvg(c, 0, brand, Math.round(44 * Math.min(1.15, AC_MODEL_SIZES[c] + 0.15)))}</div><b>${c}</b><span>${esc(AC_MODELS[c][0])}</span></div>`).join("")}</div></div>`;
  $("hangar-modal").classList.add("show");
  $("ic-close").onclick = () => $("hangar-modal").classList.remove("show");
  const look = () => {
    const v = $("ic-q").value.trim(), fam = v ? acFamily(v) : null, model = v ? acModel(v) : null;
    $("hg-sheet").querySelectorAll(".ic-fam").forEach((el) => el.classList.toggle("hit", !model && el.dataset.fam === fam));
    $("hg-sheet").querySelectorAll(".ic-model").forEach((el) => el.classList.toggle("hit", el.dataset.model === model));
    $("ic-hit").innerHTML = !v ? "" : model ? `${acSvg(v, 0, brand, 22)} <b>${esc(acDesignator(v))}</b> → ${esc(AC_MODELS[model][0])}`
      : fam ? `${acSvg(v, 0, brand, 22)} <b>${esc(acDesignator(v))}</b> → ${t(AC_FAMILY_NAMES[fam])}` : `${t("Not a type Flare knows: shown as a jet")}`;
    const hit = model ? $("hg-sheet").querySelector(`.ic-model[data-model="${model}"]`) : fam && $("hg-sheet").querySelector(`.ic-fam[data-fam="${fam}"]`);
    if (hit) hit.scrollIntoView({ block: "nearest" });
  };
  $("ic-q").oninput = look; look(); $("ic-q").focus();
}
$("hg-q").oninput = () => { HG.q = $("hg-q").value; renderHangar(); };
$("hg-sort").onchange = () => { HG.sort = $("hg-sort").value; lsSet("flare.hgsort", HG.sort); renderHangar(); };
$("hangar-modal").onclick = (e) => { if (e.target.id === "hangar-modal") $("hangar-modal").classList.remove("show"); };
async function openAircraft(id, onSaved) {
  let a = { registration: "", type: "", name: "", airline: "", home_base: "", location: "", image: "", notes: "", minutes: 0, flights: 0, distance_nm: 0, recent: [] };
  if (id) { try { a = await (await fetch(`/api/hangar/${id}`)).json(); } catch (e) { return; } }
  const v = (k) => esc(a[k] || "");
  $("hg-sheet").innerHTML = `<div class="hg-hero" style="${hgImage(a)}"><div class="shade" style="position:absolute;inset:0;background:linear-gradient(180deg,rgba(0,0,0,0),rgba(0,0,0,.8))"></div>
      <div class="txt"><div class="reg" style="font:700 30px/1.1 system-ui" id="hg-title">${id ? esc(a.registration) : t("New aircraft")}</div>
      <div class="meta">${id ? esc([a.type, a.airline || a.name].filter(Boolean).join(" · ")) : t("Add it once — then pick it whenever you plan a flight.")}</div></div>
      <button class="hbtn" id="hg-close" style="position:absolute;right:12px;top:12px;background:rgba(0,0,0,.5);color:#fff">✕</button>${photoCredit(a)}</div>
    <div class="hg-body">
      ${id ? `<div class="hg-stats"><div><b>${fmtHours(a.minutes)}</b><small>${t("Flight hours")}</small></div><div><b>${a.flights}</b><small>${t("Flights")}</small></div>
        <div><b>${Math.round(a.distance_nm || 0).toLocaleString()} nm</b><small>${t("Distance")}</small></div>
        <div><b>${esc(a.location || "—")}</b><small>${isFlying(a) ? t("Flying from") : t("Parked at")}</small></div></div>` : ""}
      <div class="hg-form">
        <label>${t("Registration")}<input class="wiz-input" id="hg-reg" maxlength="10" value="${v("registration")}" placeholder="G-EZAB"></label>
        <label>${t("Type (ICAO)")}<input class="wiz-input" id="hg-type" maxlength="4" value="${v("type")}" placeholder="A320"><span id="hg-type-ic">${a.type ? iconPreview(a.type) : ""}</span></label>
        <label>${t("Airline / livery")}<input class="wiz-input" id="hg-airline" maxlength="40" value="${v("airline")}" placeholder="easyJet"></label>
        <label>${t("Nickname")}<input class="wiz-input" id="hg-name" maxlength="40" value="${v("name")}" placeholder="${t("Optional")}"></label>
        <label>${t("Home base")}<input class="wiz-input" id="hg-home" maxlength="4" value="${v("home_base")}" placeholder="EGJJ"></label>
        <label>${t("Current location")}<input class="wiz-input" id="hg-loc" maxlength="4" value="${v("location")}" placeholder="${t("Updated after every flight")}"></label>
        <label class="full">${t("Photo (https:// image link)")}<input class="wiz-input" id="hg-img" value="${v("image")}" placeholder="${a.photo_by ? t("Leave empty to keep the automatic photo") : "https://…"}"></label>
        ${id && !a.image ? `<div class="full hg-phnote"><span id="hg-ph-note">${esc(photoNote(a))}</span>
          <button class="btn" id="hg-ph-again" type="button">${t("Look again")}</button></div>` : ""}
        <label class="full">${t("Notes")}<textarea class="wiz-input" id="hg-notes" rows="2" maxlength="500">${v("notes")}</textarea></label></div>
      <div class="row" style="margin-top:14px;gap:8px;flex-wrap:wrap">
        <button class="btn primary" id="hg-save">${id ? t("Save changes") : t("Add to hangar")}</button>
        ${id ? `<button class="btn" id="hg-fly">✈ ${t("Fly this aircraft")}</button><span class="grow" style="flex:1"></span><button class="btn" id="hg-del" style="color:var(--bad)">${t("Remove")}</button>` : ""}</div>
      <div class="msg" id="hg-msg"></div>
      ${id && (a.flight_ids || []).length ? `<div class="rp-label">${t("Move flights to another aircraft")}</div>
        <div class="row" style="gap:8px;flex-wrap:wrap;align-items:center"><select class="wiz-input" id="hg-move-to" style="flex:1;min-width:180px;margin:0">
          <option value="">${t("Loading your hangar…")}</option></select>
          <button class="btn" id="hg-move" disabled>${t("Move all")} ${(a.flight_ids || []).length} ${(a.flight_ids || []).length === 1 ? t("flight") : t("flights")}</button></div>
        <div class="sub" style="margin-top:4px">${t("For flights logged against the wrong aircraft: their hours, distance and count move too. Tick flights below to move only those.")}</div>
        <div class="msg" id="hg-move-msg"></div>` : ""}
      ${id ? `<div class="rp-label">${t("Recent flights")}</div><div class="hg-recent">${(a.recent || []).map((r) => `<div data-f="${r.id}">
          <input type="checkbox" class="hg-pick" data-pick="${r.id}" title="${t("Select to move")}" style="margin:0 6px 0 0">
          <b style="min-width:110px">${esc(r.origin || "—")} → ${esc(r.destination || "—")}</b><span class="sub" style="flex:1">${esc(r.flight_no || "")} ${new Date(r.created_at).toLocaleDateString()}</span>
          <span>${hm(r.block_min)}</span><b style="color:${scoreColor(r.score)};min-width:24px;text-align:right">${esc(r.grade || "")}</b></div>`).join("")
        || `<div class="sub" style="cursor:default">${t("No flights in this aircraft yet.")}</div>`}</div>` : ""}
    </div>`;
  $("hangar-modal").classList.add("show");
  const close = () => $("hangar-modal").classList.remove("show");
  $("hg-close").onclick = close;
  $("hg-type").oninput = () => { const v = $("hg-type").value.trim(); $("hg-type-ic").innerHTML = v ? iconPreview(v) : ""; };
  $("hg-save").onclick = async () => {
    const body = { registration: $("hg-reg").value, type: $("hg-type").value, airline: $("hg-airline").value, name: $("hg-name").value,
      home_base: $("hg-home").value, location: $("hg-loc").value, image: $("hg-img").value, notes: $("hg-notes").value };
    if (id) body.id = id;
    const btn = $("hg-save"), msg = $("hg-msg");
    msg.classList.remove("err"); msg.textContent = t("Saving…"); btn.disabled = true;
    let r;
    try { r = await post("/api/hangar", body); }
    catch (e) { r = { error: t("Couldn't reach Flare — is it still running?") }; }
    finally { btn.disabled = false; }
    if (!r || r.error) { msg.classList.add("err"); msg.textContent = t((r && r.error) || "Couldn't save the aircraft"); return; }
    msg.textContent = "";
    close(); HG.list = null;
    if (onSaved) onSaved(r.aircraft);
    if (document.body.classList.contains("view-hangar")) renderHangar();
  };
  if ($("hg-ph-again")) $("hg-ph-again").onclick = async () => {
    $("hg-ph-note").textContent = t("Looking on Planespotters.net…"); $("hg-ph-again").disabled = true;
    let r;
    try { r = await post(`/api/hangar/${id}/photo`, {}); } catch (e) { r = { error: t("Couldn't reach Flare — is it still running?") }; }
    if (r && r.aircraft && !r.aircraft.photo && psBlocked(r.aircraft)) r = { ok: true, aircraft: await photoFromWindow(r.aircraft) };
    $("hg-ph-again").disabled = false;
    if (!r || r.error) { $("hg-ph-note").textContent = t((r && r.error) || "Something went wrong"); return; }
    HG.list = null;
    if (r.aircraft.photo) { openAircraft(id, onSaved); if (document.body.classList.contains("view-hangar")) renderHangar(); }
    else $("hg-ph-note").textContent = photoNote(r.aircraft);
  };
  if ($("hg-fly")) $("hg-fly").onclick = () => {
    close(); FC.mode = "plan"; FC.acId = a.id;
    FC.prefill = { ...(FC.prefill || {}), aircraft: a.type, registration: a.registration, origin: a.location || a.home_base, hangar_id: a.id };
    MAP.flight = null; showView("map"); renderFlightCard(true);
  };
  if ($("hg-del")) $("hg-del").onclick = async () => {
    if (!confirm(`${t("Remove")} ${a.registration} ${t("from your hangar? Your logged flights stay in the logbook.")}`)) return;
    await post(`/api/hangar/${id}`, null, "DELETE");
    close(); HG.list = null; renderHangar();
  };
  $("hg-sheet").querySelectorAll("[data-f]").forEach((r) => r.onclick = (e) => { if (e.target.closest(".hg-pick")) return; close(); openFlight(+r.dataset.f); });
  const picked = () => [...$("hg-sheet").querySelectorAll(".hg-pick:checked")].map((c) => +c.dataset.pick);
  const allN = (a.flight_ids || []).length;
  const moveLabel = () => { const n = picked().length;
    $("hg-move").textContent = n ? `${t("Move")} ${n} ${t("selected")}` : `${t("Move all")} ${allN} ${allN === 1 ? t("flight") : t("flights")}`; };
  $("hg-sheet").querySelectorAll(".hg-pick").forEach((c) => c.onchange = () => $("hg-move") && moveLabel());
  if ($("hg-move-to")) {
    fetch("/api/hangar").then((r) => r.json()).then((d) => {
      const others = (d.aircraft || []).filter((x) => x.id !== a.id);
      $("hg-move-to").innerHTML = others.length ? `<option value="">${t("Choose an aircraft…")}</option>` + others.map((x) =>
        `<option value="${x.id}">${esc(x.registration)}${x.type ? " · " + esc(x.type) : ""}${x.airline ? " · " + esc(x.airline) : ""}</option>`).join("")
        : `<option value="">${t("Add another aircraft first")}</option>`;
    }).catch(() => {});
    $("hg-move-to").onchange = () => { $("hg-move").disabled = !$("hg-move-to").value; };
    $("hg-move").onclick = async () => {
      const sel = $("hg-move-to"), to = +sel.value; if (!to) return;
      const name = sel.options[sel.selectedIndex].textContent;
      const ids = picked();
      if (!confirm(ids.length ? `${t("Move")} ${ids.length} ${ids.length === 1 ? t("flight") : t("flights")} ${t("from")} ${a.registration} ${t("to")} ${name}?`
        : `${t("Move all flights from")} ${a.registration} ${t("to")} ${name}?`)) return;
      const r = await post(`/api/hangar/${a.id}/move`, ids.length ? { to, flight_ids: ids } : { to });
      if (!r || r.error) { $("hg-move-msg").classList.add("err"); $("hg-move-msg").textContent = t((r && r.error) || "Couldn't move the flights"); return; }
      HG.list = null;
      if (document.body.classList.contains("view-hangar")) renderHangar();
      openAircraft(a.id, onSaved);
      if (typeof loadLog === "function") loadLog();
    };
  }
}
