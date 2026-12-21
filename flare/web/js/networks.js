// Flare — VATSIM/IVAO traffic, events, ATC. Classic script: shares globals with the other files in js/.
// ---- VATSIM events
const EV = { when: "today", data: null, at: 0 };
function evDur(ms) { const m = ms / 60000; return m >= 2880 ? `${Math.round(m / 1440)} ${t("days")}` : fmtMin(m); }
function evWhen(e, now = Date.now()) {
  const s = Date.parse(e.start), en = Date.parse(e.end);
  if (now >= s && now < en) return { live: true, text: `${t("Live now")} · ${t("ends in")} ${evDur(en - now)}` };
  return { live: false, text: `${t("Starts in")} ${evDur(s - now)}` };
}
async function renderEvents() {
  document.querySelectorAll("#ev-tabs button").forEach((b) => b.classList.toggle("on", b.dataset.when === EV.when));
  if (!EV.data || Date.now() - EV.at > 300000) {
    $("ev-list").innerHTML = `<div class="ev-empty">${t("Loading…")}</div>`;
    try { EV.data = await (await fetch("/api/events")).json(); EV.at = Date.now(); }
    catch (e) { EV.data = { events: [], error: "Couldn't load VATSIM events" }; }
  }
  const now = Date.now(), q = $("ev-q").value.trim().toUpperCase();
  const f = (appInfo || {}).flight, mine = new Set([f && f.origin, f && f.destination].filter(Boolean));
  const horizon = { now: 0, today: 864e5, week: 7 * 864e5, all: Infinity }[EV.when];
  const list = (EV.data.events || []).filter((e) => {
    const s = Date.parse(e.start), en = Date.parse(e.end);
    if (en <= now) return false;
    if (EV.when === "now" ? s > now : s - now > horizon) return false;
    return !q || (e.name + " " + e.organiser + " " + e.airports.join(" ") + " " + e.routes.map((r) => r.dep + " " + r.arr).join(" ")).toUpperCase().includes(q);
  });
  if (!list.length) {
    $("ev-list").innerHTML = `<div class="ev-empty">${esc(t(EV.data.error || (EV.when === "now" ? "No events are live right now." : "No events found.")))}</div>`;
    return;
  }
  const fmt = (d) => new Date(d).toLocaleString([], { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
  const fmtT = (d) => new Date(d).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  const zulu = (d) => new Date(d).toISOString().slice(11, 16) + "z";
  $("ev-list").innerHTML = list.map((e, i) => {
    const w = evWhen(e, now), isMine = e.airports.some((a) => mine.has(a)) || e.routes.some((r) => mine.has(r.dep) || mine.has(r.arr));
    return `<div class="ev-card ${isMine ? "mine" : ""}">
      <div class="ev-banner ${e.banner ? "" : "none"}" ${e.banner ? `style="background-image:url('${esc(e.banner)}')"` : ""}><span class="ev-when ${w.live ? "live" : ""}">${esc(w.text)}</span></div>
      <div class="ev-body">
        <h3>${esc(e.name)}</h3>
        <div class="ev-time">${fmt(e.start)} – ${fmtT(e.end)} · ${zulu(e.start)}–${zulu(e.end)}${e.organiser ? " · " + esc(e.organiser) : ""}${isMine ? ` · <b style="color:var(--brand)">${t("On your route")}</b>` : ""}</div>
        ${e.summary ? `<div class="ev-sum">${esc(e.summary)}</div>` : ""}
        ${e.airports.length ? `<div class="ev-chips">${e.airports.map((a) => `<button class="ev-chip" data-apt="${esc(a)}" title="${t("Show on the map")}">${esc(a)}</button>`).join("")}</div>` : ""}
        ${e.routes.map((r, j) => `<div class="ev-route"><b>${esc(r.dep || "?")} → ${esc(r.arr || "?")}</b><span class="r">${esc(r.route)}</span>
          <button class="btn" data-ev="${i}" data-rt="${j}">${t("Fly this")}</button></div>`).join("")}
        <div class="ev-actions">${e.link ? `<button class="btn" data-link="${esc(e.link)}">${t("Event details")}</button>` : ""}
          ${!e.routes.length && e.airports.length ? `<button class="btn" data-ev="${i}" data-rt="-1">${t("Fly to this event")}</button>` : ""}</div>
      </div></div>`;
  }).join("");
  $("ev-list").querySelectorAll("[data-link]").forEach((b) => b.onclick = () => openUrl(b.dataset.link));
  $("ev-list").querySelectorAll("[data-apt]").forEach((b) => b.onclick = () => showAirportOnMap(b.dataset.apt));
  $("ev-list").querySelectorAll("[data-ev]").forEach((b) => b.onclick = () => {
    const e = list[Number(b.dataset.ev)], rt = e.routes[Number(b.dataset.rt)];
    FC.prefill = rt ? { origin: rt.dep, destination: rt.arr, route: rt.route, net: "vatsim" } : { destination: e.airports[0], net: "vatsim" };
    FC.mode = "plan"; MAP.flight = null; showView("map"); renderFlightCard(true);
  });
}
document.querySelectorAll("#ev-tabs button").forEach((b) => b.onclick = () => { EV.when = b.dataset.when; renderEvents(); });
$("ev-q").oninput = () => renderEvents();
async function showAirportOnMap(icao) {
  MAP.flight = null; showView("map");
  try {
    const d = await (await fetch(`/api/airport/${encodeURIComponent(icao)}`)).json();
    if (d && d.lat != null && MAP.map) { $("ml-follow").checked = false; MAP.map.setView([d.lat, d.lon], 10); }
  } catch (e) {}
}

// weather radar: RainViewer's free composite of national radars, refreshed every 10 minutes
async function radarLayer() {
  clearTimeout(MAP.radarTimer);
  if (MAP.radar) { MAP.map.removeLayer(MAP.radar); MAP.radar = null; }
  if (!$("ml-radar").checked) return;
  try {
    const d = await (await fetch("https://api.rainviewer.com/public/weather-maps.json")).json();
    const f = (d.radar && d.radar.past || []).slice(-1)[0];
    if (!f) return;
    MAP.radar = L.tileLayer(`${d.host}${f.path}/256/{z}/{x}/{y}/2/1_1.png`, { opacity: .6, maxNativeZoom: 7, maxZoom: 20, zIndex: 250,
      attribution: '<a href="https://www.rainviewer.com/api.html" target="_blank">RainViewer</a>' }).addTo(MAP.map);
  } catch (e) { /* offline: no radar */ }
  MAP.radarTimer = setTimeout(radarLayer, 600000);
}
// your flown routes: the more often you've flown a pair, the brighter the line
async function drawMyRoutes() {
  MAP.routes.clearLayers();
  if (!$("ml-routes").checked) return;
  let d;
  try { d = await (await fetch("/api/routes")).json(); } catch (e) { return; }
  const max = Math.max(1, ...d.routes.map((r) => r.n));
  for (const r of d.routes) {
    L.polyline(gcPoints(r.a, r.b), { color: "#ff7a00", weight: 1.5 + 2.5 * r.n / max, opacity: .25 + .7 * r.n / max })
      .bindTooltip(`${esc(r.from)} ⇄ ${esc(r.to)} · ${r.n} ${t(r.n === 1 ? "flight" : "flights")}`, { sticky: true }).addTo(MAP.routes);
  }
}
function gcPoints(a, b, n = 32) {                      // great-circle arc between two airports
  const R = Math.PI / 180, [la1, lo1, la2, lo2] = [a[0] * R, a[1] * R, b[0] * R, b[1] * R];
  const d = 2 * Math.asin(Math.sqrt(Math.sin((la2 - la1) / 2) ** 2 + Math.cos(la1) * Math.cos(la2) * Math.sin((lo2 - lo1) / 2) ** 2));
  if (d < 1e-6) return [a, b];
  const out = [];
  for (let i = 0; i <= n; i++) {
    const f = i / n, A = Math.sin((1 - f) * d) / Math.sin(d), B = Math.sin(f * d) / Math.sin(d);
    const x = A * Math.cos(la1) * Math.cos(lo1) + B * Math.cos(la2) * Math.cos(lo2);
    const y = A * Math.cos(la1) * Math.sin(lo1) + B * Math.cos(la2) * Math.sin(lo2);
    const z = A * Math.sin(la1) + B * Math.sin(la2);
    out.push([Math.atan2(z, Math.sqrt(x * x + y * y)) / R, Math.atan2(y, x) / R]);
  }
  return out;
}
function fitMapHeight() {
  document.documentElement.style.setProperty("--hdr", document.querySelector("header").offsetHeight + "px");
}
window.addEventListener("resize", () => { if (MAP.map && document.body.classList.contains("view-map")) { fitMapHeight(); MAP.map.invalidateSize(); } });
function fitMinZoom() {
  const w = MAP.map.getSize().x;
  MAP.map.setMinZoom(Math.max(1, Math.ceil(Math.log2(Math.max(w, 256) / 256) * 2) / 2));
}
// ---- airport ground layout (OpenStreetMap): taxiways, aprons, terminals, stands and gates
const GROUND_MIN_ZOOM = 14;
const GROUND_PRELOAD_ZOOM = 11;   // zoomed in on an airport but not yet close enough to draw it: start downloading its layout
function groundPreload(b) {
  const [x0, y0] = tileXY(b.getNorth(), b.getWest(), 12), [x1, y1] = tileXY(b.getSouth(), b.getEast(), 12);
  if ((x1 - x0 + 1) * (y1 - y0 + 1) > 6) return;
  for (let x = x0; x <= x1; x++) for (let y = y0; y <= y1; y++) {
    const k = `${x}/${y}`;
    if (MAP.groundTiles[k]) continue;
    MAP.groundTiles[k] = { pending: true };
    fetch(`/api/ground/${k}`).then((r) => r.json()).then((d) => { MAP.groundTiles[k] = d; }, () => { MAP.groundTiles[k] = { error: "offline" }; })
      .then(() => {
        if (MAP.groundTiles[k].error) setTimeout(() => { delete MAP.groundTiles[k]; }, 120000);
        if (MAP.map && MAP.map.getZoom() >= GROUND_MIN_ZOOM) { MAP.groundShown = null; drawGround(); }   // zoomed in meanwhile
      });
  }
}
function tileXY(lat, lon, z) {
  const n = 2 ** z, r = lat * Math.PI / 180;
  return [Math.floor((lon + 180) / 360 * n), Math.floor((1 - Math.log(Math.tan(r) + 1 / Math.cos(r)) / Math.PI) / 2 * n)];
}
// taxiways and holding points are thin: let a click a few pixels off still count
function groundHits() { return MAP.groundHits || (MAP.groundHits = L.canvas({ tolerance: 6 })); }
function groundLoadingNote(failed) {
  const el = $("map-gnd-loading");
  if (!el) return;
  clearTimeout(MAP.groundNoteTimer);
  if (MAP.groundLoading > 0 || MAP.groundWaiting) {
    $("map-gnd-loading-text").textContent = t("Loading airport layout…");
    el.style.display = "";
  } else if (failed) {
    $("map-gnd-loading-text").textContent = t("Airport layout unavailable right now, trying again shortly");
    el.style.display = "";
    MAP.groundNoteTimer = setTimeout(() => { el.style.display = "none"; }, 6000);
  } else el.style.display = "none";
}
async function drawGround() {
  if (!MAP.map) return;
  const z = MAP.map.getZoom();
  const b = MAP.map.getBounds();
  if ($("ml-ground").checked && z >= GROUND_PRELOAD_ZOOM && z < GROUND_MIN_ZOOM) groundPreload(b);
  if (!$("ml-ground").checked || z < GROUND_MIN_ZOOM) {
    MAP.ground.clearLayers(); MAP.groundShown = null; MAP.groundWaiting = MAP.groundWaitingWas = false;
    if (!MAP.groundLoading && $("map-gnd-loading")) $("map-gnd-loading").style.display = "none";
    taxiBar(); return;
  }
  const [x0, y0] = tileXY(b.getNorth(), b.getWest(), 12), [x1, y1] = tileXY(b.getSouth(), b.getEast(), 12);
  const keys = [];
  for (let x = x0; x <= x1; x++) for (let y = y0; y <= y1; y++) keys.push(`${x}/${y}`);
  if (keys.length > 9) return;
  const missing = keys.filter((k) => !MAP.groundTiles[k]);
  // the first look at an airport downloads its layout from OpenStreetMap, which can take a while: say so
  MAP.groundLoading = (MAP.groundLoading || 0) + (missing.length ? 1 : 0);
  if (missing.length) groundLoadingNote();
  await Promise.all(missing.map(async (k) => {
    MAP.groundTiles[k] = MAP.groundTiles[k] || { pending: true };
    try { MAP.groundTiles[k] = await (await fetch(`/api/ground/${k}`)).json(); } catch (e) { MAP.groundTiles[k] = { error: "offline" }; }
    if (MAP.groundTiles[k].error) {
      setTimeout(() => { delete MAP.groundTiles[k]; if (MAP.map) { MAP.groundShown = null; drawGround(); } }, 120000);   // and try again
    }
  }));
  if (missing.length) MAP.groundLoading--;
  MAP.groundWaiting = keys.some((k) => MAP.groundTiles[k] && MAP.groundTiles[k].pending);   // still coming from a preload
  if (missing.length || MAP.groundWaiting || MAP.groundWaitingWas) groundLoadingNote(missing.some((k) => MAP.groundTiles[k].error));
  MAP.groundWaitingWas = MAP.groundWaiting;
  const shown = keys.join(",") + "|" + keys.map((k) => MAP.groundTiles[k] && !MAP.groundTiles[k].pending ? 1 : 0).join("") + "|" + z + "|" + isDark() + "|" + TAXI.refs.join(" ") + "|" + TAXI.hold;
  if (MAP.groundShown === shown) return;
  MAP.groundShown = shown;
  MAP.ground.clearLayers();
  const dark = isDark(), labels = z >= 16;
  const c = dark ? { apron: "#3f3f46", term: "#52525b", twy: "#d4a017", rwy: "#27272a", stand: "#ff7a00", gate: "#a1a1aa" }
                 : { apron: "#d4d4d8", term: "#a1a1aa", twy: "#ca8a04", rwy: "#52525b", stand: "#ea580c", gate: "#52525b" };
  const seenRwy = new Set();
  for (const k of keys) {
    const d = MAP.groundTiles[k];
    if (!d || d.error || d.empty || d.pending) continue;
    for (const g of d.aprons || []) L.polygon(g, { stroke: false, fillColor: c.apron, fillOpacity: .55, interactive: false }).addTo(MAP.ground);
    for (const g of d.terminals || []) L.polygon(g, { color: c.term, weight: 1, fillColor: c.term, fillOpacity: .8, interactive: false }).addTo(MAP.ground);
    for (const [ref, g, w] of d.runways || []) {   // a runway crossing tiles comes in each of them: draw it once
      const id = g[0].join() + "|" + g[g.length - 1].join();
      if (!seenRwy.has(id)) { seenRwy.add(id); drawRunway(ref, g, w, z, c); }
    }
    for (const [ref, g] of d.taxiways || []) {
      const line = L.polyline(g, { color: c.twy, weight: z >= 16 ? 2.5 : 1.5, opacity: .9, renderer: groundHits() }).addTo(MAP.ground);
      if (ref) {   // click a taxiway (or its letter) to add it to your taxi route
        const on = TAXI.refs.includes(taxiRef(ref));
        line.bindTooltip(`${esc(ref)} · ${t("click to add to your taxi route")}`, { sticky: true, className: "gnd-label" });
        line.on("click", (e) => { L.DomEvent.stop(e); taxiAdd(ref); });
        if (labels && g.length) {
          const m = L.marker(g[Math.floor(g.length / 2)], { icon: L.divIcon({ className: "", html: "" }), interactive: false })
            .bindTooltip(esc(ref), { permanent: true, interactive: true, direction: "center", className: "gnd-label twy" + (on ? " on" : "") }).addTo(MAP.ground);
          const el = m.getTooltip().getElement();
          if (el) { el.style.cursor = "pointer"; L.DomEvent.on(el, "click", (e) => { L.DomEvent.stop(e); taxiAdd(ref); }); }
        }
      }
    }
    for (const [ref, la, lo] of d.stands || []) {
      const m = L.circleMarker([la, lo], { radius: z >= 17 ? 4 : 2.5, color: c.stand, weight: 1, fillColor: c.stand, fillOpacity: .9 }).addTo(MAP.ground);
      // "Stand 5" labels side by side run into each other ("Stand 5Stand 6"): the map shows just "5", the tooltip the full name
      const short = String(ref || "").replace(/^\s*(stand|parking|bay)\s+/i, "");
      if (ref) m.bindTooltip(esc(labels ? short : ref), labels ? { permanent: true, direction: "right", offset: [4, 0], className: "gnd-label stand" } : { className: "gnd-label" });
      if (ref && labels && short !== ref) m.on("mouseover", () => m.getTooltip().setContent(esc(ref))).on("mouseout", () => m.getTooltip().setContent(esc(short)));
    }
    for (const [ref, la, lo] of d.holds || []) {   // runway holding points: click one to hold there
      if (z < 15) break;
      const on = ref && TAXI.hold === taxiRef(ref);
      const m = L.circleMarker([la, lo], { radius: z >= 17 ? 5 : 3.5, color: "#fff", weight: 1.5, fillColor: on ? "#38bdf8" : "#ef4444", fillOpacity: 1,
        renderer: groundHits() }).addTo(MAP.ground);
      const tip = ref ? `${t("Holding point")} ${esc(ref)}` : t("Holding point");
      m.bindTooltip(labels && ref ? esc(ref) : `${tip} · ${t("click to hold here")}`, labels && ref
        ? { permanent: true, direction: "top", offset: [0, -4], className: "gnd-label holdpt" + (on ? " on" : "") } : { className: "gnd-label" });
      if (ref) m.on("click", (e) => { L.DomEvent.stop(e); taxiHold(ref); });
    }
    for (const [ref, la, lo] of d.gates || []) {
      const m = L.circleMarker([la, lo], { radius: 3, color: c.gate, weight: 1.5, fillOpacity: 0 }).addTo(MAP.ground);
      if (ref) m.bindTooltip(`${t("Gate")} ${esc(ref)}`, labels ? { permanent: true, direction: "left", offset: [-4, 0], className: "gnd-label" } : { className: "gnd-label" });
    }
  }
  taxiBar();
}
// ---- runways drawn to scale with their paint: designators, centreline, threshold piano keys, aiming points,
// touchdown zone and edge lines (ICAO sizes), so they read like the runway you see out of the window
function rwyDesignators(ref, brg) {
  // "13/31" -> [the end the way starts at, the end it finishes at]: the start end is the one you take off from heading along the way
  const parts = String(ref || "").toUpperCase().replace(/\s+/g, "").split("/").filter(Boolean);
  const num = (p) => parseInt(p, 10), off = (a, b) => Math.abs(((a - b) % 360 + 540) % 360 - 180);
  const recip = (p) => {
    const n = num(p), side = p.replace(/^\d+/, "");
    return String((n + 17) % 36 + 1).padStart(2, "0") + ({ L: "R", R: "L" }[side] ?? side);
  };
  if (!parts.length || parts.length > 2 || parts.some((p) => !/^\d{1,2}[LRC]?$/.test(p) || num(p) < 1 || num(p) > 36)) return null;
  const [a, b] = parts.length === 2 ? parts : [parts[0], recip(parts[0])];
  return off(num(a) * 10, brg) <= off(num(b) * 10, brg) ? [a, b] : [b, a];
}
function drawRunway(ref, g, width, z, c) {
  const W = Math.max(10, Math.min(90, +width || 45));
  const lat0 = (g[0][0] + g[g.length - 1][0]) / 2, kx = 111320 * Math.cos(lat0 * Math.PI / 180), ky = 111320;
  const closed = g.length > 3 && g[0][0] === g[g.length - 1][0] && g[0][1] === g[g.length - 1][1];
  const ex = (g[g.length - 1][1] - g[0][1]) * kx, ey = (g[g.length - 1][0] - g[0][0]) * ky, len = Math.hypot(ex, ey);
  if (closed || len < 150) {   // mapped as an outline, or too short to paint: just the surface
    (closed ? L.polygon(g, { stroke: false, fillColor: c.rwy, fillOpacity: .95, interactive: false })
            : L.polyline(g, { color: c.rwy, weight: 6, opacity: .95, interactive: false })).addTo(MAP.ground);
    return;
  }
  const ux = ex / len, uy = ey / len, brg = (Math.atan2(ux, uy) * 180 / Math.PI + 360) % 360;
  const pxPerM = 2 ** z / (156543.03 * Math.cos(lat0 * Math.PI / 180));
  // a point `s` metres in from threshold `end` (0: where the way starts, 1: where it ends), `t` metres right of the centreline
  const pt = (end, s, t) => {
    const a = end ? len - s : s, side = end ? -t : t;
    return [g[0][0] + (uy * a - ux * side) / ky, g[0][1] + (ux * a + uy * side) / kx];
  };
  const rect = (end, s0, s1, t0, t1) => [pt(end, s0, t0), pt(end, s1, t0), pt(end, s1, t1), pt(end, s0, t1)];
  L.polygon(rect(0, 0, len, -W / 2, W / 2), { stroke: false, fillColor: c.rwy, fillOpacity: .95, interactive: false }).addTo(MAP.ground);
  const paint = dark => dark ? "#e4e4e7" : "#ffffff";
  const ids = rwyDesignators(ref, brg);
  // the designators, painted upright for the aircraft landing on them; big enough to read even when zoomed out
  const font = Math.max(11, Math.min(46, W * pxPerM * .32));
  let idEnd = 50;
  if (ids) for (const end of [0, 1]) {
    const m = ids[end].match(/^(\d+)([LRC]?)$/), lines = m[2] ? 2 : 1;
    const hM = font * 1.05 * lines / pxPerM;                     // how many metres of runway the text covers
    idEnd = Math.max(idEnd, 48 + hM);
    if (48 + hM > len / 2) continue;
    const rot = (brg + (end ? 180 : 0)) % 360;
    L.marker(pt(end, 48 + hM / 2, 0), { interactive: false, keyboard: false, icon: L.divIcon({ className: "rwy-id", iconSize: [0, 0],
      html: `<div style="font-size:${font.toFixed(1)}px;transform:translate(-50%,-50%) rotate(${rot.toFixed(1)}deg)">${m[1]}${m[2] ? "<br>" + m[2] : ""}</div>` }) }).addTo(MAP.ground);
  }
  // the runway's name ("13/31") along it: every few hundred pixels, turned to lie along the runway and kept upright
  const name = String(ref || "").trim();
  if (name) {
    let rot = brg - 90;
    if (rot > 90) rot -= 180;
    if (rot < -90) rot += 180;
    const n = Math.max(1, Math.floor(len * pxPerM / 380));
    for (let i = 0; i < n; i++) {
      const s = len * (i + .5) / n;
      if (n > 1 && (s < idEnd + 60 || s > len - idEnd - 60)) continue;   // keep clear of the numbers at the ends
      L.marker(pt(0, s, 0), { interactive: false, keyboard: false, icon: L.divIcon({ className: "rwy-ref", iconSize: [0, 0],
        html: `<div style="transform:translate(-50%,-50%) rotate(${rot.toFixed(1)}deg)">${esc(name)}</div>` }) }).addTo(MAP.ground);
    }
  }
  // centreline: 30 m stripes, 20 m gaps, between the designators
  const cl = [];
  for (let s = idEnd + 12; s + 30 <= len - idEnd - 12; s += 50) cl.push([pt(0, s, 0), pt(0, s + 30, 0)]);
  if (cl.length) L.polyline(cl, { color: paint(isDark()), weight: Math.max(1, .9 * pxPerM), opacity: .9, interactive: false }).addTo(MAP.ground);
  if (z < 15) return;
  const rects = [];
  const keys = W >= 60 ? 16 : W >= 45 ? 12 : W >= 30 ? 8 : W >= 23 ? 6 : 4;
  // piano keys spread evenly across, the gap down the middle twice the others
  const keyW = W >= 30 ? 1.8 : 1.5, outer = W / 2 - 3, step = keyW + (outer - keys / 2 * keyW) / (keys / 2);
  const aimAt = len >= 2400 ? 400 : len >= 1200 ? 300 : len >= 800 ? 250 : 150, aimLen = len >= 2400 ? 60 : 45;
  const aimIn = W >= 45 ? 9 : W >= 30 ? 6 : 3, aimW = W >= 45 ? 10 : W >= 30 ? 6 : 4;
  for (const end of [0, 1]) {
    for (let i = 0; i < keys / 2; i++) {                         // threshold piano keys, 30 m long, 6 m in from the end
      const tc = outer - keyW / 2 - i * step;
      for (const sg of [1, -1]) rects.push(rect(end, 6, 36, sg * (tc - keyW / 2), sg * (tc + keyW / 2)));
    }
    if (len >= 800 && aimAt + aimLen < len / 2)                   // aiming point: the two big blocks
      for (const sg of [1, -1]) rects.push(rect(end, aimAt, aimAt + aimLen, sg * aimIn, sg * (aimIn + aimW)));
    if (z >= 16 && len >= 900) {                                  // touchdown zone: bars in pairs every 150 m
      const tdz = len >= 2400 ? [[150, 3], [300, 2], [600, 2], [750, 1], [900, 1]] : len >= 1500 ? [[150, 2], [450, 1], [600, 1]] : [[150, 1]];
      for (const [s, n] of tdz) {
        if (s + 22.5 >= len / 2 || (s < aimAt + aimLen && s + 22.5 > aimAt)) continue;
        for (let b = 0; b < n; b++) {
          const t0 = aimIn + b * 3.3;
          for (const sg of [1, -1]) rects.push(rect(end, s, s + 22.5, sg * t0, sg * (t0 + 1.8)));
        }
      }
    }
  }
  L.polygon(rects.map((r) => [r]), { stroke: false, fillColor: paint(isDark()), fillOpacity: .92, interactive: false }).addTo(MAP.ground);
  if (z >= 16) {                                                  // edge lines
    const e = W / 2 - .5;
    L.polyline([[pt(0, 0, e), pt(0, len, e)], [pt(0, 0, -e), pt(0, len, -e)]], { color: paint(isDark()), weight: Math.max(1, .9 * pxPerM),
      opacity: .8, interactive: false }).addTo(MAP.ground);
  }
}
// ---- taxi route: click the taxiway letters ATC gives you (or type them) and Flare draws the way along them
const TAXI = { text: "", refs: [], hold: "", seq: 0 };
function taxiRef(r) { return String(r || "").toUpperCase().replace(/[^A-Z0-9]/g, ""); }
function taxiBar() {
  const bar = $("taxi-bar");
  if (!bar) return;
  bar.style.display = (MAP.groundShown || TAXI.text) && !MAP.flight ? "" : "none";
}
function taxiAdd(ref) {
  const r = taxiRef(ref);
  if (!r) return;
  const words = TAXI.text.trim().split(/\s+/).filter(Boolean);
  if (words.length && taxiRef(words[words.length - 1]) === r) return;       // a double click
  TAXI.text = [...words, r].join(" ");
  $("taxi-input").value = TAXI.text;
  taxiRoute();
}
function taxiHold(ref) {                   // "… hold A10": replaces any hold already in the route
  const r = taxiRef(ref);
  const words = TAXI.text.trim().toUpperCase().split(/\s+/).filter(Boolean);
  const cut = words.findIndex((w) => ["HOLD", "HOLDING", "HS", "SHORT"].includes(w));
  TAXI.text = [...(cut >= 0 ? words.slice(0, cut) : words), "HOLD", r].join(" ");
  $("taxi-input").value = TAXI.text;
  taxiRoute();
}
async function taxiRoute() {
  const seq = ++TAXI.seq, text = TAXI.text.trim();
  MAP.taxi.clearLayers();
  $("taxi-msg").textContent = "";
  if (!text) { TAXI.refs = []; TAXI.hold = ""; MAP.groundShown = null; drawGround(); taxiBar(); return; }
  const c = MAP.map.getCenter();
  let d;
  try { d = await (await fetch(`/api/ground/taxi?lat=${c.lat}&lon=${c.lng}&route=${encodeURIComponent(text)}`)).json(); }
  catch (e) { d = { error: "Flare isn't responding." }; }
  if (seq !== TAXI.seq) return;                                            // typed again meanwhile
  TAXI.refs = d.route || [];
  TAXI.hold = (/\bHOLD(?:ING)?\s+(?:SHORT\s+|AT\s+|POINT\s+)*([A-Z0-9]+)/.exec(text.toUpperCase()) || [])[1] || "";
  MAP.groundShown = null; drawGround();                                    // light up the letters in the route
  if (d.error) { $("taxi-msg").textContent = t(d.error); return; }
  L.polyline(d.path, { pane: "taxi", color: "#000", weight: 9, opacity: .35, interactive: false }).addTo(MAP.taxi);
  L.polyline(d.path, { pane: "taxi", color: "#38bdf8", weight: 5, opacity: .95, interactive: false }).addTo(MAP.taxi);
  const end = d.path[d.path.length - 1];
  L.circleMarker(end, { pane: "taxi", radius: 6, color: "#fff", weight: 2, fillColor: "#ef4444", fillOpacity: 1, interactive: false })
    .bindTooltip(`${t("Hold")} ${esc(d.hold || "")}`, { permanent: true, direction: "right", offset: [8, 0], className: "gnd-label hold" }).addTo(MAP.taxi);
  $("taxi-msg").textContent = `${d.route.join(" › ")} · ${Math.round(d.length_m).toLocaleString()} m`;
}
function wireTaxiBar() {
  const pane = MAP.map.createPane("taxi");                                 // above the airport layout,
  pane.style.zIndex = 450; pane.style.pointerEvents = "none";              // letting clicks through to it
  MAP.taxi = L.layerGroup().addTo(MAP.map);
  let tm;
  $("taxi-input").oninput = () => { TAXI.text = $("taxi-input").value.toUpperCase(); clearTimeout(tm); tm = setTimeout(taxiRoute, 400); };
  $("taxi-clear").onclick = () => { TAXI.text = ""; $("taxi-input").value = ""; taxiRoute(); };
  $("taxi-undo").onclick = () => { const w = TAXI.text.trim().split(/\s+/).filter(Boolean); w.pop();
    TAXI.text = w.join(" "); $("taxi-input").value = TAXI.text; taxiRoute(); };
}
// ---- ATC on your route: the online controllers along the plan, in order, and who you're with now
const RATC = { timer: null, data: null };
function ratcNet() {
  const n = (((appInfo && appInfo.settings) || {}).network || "");
  return n === "ivao" ? "ivao" : "vatsim";
}
function ratcShow() {
  const f = appInfo && appInfo.flight, box = $("ratc");
  const on = !!(f && f.origin && f.destination && !MAP.flight);
  box.style.display = on ? "" : "none";
  return on;
}
async function pollRouteAtc() {
  clearTimeout(RATC.timer);
  if (!MAP.map) return;
  RATC.timer = setTimeout(pollRouteAtc, 30000);
  if (!ratcShow()) return;
  const net = ratcNet();
  document.querySelectorAll("[data-ratc]").forEach((b) => b.classList.toggle("on", b.dataset.ratc === net));
  try { RATC.data = await (await fetch(`/api/net/route?net=${net}`)).json(); } catch (e) { RATC.data = { items: [], error: "Flare isn't responding." }; }
  renderRouteAtc();
}
function renderRouteAtc() {
  const d = RATC.data || { items: [] }, items = d.items || [], net = d.network || ratcNet();
  const now = items.filter((x) => x.state === "now"), on = items.filter((x) => !x.booked);
  $("ratc-cnt").innerHTML = items.length ? (now.length ? `<b>●</b> ${esc(now[now.length - 1].callsign)}` : on.length ? `${on.length} ${t("online")}` : `${items.length} ${t("booked")}`) : "";
  const label = { dep: "Departure", enroute: "En route", arr: "Arrival" };
  let html = "", ph = null;
  items.forEach((a, i) => {
    if (a.phase !== ph) { ph = a.phase; html += `<div class="ratc-ph">${t(label[ph])}${a.airport ? " · " + esc(a.airport) : ""}</div>`; }
    const st = a.booked ? (a.state === "passed" ? t("Passed") : `${t("Booked")} ${zHM(a.start)}–${zHM(a.end)}z`)
      : a.state === "now" ? t("Now") : a.state === "passed" ? t("Passed")
      : (a.state === "next" ? t("Next") : "") + (a.dist_nm ? `${a.state === "next" ? " · " : ""}${a.dist_nm.toLocaleString()} nm` : "");
    html += `<div class="ratc-row ${a.state || ""}${a.booked ? " booked" : ""}" data-i="${i}"><span class="cs">${esc(a.callsign)}</span><span class="fq">${a.booked ? "" : esc(a.freq || "—")}</span>
      <span class="nm">${esc(a.name || t(FACILITY[a.kind] || a.kind))}</span><span class="st">${st}</span></div>`;
  });
  $("ratc-list").innerHTML = html;
  $("ratc-msg").textContent = d.error ? t(d.error) : items.length ? "" : t("No controllers online along your route right now.");
  $("ratc-list").querySelectorAll(".ratc-row").forEach((r) => r.onclick = () => {
    const a = items[+r.dataset.i];
    selectAtc("route:" + a.callsign, null, {}, [a], net);
  });
}
function wireRouteAtc() {
  const box = $("ratc");
  if (lsGet("flare.ratc") === "1") box.classList.remove("collapsed");
  $("ratc-head").onclick = () => { box.classList.toggle("collapsed"); lsSet("flare.ratc", box.classList.contains("collapsed") ? "0" : "1"); };
  document.querySelectorAll("[data-ratc]").forEach((b) => b.onclick = async () => {
    renderApp(await post("/api/settings", { network: b.dataset.ratc })); pollRouteAtc(); });
  pollRouteAtc();
}
// ---- controller details: click a sector or an airport badge
const FACILITY = { DEL: "Delivery", GND: "Ground", TWR: "Tower", APP: "Approach", CTR: "Centre", FSS: "Flight service", ATIS: "ATIS" };
function onlineFor(since) {
  const t0 = since ? Date.parse(since) : NaN;
  if (isNaN(t0)) return "—";
  const m = Math.max(0, Math.floor((Date.now() - t0) / 60000));
  return `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`;
}
// booked positions (VATSIM bookings): "Booked from 17:45 to 20:00z"
const BOOKED_COLOR = "#9ca3af";
const APP_CEILING_FT = 19500;            // as routeatc.py: approach areas that don't say end here
function atLevel(a, alt) {               // within the levels an area covers (routeatc.py levels())
  const floor = a.floor_ft || 0, ceil = a.ceil_ft || (String(a.fir || "").startsWith("T:") ? APP_CEILING_FT : Infinity);
  return alt >= floor && alt <= ceil;
}
function zHM(iso) { return String(iso || "").slice(11, 16); }
function bookedText(a) { return t("Booked from {0} to {1}").replace("{0}", zHM(a.start)).replace("{1}", zHM(a.end) + "z"); }
// hovering an area or its name: the area's name, then each position (frequency and controller, or when it's booked)
const ATC_TIP = { sticky: true, className: "atc-tip", direction: "top", offset: [0, -8] };
function atcTip(owners) {
  const name = owners[0].name || owners[0].callsign;
  return `<div class="bt-t">${esc(name)}</div>` + owners.map((a) => `<div class="bt-one"><b>${esc(a.callsign)}</b><span>${a.booked
    ? esc(bookedText(a)) : esc(a.freq || "—") + (a.controller ? " · " + esc(a.controller) + (a.rating ? ` (${esc(a.rating)})` : "") : "")}</span></div>`).join("");
}
// an area's name: hover it for the area's card, click it for the controller details. Centre and control areas have
// it in the middle; approach areas, which are centred on their airport, along their top edge, clear of the airport
function sectorName(group, layer, text, cls, tip, onClick, atTop) {
  // the names have a layer of their own above every other marker (below the airports' letters and counts), and the
  // page shows the card itself (wireSecPop), as it does for the airports, rather than through the map's markers
  if (!MAP.map.getPane("secnames")) { MAP.map.createPane("secnames").style.zIndex = 630; wireSecPop(); }
  const b = layer.getBounds(), c = b.getCenter();
  const m = L.marker(atTop ? [b.getNorth(), c.lng] : c, { pane: "secnames", interactive: false, keyboard: false,
    icon: L.divIcon({ className: "sector-name" + (atTop ? " top" : ""), iconSize: [0, 0],
      html: `<span class="sector-label ${cls}">${esc(text)}</span>` }) }).addTo(group);
  const el = m.getElement() && m.getElement().querySelector("span");
  if (el) { el._secTip = tip; el._secClick = onClick; }
}
function wireSecPop() {
  const box = MAP.map.getContainer();
  const pop = document.createElement("div");
  pop.className = "leaflet-tooltip atc-tip sec-pop"; pop.style.display = "none"; box.appendChild(pop);
  const name = (e) => e.target && e.target.closest && e.target.closest(".sector-name span");
  box.addEventListener("mouseover", (e) => {
    const el = name(e);
    if (!el || !el._secTip) return;
    pop.innerHTML = el._secTip; pop.style.display = "block";
    const br = box.getBoundingClientRect(), r = el.getBoundingClientRect(), w = pop.offsetWidth, h = pop.offsetHeight;
    let x = r.left + r.width / 2 - br.left - w / 2, y = r.top - br.top - h - 8;
    if (y < 8) y = r.bottom - br.top + 8;                     // no room above: under the name
    pop.style.left = Math.max(8, Math.min(x, br.width - w - 8)) + "px"; pop.style.top = y + "px";
  });
  box.addEventListener("mouseout", (e) => { if (name(e)) pop.style.display = "none"; });
  MAP.map.on("movestart zoomstart", () => pop.style.display = "none");
  MAP.secPop = pop;
  box.addEventListener("click", (e) => {
    const el = name(e);
    if (el && el._secClick) { L.DomEvent.stop(e); pop.style.display = "none"; el._secClick(); }
  });
}
function linkify(txt) {                // ATIS lines: web addresses open in the browser
  return esc(txt).replace(/\b((?:https?:\/\/)?(?:[a-z0-9-]+\.)+[a-z]{2,}\/[^\s<]*)/gi,
    (m) => `<a href="#" data-url="${m.startsWith("http") ? m : "https://" + m}">${m}</a>`);
}
function selectAtc(key, layer, base, owners, net, refresh) {
  clearAtcSel(refresh);
  MAP.atcSel = { key, layer, base };
  if (layer) {
    layer.setStyle({ weight: 3, fillOpacity: .28, color: base.color === "#22c55e" ? "#4ade80" : base.color === BOOKED_COLOR ? "#d4d4d8" : "#ffb15c" });
    layer.bringToFront();
  }
  const netName = { vatsim: "VATSIM", ivao: "IVAO" }[net] || net;
  $("atc-card").innerHTML = `<button class="hbtn atc-x" title="Close">✕</button>` + owners.map((a) => `
    <div class="atc-one${a.booked ? " booked" : ""}">
      <div class="atc-cs">${esc(a.callsign)}</div>
      <div class="atc-who">${a.booked ? `${esc(bookedText(a))} • ` : a.controller ? esc(a.controller) + (a.rating ? ` (${esc(a.rating)})` : "") + " • " : ""}${netName}</div>
      <div class="atc-stats">
        <div><b>${a.facility ? esc(a.facility) : t(FACILITY[a.kind] || a.kind)}</b><small>${t("Facility type")}</small></div>
        <div><b>${esc(a.freq || "—")}</b><small>${t("Frequency")}</small></div>
        ${a.booked ? `<div><b style="white-space:nowrap">${zHM(a.start)}–${zHM(a.end)}z</b><small>${t("Booked")}</small></div>`
          : `<div><b>${onlineFor(a.since)}</b><small>${t("Time online")}</small></div>`}
      </div>
      ${a.name || (a.info || []).length ? `<div class="atc-info">${a.name ? `<b>${esc(a.name)}</b><br>` : ""}${(a.info || []).map(esc).join("<br>")}</div>` : ""}
    </div>`).join("");
  $("atc-card").style.display = "block";
  $("atc-card").querySelector(".atc-x").onclick = () => clearAtcSel();
}
function clearAtcSel(keepCard) {
  if (MAP.selTrail && !keepCard) { MAP.selTrail.clearLayers(); MAP.selWho = null; }
  if (!keepCard && !PF.p) routeSelect(null);           // the open flight panel keeps its route
  if (MAP.atcSel && MAP.atcSel.layer) { try { MAP.atcSel.layer.setStyle(MAP.atcSel.base); } catch (e) {} }
  MAP.atcSel = null;
  if (!keepCard) $("atc-card").style.display = "none";
}
// ---- online networks
// network traffic colours; Flare pilots orange, friends green
const NET_COLORS = { flare: "#ff7a00", vatsim: null, ivao: "#38bdf8" };
const FRIEND_COLOR = "#22c55e";
const NET_NAMES = { flare: "Flare", vatsim: "VATSIM", ivao: "IVAO" };
const SIM_NAMES = { msfs: "MSFS", xplane: "X-Plane" };
const ATC_LETTER = { DEL: "D", GND: "G", TWR: "T", ATIS: "A" };     // airport badges (A is ATIS); approach and centre have none
const ATC_COLORS = { DEL: "#2563eb", GND: "#16a34a", TWR: "#dc2626", APP: "#d97706", ATIS: "#eab308" };
function netColor(net) { return NET_COLORS[net] || (isDark() ? "#e4e4e7" : "#3f3f46"); }
function paintNetDots() { document.querySelectorAll("[data-dot]").forEach((d) => d.style.background = netColor(d.dataset.dot)); }
function friendSet() {
  return new Set((((appInfo && appInfo.settings) || {}).friends || "").split(/[^0-9]+/).filter(Boolean));
}
function pilotId(p) { return String(p.cid || p.fid || ""); }
async function setFriend(id, on) {
  const f = friendSet();
  if (on) f.add(String(id)); else f.delete(String(id));
  renderApp(await post("/api/settings", { friends: [...f].join(",") }));
  pollNetworks(true);
}
// A Flare pilot flying online shows up twice: in Flare's own feed and on VATSIM/IVAO. They're the same aircraft when the
// callsign matches and the two positions are close (the feeds update at different moments, so allow a few miles).
const TWIN_DEG = 0.25;
const TWIN_NEAR_DEG = 0.12;                            // ~7 nm, for pilots matched by position alone
// Heights can disagree by more than you'd think: the feeds update at different moments (a climbing aircraft moves
// hundreds of feet in 15 s), and the network clients report a different altitude from the sim's (by 1,000 ft or more
// at cruise on a cold day). Allow 5% of the height, and at least 600 ft.
function twinAltOk(f, p) { return Math.abs(f.alt - p.alt) < Math.max(600, 0.05 * Math.max(f.alt, p.alt)); }
function linkTwins(flarePilots, netPilots) {
  const byCs = new Map();                              // callsign -> Flare pilots (a group flight can share one)
  for (const f of flarePilots) if (f.callsign && f.callsign !== "FLARE") {
    const cs = f.callsign.toUpperCase();
    (byCs.get(cs) || byCs.set(cs, []).get(cs)).push(f);
  }
  const twins = new Map();                             // network pilot -> Flare pilot, and back
  const link = (net, p, f) => {
    twins.set(p, { net: "flare", id: String(f.fid || ""), p: f });
    twins.set(f, { net, id: String(p.cid || ""), p });
  };
  for (const [net, p] of netPilots) {
    const d = (f) => Math.hypot(f.lat - p.lat, f.lon - p.lon);
    const f = (byCs.get(String(p.callsign || "").toUpperCase()) || [])
      .filter((f) => !twins.has(f) && Math.abs(f.lat - p.lat) <= TWIN_DEG && Math.abs(f.lon - p.lon) <= TWIN_DEG)
      .sort((a, b) => d(a) - d(b))[0];
    if (f) link(net, p, f);
  }
  // a Flare pilot with no callsign set (shown as FLARE), or a different one: the same aircraft when it's the only
  // network pilot in the air right next to it, at about the same height and speed
  for (const f of flarePilots) {
    if (twins.has(f) || f.on_ground || !isFinite(f.lat) || !isFinite(f.lon)) continue;
    const near = netPilots.filter(([, p]) => !twins.has(p) && !p.on_ground && Math.abs(f.lat - p.lat) < TWIN_NEAR_DEG
      && Math.abs(f.lon - p.lon) < TWIN_NEAR_DEG / Math.max(0.2, Math.cos(f.lat * Math.PI / 180))
      && [f.alt, p.alt, f.gs, p.gs].every((v) => typeof v === "number" && isFinite(v))
      && twinAltOk(f, p) && Math.abs(f.gs - p.gs) < 40);
    if (near.length !== 1) continue;
    link(near[0][0], near[0][1], f);
  }
  return twins;
}

// Where each friend is online right now: friend ID -> [{net, callsign}] (a Flare pilot on VATSIM is listed under both)
function friendsOnline(feeds, twins, friends) {
  const out = new Map();
  for (const [net, d] of feeds) for (const p of (d && !d.error && d.pilots) || []) {
    const tw = twins.get(p);
    for (const id of [pilotId(p), tw && tw.id]) {
      if (!id || !friends.has(id)) continue;
      const list = out.get(id) || out.set(id, []).get(id);
      if (!list.some((x) => x.net === net)) list.push({ net, callsign: p.callsign || "" });
    }
  }
  return out;
}
// Your own aircraft on VATSIM/IVAO: Flare already draws you (orange), so the network's copy, a few seconds behind,
// isn't drawn again. It's you when the CID is your VATSIM CID, or your callsign is within a few miles of you.
function isMe(net, p, me, my) {
  if (!me) return false;
  if (net === "vatsim" && my.cid && String(p.cid || "") === my.cid) return true;
  const cs = String(p.callsign || "").toUpperCase();
  return !!cs && my.callsigns.includes(cs) && Math.abs(p.lat - me.lat) <= TWIN_DEG && Math.abs(p.lon - me.lng) <= TWIN_DEG;
}
function myIdentity() {
  const st = (appInfo && appInfo.settings) || {}, f = (appInfo && appInfo.flight) || {};
  const nm = typeof NETME !== "undefined" && NETME.data && NETME.data.me;
  const callsigns = [st.callsign, f.callsign, f.flight, nm && nm.callsign].filter(Boolean).map((c) => String(c).toUpperCase().replace(/\s/g, ""));
  return { cid: String(st.vatsim_cid || ""), callsigns };
}

// All traffic is drawn on one canvas: thousands of aircraft stay smooth while panning and zooming. Each aircraft
// is drawn with the silhouette for its type (actypes.js).
let TrafficLayer = null;          // built once Leaflet has loaded
// a longitude moved by whole turns so it sits within 180° of ref (the same place, on the world copy nearest ref)
const lngNear = (lon, ref) => lon + 360 * Math.round((ref - lon) / 360);
// The map's world repeats east and west, but Leaflet draws a marker, line or shape only where its longitude puts it,
// on the middle copy. So every layer is placed on the copy nearest a reference longitude, which follows the view:
// once the view gets near the far side of the reference, the reference moves to the view's centre and the layers are
// placed again. Tiles repeat by themselves and aren't touched.
function wrapMapLayers(map) {
  const toLayer = map.latLngToLayerPoint, toNew = map._latLngToNewLayerPoint;
  map._wrapRef = map.getCenter().lng;
  const near = (ll) => {
    ll = L.latLng(ll);
    if (Math.abs(ll.lng) > 720) return ll;             // the map's east/west drag limit (far out at ±100000°), not a place
    // a line or shape is placed in one piece: its first point on the copy nearest the reference, each next point
    // next to the one before, so it's never torn in two (and one that crosses 180° goes the short way)
    const chain = map._wrapChain, lng = lngNear(ll.lng, chain === undefined || chain === null ? map._wrapRef : chain);
    if (chain !== undefined) map._wrapChain = lng;
    return lng === ll.lng ? ll : L.latLng(ll.lat, lng, ll.alt);
  };
  const project = L.Polyline.prototype._projectLatlngs;
  if (!project._wraps) {
    L.Polyline.prototype._projectLatlngs = function (latlngs, result, bounds) {
      const m = this._map;
      if (!m || m._wrapRef === undefined || m._wrapChain !== undefined) return project.call(this, latlngs, result, bounds);
      m._wrapChain = null;                             // the shape's own rings come through here again, in the chain
      try { return project.call(this, latlngs, result, bounds); } finally { m._wrapChain = undefined; }
    };
    L.Polyline.prototype._projectLatlngs._wraps = true;
  }
  map.latLngToLayerPoint = function (ll) { return toLayer.call(this, near(ll)); };
  map._latLngToNewLayerPoint = function (ll, zoom, center) { return toNew.call(this, near(ll), zoom, center); };
  // but moving the view (setView, panTo, flyTo) goes to the place as given, so the centre stays within ±180°
  map._getCenterOffset = function (ll) { return toLayer.call(this, L.latLng(ll)).subtract(this._getCenterLayerPoint()); };
  map.on("move", () => {
    const c = map.getCenter().lng, half = map.getSize().x / 2 / (256 * 2 ** map.getZoom()) * 360;   // degrees, centre to edge
    if (Math.abs(c - map._wrapRef) <= Math.max(5, 170 - half)) return;
    map._wrapRef = c;
    map.eachLayer((l) => {
      if (l instanceof L.GridLayer) return;
      const ev = l.getEvents && l.getEvents();
      if (ev && ev.viewreset) ev.viewreset.call(l);
    });
  });
}
function trafficLayerClass() { return TrafficLayer || (TrafficLayer = L.Layer.extend({
  initialize() { this.items = []; this._pts = []; this.trails = false; },
  onAdd(map) {
    this._c = L.DomUtil.create("canvas", "traffic-canvas leaflet-zoom-animated");
    map.getPanes().overlayPane.appendChild(this._c);
    map.on("moveend resize", this._redraw, this);
    map.on("zoomanim", this._anim, this);
    map.on("mousemove", this._hover, this);
    map.on("mouseout", this._hideTip, this);
    map.on("click", this._click, this);
    this._redraw();
  },
  onRemove(map) {
    L.DomUtil.remove(this._c);
    map.off("moveend resize", this._redraw, this); map.off("zoomanim", this._anim, this);
    map.off("mousemove", this._hover, this); map.off("mouseout", this._hideTip, this); map.off("click", this._click, this);
    this._hideTip();
  },
  setData(items) { this.items = items; this._redraw(); },
  _anim(e) {
    if (!this._nw) return;
    const scale = this._map.getZoomScale(e.zoom, this._zoom);
    L.DomUtil.setTransform(this._c, this._map._latLngToNewLayerPoint(this._nw, e.zoom, e.center), scale);
  },
  _redraw() {
    const map = this._map;
    if (!map) return;
    const size = map.getSize(), dpr = window.devicePixelRatio || 1, c = this._c;
    this._zoom = map.getZoom(); this._nw = map.containerPointToLatLng([0, 0]);
    L.DomUtil.setPosition(c, map.containerPointToLayerPoint([0, 0]));
    if (c.width !== size.x * dpr || c.height !== size.y * dpr) {
      c.width = size.x * dpr; c.height = size.y * dpr; c.style.width = size.x + "px"; c.style.height = size.y + "px";
    }
    const ctx = c.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, size.x, size.y);
    const z = this._zoom, sc = (z < 4 ? 15 : z < 6 ? 18 : z < 9 ? 21 : 24) / 24;
    this._pts = [];
    const c0 = map.getCenter().lng;                     // the world repeats: draw each aircraft on the copy nearest the view
    if (this.trails) {                                  // recent trails first, under the aircraft
      ctx.lineWidth = z < 6 ? 1 : 1.6; ctx.lineJoin = "round";
      for (const p of this.items) {
        if (!p.trail || p.trail.length < 2) continue;
        ctx.beginPath();
        let on = false;
        let prev = c0;
        for (const [la, lo] of p.trail) {
          prev = lngNear(lo, prev);                       // each point on the copy next to the one before: no jumps at 180°
          const q = map.latLngToContainerPoint([la, prev]);
          if (on) ctx.lineTo(q.x, q.y); else { ctx.moveTo(q.x, q.y); on = true; }
        }
        const q = map.latLngToContainerPoint([p.lat, lngNear(p.lon, prev)]);
        ctx.lineTo(q.x, q.y);
        ctx.globalAlpha = p.friend || p.inParty || p.net === "flare" ? .75 : .45;
        ctx.strokeStyle = p.color; ctx.stroke();
      }
      ctx.globalAlpha = 1;
    }
    ctx.lineWidth = 1.1; ctx.strokeStyle = "rgba(0,0,0,.65)";
    for (const p of this.items) {
      const lon = lngNear(p.lon, c0), pt = map.latLngToContainerPoint([p.lat, lon]);
      if (pt.x < -16 || pt.y < -16 || pt.x > size.x + 16 || pt.y > size.y + 16) continue;
      ctx.save();
      if (p._typeKey !== p.type) { p._typeKey = p.type; p._ic = acIconFor(p.type); }      // its silhouette and size, by type
      const k = sc * acMapScale(p.type, acOnGround(p));                                    // bigger types bigger, smaller on the ground
      ctx.translate(pt.x, pt.y); ctx.rotate((p.hdg || 0) * Math.PI / 180); ctx.scale(k, k);
      acDraw(ctx, p._ic.shape, p.color);
      ctx.restore();
      this._pts.push([pt.x, pt.y, p, lon]);
    }
  },
  find(cp) {
    let best = null, bd = 12 * 12;
    for (const [x, y, p, lon] of this._pts) { const d = (x - cp.x) ** 2 + (y - cp.y) ** 2; if (d <= bd) { bd = d; best = p; this._findLon = lon; } }
    return best;
  },
  _hideTip() { if (this._tip && this._map) this._map.removeLayer(this._tip); this._tip = null; this._tipKey = null; hoverTrail(null); },
  _hover(e) {
    const over = e.originalEvent && e.originalEvent.target;          // an airport's counts or its list are on top
    const p = over && over.closest && over.closest("[data-apt], #apt-pop, .sector-name") ? null : this.find(e.containerPoint);
    this._map.getContainer().style.cursor = p ? "pointer" : "";
    hoverTrail(p);
    if (!p) return this._hideTip();
    if (!this._tip) this._tip = L.tooltip({ direction: "top", offset: [0, -12], className: "ptip", opacity: 1 });
    const k = trailKey(p);
    if (k !== this._tipKey || !this._map.hasLayer(this._tip)) { this._tipKey = k; this._tip.setContent(pilotTip(p)); }
    this._tip.setLatLng([p.lat, this._findLon]);
    if (!this._map.hasLayer(this._tip)) this._tip.addTo(this._map);
  },
  _click(e) { const p = this.find(e.containerPoint); if (p) openPilotFlight(p); },
})); }
function clickTraffic(ev) {
  const p = MAP.traffic && MAP.traffic.find(ev.containerPoint);
  if (p) openPilotFlight(p);
  return !!p;
}
// pilotTip (the hover card) and the flight panel are in pilot.js
// full trails of other traffic, cached briefly so hovering back and forth doesn't refetch
const TRAILS = new Map();
const trailKey = (p) => { const who = p.net === "flare" ? p.uid : p.callsign; return who ? `${p.net}:${who}` : null; };
async function fetchTrail(p) {
  const k = trailKey(p), hit = TRAILS.get(k);
  if (hit && Date.now() - hit.at < 20000) return hit.pts;
  const who = k.slice(k.indexOf(":") + 1);
  const d = await (await fetch(`/api/net/${p.net}/trail/${encodeURIComponent(who)}`)).json();
  TRAILS.set(k, { at: Date.now(), pts: d.trail || [] });
  if (TRAILS.size > 200) TRAILS.delete(TRAILS.keys().next().value);
  return d.trail || [];
}
function drawNetTrail(group, p, trail, weight = 3.5, opacity = .95) {
  group.clearLayers();
  const pts = trail.concat([[p.lat, p.lon, p.alt]]);
  for (let i = 1; i < pts.length; i++) {
    L.polyline([[pts[i - 1][0], pts[i - 1][1]], [pts[i][0], pts[i][1]]], { color: altColor(pts[i][2]), weight, opacity, interactive: false })
      .addTo(group);
  }
}
async function showSelectedTrail(p) {
  MAP.selTrail.clearLayers();
  const k = trailKey(p);
  if (!k) return;
  MAP.selWho = k;
  let trail;
  try { trail = await fetchTrail(p); } catch (e) { return; }
  if (MAP.selWho !== k) return;                         // another aircraft was clicked meanwhile
  drawNetTrail(MAP.selTrail, p, trail);
  if (MAP.hoverWho === k) MAP.hoverTrail.clearLayers();
}
// hovering an aircraft previews its trail (after a short pause, so sweeping the mouse across traffic stays smooth)
function hoverTrail(p) {
  const k = p ? trailKey(p) : null;
  if (k === MAP.hoverWho) return;
  MAP.hoverWho = k;
  clearTimeout(MAP.hoverTimer);
  if (MAP.hoverTrail) MAP.hoverTrail.clearLayers();
  routeHover(null);                                    // back to the open flight's route, if any
  if (!k || k === MAP.selWho) return;
  MAP.hoverTimer = setTimeout(async () => {
    if (MAP.hoverWho === k) routeHover(p);             // the way they're going (pilot.js)
    let trail;
    try { trail = await fetchTrail(p); } catch (e) { return; }
    if (MAP.hoverWho === k && k !== MAP.selWho) drawNetTrail(MAP.hoverTrail, p, trail, 3, .8);
  }, 150);
}
function showPilot(p) {
  clearAtcSel(true);
  showSelectedTrail(p);
  routeSelect(p);
  const tw = p.twin, fs = friendSet();
  const id = tw && tw.net === "flare" && tw.id ? tw.id : pilotId(p);   // a Flare ID follows the pilot onto any network
  const isFriend = !!p.friend;
  const idLabel = p.net === "flare" ? t("Flare ID") : "CID";
  // is a Flare pilot also connected to VATSIM/IVAO? (only said when those networks could be checked)
  const checked = (MAP.netsChecked || []).map((n) => NET_NAMES[n] || n);
  const dot = (on) => `<i class="on-dot${on ? " on" : ""}"></i>`;
  const twinLine = tw ? `<br><span style="color:#a1a1aa">${tw.net === "flare" ? `${t("Flare pilot")} · ${t("Flare ID")} ${esc(tw.id)}`
      : `${dot(true)}${t("Online on")} ${NET_NAMES[tw.net] || tw.net} · CID ${esc(tw.id)}`}</span>`
    : p.net === "flare" && checked.length ? `<br><span style="color:#a1a1aa">${dot(false)}${t("Not online on")} ${checked.join(" " + t("or") + " ")}</span>` : "";
  $("atc-card").innerHTML = `<button class="hbtn atc-x" title="Close">✕</button>
    <div class="atc-one">
      <div class="atc-cs" style="color:${p.color}">${esc(p.callsign)} ${p.premium ? premiumBadge(20) : ""}</div>
      <div class="atc-who">${p.name ? esc(p.name) + " • " : ""}${NET_NAMES[p.net] || p.net}${p.sim ? " • " + esc(SIM_NAMES[p.sim] || p.sim) : ""}</div>
      ${p.team ? `<div class="atc-team">${tmTag(p.team)} ${esc(p.team.name)} · <a href="#" data-open-team="${p.team.id}">${t("Your team")}</a></div>` : ""}
      <div class="atc-stats">
        <div><b>${Math.round(p.alt || 0).toLocaleString()}</b><small>${t("Altitude")} ft</small></div>
        <div><b>${Math.round(p.gs || 0)}</b><small>${t("Ground speed")} kt</small></div>
        <div><b>${String(Math.round(p.hdg || 0)).padStart(3, "0")}°</b><small>${t("Heading")}</small></div>
      </div>
      <div class="atc-info">${p.type ? `<b>${esc(p.type)}</b>` : ""}${p.dep || p.arr ? ` &nbsp;${esc(p.dep || "?")} → ${esc(p.arr || "?")}` : ""}
        ${pilotId(p) ? `<br><span style="color:#a1a1aa">${idLabel} ${esc(pilotId(p))}</span>` : ""}${twinLine}</div>
      ${id ? `<button class="btn friend-btn" id="friend-btn">${isFriend ? "★ " + t("Remove friend") : "☆ " + t("Add friend")}</button>` : ""}
    </div>`;
  $("atc-card").style.display = "block";
  $("atc-card").querySelector(".atc-x").onclick = () => clearAtcSel();
  const ot = $("atc-card").querySelector("[data-open-team]");
  if (ot) ot.onclick = (e) => { e.preventDefault(); openTeam(+ot.dataset.openTeam); };
  if (id) $("friend-btn").onclick = async () => {
    if (isFriend) {                                    // unfriend whichever of their IDs is in the list
      [pilotId(p), tw && tw.id].filter(Boolean).forEach((x) => fs.delete(String(x)));
      renderApp(await post("/api/settings", { friends: [...fs].join(",") })); pollNetworks(true);
    } else await setFriend(id, true);
    $("atc-card").style.display = "none";
  };
}

// their licence (CC BY-NC-SA 4.0) asks for the credit wherever their airspace is shown
const GLASS_CREDIT = 'Tower airspace: <a href="https://github.com/lennycolton/vatglasses-data">VATGlasses</a> (<a href="https://creativecommons.org/licenses/by-nc-sa/4.0/">CC BY-NC-SA 4.0</a>)';
async function pollNetworks() {
  clearTimeout(MAP.netTimer);
  if (!MAP.map) return;
  if (typeof loadTeams === "function") await loadTeams().catch(() => null);   // teammates, in their team's colour
  paintNetDots();
  const wanted = {};
  document.querySelectorAll("[data-net]").forEach((c) => { (wanted[c.dataset.net] = wanted[c.dataset.net] || {})[c.dataset.what] = c.checked; });
  const nets = Object.keys(wanted).filter((n) => wanted[n].pilots || wanted[n].atc);
  // With any traffic on, every network's pilots are read (only the ticked ones are drawn): that's how Flare knows which
  // Flare pilots are also on VATSIM/IVAO, and which friends are online anywhere
  const fetchNets = nets.some((n) => wanted[n].pilots) ? [...new Set(nets.concat(Object.keys(wanted)))] : nets;
  const fetched = await Promise.all(fetchNets.map(async (net) => {
    try { return [net, await (await fetch(`/api/net/${net}`)).json()]; }
    catch (e) { return [net, { pilots: [], atc: [], error: "offline" }]; }
  }));
  const results = fetched.filter(([net]) => nets.includes(net));
  const flareFeed = (fetched.find(([net]) => net === "flare") || [, {}])[1].pilots || [];
  MAP.flareFeed = flareFeed.map((p) => ({ ...p, net: "flare" }));     // a VATSIM/IVAO pilot's Flare side (pilot.js)
  const netFeeds = fetched.filter(([net, d]) => net !== "flare" && !d.error);
  const twins = linkTwins(flareFeed, netFeeds.flatMap(([net, d]) => (d.pilots || []).map((p) => [net, p])));
  MAP.netsChecked = netFeeds.map(([net]) => net);
  MAP.friendsOnline = friendsOnline(fetched, twins, friendSet());
  if (typeof renderFriendList === "function") { renderFriendList("friend-list"); renderFriendList("map-friend-list"); }
  const flareShown = nets.includes("flare") && wanted.flare.pilots;
  const meAt = MAP.me ? MAP.me.getLatLng() : null, my = myIdentity();
  const friends = friendSet(), traffic = [], hidden = [], status = [];
  let nP = 0, nA = 0, nF = 0, glass = false;
  document.querySelectorAll("[data-cnt]").forEach((el) => el.textContent = "");
  for (const net of Object.keys(wanted)) if (!nets.includes(net) && MAP.nets[net]) MAP.nets[net].atc.clearLayers();
  for (const [net, d] of results) {
    const w = wanted[net];
    const g = MAP.nets[net] || (MAP.nets[net] = { atc: L.layerGroup().addTo(MAP.map) });
    g.atc.clearLayers();
    if (MAP.secPop) MAP.secPop.style.display = "none";      // its name was just redrawn
    d.pilots = d.pilots || []; d.atc = d.atc || [];
    const cnt = (what, n) => { const el = document.querySelector(`[data-cnt="${net}:${what}"]`); if (el) el.textContent = n.toLocaleString(); };
    if (net === "flare") {
      if (d.error) status.push(esc(t(d.error)));
      else status.push(t(d.sharing ? "You're visible to other Flare pilots" : "You're not sharing your position"));
    } else if (d.error) status.push(esc(t(d.error)));
    if (w.pilots) {
      // your own aircraft isn't in the Flare list (it's drawn as your plane), but you're one of the pilots online
      const you = net === "flare" && d.sharing && !!MAP.me ? 1 : 0;
      cnt("pilots", d.pilots.length + you); nP += d.pilots.length + you;
      const cel = document.querySelector('[data-cnt="flare:pilots"]');
      if (net === "flare" && cel) cel.title = you ? t("Including you") : "";
      for (const p of d.pilots) {
        const tw = twins.get(p);
        const fr = friends.has(pilotId(p)) || !!(tw && friends.has(tw.id));
        const dup = (tw && tw.net === "flare" && flareShown)   // drawn once, as the Flare pilot
          || (net !== "flare" && isMe(net, p, meAt, my));       // or it's you, already drawn as your own aircraft
        if (fr && !dup) nF++;
        const inParty = net === "flare" && p.party && myParty() && p.party === myParty().code;
        const team = typeof teamOf === "function" ? teamOf(net === "flare" ? p.fid : tw && tw.net === "flare" ? tw.id : null) : null;
        (dup ? hidden : traffic).push({ ...p, net, friend: fr, inParty, twin: tw ? { net: tw.net, id: tw.id } : null,
          team: team ? { id: team.id, tag: team.tag, name: team.name, color: team.color } : null,
          color: fr ? FRIEND_COLOR : inParty ? PARTY_COLOR : team ? tmColor(team) : net === "flare" && p.premium && p.color ? p.color : netColor(net) });
      }
    }
    if (w.atc) cnt("atc", d.atc.length);
    if (w.atc) {
      nA += d.atc.length;
      const fill = isDark() ? "#ededef" : "#18181b";
      const me = MAP.lastSample, myAlt = me && !me.on_ground ? me.alt_ft : null;
      for (const [fid, geom] of Object.entries(d.sectors || {})) {
        const owners = d.atc.filter((a) => a.fir === fid);
        const tracon = fid.startsWith("T:");
        // in flight, an area whose levels you're outside (above an approach area or a TMA, below an upper sector) can't
        // be your airspace: it's drawn faintly, out of the way
        const away = myAlt !== null && !atLevel(owners[0], myAlt);
        const col = tracon ? "#22c55e" : "#ff8a1f";
        const base = away ? { color: col, weight: .8, opacity: .35, fillColor: tracon ? col : fill, fillOpacity: .02 }
          : tracon ? { color: col, weight: 1.2, fillColor: col, fillOpacity: .08 } : { color: col, weight: 1.2, fillColor: fill, fillOpacity: .06 };
        const selKey = net + "|" + fid;
        const layer = L.geoJSON({ type: "Feature", geometry: geom }, { style: base })
          .bindTooltip(atcTip(owners), ATC_TIP)
          .on("click", (ev) => { L.DomEvent.stopPropagation(ev); if (!clickTraffic(ev)) selectAtc(selKey, layer, base, owners, net); })
          .addTo(g.atc);
        if (MAP.atcSel && MAP.atcSel.key === selKey) selectAtc(selKey, layer, base, owners, net, true);
        sectorName(g.atc, layer, owners[0].callsign, away ? "faded" : "", atcTip(owners), () => selectAtc(selKey, layer, base, owners, net), fid.startsWith("T:"));
      }
      // booked positions due on soon: their sectors greyed out (online ones are drawn above)
      d.booked = d.booked || [];
      for (const [fid, geom] of Object.entries(d.booked_sectors || {})) {
        const owners = d.booked.filter((a) => a.fir === fid);
        if (!owners.length) continue;
        const base = { color: BOOKED_COLOR, weight: 1.2, dashArray: "5 4", fillColor: BOOKED_COLOR, fillOpacity: .1 };
        const selKey = net + "|booked:" + fid;
        const layer = L.geoJSON({ type: "Feature", geometry: geom }, { style: base })
          .bindTooltip(atcTip(owners), ATC_TIP)
          .on("click", (ev) => { L.DomEvent.stopPropagation(ev); if (!clickTraffic(ev)) selectAtc(selKey, layer, base, owners, net); })
          .addTo(g.atc);
        layer.bringToBack();
        if (MAP.atcSel && MAP.atcSel.key === selKey) selectAtc(selKey, layer, base, owners, net, true);
        sectorName(g.atc, layer, owners[0].callsign, "booked", atcTip(owners), () => selectAtc(selKey, layer, base, owners, net), fid.startsWith("T:"));
      }
      if (Object.values(d.zones || {}).some((z) => z.by === "VATGlasses")) glass = true;
      // tower areas: the real control zone where there is one (solid), else drawn from the airport's runways (dashed)
      for (const [icao, zone] of Object.entries(d.zones || {})) {
        const owners = d.atc.filter((a) => zone.airports.includes(a.callsign.toUpperCase().split("_")[0]) && ["TWR", "GND", "DEL", "ATIS"].includes(a.kind));
        if (!owners.length) continue;
        const base = { color: ATC_COLORS.TWR, weight: 1.2, dashArray: zone.real ? null : "4 3", fillColor: ATC_COLORS.TWR, fillOpacity: zone.real ? .13 : .07 };
        const selKey = net + "|twr:" + icao;
        const layer = L.polygon(zone.polys.map((p) => [p]), base)
          .bindTooltip(`${zone.real ? esc(zone.name || t("Tower area")) : t("Tower area (approximate)")}<br>` + owners.map((a) => `<b>${esc(a.callsign)}</b> ${esc(a.freq || "")}`).join("<br>"), { sticky: true })
          .on("click", (ev) => { L.DomEvent.stopPropagation(ev); if (!clickTraffic(ev)) selectAtc(selKey, layer, base, owners, net); })
          .addTo(g.atc);
        if (MAP.atcSel && MAP.atcSel.key === selKey) selectAtc(selKey, layer, base, owners, net, true);
      }
      APTS.atc[net] = d.atc.concat(d.booked || []);
    }
    if (w.pilots && d.airports) APTS.traffic[net] = d.airports;
  }
  if (MAP.map.attributionControl && glass !== !!MAP.glassCredit) MAP.map.attributionControl[glass ? "addAttribution" : "removeAttribution"](GLASS_CREDIT);
  MAP.glassCredit = glass;
  for (const net of Object.keys(APTS.atc)) if (!nets.includes(net) || !wanted[net].atc) delete APTS.atc[net];
  for (const net of Object.keys(APTS.traffic)) if (!nets.includes(net) || !wanted[net].pilots) delete APTS.traffic[net];
  APTS.pilots = traffic.concat(hidden);
  MAP.friendTraffic = traffic.filter((p) => p.friend);           // friends drawn on the map (friends.js: Friends flying)
  MAP.teamTraffic = traffic.filter((p) => p.team);               // teammates (teams.js: Show on map)
  if (typeof updateMapFriends === "function") updateMapFriends();
  drawAirports();
  refreshInbound();
  MAP.busy.clearLayers();
  if ($("ml-busy").checked) {
    const seen = {};
    for (const [net, d] of results) if (wanted[net].pilots) for (const b of d.busy || []) {
      const k = b.icao, e = seen[k] || (seen[k] = { ...b, dep: 0, arr: 0, nets: [] });
      e.dep += b.dep; e.arr += b.arr; e.nets.push(NET_NAMES[net]);
    }
    const list = Object.values(seen).sort((x, y) => (y.dep + y.arr) - (x.dep + x.arr)).slice(0, 25);
    const top = Math.max(1, ...list.map((b) => b.dep + b.arr));
    for (const b of list) {
      const n = b.dep + b.arr;
      L.circleMarker([b.lat, b.lon], { radius: 8 + 16 * n / top, color: "#ff7a00", weight: 1, fillColor: "#ff7a00", fillOpacity: .12 + .2 * n / top })
        .bindTooltip(`<b>${esc(b.icao)}</b> · ${t("busy")}<br>${b.dep} ${t("departing")} · ${b.arr} ${t("arriving")}<br><small>${b.nets.join(", ")}</small>`)
        .addTo(MAP.busy);
    }
  }
  // friends on top, then Flare pilots, then the rest
  traffic.sort((a, b) => (a.friend - b.friend) || (!!a.inParty - !!b.inParty) || (!!a.team - !!b.team) || ((a.net === "flare") - (b.net === "flare")));
  if (MAP.traffic) MAP.traffic.setData(traffic);
  if (typeof pfRefresh === "function") pfRefresh(traffic.concat(hidden));
  $("net-total").textContent = nets.length ? `${t("Showing")}: ${nP.toLocaleString()} ${t("pilots")} · ${nA.toLocaleString()} ATC` +
    (nF ? ` · ${nF} ${t(nF === 1 ? "friend" : "friends")}` : "") : "";
  $("net-status").innerHTML = status.join("<br>");
  if (nets.length) MAP.netTimer = setTimeout(pollNetworks, 15000);
}
// ---- airports: the ICAO, its ATC letters, and its traffic counted by kind (hover a count for the list)
const APTS = { atc: {}, traffic: {}, pilots: [] };
const APT_KINDS = [                                    // [kind, title, symbol, colour]
  ["dep", "Departures", "▲", "#22c55e"], ["local", "Locals", "▬", "#a855f7"], ["prefile", "Prefiles", "▬", null],
  ["arr", "Arrivals", "▼", "#f59e0b"], ["landed", "Landed", "▼", "#ef4444"]];
function aptKindColor(c) { return c || (isDark() ? "#e4e4e7" : "#52525b"); }
function drawAirports() {
  if (!MAP.map) return;
  if (!MAP.apts) {
    MAP.map.createPane("apts").style.zIndex = 640;     // above the aircraft, so the counts can be hovered
    MAP.apts = L.layerGroup().addTo(MAP.map); MAP.map.on("zoomend moveend", () => drawAirports()); wireAptPop();
  }
  const pop = $("apt-pop");
  if (pop && pop.style.display === "block") { MAP.aptPending = true; return; }   // redraw once the list closes
  MAP.aptPending = false;
  MAP.apts.clearLayers();
  const apts = {};                                     // icao -> {lat, lon, atc: [[net, a]], counts, lists}
  const get = (icao, lat, lon) => apts[icao] || (apts[icao] = { icao, lat, lon, atc: [], lists: Object.fromEntries(APT_KINDS.map((k) => [k[0], []])) });
  for (const [net, list] of Object.entries(APTS.atc))
    for (const a of list) if (a.lat !== null && ATC_LETTER[a.kind] && (!a.fir || a.kind === "APP")) get(a.callsign.split("_")[0], a.lat, a.lon).atc.push([net, a]);
  for (const [net, list] of Object.entries(APTS.atc))           // approach shows in the details, not as a letter
    for (const a of list) if (a.kind === "APP" && a.lat !== null && apts[a.callsign.split("_")[0]]) apts[a.callsign.split("_")[0]].atc.push([net, a]);
  for (const [net, map] of Object.entries(APTS.traffic))
    for (const [icao, e] of Object.entries(map)) { const x = get(icao, e.lat, e.lon); for (const [k] of APT_KINDS) for (const r of e[k] || []) x.lists[k].push({ ...r, net }); }
  // how much traffic an airport needs to show at this zoom (airports with ATC always show)
  const z = MAP.map.getZoom(), need = z >= 7 ? 1 : z >= 6 ? 3 : z >= 5 ? 6 : z >= 4 ? 12 : 25;
  const view = MAP.map.getBounds().pad(0.2), c0 = MAP.map.getCenter().lng;    // the view can reach past 180°
  const shown = Object.values(apts).map((a) => ({ ...a, n: APT_KINDS.reduce((s, [k]) => s + a.lists[k].length, 0) }))
    .filter((a) => (a.atc.some(([, x]) => x.kind !== "APP") || a.n >= need) && view.contains([a.lat, lngNear(a.lon, c0)]))
    .sort((x, y) => y.n - x.n).slice(0, 400);
  MAP.aptShown = {};
  for (const a of shown) {
    MAP.aptShown[a.icao] = a;
    const kinds = [...new Set(a.atc.map(([, x]) => x.kind))].filter((k) => ATC_LETTER[k])
      .sort((x, y) => ["DEL", "GND", "TWR", "ATIS"].indexOf(x) - ["DEL", "GND", "TWR", "ATIS"].indexOf(y));
    const live = (k) => a.atc.some(([, x]) => x.kind === k && !x.booked);       // only booked: a grey letter
    const counts = APT_KINDS.filter(([k]) => a.lists[k].length).map(([k, , sym, c]) =>
      `<span data-apt="${esc(a.icao)}" data-k="${k}" style="color:${aptKindColor(c)}"><i>${sym}</i>${a.lists[k].length}</span>`).join("");
    L.marker([a.lat, a.lon], { icon: L.divIcon({ className: "apt-marker", iconSize: [0, 0],
      html: `<div class="apt" data-icao="${esc(a.icao)}"><div class="apt-l"><b>${esc(a.icao)}</b>${scBadge(a.icao)}${kinds.length ? `<div class="atc-icon" data-apt="${esc(a.icao)}" data-k="atc">${kinds.map((k) => !live(k)
        ? `<i class="bk" style="background:${BOOKED_COLOR};color:#1c1917" title="${esc(t("Booked"))}">${ATC_LETTER[k]}</i>`
        : k === "ATIS" ? `<i data-apt="${esc(a.icao)}" data-k="atis" style="background:${ATC_COLORS[k]};color:#1c1917">${ATC_LETTER[k]}</i>`
        : `<i style="background:${ATC_COLORS[k] || "#71717a"};color:#fff">${ATC_LETTER[k]}</i>`).join("")}</div>` : ""}</div>
        ${counts ? `<div class="apt-n">${counts}</div>` : ""}</div>` }), keyboard: false, pane: "apts" })
      .addTo(MAP.apts);
  }
}
// hovering an airport draws a dashed line from it to each aircraft flying in (great circle, coloured as Arrivals)
function showInbound(icao) {
  if (!MAP.map) return;
  if (!MAP.inbound) MAP.inbound = L.layerGroup().addTo(MAP.map);
  if (icao === MAP.inboundIcao && !showInbound.refresh) return;
  MAP.inboundIcao = icao;
  MAP.inbound.clearLayers();
  const a = icao && MAP.aptShown && MAP.aptShown[icao];
  if (!a) return;
  const byKey = new Map((APTS.pilots || []).map((p) => [p.net + ":" + p.callsign, p]));
  const seen = new Set(), col = aptKindColor(APT_KINDS.find((k) => k[0] === "arr")[3]);
  for (const r of a.lists.arr || []) {
    const p = byKey.get(r.net + ":" + r.cs);
    if (!p || p.lat === null || p.lat === undefined) continue;
    const at = p.lat.toFixed(3) + "," + p.lon.toFixed(3);       // a pilot on Flare and VATSIM at once gets one line
    if (seen.has(at)) continue;
    seen.add(at);
    L.polyline(gcPoints([p.lat, p.lon], [a.lat, a.lon]), { color: col, weight: 1.8, opacity: .9, dashArray: "6 6", interactive: false })
      .addTo(MAP.inbound);
  }
}
function refreshInbound() {
  if (!MAP.inboundIcao) return;
  showInbound.refresh = true; showInbound(MAP.inboundIcao); showInbound.refresh = false;
}
// the list that opens when you hover a count (it stays open while the mouse is on it)
function wireAptPop() {
  const box = MAP.map.getContainer();
  let pop = $("apt-pop");
  if (!pop) { pop = document.createElement("div"); pop.id = "apt-pop"; pop.className = "apt-pop"; box.appendChild(pop); }
  L.DomEvent.disableClickPropagation(pop); L.DomEvent.disableScrollPropagation(pop);
  let hideT;
  const hide = () => { hideT = setTimeout(() => { pop.style.display = "none"; pop.dataset.key = ""; if (MAP.aptPending) drawAirports(); }, 250); };
  box.addEventListener("mouseover", (e) => {
    const el = e.target.closest && e.target.closest("[data-apt]");
    if (el) { clearTimeout(hideT); showAptPop(el); } else if (e.target.closest && e.target.closest("#apt-pop")) clearTimeout(hideT);
    // the inbound lines stay while the mouse is on the airport or on its open list
    const apt = e.target.closest && e.target.closest(".apt[data-icao]");
    const onPop = e.target.closest && e.target.closest("#apt-pop") && pop.style.display === "block";
    showInbound(apt ? apt.dataset.icao : onPop ? (pop.dataset.key || "").split("|")[0] : null);
  });
  box.addEventListener("mouseout", (e) => { if (e.target.closest && e.target.closest("[data-apt], #apt-pop")) hide(); });
  box.addEventListener("mouseleave", () => showInbound(null));
  box.addEventListener("click", (e) => {
    const lab = e.target.closest && e.target.closest(".apt-l > b");
    if (lab) {                                         // the ICAO opens the airport panel (airport.js)
      L.DomEvent.stop(e);
      const apt = lab.closest(".apt[data-icao]");
      if (apt) openAirport(apt.dataset.icao);
      return;
    }
    const el = e.target.closest && e.target.closest("[data-apt]");
    if (el) {                                          // the ATC letters open the controllers' details
      L.DomEvent.stop(e);
      const a = MAP.aptShown[el.dataset.apt];
      if (a && (el.dataset.k === "atc" || el.dataset.k === "atis")) { const owners = a.atc.map(([, x]) => x); selectAtc(a.atc[0][0] + "|@" + a.icao, null, null, owners, a.atc[0][0]); }
      return;
    }
    const link = e.target.closest && e.target.closest("#apt-pop [data-url]");
    if (link) { L.DomEvent.stop(e); if (typeof openUrl === "function") openUrl(link.dataset.url); else window.open(link.dataset.url); return; }
    const row = e.target.closest && e.target.closest("#apt-pop [data-cs]");
    if (row) {                                         // a pilot in the list: show them on the map
      const p = (APTS.pilots || []).find((x) => x.callsign === row.dataset.cs && x.net === row.dataset.net);
      if (p) { MAP.map.panTo([p.lat, p.lon]); showPilot(p); }
    }
  });
}
function showAptPop(el) {
  const pop = $("apt-pop"), a = MAP.aptShown[el.dataset.apt], k = el.dataset.k;
  if (!a || !pop) return;
  const key = a.icao + "|" + k;
  if (pop.dataset.key === key && pop.style.display === "block") return;
  pop.dataset.key = key;
  let title, color, rows, cls = "";
  if (k === "atis") {                                  // the ATIS text, as the controller wrote it
    const atis = a.atc.filter(([, x]) => x.kind === "ATIS" && !x.booked);
    const nm = (atis[0] && atis[0][1].name || a.icao).replace(/\s+(international|intl\.?|airport)\b.*$/i, "");
    title = `${nm} ATIS`; color = ATC_COLORS.ATIS; cls = " atis";
    rows = atis.map(([net, x]) => `<div class="apt-row atis-one"><div class="atis-h"><b class="cs">${esc(x.callsign)}</b>
        <span class="fq">${esc(x.freq || "—")}</span><span class="sp"></span>
        ${x.controller ? `<b>${esc(x.controller)}</b>` : ""}${x.rating ? `<span class="rt">${esc(x.rating)}</span>` : ""}
        ${x.code ? `<span class="code">${t("Info")} ${esc(x.code)}</span>` : ""}${Object.keys(APTS.atc).length > 1 ? `<small>${NET_NAMES[net] || net}</small>` : ""}</div>
        <div class="atis-txt">${(x.info || []).length ? x.info.map(linkify).join("<br>") : `<i>${t("No ATIS text")}</i>`}</div></div>`);
  } else if (k === "atc") {
    title = `${a.icao} ATC`; color = ATC_COLORS.TWR;
    rows = a.atc.map(([net, x]) => x.booked ? `<div class="apt-row booked"><b class="cs">${esc(x.callsign)}</b><span class="dot">•</span>${esc(bookedText(x))}</div>`
      : `<div class="apt-row"><b class="cs">${esc(x.callsign)}</b><span class="dot">•</span>${esc(x.freq || "—")}
      ${x.controller ? `<span class="dot">•</span><b>${esc(x.controller)}</b>` : ""}${Object.keys(APTS.atc).length > 1 ? `<span class="dot">•</span>${NET_NAMES[net] || net}` : ""}</div>`);
  } else {
    const kind = APT_KINDS.find((x) => x[0] === k);
    title = `${a.icao} ${t(kind[1])}`; color = aptKindColor(kind[3]);
    const inbound = k === "arr" || k === "landed";
    const live = new Set((APTS.pilots || []).map((p) => p.net + ":" + p.callsign));
    rows = a.lists[k].map((r) => {
      const other = inbound ? r.dep : r.arr;
      return `<div class="apt-row ${live.has(r.net + ":" + r.cs) ? "go" : ""}" data-cs="${esc(r.cs || "")}" data-net="${esc(r.net)}"><b class="cs">${esc(r.cs || "")}</b>
        ${r.dep || r.arr ? `<span class="dot">•</span>${esc(r.ac || "")}${other ? `<span class="dot">•</span>${t(inbound ? "from" : "to")} <b>${esc(other)}</b>` : ""}`
          : `<span class="dot">•</span>${t("No flight plan")}`}
        ${r.nm !== null && r.nm !== undefined ? `<span class="dot">•</span>${r.nm.toLocaleString()} nm` : ""}
        <span class="dot">•</span><b>${esc(k === "prefile" ? String(r.cid || "") : r.name || String(r.cid || ""))}</b></div>`;
    });
  }
  pop.className = "apt-pop" + cls;
  pop.innerHTML = `<div class="apt-t" style="color:${color}">${esc(title)}</div><div class="apt-rows">${rows.join("")}</div>`;
  const br = MAP.map.getContainer().getBoundingClientRect(), r = el.getBoundingClientRect();
  pop.style.display = "block";
  const w = pop.offsetWidth, h = pop.offsetHeight;
  let x = r.right - br.left + 10, y = r.top - br.top - 14;
  if (x + w > br.width - 8) x = Math.max(8, r.left - br.left - w - 10);
  y = Math.max(8, Math.min(y, br.height - h - 8));
  pop.style.left = x + "px"; pop.style.top = y + "px";
}
// ---- you on VATSIM (connection, filed plan, squawk) and the ATIS at your airports
const NETME = { timer: null, data: null };
function netMeOn() { const n = ((appInfo || {}).settings || {}).network; return (n === "vatsim" || n === "ivao") && !!(appInfo && appInfo.flight) ? n : ""; }
async function pollNetMe() {
  clearTimeout(NETME.timer);
  NETME.timer = setTimeout(pollNetMe, 30000);
  if (!netMeOn()) { NETME.data = null; return; }
  try { NETME.data = await (await fetch("/api/net/me")).json(); } catch (e) { return; }
  if (typeof renderFlightCard === "function" && $("flight-card")) renderFlightCard();
  renderNetMeCard();
}
// the ATIS for one side ("dep" or "arr") of your flight: {icao, letter, runways, approach, callsign, freq, lines}
function atisFor(side) {
  const a = NETME.data && NETME.data.atis && NETME.data.atis[side];
  const s = a && a[side];
  return s ? { icao: a.icao, qnh: a.qnh, ...s } : null;
}
function atisLine(side) {
  const a = atisFor(side);
  if (!a) return "";
  const rw = (a.runways || []).join(", ");
  return `${t("ATIS")} ${esc(a.letter || "")}${rw ? ` · ${t(side === "arr" ? "landing" : "departing")} ${esc(rw)}` : ""}${a.approach ? ` · ${esc(a.approach)}` : ""}`;
}
function squawkHtml(sq, bare) {
  const lb = bare ? "" : t("Squawk") + " ";
  if (!sq || !sq.assigned) return sq && sq.set ? `${lb}${esc(sq.set)}` : "";
  return sq.ok === false ? `<b class="bad">⚠ ${lb}${esc(sq.set || "—")}, ${t("assigned")} ${esc(sq.assigned)}</b>`
    : `${lb}${esc(sq.assigned)}${sq.ok ? " ✓" : ""}`;
}
function fmtLevel(v) { const n = parseInt(String(v || "").replace(/^FL/i, ""), 10); return !n ? esc(v || "") : "FL" + String(n >= 1000 ? Math.round(n / 100) : n).padStart(3, "0"); }
// one line on the flight card: connection, squawk, plan check, arrival ATIS
function fcNetLine() {
  const d = NETME.data;
  if (!d || !netMeOn()) return "";
  const parts = [];
  if (d.network === "vatsim") {
    const me = d.me;
    parts.push(me ? `<b class="${me.state === "connected" ? "good" : ""}">${me.state === "connected" ? "●" : "◐"} VATSIM · ${esc(me.callsign || "")}</b>`
      : `<span class="sub">○ ${t("Not on VATSIM")}</span>`);
    const sq = squawkHtml(d.squawk);
    if (sq) parts.push(sq);
    if ((d.checks || []).length) parts.push(`<b class="bad" title="${esc(d.checks.map((c) => `${t(c.what)}: ${c.filed} / ${c.planned}`).join("\n"))}">⚠ ${t("Filed plan differs")}</b>`);
  }
  const arr = atisFor("arr"), dep = atisFor("dep"), s = MAP.lastSample;
  const show = s && s.on_ground && dep ? ["dep", dep] : arr ? ["arr", arr] : dep ? ["dep", dep] : null;
  if (show) parts.push(`<span title="${esc((show[1].lines || []).join("\n"))}">${esc(show[1].icao)} ${atisLine(show[0])}</span>`);
  return parts.length ? `<div class="fc-net">${parts.join(`<span class="sep">·</span>`)}</div>` : "";
}
// the EFB's Online card
function renderNetMeCard() {
  const box = $("efb-net");
  if (!box) return;
  const d = NETME.data, net = netMeOn();
  if (!net) { box.style.display = "none"; return; }
  box.style.display = "";
  if (!d) { box.innerHTML = `<h3>${NETWORKS[net]}</h3><div class="msg">${t("Looking for you on the network…")}</div>`; return; }
  let h = `<h3>${NETWORKS[d.network] || "VATSIM"}</h3>`;
  if (d.network === "vatsim") {
    const me = d.me;
    if (!me) {
      h += `<div><b>○ ${t("Not connected")}</b></div><div class="msg" style="margin:4px 0 0">${d.cid ? t("Flare can't see your CID on VATSIM yet: it shows here a few seconds after you connect or prefile.")
        : t("Add your VATSIM CID in Settings so Flare can find your prefile too. Until then it looks for your callsign and your aircraft's position.")}</div>`;
    } else {
      const fp = me.plan || {};
      h += `<div><b class="${me.state === "connected" ? "good" : ""}">${me.state === "connected" ? "● " + t("Connected as") : "◐ " + t("Flight plan received for")} ${esc(me.callsign || "")}</b>
        ${me.state === "connected" && me.since ? `<span class="sub"> · ${t("online")} ${onlineFor(me.since)}${me.server ? " · " + esc(me.server) : ""}</span>` : ""}</div>
        <div class="efb-kv" style="margin-top:8px">
          ${fp.dep ? `<span>${t("Filed")}</span><b>${esc(fp.dep)} → ${esc(fp.arr || "")} · ${esc(fp.aircraft || "")} · ${fmtLevel(fp.level)}${fp.revision ? ` <span class="sub">(${t("rev.")} ${esc(fp.revision)})</span>` : ""}</b>` : ""}
          ${d.squawk && (d.squawk.assigned || d.squawk.set) ? `<span>${t("Squawk")}</span><b>${squawkHtml(d.squawk, true)}</b>` : ""}</div>`;
      if (d.squawk && d.squawk.ok === false) h += `<div class="msg bad" style="margin:4px 0 0">${t("Set your transponder to the code ATC assigned:")} <b>${esc(d.squawk.assigned)}</b></div>`;
      h += (d.checks || []).length ? `<div class="net-checks"><b class="bad">⚠ ${t("Your filed plan differs from your plan in Flare:")}</b>${d.checks.map((c) => `<div><span>${t(c.what)}</span>
          ${c.what === "Route" ? `${(c.missing || []).length ? `${t("not filed")}: <b>${esc(c.missing.join(" "))}</b>` : ""}${(c.missing || []).length && (c.extra || []).length ? " · " : ""}${(c.extra || []).length ? `${t("only filed")}: <b>${esc(c.extra.join(" "))}</b>` : ""}`
            : `${t("filed")} <b>${esc(c.filed)}</b>, ${t("planned")} <b>${esc(c.planned)}</b>`}</div>`).join("")}</div>`
        : fp.dep ? `<div class="msg good" style="margin:6px 0 0">✓ ${t("Your filed plan matches your plan in Flare.")}</div>` : "";
    }
  }
  for (const side of ["dep", "arr"]) {
    const a = atisFor(side);
    if (!a) continue;
    h += `<div class="net-atis"><div class="efb-sub">${t(side === "dep" ? "Departure" : "Arrival")} · ${esc(a.icao)} ${t("ATIS")} <b>${esc(a.letter || "—")}</b>
      <span class="sub">${esc(a.freq || "")}</span></div>
      <div>${(a.runways || []).length ? `${t(side === "arr" ? "Landing" : "Departing")} <b>${esc(a.runways.join(", "))}</b>` : t("Runways not found in the ATIS")}${a.approach ? ` · ${esc(a.approach)} ${t("approach")}` : ""}${a.qnh ? ` · QNH ${esc(a.qnh)}` : ""}</div>
      <details><summary>${t("Full ATIS")}</summary><div class="metar">${(a.lines || []).map(esc).join("<br>")}</div></details></div>`;
  }
  box.innerHTML = h;
}
setTimeout(pollNetMe, 1500);
function atisNotice(n) {          // "EGLL information L is current (was K): landing 27L, ILS approach."
  const rw = (n.runways || []).join(", ");
  return `${n.icao} ${t("information")} ${n.letter} ${t("is current")} (${t("was")} ${n.was})${rw ? `: ${t("landing")} ${rw}` : ""}${n.approach ? `, ${n.approach} ${t("approach")}` : ""}.`;
}
