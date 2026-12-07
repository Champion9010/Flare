// Flare — flight and departure reports, the logbook's route map. Classic script: shares globals with the other files in js/.
// ------------------------------------------------------------------ flights: report & charts
async function openFlight(id) {
  selectedFlight = id; selectedId = null; selectedDep = null; reportBack = null; renderLog();
  const r = await (await fetch(`/api/flights/${id}`)).json();
  showView("report"); renderReport(r);
}
// "Flown on VATSIM as BAW123": the network you were connected to when the report was logged
function onlineTag(r) {
  const o = r && r.online;
  return o && o.callsign ? ` · <span class="online-tag">${t("Flown on")} ${o.network === "ivao" ? "IVAO" : "VATSIM"} ${t("as")} ${esc(o.callsign)}</span>` : "";
}
function renderFlight(r) {
  current = r;
  const tm = r.times, d = r.distance, fu = r.fuel, sc = r.score, f = r.flight;
  const circ = 2 * Math.PI * 40, off = circ * (1 - (sc.total || 0) / 100);
  $("r-title").textContent = `Flight #${r.id ?? ""} · ${r.created_at.replace("T", " ")}`;
  $("btn-share").style.display = "none"; $("btn-replay").style.display = "none";
  $("btn-flightmap").style.display = r.imported ? "none" : "";
  // each part at least as wide as its label, so a 1-minute taxi still reads "Taxi 1m"
  const seg = (label, min, color) => min ? `<div style="flex:${Math.max(min, 0.5)} 1 0;min-width:max-content;background:${color};padding:4px 6px;color:#fff;font-size:11px;white-space:nowrap">${label} ${hm(min)}</div>` : "";
  const plan = f && !r.imported ? `<div class="plancheck"><b>${esc(f.flight || f.callsign || "Flight")}</b> planned ${esc(f.origin)} → ${esc(f.destination)}
      ${f.route_matches ? `<b style="color:var(--good)">✓ flown as planned</b>` : `<b style="color:var(--warn)">✗ route differs</b>`}
      ${f.actual_burn ? `<div style="margin-top:4px">Trip burn ${fmtW(f.actual_burn, planUnit(f.units))}${f.burn_vs_plan !== undefined ? ` (${fmtW(f.burn_vs_plan, planUnit(f.units), true)} vs plan)` : ""}` +
        `${f.block_vs_plan_min !== undefined ? ` · block ${f.block_vs_plan_min >= 0 ? "+" : ""}${f.block_vs_plan_min} min vs plan` : ""}</div>` : ""}
      ${f.arrival_delay_min !== undefined ? `<div style="margin-top:4px">${f.on_time ? `<b style="color:var(--good)">${t("On time")}</b>` : `<b style="color:var(--warn)">${t("Late")}</b>`}
        · ${t("arrived")} ${Math.abs(f.arrival_delay_min)} min ${f.arrival_delay_min <= 0 ? t("early") : t("late")}${f.off_block_delay_min !== undefined
          ? ` · ${t("off blocks")} ${f.off_block_delay_min >= 0 ? "+" : ""}${f.off_block_delay_min} min` : ""}</div>` : ""}</div>` : "";
  let h = `<div class="hero"><div>
      <div class="vs" style="font-size:40px">${esc(r.origin || "—")}<span style="color:var(--brand);margin:0 8px">→</span>${esc(r.destination || "—")}</div>
      <div class="label">${esc((f && f.flight) || r.aircraft || "")}</div>
      <div class="sub">${esc(r.aircraft || "")}${r.air_start ? " · started in the air" : ""}${r.slewed ? " · slewed en route" : ""}${r.touch_and_gos ? ` · ${r.touch_and_gos} touch-and-go` : ""}${onlineTag(r)}</div></div>
    <div class="ring"><svg width="92" height="92"><circle cx="46" cy="46" r="40" fill="none" stroke="${css("--panel2")}" stroke-width="8"/>
      <circle cx="46" cy="46" r="40" fill="none" stroke="${scoreColor(sc.total)}" stroke-width="8" stroke-linecap="round"
        stroke-dasharray="${circ}" stroke-dashoffset="${off}"/></svg>
      <div class="g"><div><b>${sc.grade || "—"}</b><small>${sc.total != null ? sc.total + "/100" : t("no grade")}</small></div></div></div></div>
  ${plan}
  ${r.imported ? `<div class="ft-missing"><span>⇪</span><div class="grow"><b>${t("Imported from a CSV file")}</b>
    <div class="sub">${t("Its route, times and figures came from the file, so there's no track, departure or landing analysis, or grade.")}</div></div></div>` : ""}
  ${!r._friend && !r.imported && (!tm.block_min || r.air_start) && !r.times_edited ? `<div class="ft-missing"><span>⏱</span><div class="grow"><b>${t("Flare didn't see all of this flight")}</b>
    <div class="sub">${t("If it was started late, add your off-blocks and take-off times and fuel so your hours and hangar are right.")}</div></div>
    <button class="btn" data-ftedit="1">${t("Add times")}</button></div>` : ""}
  <div style="display:flex;border-radius:8px;overflow:hidden;margin-top:14px">${seg("Taxi", tm.taxi_out_min, "#52525b")}${seg("Air", tm.air_min, css("--accent"))}${seg("Taxi", tm.taxi_in_min, "#52525b")}</div>
  <div class="grid">
    <div><small>Block time</small><b>${hm(tm.block_min)}</b></div>
    <div><small>Air time</small><b>${hm(tm.air_min)}</b></div>
    <div><small>Taxi out / in</small><b>${tm.taxi_out_min === null ? "—" : fmt(tm.taxi_out_min, 0) + "m"} / ${tm.taxi_in_min === null ? "—" : fmt(tm.taxi_in_min, 0) + "m"}</b></div>
    <div><small>Distance flown</small><b>${fmt(d.flown_nm)} nm</b></div>
    <div><small>Great circle</small><b>${fmt(d.great_circle_nm)} nm</b></div>
    <div><small>Cruise altitude</small><b>${r.max_alt_ft >= 18000 ? "FL" + Math.round(r.max_alt_ft / 100) : fmt(r.max_alt_ft) + " ft"}</b></div>
    <div><small>Max ground speed</small><b>${fmt(r.max_gs_kt)} kt</b></div>
    <div><small>Fuel used (block)</small><b>${fu.block_lb ? fmtW(fu.block_lb) : "—"}</b></div>
    <div><small>Fuel remaining</small><b>${fu.remaining_lb ? fmtW(fu.remaining_lb) : "—"}</b></div>
  </div>
  ${r._friend ? "" : `<button class="ft-edit" data-ftedit="1">✎ ${t("Edit times & fuel")}</button>`}${r.times_edited
    ? ` <span class="ft-edited">${r._friend ? "⏱ " : "· "}${t("times entered by hand")}${r.clock && r.clock.off_blocks ? ` (${t("off blocks")} ${esc(r.clock.off_blocks)})` : ""}</span>` : ""}
  ${r.imported ? "" : `<div class="section"><h3>Departure &amp; landing</h3><div class="gates">
    ${r.departure_id ? `<div class="gate" style="cursor:pointer" data-fdep="${r.departure_id}"><span class="dot" style="background:${scoreColor(r.departure_score)}"></span>
      <div class="grow"><b>Departure</b> ${esc([r.origin, r.origin_rwy].filter(Boolean).join(" "))} — score ${r.departure_score}</div><span class="sub">View →</span></div>`
      : `<div class="gate"><span class="dot" style="background:var(--muted)"></span><div>No departure — this flight started in the air</div></div>`}
    ${r.landing_id ? `<div class="gate" style="cursor:pointer" data-fland="${r.landing_id}"><span class="dot" style="background:${scoreColor(r.landing_score)}"></span>
      <div class="grow"><b>Landing</b> ${esc([r.destination, r.destination_rwy].filter(Boolean).join(" "))} — ${fmt(r.landing_vs_fpm)} fpm, score ${r.landing_score}</div><span class="sub">View →</span></div>` : ""}
  </div><div class="msg" style="margin-top:6px">Flight grade = 40% departure + 60% landing.</div></div>`}
  ${r.imported && r.landing_vs_fpm != null ? `<div class="section"><h3>${t("Landing")}</h3><div><b style="color:${vsColor(r.landing_vs_fpm)}">${fmt(r.landing_vs_fpm)} fpm</b> ${t("at")} ${esc(r.destination || "")}</div></div>` : ""}
  ${r.stand_out || r.stand_in ? `<div class="section"><h3>Stands</h3><div>${r.stand_out ? `${t("Departed from stand")} <b>${esc(r.stand_out)}</b>` : ""}
    ${r.stand_out && r.stand_in ? " · " : ""}${r.stand_in ? `${t("arrived at stand")} <b>${esc(r.stand_in)}</b>` : ""}</div></div>` : ""}
  ${r._friend ? ((r.tags || []).length ? `<div class="section"><h3>🏷 ${t("Tags")}</h3><div class="tag-edit">${(r.tags || []).map((x) => `<span class="ftag">${esc(x)}</span>`).join("")}</div></div>` : "")
    : `<div class="section"><h3>🏷 ${t("Tags")}</h3><div class="tag-edit" id="ft-tags"></div></div>`}
  ${r.notes ? `<div class="section"><h3>${t("Notes")}</h3><div style="white-space:pre-wrap">${esc(r.notes)}</div></div>` : ""}
  ${r.remarks ? `<div class="section"><h3>💬 ${t("Pilot remarks")}</h3><div class="fr-remarks">${esc(r.remarks)}</div></div>` : ""}`;
  $("r-body").innerHTML = h;
  const back = { flight: r.id, label: `${t("Flight")} #${r.id ?? ""}` };       // the departure/landing report gets a way back here
  const fr = r._friend;                                                       // a friend's flight carries its own reports
  $("r-body").querySelectorAll("[data-ftedit]").forEach((el) => el.onclick = () => openFlightTimes(r));
  if (!fr && $("ft-tags")) renderFlightTags(r);
  $("r-body").querySelectorAll("[data-fdep]").forEach((el) => el.onclick = () => fr ? showFriendPart("departure") : openDeparture(+el.dataset.fdep, back));
  $("r-body").querySelectorAll("[data-fland]").forEach((el) => el.onclick = () => fr ? showFriendPart("landing") : openLanding(+el.dataset.fland, back));
  drawCharts();
}
// a flight's tags: click one to find the others with it, ✕ to remove it, type a new one and press Enter (or a comma)
async function renderFlightTags(r) {
  const box = $("ft-tags"); if (!box) return;
  const tags = r.tags || [];
  box.innerHTML = tags.map((x, i) => `<span class="ftag" data-find="${esc(x)}">${esc(x)}<span class="x" data-rm="${i}" title="${t("Remove")}">✕</span></span>`).join("")
    + `<input class="wiz-input" id="ft-tag-in" list="ft-tag-list" maxlength="24" placeholder="${tags.length >= 10 ? t("10 tags at most") : t("Add a tag…")}" ${tags.length >= 10 ? "disabled" : ""}>
       <datalist id="ft-tag-list"></datalist><span class="sub" id="ft-tag-msg"></span>`;
  const save = async (next) => {
    const res = await post(`/api/flights/${r.id}/tags`, { tags: next });
    if (!res || res.error) { $("ft-tag-msg").textContent = t((res && res.error) || "Couldn't save"); return; }
    r.tags = res.tags; renderFlightTags(r);
    const e = (logEntries || []).find((x) => x.kind === "flight" && x.id === r.id); if (e) e.tags = res.tags;
    setTimeout(() => $("ft-tag-in") && $("ft-tag-in").focus(), 0);
  };
  box.querySelectorAll("[data-rm]").forEach((el) => el.onclick = (e) => { e.stopPropagation(); save(tags.filter((_, i) => i !== +el.dataset.rm)); });
  box.querySelectorAll("[data-find]").forEach((el) => el.onclick = () => { showView("home"); if (logTab !== "flights") showLogTab("flights");
    setLogQuery(tagToken(el.dataset.find)); $("log-q").scrollIntoView({ block: "center" }); });
  const inp = $("ft-tag-in");
  inp.onkeydown = (e) => {
    if (e.key !== "Enter" && e.key !== ",") return;
    e.preventDefault();
    const v = inp.value.trim(); if (!v) return;
    if (tags.some((x) => x.toLowerCase() === v.toLowerCase())) { inp.value = ""; return; }
    save([...tags, v]);
  };
  inp.onblur = () => { const v = inp.value.trim(); if (v && !tags.some((x) => x.toLowerCase() === v.toLowerCase())) save([...tags, v]); };
  try {
    const all = (await (await fetch("/api/tags")).json()).tags || [];
    $("ft-tag-list").innerHTML = all.filter((x) => !tags.some((y) => y.toLowerCase() === x.tag.toLowerCase()))
      .map((x) => `<option value="${esc(x.tag)}">`).join("");
  } catch (e) { /* suggestions are optional */ }
}
function drawFlightCharts(r) {
  const tr = (r.track || []).filter((p) => p[3] !== null);
  $("ch-profile").textContent = "Altitude profile"; $("ch-vs").textContent = "Ground speed"; $("ch-spd").textContent = `Fuel on board (${wShowUnit("lb")})`;
  $("ch-rwy").textContent = "Route"; $("leg-profile").style.display = "none"; $("leg-spd").style.display = "none"; $("rwy-note").textContent = "";
  if (tr.length < 2) { ["c-profile", "c-vs", "c-spd", "c-rwy"].forEach((id) => noData($(id), "Not enough track data")); return; }
  const t0 = tr[0][0], xs = tr.map((p) => (p[0] - t0) / 60), X1 = Math.max(1, xs.at(-1));
  const pad = { l: 56, r: 12, t: 10, b: 24 };
  const series = (cv, idx, color, fmtY, fill) => {
    const ys = tr.map((p) => idx === 5 ? wConv(p[5], "lb") : p[idx]);      // fuel in the unit you chose
    if (ys.every((v) => v === null)) { noData($(cv), "No data"); return; }
    const vals = ys.filter((v) => v !== null), lo = fill ? 0 : Math.min(...vals) * 0.98, hi = Math.max(...vals) * 1.05 || 1;
    const { ctx, w, h } = setup($(cv));
    const { X, Y } = axes(ctx, w, h, pad, [0, X1], [lo, hi], (v) => `${v}m`, fmtY);
    if (fill) {
      const g = ctx.createLinearGradient(0, pad.t, 0, h - pad.b); g.addColorStop(0, color + "66"); g.addColorStop(1, color + "05");
      ctx.fillStyle = g; ctx.beginPath(); ctx.moveTo(X(0), Y(lo));
      xs.forEach((x, i) => ys[i] !== null && ctx.lineTo(X(x), Y(ys[i]))); ctx.lineTo(X(xs.at(-1)), Y(lo)); ctx.closePath(); ctx.fill();
    }
    line(ctx, xs, ys, X, Y, color);
  };
  series("c-profile", 3, css("--accent"), (v) => v >= 1000 ? `${Math.round(v / 1000)}k` : `${v}`, true);
  series("c-vs", 4, css("--brand"), (v) => `${v}`);
  series("c-spd", 5, "#3fcf6a", (v) => v >= 10000 ? `${(v / 1000).toFixed(1)}k` : `${Math.round(v)}`);
  drawRouteMap(r, tr);
}

