// Flare — logbook list and live numbers. Classic script: shares globals with the other files in js/.
// ------------------------------------------------------------------ logbook
let rows = [], deps = [], depStats = {}, sortK = "id", sortDir = -1, logTab = "flights", selectedDep = null;
let flights = [], flightStats = {}, selectedFlight = null, logEntries = [], trashItems = [], logQ = "";
const LOG_COLS = {
  flights: [["id", "#"], ["created_at", "Date"], ["flight_no", "Flight"], ["aircraft", "Aircraft"], ["origin", "From"],
    ["destination", "To"], ["block_min", "Block"], ["air_min", "Air"], ["distance_nm", "Distance"], ["fuel_lb", "Fuel"],
    ["score", "Grade"], [null, ""]],
  landings: [["id", "#"], ["created_at", "Date"], ["flight", "Flight"], ["aircraft", "Aircraft"], ["airport", "Airport"],
    ["runway", "Rwy"], ["vs_fpm", "V/S"], ["g_peak", "G"], ["score", "Score"], ["kind", "Type"], [null, ""]],
  trash: [["deleted_at", "Deleted"], ["created_at", "Date"], ["kind", "What"], ["flight_no", "Flight"], ["aircraft", "Aircraft"],
    ["origin", "From"], ["destination", "To"], ["score", "Grade"], ["days_left", "Kept for"], [null, ""]],
  departures: [["id", "#"], ["created_at", "Date"], ["flight", "Flight"], ["aircraft", "Aircraft"], ["airport", "Airport"],
    ["runway", "Rwy"], ["vr_kt", "Vr"], ["rotation_rate", "Rotation"], ["centerline_ft", "C/L max"], ["score", "Score"], [null, ""]],
};
async function loadLog() {
  [rows, deps, depStats, flights, flightStats] = await Promise.all([
    fetch("/api/landings").then((r) => r.json()), fetch("/api/departures").then((r) => r.json()),
    fetch("/api/departures/stats").then((r) => r.json()), fetch("/api/flights").then((r) => r.json()),
    fetch("/api/flights/stats").then((r) => r.json())]);
  try { logEntries = await (await fetch("/api/logbook")).json(); } catch (e) { logEntries = flights.map((f) => ({ ...f, kind: "flight" })); }
  try { trashItems = (await (await fetch("/api/trash")).json()).items || []; } catch (e) { trashItems = []; }
  const st = (await (await fetch("/api/status")).json()).stats;
  homeStats = st;
  renderLog();
  renderHome();
}
function hm(min) { if (min === null || min === undefined) return "—"; const m = Math.round(min); return `${Math.floor(m / 60)}:${String(m % 60).padStart(2, "0")}`; }
function renderStats() {
  const st = homeStats || {}, d = depStats || {}, fs = flightStats || {};
  if (logTab === "trash") {
    $("stats").innerHTML = `<div class="sub" style="grid-column:1/-1">${t("Deleted flights, landings and takeoffs stay here for 30 days, then they're gone for good.")}
      ${trashItems.length ? `<button class="btn" id="trash-empty" style="margin-left:8px;color:var(--bad)">${t("Empty trash")}</button>` : ""}</div>`;
    if ($("trash-empty")) $("trash-empty").onclick = async () => {
      if (!confirm(t("Delete everything in the trash for good? This can't be undone."))) return;
      await post("/api/trash/purge", { kind: "all" }); loadLog();
    };
    return;
  }
  if (logTab === "flights") {
    $("stats").innerHTML = fs.n ? `
      <div><b>${fs.n}</b><small>Flights</small></div>
      <div><b>${hm(fs.block_min)}</b><small>Block hours</small></div>
      <div><b>${hm(fs.air_min)}</b><small>Air hours</small></div>
      <div><b>${fmt(fs.distance_nm)} nm</b><small>Distance flown</small></div>
      <div><b>${fs.airports}</b><small>Airports</small></div>
      <div><b>${fmt(fs.avg_score)}</b><small>Average grade score</small></div>
      ${punctualityTile(fs.punctuality)}` : "";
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
// on-time performance of the flights flown to a schedule (SimBrief or typed in on the map)
function punctualityTile(p) {
  if (!p || !p.n) return "";
  const avg = p.avg_delay_min, sign = avg > 0 ? "+" : "";
  const tip = `${p.on_time} ${t("of")} ${p.n} ${t("flights flown to a schedule arrived no more than 15 minutes late")}`
    + (p.early ? ` · ${p.early} ${t("early")}` : "") + ` · ${t("worst")} +${p.worst_delay_min} min`
    + (p.departures ? ` · ${t("left late")}: ${p.left_late} ${t("of")} ${p.departures}` : "");
  return `<div class="punct" title="${esc(tip)}" data-punct="1"><b style="color:${p.pct >= 80 ? css("--good") : p.pct >= 60 ? css("--warn") : css("--bad")}">${p.pct}%</b>
    <small>${t("On time")} · ${t("avg")} ${sign}${avg} min</small></div>`;
}
function delayBadge(r) {
  const d = r.arrival_delay_min;
  if (d === null || d === undefined) return "";
  const late = d > 15, txt = d === 0 ? t("on time") : `${d > 0 ? "+" : "−"}${Math.abs(d)}′`;
  return `<span class="dly ${late ? "late" : d < 0 ? "early" : "ok"}" title="${t(late ? "Arrived late" : "On time")}: ${d > 0 ? "+" : ""}${d} min ${t("against the schedule")}">${txt}</span>`;
}
document.querySelectorAll(".tab").forEach((b) => b.onclick = () => {
  logTab = b.dataset.tab; sortK = "id"; sortDir = -1;
  document.querySelectorAll(".tab").forEach((x) => x.classList.toggle("sel", x === b));
  $("export-link").href = { flights: "/api/flights.csv", landings: "/api/export.csv", departures: "/api/departures.csv" }[logTab] || "#";
  $("export-link").style.visibility = logTab === "trash" ? "hidden" : "";
  $("log-search").style.display = logTab === "trash" ? "none" : "";
  if (logTab === "trash") { sortK = "deleted_at"; $("log-help").style.display = "none"; }
  renderLog();
});
// ---- logbook search: free text plus filters like route:EGLL-KJFK tag:cargo aircraft:A320,B738 before:2026-06-01
const LOG_FILTERS = {
  route: "route", from: "from", origin: "from", to: "to", dest: "to", destination: "to", airport: "airport",
  aircraft: "aircraft", type: "aircraft", reg: "reg", registration: "reg", flight: "flight", callsign: "flight",
  tag: "tag", before: "before", after: "after", on: "on", ontime: "ontime", punctual: "ontime", imported: "imported",
};
function parseLogQuery(q) {
  const out = { terms: [], filters: [] };
  const rx = /(\w+):\s*("([^"]*)"|[^\s"]+)|"([^"]*)"|(\S+)/g;
  let m;
  while ((m = rx.exec(q || ""))) {
    const key = m[1] && LOG_FILTERS[m[1].toLowerCase()];
    if (key) {
      const raw = m[3] !== undefined ? m[3] : m[2];
      const vals = raw.split(",").map((v) => v.trim().toLowerCase()).filter(Boolean);
      if (vals.length) out.filters.push([key, vals]);
    } else {
      const term = (m[4] !== undefined ? m[4] : m[1] ? m[0] : m[5] || "").trim().toLowerCase();
      if (term) out.terms.push(term);
    }
  }
  return out;
}
// fields of a logbook row, whichever tab it's from
function logFields(r) {
  const origin = (r.origin || (logTab === "departures" ? r.airport : "") || "").toLowerCase();
  const dest = (r.destination || (logTab === "landings" ? r.airport : "") || "").toLowerCase();
  return { origin, dest, aircraft: (r.aircraft || "").toLowerCase(), reg: (r.registration || "").toLowerCase(),
    flight: (r.flight_no || r.flight || "").toLowerCase(), tags: (r.tags || []).map((x) => String(x).toLowerCase()),
    date: (r.created_at || "").slice(0, 10), runway: (r.runway || "").toLowerCase(),
    delay: r.arrival_delay_min ?? null, imported: !!r.imported };
}
function logMatches(r, q) {
  if (!q.terms.length && !q.filters.length) return true;
  const f = logFields(r);
  for (const [k, vals] of q.filters) {
    const ok = vals.some((v) => {
      if (k === "route") {
        const [a, b] = v.split(/[-–>]+/).map((x) => x.trim());
        if (!a || !b) return f.origin === a || f.dest === a;
        return (f.origin === a && f.dest === b) || (f.origin === b && f.dest === a);   // either direction
      }
      if (k === "from") return f.origin === v;
      if (k === "to") return f.dest === v;
      if (k === "airport") return f.origin === v || f.dest === v;
      if (k === "aircraft") return f.aircraft.includes(v);
      if (k === "reg") return f.reg.replace(/-/g, "") === v.replace(/-/g, "");
      if (k === "flight") return f.flight.replace(/\s/g, "").includes(v.replace(/\s/g, ""));
      if (k === "tag") return f.tags.includes(v);
      if (k === "before") return !!f.date && f.date < v;
      if (k === "after") return !!f.date && f.date > v;
      if (k === "on") return f.date.startsWith(v);
      if (k === "ontime") {
        if (f.delay === null) return false;
        return /^(no|late|n|false|0)$/.test(v) ? f.delay > 15 : /^early$/.test(v) ? f.delay < 0 : f.delay <= 15;
      }
      if (k === "imported") return /^(no|n|false|0)$/.test(v) ? !f.imported : f.imported;
      return true;
    });
    if (!ok) return false;
  }
  const hay = [f.origin, f.dest, f.aircraft, f.reg, f.flight, f.runway, f.date, ...f.tags].join(" ");
  return q.terms.every((term) => hay.includes(term));
}
function setLogQuery(q) { logQ = q; $("log-q").value = q; renderLog(); }
function addLogFilter(token) {
  const cur = logQ.trim();
  setLogQuery(cur.split(/\s+/).includes(token) ? cur : (cur ? cur + " " : "") + token);
}
const tagToken = (x) => /\s/.test(x) ? `tag:"${x}"` : `tag:${x}`;
function tagChips(tags) {
  return (tags || []).map((x) => `<span class="ftag" data-tagq="${esc(x)}" title="${t("Show flights with this tag")}">${esc(x)}</span>`).join("");
}
$("log-q").oninput = () => { logQ = $("log-q").value; clearTimeout(renderLog._q); renderLog._q = setTimeout(renderLog, 120); };
$("log-q-help").onclick = () => {
  const box = $("log-help"), ex = (c, d) => `<code data-ex="${esc(c)}">${esc(c)}</code> ${d}`;
  box.style.display = box.style.display === "none" ? "" : "none";
  box.innerHTML = [ex("route:EGLL-KJFK", t("flights between two airports, either way")), ex("from:EGLL", t("departed from")),
    ex("to:KJFK", t("arrived at")), ex("airport:EGJJ", t("from or to")), ex("aircraft:A320,B738", t("type (several with commas)")),
    ex("reg:G-EZAB", t("registration")), ex("flight:BAW", t("flight number")), ex("tag:cargo", t("tag (quotes for spaces: tag:\"world tour\")")),
    ex("after:2026-01-01", t("and")) + " " + ex("before:2026-07-01", t("dates")),
    ex("ontime:yes", t("arrived on time")) + " " + ex("ontime:late", t("or late, against the schedule")),
    ex("imported:yes", t("flights imported from a CSV file")), t("Anything else is searched everywhere.")].join("<br>");
  box.querySelectorAll("[data-ex]").forEach((c) => c.onclick = () => addLogFilter(c.dataset.ex));
};

