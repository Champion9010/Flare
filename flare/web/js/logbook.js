// Flare — logbook list and live numbers. Classic script: shares globals with the other files in js/.
// ------------------------------------------------------------------ logbook
let rows = [], deps = [], depStats = {}, sortK = "id", sortDir = -1, logTab = "flights", selectedDep = null;
let flights = [], flightStats = {}, selectedFlight = null, logEntries = [];
const LOG_COLS = {
  flights: [["id", "#"], ["created_at", "Date"], ["flight_no", "Flight"], ["aircraft", "Aircraft"], ["origin", "From"],
    ["destination", "To"], ["block_min", "Block"], ["air_min", "Air"], ["distance_nm", "Distance"], ["fuel_lb", "Fuel"],
    ["score", "Grade"], [null, ""]],
  landings: [["id", "#"], ["created_at", "Date"], ["flight", "Flight"], ["aircraft", "Aircraft"], ["airport", "Airport"],
    ["runway", "Rwy"], ["vs_fpm", "V/S"], ["g_peak", "G"], ["score", "Score"], ["kind", "Type"], [null, ""]],
  departures: [["id", "#"], ["created_at", "Date"], ["flight", "Flight"], ["aircraft", "Aircraft"], ["airport", "Airport"],
    ["runway", "Rwy"], ["vr_kt", "Vr"], ["rotation_rate", "Rotation"], ["centerline_ft", "C/L max"], ["score", "Score"], [null, ""]],
};
async function loadLog() {
  [rows, deps, depStats, flights, flightStats] = await Promise.all([
    fetch("/api/landings").then((r) => r.json()), fetch("/api/departures").then((r) => r.json()),
    fetch("/api/departures/stats").then((r) => r.json()), fetch("/api/flights").then((r) => r.json()),
    fetch("/api/flights/stats").then((r) => r.json())]);
  try { logEntries = await (await fetch("/api/logbook")).json(); } catch (e) { logEntries = flights.map((f) => ({ ...f, kind: "flight" })); }
  const st = (await (await fetch("/api/status")).json()).stats;
  homeStats = st;
  renderLog();
  renderHome();
}
function hm(min) { if (min === null || min === undefined) return "—"; const m = Math.round(min); return `${Math.floor(m / 60)}:${String(m % 60).padStart(2, "0")}`; }
function renderStats() {
  const st = homeStats || {}, d = depStats || {}, fs = flightStats || {};
  if (logTab === "flights") {
    $("stats").innerHTML = fs.n ? `
      <div><b>${fs.n}</b><small>Flights</small></div>
      <div><b>${hm(fs.block_min)}</b><small>Block hours</small></div>
      <div><b>${hm(fs.air_min)}</b><small>Air hours</small></div>
      <div><b>${fmt(fs.distance_nm)} nm</b><small>Distance flown</small></div>
      <div><b>${fs.airports}</b><small>Airports</small></div>
      <div><b>${fmt(fs.avg_score)}</b><small>Average grade score</small></div>` : "";
    return;
  }
  $("stats").innerHTML = logTab === "landings" ? (st.n ? `
    <div><b>${st.n}</b><small>Landings</small></div>
    <div><b>${fmt(st.avg_vs)} fpm</b><small>Average rate</small></div>
    <div><b>${fmt(st.best_vs)} fpm</b><small>Softest</small></div>
    <div><b>${fmt(st.avg_score)}</b><small>Average score</small></div>
    <div><b>${fmt(st.best_score)}</b><small>Best score</small></div>` : "")
  : (d.n ? `
    <div><b>${d.n}</b><small>Departures</small></div>
    <div><b>${fmt(d.avg_rotation, 1)}°/s</b><small>Avg rotation rate</small></div>
    <div><b>${fmt(d.avg_centerline)} ft</b><small>Avg max centerline dev</small></div>
    <div><b>${d.avg_gear_up === null ? "—" : fmt(d.avg_gear_up, 1) + " s"}</b><small>Avg gear-up time</small></div>
    <div><b>${fmt(d.avg_score)}</b><small>Average score</small></div>
    <div><b>${fmt(d.best_score)}</b><small>Best score</small></div>` : "");
}
document.querySelectorAll(".tab").forEach((b) => b.onclick = () => {
  logTab = b.dataset.tab; sortK = "id"; sortDir = -1;
  document.querySelectorAll(".tab").forEach((x) => x.classList.toggle("sel", x === b));
  $("export-link").href = { flights: "/api/flights.csv", landings: "/api/export.csv", departures: "/api/departures.csv" }[logTab];
  renderLog();
});
function rotColor(r) { return r === null || r === undefined ? "inherit" : r >= 1.5 && r <= 3.5 ? css("--good") : r < 1 || r > 4.5 ? css("--bad") : css("--warn"); }
function renderLog() {
  setTimeout(drawLogMap, 0);
  renderStats();
  $("log-head").innerHTML = "<tr>" + LOG_COLS[logTab].map(([k, l]) => `<th ${k ? `data-k="${k}"` : ""}>${l}</th>`).join("") + "</tr>";
  if (logTab === "flights") {
    // one list: flights (their takeoff and landing are inside them), plus any landing or takeoff that never became
    // part of a flight, so nothing goes missing
    const key = (r) => sortK === "id" ? r.created_at : r[sortK];
    const fsort = [...logEntries].sort((a, b) => ((key(a) ?? -1e9) > (key(b) ?? -1e9) ? 1 : (key(a) ?? -1e9) < (key(b) ?? -1e9) ? -1 : 0) * sortDir);
    const grade = (r) => `<b style="color:${scoreColor(r.score)}">${r.grade}</b> ${r.score}`;
    $("log").innerHTML = fsort.length ? fsort.map((r) => r.kind === "flight" ? `<tr data-flight="${r.id}" class="${r.id === selectedFlight ? "sel" : ""}">
      <td>${r.id}</td><td>${esc(r.created_at.replace("T", " "))}</td><td>${esc(r.flight_no || "—")}</td><td>${esc(r.aircraft || "—")}</td>
      <td>${esc(r.origin || "—")}</td><td>${esc(r.destination || "—")}</td><td>${hm(r.block_min)}</td><td>${hm(r.air_min)}</td>
      <td>${fmt(r.distance_nm)} nm</td><td>${r.fuel_lb ? Math.round(r.fuel_lb).toLocaleString() + " lb" : "—"}</td>
      <td>${grade(r)}</td>
      <td><button class="del" title="Delete" data-delflight="${r.id}">✕</button></td></tr>`
      : `<tr ${r.kind === "landing" ? `data-id="${r.id}"` : `data-dep="${r.id}"`} class="part">
      <td></td><td>${esc(r.created_at.replace("T", " "))}</td><td>${esc(r.flight_no || "")} <span class="tag" title="${t("Flare saw this but not a whole flight around it (for example, it was started or restarted mid-flight)")}">${r.kind === "landing" ? t("Landing only") : t("Takeoff only")}</span></td>
      <td>${esc(r.aircraft || "—")}</td><td>${esc(r.origin || "—")}</td><td>${esc(r.destination || "—")}${r.kind === "landing" && r.runway ? " " + esc(r.runway) : ""}</td>
      <td>—</td><td>—</td><td>—</td><td>${r.kind === "landing" && r.vs_fpm !== null ? `<span style="color:${vsColor(r.vs_fpm)}">${fmt(r.vs_fpm)} fpm</span>` : "—"}</td>
      <td>${grade(r)}</td>
      <td><button class="del" title="Delete" ${r.kind === "landing" ? `data-del="${r.id}"` : `data-deldep="${r.id}"`}>✕</button></td></tr>`).join("")
      : `<tr><td colspan="12" class="empty">No flights yet — a flight is logged from block-off to block-on (or from the air if you spawn on approach).</td></tr>`;
    return;
  }
  if (logTab === "departures") {
    const ds = [...deps].sort((a, b) => ((a[sortK] ?? -1e9) > (b[sortK] ?? -1e9) ? 1 : (a[sortK] ?? -1e9) < (b[sortK] ?? -1e9) ? -1 : 0) * sortDir);
    $("log").innerHTML = ds.length ? ds.map((r) => `<tr data-dep="${r.id}" class="${r.id === selectedDep ? "sel" : ""}">
      <td>${r.id}</td><td>${esc(r.created_at.replace("T", " "))}</td><td>${esc(r.flight || "—")}</td><td>${esc(r.aircraft || "—")}</td>
      <td>${esc(r.airport || "—")}</td><td>${esc(r.runway || "—")}</td><td>${fmt(r.vr_kt)}</td>
      <td style="color:${rotColor(r.rotation_rate)};font-weight:600">${r.rotation_rate === null ? "—" : fmt(r.rotation_rate, 1) + "°/s"}</td>
      <td>${r.centerline_ft === null ? "—" : fmt(r.centerline_ft) + " ft"}</td>
      <td><b style="color:${scoreColor(r.score)}">${r.grade}</b> ${r.score}</td>
      <td><button class="del" title="Delete" data-deldep="${r.id}">✕</button></td></tr>`).join("")
      : `<tr><td colspan="11" class="empty">No departures yet — they're logged automatically when you take off.</td></tr>`;
    return;
  }
  const s = [...rows].sort((a, b) => {
    const x = sortK === "vs_fpm" ? Math.abs(a[sortK]) : a[sortK], y = sortK === "vs_fpm" ? Math.abs(b[sortK]) : b[sortK];
    return (x > y ? 1 : x < y ? -1 : 0) * sortDir;
  });
  $("log").innerHTML = s.length ? s.map((r) => `<tr data-id="${r.id}" class="${r.id === selectedId ? "sel" : ""}">
    <td>${r.id}</td><td>${esc(r.created_at.replace("T", " "))}</td><td>${esc(r.flight || "—")}</td><td>${esc(r.aircraft || "—")}</td>
    <td>${esc(r.airport || "—")}</td><td>${esc(r.runway || "—")}</td>
    <td style="color:${vsColor(r.vs_fpm)};font-weight:600">${fmt(r.vs_fpm)}</td><td>${fmt(r.g_peak, 2)}</td>
    <td><b style="color:${scoreColor(r.score)}">${r.grade}</b> ${r.score}</td>
    <td><span class="tag">${r.kind === "touch_and_go" ? "touch & go" : "full stop"}</span></td>
    <td><button class="del" title="Delete" data-del="${r.id}">✕</button></td></tr>`).join("")
    : `<tr><td colspan="11" class="empty">Your logbook is empty.</td></tr>`;
}
$("log-head").addEventListener("click", (e) => {
  const k = e.target.dataset.k; if (!k) return;
  sortDir = sortK === k ? -sortDir : -1; sortK = k; renderLog();
});
$("log").addEventListener("click", async (e) => {
  const delflight = e.target.dataset.delflight;
  if (delflight) {
    e.stopPropagation();
    if (!confirm(`Delete flight #${delflight}? (Its landing and departure stay in the logbook.)`)) return;
    await post(`/api/flights/${delflight}`, null, "DELETE"); loadLog(); return;
  }
  const ftr = e.target.closest("tr[data-flight]");
  if (ftr) { openFlight(+ftr.dataset.flight); return; }
  const deldep = e.target.dataset.deldep;
  if (deldep) {
    e.stopPropagation();
    if (!confirm(`Delete departure #${deldep}?`)) return;
    await post(`/api/departures/${deldep}`, null, "DELETE"); loadLog(); return;
  }
  const dtr = e.target.closest("tr[data-dep]");
  if (dtr) { openDeparture(+dtr.dataset.dep); return; }
  const del = e.target.dataset.del;
  if (del) {
    e.stopPropagation();
    if (!confirm(`Delete landing #${del}?`)) return;
    await post(`/api/landings/${del}`, null, "DELETE"); loadLog(); return;
  }
  const tr = e.target.closest("tr[data-id]"); if (!tr) return;
  openLanding(+tr.dataset.id);
});

// ------------------------------------------------------------------ live
function toast(r) {
  const t = r.touchdown;
  $("toast").innerHTML = `<div class="vs" style="color:${vsColor(t.vs_fpm)}">${t.vs_fpm}<small> fpm</small></div>
    <div class="label">${esc(t.label)}</div><div class="sub">${t.g_peak.toFixed(2)} G · ${Math.round(t.ias_kt)} kt
    ${r.bounces.length ? ` · ${r.bounces.length} bounce${r.bounces.length > 1 ? "s" : ""}` : ""}
    ${r.runway ? ` · ${r.runway.touchdown_distance_ft} ft past threshold` : ""}</div>`;
  $("toast").classList.add("show");
  clearTimeout(toast._t); toast._t = setTimeout(() => $("toast").classList.remove("show"), 10000);
}