// the same map look as the live map (Mapbox when there's a token, else OpenStreetMap), for the smaller maps
function baseTiles(h) {
  const st = ((appInfo && appInfo.settings) || {}).map_style || "auto", key0 = st === "auto" ? (isDark() ? "dark" : "light") : st;
  const token = ((appInfo && appInfo.map) || {}).mapbox_token, tkey = `${key0}|${token && !mapboxFailed ? 1 : 0}`;
  if (h.tilesKey === tkey) return;
  if (h.tiles) h.map.removeLayer(h.tiles);
  if (token && !mapboxFailed && MAPBOX_STYLES[key0]) {
    h.tiles = L.tileLayer(`https://api.mapbox.com/styles/v1/${MAPBOX_STYLES[key0]}/tiles/512/{z}/{x}/{y}@2x?access_token=${encodeURIComponent(token)}`,
      { attribution: MAPBOX_ATTR, tileSize: 512, zoomOffset: -1, maxZoom: 20, noWrap: true }).addTo(h.map);
  } else {
    const k = key0 === "streets" || key0 === "satellite" ? (isDark() ? "dark" : "light") : key0;
    h.tiles = L.tileLayer(TILES[k][0], { attribution: TILES[k][1], maxZoom: 20, maxNativeZoom: 19, noWrap: true, className: TILES[k][2] }).addTo(h.map);
  }
  h.tilesKey = tkey;
}