function showLogTab(tab) { const b = document.querySelector(`.tab[data-tab="${tab}"]`); if (b) b.onclick(); }
$("log-trash-btn").onclick = () => showLogTab(logTab === "trash" ? "flights" : "trash");
function trashButton() {
  $("log-trash-btn").textContent = logTab === "trash" ? `← ${t("Back to flights")}` : `🗑 ${t("Trash")}${trashItems.length ? ` (${trashItems.length})` : ""}`;
}
function rotColor(r) { return r === null || r === undefined ? "inherit" : r >= 1.5 && r <= 3.5 ? css("--good") : r < 1 || r > 4.5 ? css("--bad") : css("--warn"); }
function logCompact() { return !!(appInfo && appInfo.settings && appInfo.settings.log_compact); }
$("log-compact").onclick = async () => { renderApp(await post("/api/settings", { log_compact: !logCompact() })); renderLog(); };
// the compact view: two lines per entry, route and grade on top, date, aircraft and figures under them
function logCompactRow(r, grade) {
  const fl = r.kind === "flight";
  const when = esc((r.created_at || "").replace("T", " ").slice(0, 16));
  const what = fl ? `${esc(r.flight_no || "")} ${delayBadge(r)}${r.imported ? `<span class="tag">${t("Imported")}</span>` : ""} ${tagChips(r.tags)}`
    : `${esc(r.flight_no || "")} <span class="tag">${r.kind === "landing" ? t("Landing only") : t("Takeoff only")}</span>`;
  const figs = fl ? [r.aircraft && esc(r.aircraft), r.block_min != null && `${hm(r.block_min)} ${t("block")}`,
    r.distance_nm != null && `${fmt(r.distance_nm)} nm`, r.fuel_lb && fmtW(r.fuel_lb)]
    : [r.aircraft && esc(r.aircraft), r.kind === "landing" && r.vs_fpm != null && `<span style="color:${vsColor(r.vs_fpm)}">${fmt(r.vs_fpm)} fpm</span>`];
  const attr = fl ? `data-flight="${r.id}" class="lc-row${r.id === selectedFlight ? " sel" : ""}"`
    : `${r.kind === "landing" ? `data-id="${r.id}"` : `data-dep="${r.id}"`} class="lc-row part"`;
  const del = fl ? `data-delflight="${r.id}"` : r.kind === "landing" ? `data-del="${r.id}"` : `data-deldep="${r.id}"`;
  return `<tr ${attr}><td colspan="12"><div class="lc">
    <div class="lc-top"><b class="lc-route">${esc(r.origin || "—")} → ${esc(r.destination || "—")}${r.kind === "landing" && r.runway ? ` <small>${esc(r.runway)}</small>` : ""}</b>
      <span class="lc-what">${what}</span><span class="lc-grade">${grade(r)}</span></div>
    <div class="lc-sub sub">${[when, ...figs].filter(Boolean).join(" · ")}</div>
    <button class="del lc-del" title="${t("Move to trash")}" ${del}>✕</button></div></td></tr>`;
}
function renderLog() {
  setTimeout(drawLogMap, 0);
  trashButton();
  renderStats();
  $("log-head").innerHTML = "<tr>" + LOG_COLS[logTab].map(([k, l]) => `<th ${k ? `data-k="${k}"` : ""}>${l}</th>`).join("") + "</tr>";
  const compact = logCompact() && logTab === "flights";
  $("log-compact").classList.toggle("on", logCompact());
  $("log-compact").style.display = logTab === "flights" ? "" : "none";
  $("log").closest("table").classList.toggle("compact", compact);
  if (logTab === "flights") {
    // one list: flights (their takeoff and landing are inside them), plus any landing or takeoff that never became
    // part of a flight, so nothing goes missing
    const key = (r) => sortK === "id" ? r.created_at : r[sortK];
    const lq = parseLogQuery(logQ);
    const shown = logEntries.filter((r) => logMatches(r, lq));
    $("log-q-count").textContent = logQ.trim() ? `${shown.length} ${t("of")} ${logEntries.length}` : "";
    const fsort = [...shown].sort((a, b) => ((key(a) ?? -1e9) > (key(b) ?? -1e9) ? 1 : (key(a) ?? -1e9) < (key(b) ?? -1e9) ? -1 : 0) * sortDir);
    const grade = (r) => r.grade ? `<b style="color:${scoreColor(r.score)}">${r.grade}</b> ${r.score}` : `<span class="sub">—</span>`;
    if (compact) {
      $("log").innerHTML = fsort.length ? fsort.map((r) => logCompactRow(r, grade)).join("")
        : `<tr><td colspan="12" class="empty">${logEntries.length ? t("No flights match your search.") : t("No flights yet.")}</td></tr>`;
      return;
    }
    $("log").innerHTML = fsort.length ? fsort.map((r) => r.kind === "flight" ? `<tr data-flight="${r.id}" class="${r.id === selectedFlight ? "sel" : ""}">
      <td>${r.id}</td><td>${esc(r.created_at.replace("T", " "))}</td><td>${esc(r.flight_no || "—")} ${delayBadge(r)}${r.imported ? `<span class="tag" title="${t("Imported from a CSV file")}">${t("Imported")}</span>` : ""} ${tagChips(r.tags)}</td><td>${esc(r.aircraft || "—")}</td>
      <td>${esc(r.origin || "—")}</td><td>${esc(r.destination || "—")}</td><td>${hm(r.block_min)}</td><td>${hm(r.air_min)}</td>
      <td>${fmt(r.distance_nm)} nm</td><td>${r.fuel_lb ? fmtW(r.fuel_lb) : "—"}</td>
      <td>${grade(r)}</td>
      <td><button class="del" title="${t("Move to trash")}" data-delflight="${r.id}">✕</button></td></tr>`
      : `<tr ${r.kind === "landing" ? `data-id="${r.id}"` : `data-dep="${r.id}"`} class="part">
      <td></td><td>${esc(r.created_at.replace("T", " "))}</td><td>${esc(r.flight_no || "")} <span class="tag" title="${t("Flare saw this but not a whole flight around it (for example, it was started or restarted mid-flight)")}">${r.kind === "landing" ? t("Landing only") : t("Takeoff only")}</span></td>
      <td>${esc(r.aircraft || "—")}</td><td>${esc(r.origin || "—")}</td><td>${esc(r.destination || "—")}${r.kind === "landing" && r.runway ? " " + esc(r.runway) : ""}</td>
      <td>—</td><td>—</td><td>—</td><td>${r.kind === "landing" && r.vs_fpm !== null ? `<span style="color:${vsColor(r.vs_fpm)}">${fmt(r.vs_fpm)} fpm</span>` : "—"}</td>
      <td>${grade(r)}</td>
      <td><button class="del" title="Delete" ${r.kind === "landing" ? `data-del="${r.id}"` : `data-deldep="${r.id}"`}>✕</button></td></tr>`).join("")
      : `<tr><td colspan="12" class="empty">${logEntries.length ? t("No flights match your search.")
        : "No flights yet — a flight is logged from block-off to block-on (or from the air if you spawn on approach)."}</td></tr>`;
    return;
  }
  if (logTab === "trash") {
    $("log-q-count").textContent = "";
    const key = (r) => r[sortK];
    const ts = [...trashItems].sort((a, b) => ((key(a) ?? -1e9) > (key(b) ?? -1e9) ? 1 : (key(a) ?? -1e9) < (key(b) ?? -1e9) ? -1 : 0) * sortDir);
    const what = { flight: t("Flight"), landing: t("Landing"), departure: t("Takeoff") };
    $("log").innerHTML = ts.length ? ts.map((r) => `<tr class="part">
      <td>${new Date(r.deleted_at * 1000).toLocaleString()}</td><td>${esc((r.created_at || "").replace("T", " "))}</td>
      <td>${what[r.kind] || esc(r.kind)} #${r.id}</td><td>${esc(r.flight_no || "—")}</td><td>${esc(r.aircraft || "—")}</td>
      <td>${esc(r.origin || "—")}</td><td>${esc(r.destination || "—")}${r.kind === "landing" && r.runway ? " " + esc(r.runway) : ""}</td>
      <td>${r.grade ? `<b style="color:${scoreColor(r.score)}">${esc(r.grade)}</b> ${r.score ?? ""}` : "—"}</td>
      <td>${r.days_left} ${r.days_left === 1 ? t("day") : t("days")}</td>
      <td class="trash-act"><button class="btn" data-restore="${r.kind}:${r.id}">↺ ${t("Restore")}</button><button class="del" title="${t("Delete for good")}" data-purge="${r.kind}:${r.id}">✕</button></td></tr>`).join("")
      : `<tr><td colspan="10" class="empty">${t("The trash is empty.")}</td></tr>`;
    return;
  }
  if (logTab === "departures") {
    const lq = parseLogQuery(logQ), dshow = deps.filter((r) => logMatches(r, lq));
    $("log-q-count").textContent = logQ.trim() ? `${dshow.length} ${t("of")} ${deps.length}` : "";
    const ds = [...dshow].sort((a, b) => ((a[sortK] ?? -1e9) > (b[sortK] ?? -1e9) ? 1 : (a[sortK] ?? -1e9) < (b[sortK] ?? -1e9) ? -1 : 0) * sortDir);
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
  const lq = parseLogQuery(logQ), lshow = rows.filter((r) => logMatches(r, lq));
  $("log-q-count").textContent = logQ.trim() ? `${lshow.length} ${t("of")} ${rows.length}` : "";
  const s = [...lshow].sort((a, b) => {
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
$("stats").addEventListener("click", (e) => { if (e.target.closest("[data-punct]")) addLogFilter("ontime:late"); });
$("log-head").addEventListener("click", (e) => {
  const k = e.target.dataset.k; if (!k) return;
  sortDir = sortK === k ? -sortDir : -1; sortK = k; renderLog();
});
$("log").addEventListener("click", async (e) => {
  const tq = e.target.closest("[data-tagq]");
  if (tq) { e.stopPropagation(); addLogFilter(tagToken(tq.dataset.tagq)); return; }
  const rs = e.target.closest("[data-restore]"), pg = e.target.closest("[data-purge]");
  if (rs || pg) {
    const [kind, id] = (rs || pg).dataset[rs ? "restore" : "purge"].split(":");
    if (pg && !confirm(t("Delete this for good? It can't be restored afterwards."))) return;
    const r = await post(rs ? "/api/trash/restore" : "/api/trash/purge", { kind, id: +id });
    if (r && r.error) alert(t(r.error));
    loadLog(); return;
  }
  const delflight = e.target.dataset.delflight;
  if (delflight) {
    e.stopPropagation();
    if (!confirm(`${t("Move flight")} #${delflight} ${t("to the trash? You can restore it for 30 days. (Its landing and departure stay in the logbook.)")}`)) return;
    await post(`/api/flights/${delflight}`, null, "DELETE"); loadLog(); return;
  }
  const ftr = e.target.closest("tr[data-flight]");
  if (ftr) { openFlight(+ftr.dataset.flight); return; }
  const deldep = e.target.dataset.deldep;
  if (deldep) {
    e.stopPropagation();
    if (!confirm(`${t("Move takeoff")} #${deldep} ${t("to the trash? You can restore it for 30 days.")}`)) return;
    await post(`/api/departures/${deldep}`, null, "DELETE"); loadLog(); return;
  }
  const dtr = e.target.closest("tr[data-dep]");
  if (dtr) { openDeparture(+dtr.dataset.dep); return; }
  const del = e.target.dataset.del;
  if (del) {
    e.stopPropagation();
    if (!confirm(`${t("Move landing")} #${del} ${t("to the trash? You can restore it for 30 days.")}`)) return;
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

// ------------------------------------------------------------------ import flights from a CSV file
const IMP = { text: "", name: "", opts: { dayfirst: "auto", fuel_unit: "auto" } };
const IMP_FIELDS = { date: "Date", origin: "From", destination: "To", aircraft: "Aircraft", registration: "Registration",
  flight_no: "Flight", block: "Block time", air: "Air time", distance: "Distance", fuel: "Fuel", landing_rate: "Landing rate",
  off_blocks: "Off blocks", on_blocks: "On blocks", notes: "Notes", tags: "Tags" };
function pickImportFile() { $("log-import-file").value = ""; $("log-import-file").click(); }
// the button opens a short intro first: what Flare reads, a template to start from, and the file picker
$("log-import-btn").onclick = () => {
  const box = $("log-import");
  if (box.style.display !== "none" && !IMP.text) { closeImport(); return; }
  if (logTab !== "flights") showLogTab("flights");
  box.style.display = "";
  box.innerHTML = `<button class="hbtn imp-x" id="imp-close" title="${t("Close")}">✕</button><b>⇪ ${t("Import flights")}</b>
    <div class="sub" style="margin:6px 0 8px">${t("Bring in flights from another logbook or a spreadsheet saved as CSV. Flare needs a date, a departure airport and an arrival airport (ICAO codes) for each flight, and reads these columns too:")}
      ${Object.entries(IMP_FIELDS).filter(([f]) => !["date", "origin", "destination"].includes(f)).map(([, l]) => t(l)).join(", ")}.
      ${t("You'll see what Flare found before anything is saved.")}</div>
    <button class="btn primary" id="imp-pick">${t("Choose a CSV file…")}</button>
    <a class="btn" href="/api/import/template.csv" download="flare-import-template.csv">⤓ ${t("Download a template")}</a>`;
  $("imp-close").onclick = closeImport;
  $("imp-pick").onclick = pickImportFile;
};
$("log-import-file").onchange = async () => {
  const file = $("log-import-file").files[0]; if (!file) return;
  if (file.size > 20e6) { alert(t("That file is too big (20 MB at most)")); return; }
  IMP.text = await file.text(); IMP.name = file.name; IMP.opts = { dayfirst: "auto", fuel_unit: "auto" };
  if (logTab !== "flights") showLogTab("flights");
  importPreview();
};
async function importPreview() {
  const box = $("log-import");
  box.style.display = ""; box.innerHTML = `<div class="sub">${t("Reading")} ${esc(IMP.name)}…</div>`;
  const r = await post("/api/import/flights", { csv: IMP.text, options: importOpts() });
  renderImport(r);
}
function importOpts() {
  const o = IMP.opts, b = (v) => v === "auto" ? "auto" : v === "true";
  return { dayfirst: b(o.dayfirst), fuel_unit: o.fuel_unit };
}
function renderImport(r) {
  const box = $("log-import");
  const close = `<button class="hbtn imp-x" id="imp-close" title="${t("Close")}">✕</button>`;
  if (!r || r.error) {
    box.innerHTML = `${close}<b>⇪ ${t("Import flights")}</b> · ${esc(IMP.name)}<div class="msg" style="color:var(--bad);margin-top:6px">${esc(t((r && r.error) || "That file couldn't be read"))}</div>
      ${r && r.unmapped && r.unmapped.length ? `<div class="sub">${t("Columns in the file")}: ${r.unmapped.map(esc).join(", ")}</div>` : ""}
      <div class="sub">${t("Flare needs at least a date, a departure airport and an arrival airport column (ICAO codes).")}</div>`;
    $("imp-close").onclick = closeImport; return;
  }
  const cols = Object.entries(r.columns || {}).map(([f, h]) => `<span class="imp-col"><b>${t(IMP_FIELDS[f] || f)}</b> ← ${esc(h)}</span>`).join("");
  const sel = (id, val, opts) => `<select class="wiz-input" id="${id}">${opts.map(([v, l]) => `<option value="${v}" ${String(val) === v ? "selected" : ""}>${t(l)}</option>`).join("")}</select>`;
  const rows = (r.sample || []).map((s) => `<tr><td>${esc(s.date)}</td><td>${esc(s.flight_no || "—")}</td><td>${esc(s.origin)} → ${esc(s.destination)}</td>
    <td>${esc(s.aircraft || "—")}${s.registration ? ` · ${esc(s.registration)}` : ""}</td><td>${hm(s.block_min)}</td>
    <td>${s.distance_nm != null ? fmt(s.distance_nm) + " nm" : "—"}</td><td>${s.fuel_lb ? fmtW(s.fuel_lb) : "—"}</td>
    <td>${s.vs_fpm != null ? fmt(s.vs_fpm) + " fpm" : "—"}</td></tr>`).join("");
  box.innerHTML = `${close}<b>⇪ ${t("Import flights")}</b> · ${esc(IMP.name)}
    <div class="imp-sum"><b>${r.ready}</b> ${t(r.ready === 1 ? "flight ready to import" : "flights ready to import")}
      ${r.duplicates ? ` · ${r.duplicates} ${t("already in your logbook")}` : ""}
      ${r.skipped_n ? ` · <span style="color:var(--warn)">${r.skipped_n} ${t(r.skipped_n === 1 ? "row skipped" : "rows skipped")}</span>` : ""}</div>
    <div class="imp-cols">${cols}</div>
    ${r.unmapped && r.unmapped.length ? `<div class="sub">${t("Not used")}: ${r.unmapped.map(esc).join(", ")}</div>` : ""}
    <div class="imp-opts"><label>${t("Dates")} ${sel("imp-df", IMP.opts.dayfirst === "auto" ? String(r.dayfirst) : IMP.opts.dayfirst,
      [["true", "day/month/year"], ["false", "month/day/year"]])}</label>
      ${r.columns && r.columns.fuel ? `<label>${t("Fuel in")} ${sel("imp-fu", IMP.opts.fuel_unit === "auto" ? r.fuel_unit : IMP.opts.fuel_unit, [["lb", "lb"], ["kg", "kg"]])}</label>` : ""}</div>
    ${rows ? `<div class="tbl imp-tbl"><table><thead><tr><th>${t("Date")}</th><th>${t("Flight")}</th><th>${t("Route")}</th><th>${t("Aircraft")}</th>
      <th>${t("Block")}</th><th>${t("Distance")}</th><th>${t("Fuel")}</th><th>${t("Landing")}</th></tr></thead><tbody>${rows}</tbody></table></div>
      ${r.ready > (r.sample || []).length ? `<div class="sub">${t("and")} ${r.ready - r.sample.length} ${t("more")}</div>` : ""}` : ""}
    ${r.skipped_n ? `<details class="sub"><summary>${t("Skipped rows")}</summary>${r.skipped.map((s) => `${t("line")} ${s.line}: ${esc(t(s.why))}`).join("<br>")}${r.skipped_n > r.skipped.length ? "<br>…" : ""}</details>` : ""}
    <div class="sub" style="margin-top:6px">${t("Imported flights have their route, times and figures but no track or grade. Aircraft with a registration are added to your hangar.")}</div>
    <div style="margin-top:8px"><button class="btn primary" id="imp-go" ${r.ready ? "" : "disabled"}>${t("Import")} ${r.ready} ${t(r.ready === 1 ? "flight" : "flights")}</button>
      <button class="btn" id="imp-cancel">${t("Cancel")}</button></div>`;
  $("imp-close").onclick = $("imp-cancel").onclick = closeImport;
  if ($("imp-df")) $("imp-df").onchange = () => { IMP.opts.dayfirst = $("imp-df").value; importPreview(); };
  if ($("imp-fu")) $("imp-fu").onchange = () => { IMP.opts.fuel_unit = $("imp-fu").value; importPreview(); };
  $("imp-go").onclick = async () => {
    $("imp-go").disabled = true; $("imp-go").textContent = t("Importing…");
    const res = await post("/api/import/flights", { csv: IMP.text, options: importOpts(), commit: true });
    if (!res || res.error) { alert(t((res && res.error) || "The import failed")); renderImport(res); return; }
    box.innerHTML = `${close}<b>✓ ${res.imported} ${t(res.imported === 1 ? "flight imported" : "flights imported")}</b>
      <span class="sub">· <a href="#" id="imp-show">${t("Show them")}</a></span>`;
    $("imp-close").onclick = closeImport;
    $("imp-show").onclick = (e) => { e.preventDefault(); closeImport(); setLogQuery("imported:yes"); };
    IMP.text = "";
    loadLog();
  };
}
function closeImport() { $("log-import").style.display = "none"; $("log-import").innerHTML = ""; IMP.text = ""; }