// ---- the logbook's map: every flight's route as a plain line; hover a row or route to pick it out, click a route to open it
const LOGM = { map: null, tiles: null, all: null, hi: null, routes: [], at: 0, fitted: false, hover: null };
async function drawLogMap() {
  const box = $("log-map");
  const show = logTab === "flights" && (flights || []).length > 0;
  box.style.display = show ? "" : "none";
  if (!show) return;
  try { await loadLeaflet(); } catch (e) { box.style.display = "none"; return; }
  if (!LOGM.map) {
    LOGM.map = L.map("log-map", { zoomControl: true, scrollWheelZoom: true, worldCopyJump: false, zoomSnap: 0.5, wheelPxPerZoomLevel: 110 })
      .setView([45, 0], 3);              // a starting view: Leaflet won't resize a map that has none
    LOGM.all = L.layerGroup().addTo(LOGM.map); LOGM.hi = L.layerGroup().addTo(LOGM.map);
    // the map is often built while its page is hidden (0 × 0): size it and fit the routes once it's really shown
    if (window.ResizeObserver) new ResizeObserver(() => { if (box.offsetWidth) { LOGM.map.invalidateSize(); fitLogMap(); } }).observe(box);
  }
  baseTiles(LOGM);
  LOGM.map.invalidateSize();
  const n = (flights || []).length ? flights[0].id : 0;
  if (!LOGM.routes.length || LOGM.newest !== n) {                    // a new flight was logged (or first time): fetch the routes
    try { LOGM.routes = (await (await fetch("/api/flights/routes")).json()).routes || []; } catch (e) { LOGM.routes = []; }
    LOGM.newest = n; LOGM.fitted = false;
  }
  LOGM.all.clearLayers();
  const line = css("--brand");
  for (const r of LOGM.routes) {
    // one plain line per route; an invisible wider line on top makes it easy to hover and click
    L.polyline(r.pts.map((p) => [p[0], p[1]]), { color: line, weight: 2, opacity: .65, interactive: false }).addTo(LOGM.all);
    L.polyline(r.pts.map((p) => [p[0], p[1]]), { color: "#000", weight: 12, opacity: 0 })
      .bindTooltip(`${esc(r.origin || "—")} → ${esc(r.destination || "—")} · ${new Date(r.created_at).toLocaleDateString()}`, { sticky: true })
      .on("mouseover", () => lightLogRoute(r.id)).on("mouseout", () => lightLogRoute(null))
      .on("click", () => openFlight(r.id)).addTo(LOGM.all);
  }
  requestAnimationFrame(() => { LOGM.map.invalidateSize(); fitLogMap(); });
  lightLogRoute(LOGM.hover);
}
function fitLogMap() {                       // show every route, once the map has a real size
  if (LOGM.fitted || !LOGM.routes.length || !LOGM.map.getSize().x) return;
  LOGM.map.fitBounds(L.latLngBounds(LOGM.routes.flatMap((r) => r.pts.map((p) => [p[0], p[1]]))), { padding: [24, 24], maxZoom: 9 });
  LOGM.fitted = true;
}
function lightLogRoute(id) {
  LOGM.hover = id;
  if (!LOGM.hi) return;
  LOGM.hi.clearLayers();
  document.querySelectorAll("#log tr.maphi").forEach((tr) => tr.classList.remove("maphi"));
  const r = id && LOGM.routes.find((x) => x.id === id);
  if (!r) return;
  L.polyline(r.pts.map((p) => [p[0], p[1]]), { color: css("--brand"), weight: 4, opacity: 1, interactive: false }).addTo(LOGM.hi);
  const ends = [r.pts[0], r.pts[r.pts.length - 1]];
  ends.forEach((p, i) => L.circleMarker([p[0], p[1]], { radius: 5, color: "#fff", weight: 2, fillColor: i ? css("--good") : css("--brand"), fillOpacity: 1 }).addTo(LOGM.hi));
  const tr = document.querySelector(`#log tr[data-flight="${id}"]`);
  if (tr) tr.classList.add("maphi");
}
$("log").addEventListener("mouseover", (e) => {
  const tr = e.target.closest && e.target.closest("tr[data-flight]");
  if (tr && +tr.dataset.flight !== LOGM.hover) lightLogRoute(+tr.dataset.flight);
});
$("log").addEventListener("mouseleave", () => lightLogRoute(null));

// a logged flight's route on a real map: the track flown, coloured by altitude, with where it started and ended
const REP = { map: null, tiles: null, layer: null, id: null };
async function drawRouteMap(r, tr) {
  try { await loadLeaflet(); } catch (e) { $("rwy-note").textContent = t("The map couldn't load."); return; }
  if (!REP.map) {
    REP.map = L.map("rep-map", { zoomControl: true, scrollWheelZoom: false, worldCopyJump: false, zoomSnap: 0.5 });
    REP.layer = L.layerGroup().addTo(REP.map);
    REP.map.on("click", () => REP.map.scrollWheelZoom.enable());   // scroll-zoom only once you click in, so the page still scrolls
  }
  baseTiles(REP);
  REP.map.invalidateSize();
  $("rwy-note").textContent = (r.air_start ? t("Flare started tracking this flight in the air, so the route begins there.") + " " : "")
    + (r.slewed ? t("Straight jumps are slews.") + " " : "") + t("Colour shows altitude.");
  if (REP.id === r.id && REP.layer.getLayers().length) return;          // already drawn (charts redraw on resize)
  REP.id = r.id;
  REP.layer.clearLayers();
  REP.map.scrollWheelZoom.disable();
  const pts = tr.map((p) => [p[0], p[1], p[2], p[3]]);
  drawTrail(REP.layer, pts, 3);
  const first = pts[0], last = pts[pts.length - 1];
  const pin = (p, label, col) => L.marker([p[1], p[2]], { icon: L.divIcon({ className: "", iconSize: [14, 14], iconAnchor: [7, 7],
    html: `<div style="width:14px;height:14px;border-radius:50%;background:${col};border:2px solid #fff;box-shadow:0 1px 4px rgba(0,0,0,.5)"></div>` }) })
    .bindTooltip(esc(label), { permanent: true, direction: "right", className: "wpt-label", offset: [8, 0] }).addTo(REP.layer);
  pin(first, r.air_start ? t("Tracking started") : (r.origin || t("Start")), css("--brand"));
  pin(last, r.destination || t("End"), css("--good"));
  const bounds = L.latLngBounds(pts.map((p) => [p[1], p[2]]));
  requestAnimationFrame(() => { REP.map.invalidateSize(); REP.map.fitBounds(bounds, { padding: [30, 30], maxZoom: 13 }); });
}

// ------------------------------------------------------------------ departures: report & charts
async function openDeparture(id, back) {
  selectedDep = id; selectedId = null; reportBack = back || null; renderLog();
  const r = await (await fetch(`/api/departures/${id}`)).json();
  showView("report"); renderReport(r);
}
function depPlanLine(r) {
  const f = r.flight; if (!f) return "";
  const ok = (v) => v === true ? `<b style="color:var(--good)">✓</b>` : v === false ? `<b style="color:var(--warn)">✗</b>` : "";
  let check = "";
  if (f.at_origin) check = `${ok(true)} Departed from ${esc(f.origin)}` + (f.planned_runway_used === null ? "" : f.planned_runway_used
      ? ` · planned runway ${esc(f.origin_rwy)} ${ok(true)}` : ` · planned ${esc(f.origin_rwy)}, used ${esc(r.runway.ident)} ${ok(false)}`);
  else if (f.departed_from) check = `${ok(false)} Departed from ${esc(f.departed_from)} (planned ${esc(f.origin)})`;
  const pu = planUnit(f.units);
  const tow = f.actual_weight ? ` · TOW ${fmtW(f.actual_weight, pu)}` +
    (f.weight_vs_plan !== undefined ? ` (${fmtW(f.weight_vs_plan, pu, true)} vs plan)` : "") +
    (f.overweight ? ` <b style="color:var(--bad)">over max takeoff weight</b>` : "") : "";
  return `<div class="plancheck"><b>${esc(f.flight || f.callsign || "Flight")}</b> ${esc(f.origin)} → ${esc(f.destination)} · ${esc(f.aircraft || "")}${tow}
    ${check ? `<div style="margin-top:4px">${check}</div>` : ""}</div>`;
}
function renderDeparture(r) {
  current = r;
  const lo = r.liftoff, rw = r.runway, ro = r.roll, rot = r.rotation, cl = r.climb, sc = r.score;
  const circ = 2 * Math.PI * 40, off = circ * (1 - sc.total / 100);
  $("r-title").textContent = `Departure #${r.id ?? ""} · ${r.created_at.replace("T", " ")}`;
  const xw = lo.crosswind_kt;
  let h = `<div class="hero"><div>
      <div class="vs" style="font-size:44px">${rw ? esc(rw.airport + " " + rw.ident) : "Departure"}</div>
      <div class="label">Rotation ${rot.rotation_rate_dps === null ? "—" : `<span style="color:${rotColor(rot.rotation_rate_dps)}">${fmt(rot.rotation_rate_dps, 1)}°/s</span>`}</div>
      <div class="sub">${esc(r.aircraft || "")}${rw && rw.intersection_departure ? ` · intersection departure (${fmt(rw.roll_start_ft)} ft down the runway)` : ""}${onlineTag(r)}</div></div>
    <div class="ring"><svg width="92" height="92"><circle cx="46" cy="46" r="40" fill="none" stroke="${css("--panel2")}" stroke-width="8"/>
      <circle cx="46" cy="46" r="40" fill="none" stroke="${scoreColor(sc.total)}" stroke-width="8" stroke-linecap="round"
        stroke-dasharray="${circ}" stroke-dashoffset="${off}"/></svg>
      <div class="g"><div><b>${sc.grade}</b><small>${sc.total}/100</small></div></div></div></div>
  ${depPlanLine(r)}
  ${coachingSection(r)}
  <div class="grid">
    <div><small>Vr (rotate)</small><b>${fmt(rot.vr_kt)} kt</b></div>
    <div><small>Liftoff speed</small><b>${fmt(lo.ias_kt)} kt</b></div>
    <div><small>Rotate → liftoff</small><b>${fmt(rot.rotation_to_liftoff_s, 1)} s</b></div>
    <div><small>Pitch at liftoff</small><b style="color:${rot.pitch_at_liftoff_deg > 11 ? css("--warn") : "inherit"}">${fmt(rot.pitch_at_liftoff_deg, 1)}°</b></div>
    <div><small>Max pitch (10 s)</small><b>${fmt(rot.max_pitch_10s_deg, 1)}°</b></div>
    <div><small>Bank at liftoff</small><b>${fmt(Math.abs(lo.bank_deg), 1)}°</b></div>
    <div><small>Wind</small><b>${fmt(lo.wind_dir_deg).padStart(3, "0")}° / ${fmt(lo.wind_kt)} kt</b></div>
    <div><small>${lo.headwind_kt >= 0 ? "Headwind" : "Tailwind"}</small><b style="color:${lo.headwind_kt < -5 ? css("--warn") : "inherit"}">${fmt(Math.abs(lo.headwind_kt), 1)} kt</b></div>
    <div><small>Crosswind</small><b>${fmt(Math.abs(xw), 1)} kt ${xw > 0.5 ? "from R" : xw < -0.5 ? "from L" : ""}</b></div>
  </div>
  <div class="section"><h3>Takeoff roll${rw ? ` · ${esc(rw.airport)} ${esc(rw.ident)} · ${fmt(rw.length_ft)} × ${fmt(rw.width_ft)} ft` : ""}</h3>
  <div class="grid" style="margin-top:0">
    <div><small>Ground roll</small><b>${fmt(ro.distance_ft)} ft</b></div>
    <div><small>Roll time</small><b>${fmt(ro.time_s, 1)} s</b></div>
    <div><small>Avg acceleration</small><b>${fmt(ro.avg_accel_kt_s, 1)} kt/s</b></div>
    ${rw ? `<div><small>Roll started</small><b>${fmt(rw.roll_start_ft)} ft</b></div>
    <div><small>Runway left at liftoff</small><b style="color:${rw.remaining_at_liftoff_ft < 1500 ? css("--bad") : "inherit"}">${fmt(rw.remaining_at_liftoff_ft)} ft</b></div>
    <div><small>Max centerline dev</small><b>${fmt(rw.max_centerline_dev_ft)} ft</b></div>` : ""}
  </div></div>
  <div class="section"><h3>Initial climb</h3><div class="grid" style="margin-top:0">
    <div><small>Speed at 35 ft</small><b>${fmt(cl.ias_at_35ft_kt)} kt</b></div>
    <div><small>Time to 1000 ft</small><b>${fmt(cl.time_to_1000ft_s, 1)} s</b></div>
    <div><small>Avg climb</small><b>${fmt(cl.avg_climb_fpm)} fpm</b></div>
    <div><small>Max bank < 1000 ft</small><b style="color:${cl.max_bank_below_1000_deg > 15 ? css("--warn") : "inherit"}">${fmt(cl.max_bank_below_1000_deg, 1)}°</b></div>
    <div><small>Lowest V/S after 35 ft</small><b style="color:${cl.min_vs_after_35ft_fpm < 0 ? css("--bad") : "inherit"}">${fmt(cl.min_vs_after_35ft_fpm)} fpm</b></div>
    <div><small>Gear up</small><b>${cl.retractable_gear ? (cl.gear_up_s === null ? "not retracted" : `${fmt(cl.gear_up_s, 1)} s · ${fmt(cl.gear_up_height_ft)} ft`) : "fixed gear"}</b></div>
  </div></div>`;
  const names = { centerline: "Centerline", rotation: "Rotation rate", liftoff_attitude: "Liftoff attitude", initial_climb: "Initial climb", gear: "Gear retraction" };
  h += `<div class="section"><h3>Score breakdown</h3><div class="bars">${Object.entries(sc.breakdown).map(([k, v]) =>
    `<div class="bar"><span>${names[k] || k}</span><div class="track"><div class="fill" style="width:${100 * v.points / v.max}%;background:${scoreColor(100 * v.points / v.max)}"></div></div><span>${fmt(v.points, 1)}/${fmt(v.max)}</span></div>`).join("")}</div></div>`;
  h += bestsSection(r);
  h += earnedSection(r);
  $("r-body").innerHTML = h;
  drawCharts();
}
function drawDepCharts(r) {
  const p = r.profile, pad = { l: 46, r: 12, t: 10, b: 24 }, rot = r.rotation;
  $("ch-profile").textContent = "Climb profile — height above liftoff";
  $("ch-vs").textContent = "Pitch — rotation";
  $("ch-spd").textContent = "Speed — takeoff roll";
  $("ch-rwy").textContent = "Runway — takeoff roll";
  $("leg-profile").style.display = "none"; $("leg-spd").style.display = "none";
  const tRot = rot.rotation_to_liftoff_s ? -rot.rotation_to_liftoff_s : null;
  { // climb profile
    const { ctx, w, h } = setup($("c-profile"));
    const ids = p.t.map((t, i) => i).filter((i) => p.t[i] >= -5);
    const X1 = Math.max(10, p.t[ids.at(-1)]), Ymax = Math.max(1100, ...ids.map((i) => p.hab[i])) * 1.05;
    const { X, Y } = axes(ctx, w, h, pad, [-5, X1], [0, Ymax], (v) => `${v}s`, (v) => `${v}`);
    ctx.setLineDash([5, 5]);
    [35, 1000].forEach((v) => { ctx.strokeStyle = css("--muted"); ctx.beginPath(); ctx.moveTo(X(-5), Y(v)); ctx.lineTo(X(X1), Y(v)); ctx.stroke();
      ctx.fillStyle = css("--muted"); ctx.textAlign = "left"; ctx.fillText(`${v} ft`, X(-5) + 4, Y(v) - 4); });
    ctx.setLineDash([]);
    line(ctx, ids.map((i) => p.t[i]), ids.map((i) => Math.max(0, p.hab[i])), X, Y, css("--accent"));
    marker(ctx, X(0), Y(0), css("--good"), "liftoff");
    if (r.climb.gear_up_s !== null) marker(ctx, X(r.climb.gear_up_s), Y(r.climb.gear_up_height_ft), css("--warn"), "gear up");
  }
  { // pitch around rotation
    const { ctx, w, h } = setup($("c-vs"));
    const ids = p.t.map((t, i) => i).filter((i) => p.t[i] >= -15 && p.t[i] <= 15);
    const ys = ids.map((i) => p.pitch[i]);
    const { X, Y } = axes(ctx, w, h, pad, [-15, 15], [Math.min(-1, ...ys) - 1, Math.max(12, ...ys) + 2], (v) => `${v}s`, (v) => `${v}°`);
    ctx.strokeStyle = css("--line"); ctx.beginPath(); ctx.moveTo(X(0), pad.t); ctx.lineTo(X(0), h - pad.b); ctx.stroke();
    line(ctx, ids.map((i) => p.t[i]), ys, X, Y, css("--accent"));
    if (tRot !== null) marker(ctx, X(tRot), Y(rot.ground_pitch_deg), css("--warn"), `rotate ${fmt(rot.rotation_rate_dps, 1)}°/s`);
    marker(ctx, X(0), Y(rot.pitch_at_liftoff_deg), css("--good"), `liftoff ${fmt(rot.pitch_at_liftoff_deg, 1)}°`);
  }
  { // IAS during the roll
    const { ctx, w, h } = setup($("c-spd"));
    const t0 = -(r.roll.time_s || 40) - 3;
    const ids = p.t.map((t, i) => i).filter((i) => p.t[i] >= t0 && p.t[i] <= 10);
    const ys = ids.map((i) => p.ias[i]);
    const { X, Y } = axes(ctx, w, h, pad, [t0, 10], [0, Math.max(...ys) + 10], (v) => `${v}s`, (v) => `${v}`);
    line(ctx, ids.map((i) => p.t[i]), ys, X, Y, css("--accent"));
    if (tRot !== null) marker(ctx, X(tRot), Y(rot.vr_kt), css("--warn"), `Vr ${fmt(rot.vr_kt)}`);
    marker(ctx, X(0), Y(r.liftoff.ias_kt), css("--good"), `liftoff ${fmt(r.liftoff.ias_kt)}`);
  }
  { // runway diagram
    const cv = $("c-rwy"), rw = r.runway;
    if (!rw || !p.along) { noData(cv, "Runway not identified"); $("rwy-note").textContent = ""; return; }
    const { ctx, w, h } = setup(cv);
    const L = rw.length_ft, X = (a) => 10 + (a + 200) / (L + 400) * (w - 20);
    const halfPx = Math.min(40, h / 2 - 22), mid = h / 2 - 6, Y = (c) => mid + c * halfPx / (rw.width_ft / 2);
    ctx.fillStyle = css("--panel2"); ctx.fillRect(X(0), Y(-rw.width_ft / 2), X(L) - X(0), 2 * halfPx);
    ctx.strokeStyle = css("--line"); ctx.strokeRect(X(0), Y(-rw.width_ft / 2), X(L) - X(0), 2 * halfPx);
    ctx.setLineDash([8, 8]); ctx.strokeStyle = css("--muted"); ctx.beginPath(); ctx.moveTo(X(0), mid); ctx.lineTo(X(L), mid); ctx.stroke(); ctx.setLineDash([]);
    const clamp = (c) => Math.max(-rw.width_ft, Math.min(rw.width_ft, c));
    const ids = p.t.map((t, i) => i).filter((i) => p.t[i] <= 2 && p.along[i] >= rw.roll_start_ft - 50);
    line(ctx, ids.map((i) => p.along[i]), ids.map((i) => clamp(p.cross[i])), X, Y, css("--accent"), 2);
    marker(ctx, X(rw.roll_start_ft), Y(0), css("--muted"), "start");
    if (rw.rotate_at_ft !== null) marker(ctx, X(rw.rotate_at_ft), Y(0), css("--warn"), "rotate");
    marker(ctx, X(rw.liftoff_at_ft), Y(clamp(rw.centerline_at_liftoff_ft)), css("--good"), `liftoff · ${fmt(rw.remaining_at_liftoff_ft)} ft left`);
    ctx.fillStyle = css("--muted"); ctx.textAlign = "left"; ctx.fillText(rw.ident, X(0) + 4, h - 6);
    $("rwy-note").textContent = "Lateral scale exaggerated.";
  }
}
function toastDeparture(r) {
  const rw = r.runway, rot = r.rotation;
  $("toast").innerHTML = `<div class="vs" style="font-size:30px">${rw ? esc(rw.airport + " " + rw.ident) : "Departure"} · <span style="color:${scoreColor(r.score.total)}">${r.score.grade}</span></div>
    <div class="sub">Rotation ${rot.rotation_rate_dps === null ? "—" : fmt(rot.rotation_rate_dps, 1) + "°/s"} · Vr ${fmt(rot.vr_kt)} kt ·
    pitch at liftoff ${fmt(rot.pitch_at_liftoff_deg, 1)}°${rw ? ` · ${fmt(rw.max_centerline_dev_ft)} ft max off centerline` : ""}</div>`;
  $("toast").classList.add("show");
  clearTimeout(toast._t); toast._t = setTimeout(() => $("toast").classList.remove("show"), 10000);
}

// ------------------------------------------------------------------ edit a flight's times & fuel (Flare started late, etc.)
const FT = { r: null, remaining: null };
async function openFlightTimes(r) {
  FT.r = r;
  const d = await (await fetch(`/api/flights/${r.id}/times`)).json();
  const c = d.clock || {};
  ["off_blocks", "airborne", "touchdown", "on_blocks"].forEach((k) => { $(`ft-${k}`).value = c[k] || ""; });
  FT.remaining = d.remaining_lb || null;
  $("ft-origin").value = r.origin || ""; $("ft-origin-row").style.display = r.origin && !r.times_edited ? "none" : "";
  const used = wConv(d.fuel_used_lb, "lb");
  $("ft-fuel-used").value = used ? Math.round(used) : "";
  $("ft-fuel-start").value = used && FT.remaining ? Math.round(used + wConv(FT.remaining, "lb")) : "";
  document.querySelectorAll("#times-modal .ft-unit").forEach((el) => { el.textContent = `(${wShowUnit("lb")})`; });
  $("ft-err").textContent = ""; ftCalc();
  $("times-modal").classList.add("show");
  $(c.off_blocks ? "ft-touchdown" : "ft-off_blocks").focus();
}
function ftMin(v) { const m = /^\s*(\d{1,2}):?(\d{2})\s*$/.exec(v || ""); return m && +m[1] < 24 && +m[2] < 60 ? +m[1] * 60 + +m[2] : null; }
function ftCalc() {
  const ks = ["off_blocks", "airborne", "touchdown", "on_blocks"], v = ks.map((k) => ftMin($(`ft-${k}`).value));
  let prev = null; const abs = v.map((m) => { if (m === null) return null; const a = prev === null ? m : prev + ((m - prev) % 1440 + 1440) % 1440; prev = a; return a; });
  const got = abs.filter((x) => x !== null), parts = [];
  if (got.length >= 2) parts.push(`${t("Block time")} ${hm(got.at(-1) - got[0])}`);
  if (abs[1] !== null && abs[2] !== null) parts.push(`${t("Air time")} ${hm(abs[2] - abs[1])}`);
  $("ft-calc").textContent = parts.join(" · ");
}
["off_blocks", "airborne", "touchdown", "on_blocks"].forEach((k) => { $(`ft-${k}`).oninput = ftCalc; });
$("ft-fuel-start").oninput = () => {               // fuel used = fuel at off blocks − fuel left at the end
  const st = parseFloat($("ft-fuel-start").value);
  if (FT.remaining && st > 0) $("ft-fuel-used").value = Math.max(0, Math.round(st - wConv(FT.remaining, "lb")));
};
$("ft-close").onclick = () => $("times-modal").classList.remove("show");
$("ft-save").onclick = async () => {
  const body = {};
  ["off_blocks", "airborne", "touchdown", "on_blocks"].forEach((k) => { body[k] = $(`ft-${k}`).value.trim(); });
  body.origin = $("ft-origin").value.trim();
  const used = parseFloat($("ft-fuel-used").value);
  if (!isNaN(used)) body.fuel_used_lb = wUnit() === "kg" ? used * LB_PER_KG : used;      // Flare keeps fuel in lb
  const d = await post(`/api/flights/${FT.r.id}/times`, body);
  if (d.error) { $("ft-err").textContent = t(d.error); return; }
  $("times-modal").classList.remove("show");
  renderReport(d.flight);
  loadLog();
  HG.at = 0;
};
