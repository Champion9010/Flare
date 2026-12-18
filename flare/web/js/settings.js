// Flare — settings, updates, SimBrief; switching views. Classic script: shares globals with the other files in js/.
// ------------------------------------------------------------------ app: settings, updates, SimBrief
let appInfo = null, bannerHidden = null;
async function post(url, body, method = "POST") {
  const r = await fetch(url, { method, headers: { "X-Flare": "1", "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined });
  return r.json();
}
function flightLine(r) {
  const f = r.flight; if (!f) return "";
  const ok = (v) => v === true ? `<b style="color:var(--good)">✓</b>` : v === false ? `<b style="color:var(--warn)">✗</b>` : "";
  let check = "";
  if (f.at_destination) check = `${ok(true)} Landed at destination ${esc(f.destination)}` +
    (f.planned_runway_used === null ? "" : f.planned_runway_used ? ` · planned runway ${esc(f.destination_rwy)} ${ok(true)}`
      : ` · planned ${esc(f.destination_rwy)}, used ${esc(r.runway.ident)} ${ok(false)}`);
  else if (f.at_alternate) check = `${ok(false)} Diverted to alternate ${esc(f.alternate)}`;
  else if (f.landed_at) check = `${ok(false)} Landed at ${esc(f.landed_at)} (planned ${esc(f.destination)})`;
  const pu = planUnit(f.units);
  const ldw = f.actual_weight ? ` · LDW ${fmtW(f.actual_weight, pu)}` +
      (f.weight_vs_plan !== undefined ? ` (${fmtW(f.weight_vs_plan, pu, true)} vs plan)` : "") +
      (f.overweight ? ` <b style="color:var(--bad)">overweight landing</b>` : "")
    : f.planned_ldw ? ` · planned LDW ${fmtW(f.planned_ldw, pu)}` +
    (f.max_ldw && f.planned_ldw > f.max_ldw ? ` <b style="color:var(--bad)">over max</b>` : "") : "";
  const fuelU = f.fuel_unit || pu;
  const fuel = f.fuel_at_landing !== undefined ? `<div style="margin-top:4px">Fuel at landing
      <b style="color:${f.below_reserve ? "var(--bad)" : f.below_divert_fuel ? "var(--warn)" : "inherit"}">${fmtW(f.fuel_at_landing, fuelU)}</b>
      · final reserve ${fmtW(f.final_reserve, fuelU)}${f.divert_fuel ? ` · to divert ${fmtW(f.divert_fuel, fuelU)}` : ""}
      ${f.below_reserve ? ` <b style="color:var(--bad)">below final reserve</b>` : f.below_divert_fuel ? ` <b style="color:var(--warn)">below divert fuel</b>` : ""}</div>` : "";
  return `<div class="plancheck"><b>${esc(f.flight || f.callsign || "Flight")}</b> ${esc(f.origin)} → ${esc(f.destination)}
    · ${esc(f.aircraft || "")}${f.registration ? " " + esc(f.registration) : ""}${ldw}${check ? `<div style="margin-top:4px">${check}</div>` : ""}${fuel}${limitsLine(r, true)}</div>`;
}
// landing weight against the type's typical maximum (when there's no SimBrief maximum) and the hard-landing limit
function limitsLine(r, inPlan = false) {
  const l = r.limits; if (!l) return "";
  const bits = [];
  if (l.mlw_source === "type" && l.weight_lb) bits.push(`LDW ${fmtW(l.weight_lb)} · typical max for the ${esc(l.mlw_type)} ${fmtW(l.mlw_lb)}` +
    (l.overweight ? ` <b style="color:var(--bad)">overweight landing</b>` : ""));
  if (l.hard_landing) bits.push(`<b style="color:var(--bad)">Hard landing</b>: over the ${l.hard_limit_fpm} fpm limit${l.overweight ? " for an overweight landing" : ""}, inspection required`);
  if (!bits.length) return "";
  return inPlan ? `<div style="margin-top:4px">${bits.join("<br>")}</div>` : `<div class="plancheck">${bits.join("<br>")}</div>`;
}
function genDate(g) {
  if (!g) return "";
  const d = /^\d+(\.\d+)?$/.test(String(g)) ? new Date(+g * 1000) : new Date(g);
  return isNaN(d) ? "" : ` generated ${d.toLocaleString()}`;
}
function renderApp(info) {
  appInfo = info;
  if (typeof webAppInfo === "function") webAppInfo();         // the Web dock (web.js)
  document.body.classList.toggle("custom-frame", info.window_frame === "custom");
  if (info.window_frame === "custom") document.body.classList.toggle("win-max", !!info.window_maximized);
  if ($("frame-opt")) { $("frame-opt").style.display = info.window_frame === "custom" || (info.settings || {}).window_frame === "windows" ? "" : "none";
    $("frame-custom").checked = (info.settings || {}).window_frame !== "windows"; }
  if (typeof MAP !== "undefined" && MAP.map) setTimeout(renderFlightCard, 0);
  if (typeof ofpSync === "function") ofpSync();
  if (typeof MAP !== "undefined" && MAP.map && !MAP.layersRestored) restoreLayers();
  if (typeof MAP !== "undefined" && MAP.map && RATC.flightId !== (info.flight && info.flight.id) + "|" + ((info.settings || {}).network || "")) {
    RATC.flightId = (info.flight && info.flight.id) + "|" + ((info.settings || {}).network || ""); pollRouteAtc(); }
  const nmKey = (info.flight && info.flight.id) + "|" + ((info.settings || {}).network || "") + "|" + ((info.settings || {}).vatsim_cid || "");
  if (typeof NETME !== "undefined" && NETME.key !== nmKey) { NETME.key = nmKey; NETME.data = null; pollNetMe(); }
  renderHome();
  const f = info.flight;
  $("flight-chip").innerHTML = f ? `<b>${esc(f.flight || f.callsign)}</b> ${esc(f.origin)}→${esc(f.destination)}` : "";
  $("btn-overlay").style.display = info.can_overlay ? "" : "none";
  // SimBrief
  if (document.activeElement !== $("sb-user")) $("sb-user").value = info.settings.simbrief_user || "";
  const sb = info.simbrief_status || "idle";
  $("sb-msg").className = "msg" + (sb.startsWith("error") ? " err" : "");
  $("sb-msg").textContent = sb === "fetching" ? "Fetching your latest OFP from SimBrief…" :
    sb.startsWith("error") ? sb.replace(/^error: /, "Import failed: ") :
    f ? `Imported plan${genDate(f.generated)}. Re-import after you generate a new OFP.`
      : "Flare tags each landing with your planned flight and checks destination & runway.";
  $("sb-fetch").disabled = sb === "fetching";
  $("sb-flight").innerHTML = f ? `<div class="fplan">
    <div><small>Flight</small>${esc(f.flight || "—")} ${f.callsign ? `(${esc(f.callsign)})` : ""}</div>
    <div><small>Aircraft</small>${esc(f.aircraft_name || f.aircraft)} ${esc(f.registration || "")}</div>
    <div><small>From</small>${esc(f.origin)} ${f.origin_rwy ? "rwy " + esc(f.origin_rwy) : ""}</div>
    <div><small>To</small>${esc(f.destination)} ${f.destination_rwy ? "rwy " + esc(f.destination_rwy) : ""}${f.alternate ? ` (alt ${esc(f.alternate)})` : ""}</div>
    <div><small>Planned landing weight</small>${f.planned_ldw ? fmtW(f.planned_ldw, planUnit(f.units)) : "—"}</div>
    <div><small>Enroute</small>${f.ete_min ? `${Math.floor(f.ete_min / 60)}h ${String(f.ete_min % 60).padStart(2, "0")}m` : "—"}${f.cruise_alt ? ` · FL${Math.round(f.cruise_alt / 100)}` : ""}</div>
    <div style="grid-column:1/-1"><small>Route</small><span style="word-break:break-word">${esc(f.route || "—")}</span></div>
  </div><div class="row" style="margin-top:8px"><button class="btn" id="sb-clear">Clear flight</button></div>` : "";
  if (f) $("sb-clear").onclick = async () => renderApp(await post("/api/simbrief/clear"));
  // In-sim panel
  const mp = info.msfs_panel || { sims: [] };
  $("mp-list").innerHTML = mp.sims.length ? mp.sims.map((c, i) => `<div class="row" style="margin-bottom:6px">
      <span class="grow"><b>${esc(c.sim)}</b><br><span class="msg" style="word-break:break-all">${
        c.installed ? (c.up_to_date ? "Installed ✓" : `Installed (v${esc(c.installed)}) — update available`) : "Not installed"}</span></span>
      <button class="btn ${c.installed && c.up_to_date ? "" : "primary"}" data-mp-install="${i}">${c.installed ? (c.up_to_date ? "Reinstall" : "Update") : "Install"}</button>
      ${c.installed ? `<button class="btn" data-mp-remove="${i}">Remove</button>` : ""}
    </div>`).join("")
    : `<div class="msg">No MSFS installation found on this PC.</div>`;
  $("mp-list").querySelectorAll("[data-mp-install],[data-mp-remove]").forEach((b) => {
    b.onclick = async () => {
      const c = mp.sims[+(b.dataset.mpInstall ?? b.dataset.mpRemove)];
      const r = await post(b.dataset.mpInstall !== undefined ? "/api/msfs-panel/install" : "/api/msfs-panel/uninstall", { path: c.path });
      $("mp-err").textContent = r.error || "";
      renderApp(r.version ? r : appInfo);
    };
  });
  // Updates
  const u = info.update || {};
  const pct = Math.round((u.progress || 0) * 100);
  const texts = {
    idle: `Flare ${info.version}`, checking: "Checking for updates…",
    up_to_date: `Flare ${info.version} — you're up to date`,
    available: `Version ${u.latest} is available (you have ${info.version})`,
    downloading: `Downloading ${u.latest}… ${pct}%`,
    ready: `Version ${u.latest} is ready — installs when you restart`,
    error: u.error || "Update error",
  };
  $("up-text").textContent = texts[u.status] || `Flare ${info.version}`;
  $("up-text").style.color = u.status === "error" ? "var(--bad)" : "";
  $("up-auto").checked = !!info.settings.auto_update;
  $("ac-profile").value = info.settings.aircraft_profile || "auto";
  $("lang-select").value = info.settings.language || "auto";
  $("sim-select").value = info.settings.simulator || "auto";
  if (document.activeElement !== $("mapbox-token")) $("mapbox-token").value = info.settings.mapbox_token || "";
  $("share-position").checked = info.settings.share_position !== false;
  $("pause-tod").checked = !!info.settings.pause_tod;
  $("discord-on").checked = info.settings.discord !== false;
  $("hold-end").checked = info.settings.hold_to_end !== false;
  $("autosave-on").checked = info.settings.autosave !== false;
  $("autosave-every").value = String(info.settings.autosave_every || 5);
  $("autosave-every").disabled = info.settings.autosave === false;
  $("discord-on").disabled = !info.discord_available;
  $("discord-msg").textContent = info.discord_available ? t("Shows your route, aircraft and flight phase on your Discord profile while the Discord app is running.")
    + (info.discord_status ? ` ${t("Status")}: ${info.discord_status}` : "")
    : t("Discord status isn't available in this build yet.");
  renderVisibility(info.settings.share_position !== false);
  $("my-fid").textContent = info.flare_id || "—";
  $("lb-on").checked = info.settings.leaderboard !== false;
  if (document.activeElement !== $("pilot-name")) $("pilot-name").value = info.settings.pilot_name || "";
  renderAccount(info);
  renderFriendList("friend-list"); renderFriendList("map-friend-list");
  if (document.activeElement !== $("callsign")) $("callsign").value = info.settings.callsign || "";
  $("weight-units").value = info.settings.weight_units || "";
  if (document.activeElement !== $("vatsim-cid")) $("vatsim-cid").value = info.settings.vatsim_cid || "";
  const mi = info.map || {};
  $("mapbox-msg").textContent = t(mi.own_token ? (mi.mapbox_token ? "Using your own Mapbox token." : "That doesn't look like a Mapbox public token (it should start with pk.).")
    : mi.built_in ? "Using Flare's built-in Mapbox map. You can paste your own public token (starts with pk.) instead."
    : "No Mapbox token yet — the map uses free OpenStreetMap-based tiles. Paste a Mapbox public token (starts with pk.) to switch.");
  if (document.activeElement !== $("xp-host")) $("xp-host").value = info.settings.xplane_host || "127.0.0.1";
  const canInstall = u.can_install && (u.status === "ready" || u.status === "available");
  $("up-install").style.display = canInstall ? "" : "none";
  $("up-install").textContent = u.status === "ready" ? "Restart to update" : "Download & restart";
  // Runways
  $("rw-section").style.display = info.can_update_runways ? "" : "none";
  const rs = info.runway_status || "idle";
  $("rw-text").textContent = rs === "downloading" ? "Downloading worldwide runway data…" :
    rs.startsWith("error") ? rs.replace(/^error: /, "Download failed: ") :
    info.runways ? `${info.runways.toLocaleString()} runway ends loaded` : "Not downloaded — runway analysis is off";
  $("rw-update").disabled = rs === "downloading";
  // Banner
  let bt = "", bb = "";
  if (u.status === "ready" && u.can_install) { bt = `Flare ${u.latest} is downloaded and ready.`; bb = "Restart now"; }
  else if (u.status === "available" && u.can_install) { bt = `Flare ${u.latest} is available.`; bb = "Update & restart"; }
  else if (u.status === "available") { bt = `Flare ${u.latest} is available — download it from GitHub.`; bb = "Open release page"; }
  const show = bt && bannerHidden !== u.latest;
  $("banner").classList.toggle("show", !!show);
  $("banner-text").textContent = bt; $("banner-btn").textContent = bb;
}
async function loadApp() { try { renderApp(await (await fetch("/api/app")).json()); } catch {} }
function installUpdate() {
  if (!confirm("Flare will close and restart with the new version. Continue?")) return;
  post("/api/update/install");
  $("banner-text").textContent = "Installing update — Flare will restart in a moment…";
}
$("banner-btn").onclick = () => {
  const u = appInfo.update;
  if (u.can_install) installUpdate(); else window.open(u.notes_url, "_blank");
};
$("banner-later").onclick = () => { bannerHidden = appInfo.update.latest; $("banner").classList.remove("show"); };
$("btn-settings").onclick = () => { $("modal").classList.add("show"); loadApp(); loadPremium(); loadScenery(); };
$("btn-me").onclick = () => showView("profile");
$("set-close").onclick = () => $("modal").classList.remove("show");
document.addEventListener("keydown", (e) => { if (e.key === "Escape") { $("saves-modal").classList.remove("show"); $("notes-modal").classList.remove("show"); } });
$("modal").onclick = (e) => { if (e.target === $("modal")) $("modal").classList.remove("show"); };
document.addEventListener("keydown", (e) => { if (e.key === "Escape") $("modal").classList.remove("show"); });
$("btn-overlay").onclick = () => post("/api/overlay");
$("sb-fetch").onclick = async () => {
  await post("/api/settings", { simbrief_user: $("sb-user").value.trim() });
  renderApp(await post("/api/simbrief/fetch"));
};
$("sb-user").addEventListener("keydown", (e) => { if (e.key === "Enter") $("sb-fetch").click(); });
$("up-check").onclick = async () => renderApp(await post("/api/update/check"));
$("up-install").onclick = installUpdate;
$("up-auto").onchange = async () => renderApp(await post("/api/settings", { auto_update: $("up-auto").checked }));
$("lb-on").onchange = async () => renderApp(await post("/api/settings", { leaderboard: $("lb-on").checked }));
$("pilot-name").onchange = async () => {
  const v = $("pilot-name").value.trim().replace(/\s+/g, " ").slice(0, 20);
  if (v.length < 2) { $("pilot-name").value = (appInfo.settings || {}).pilot_name || ""; return; }   // a pilot name is required
  renderApp(await post("/api/settings", { pilot_name: v }));
};
// friends: in Settings and in the map's Layers panel (Flare IDs and VATSIM/IVAO CIDs are numbers)
function renderFriendList(id) {
  const fl = [...friendSet()], el = $(id);
  const on = typeof MAP !== "undefined" && MAP.friendsOnline;           // known once the map has loaded traffic
  const status = (f) => {
    if (!on) return "";
    const where = on.get(f);
    return where ? `<i class="on-dot on"></i><b>${esc(where[0].callsign)}</b> · ${where.map((x) => NET_NAMES[x.net] || x.net).join(" + ")}`
      : `<i class="on-dot"></i><span class="off">${t("offline")}</span>`;
  };
  el.innerHTML = fl.length ? fl.map((f) => `<span class="friend-chip" title="${on ? t(on.has(f) ? "online" : "offline") : ""}">★ ${esc(f)} ${status(f)}`
    + ` <button data-unfriend="${esc(f)}" title="${t("Remove")}">✕</button></span>`).join("")
    : `<span class="msg">${t("No friends added yet.")}</span>`;
  el.querySelectorAll("[data-unfriend]").forEach((b) => b.onclick = () => setFriend(b.dataset.unfriend, false));
}
for (const px of ["", "map-"]) {
  const inp = $(px + "friend-add"), btn = $(px + "friend-add-btn");
  btn.onclick = () => {
    const v = inp.value.replace(/[^0-9]/g, "");
    if (v.length >= 4) { inp.value = ""; setFriend(v, true); }
  };
  inp.onkeydown = (e) => { if (e.key === "Enter") btn.click(); };
}
function renderAccount(info) {
  const name = (info.settings.pilot_name || "").trim();
  $("acct-avatar").textContent = name ? name.split(/\s+/).slice(0, 2).map((w) => w[0]).join("").toUpperCase() : "✈";
  const p = PREM || {};
  // the Profile button at the bottom of the left rail: initials, with the Premium badge when you have it
  const av = $("me-av");
  av.firstChild.nodeValue = $("acct-avatar").textContent;
  av.classList.toggle("prem-on", !!p.active);
  $("me-badge").innerHTML = p.active ? premiumBadge(18) : "";
  $("btn-me").title = `${name || t("Profile")} · ${p.active ? t("Flare Premium") : t("Free account")}`;
  if (typeof paintMeAvatar === "function") paintMeAvatar();
  $("acct-sum").innerHTML = p.active ? `${premiumBadge(14)} ${t("Flare Premium")}${p.until ? ` · ${t("until")} ${fmtDate(p.until)}` : ""}`
    : t("Free account");
}
$("acct-del-open").onclick = () => { $("acct-del").style.display = ""; $("acct-del-open").style.display = "none"; $("acct-confirm").focus(); };
$("acct-del-cancel").onclick = () => { $("acct-del").style.display = "none"; $("acct-del-open").style.display = "";
  $("acct-confirm").value = ""; $("acct-wipe").checked = false; $("acct-del-go").disabled = true; $("acct-msg").textContent = ""; };
$("acct-confirm").oninput = () => { $("acct-del-go").disabled = $("acct-confirm").value.trim() !== "DELETE"; };
$("acct-del-go").onclick = async () => {
  const msg = $("acct-msg"), btn = $("acct-del-go");
  msg.classList.remove("err"); msg.textContent = t("Deleting…"); btn.disabled = true;
  let r;
  try { r = await post("/api/account/delete", { confirm: "DELETE", wipe_local: $("acct-wipe").checked }); }
  catch (e) { r = { error: t("Couldn't reach Flare — is it still running?") }; }
  if (!r || r.error) { msg.classList.add("err"); msg.textContent = t((r && r.error) || "Couldn't delete the account"); btn.disabled = false; return; }
  $("acct-del-cancel").onclick();
  msg.textContent = `${t("Your account was deleted. This PC now has a new Flare ID.")}${r.backup ? ` ${t("Logbook backup saved to")} ${r.backup}` : ""}`;
  PREM = { active: false }; HG.list = null;
  renderApp(r); loadPremium(true);
  if (r.wiped) setTimeout(() => location.reload(), 6000);     // the logbook is empty now: start the page afresh
};
$("acct-reset-open").onclick = () => { $("acct-reset").style.display = ""; $("acct-reset-open").style.display = "none"; $("acct-reset-confirm").focus(); };
$("acct-reset-cancel").onclick = () => { $("acct-reset").style.display = "none"; $("acct-reset-open").style.display = "";
  $("acct-reset-confirm").value = ""; $("acct-reset-go").disabled = true; };
$("acct-reset-confirm").oninput = () => { $("acct-reset-go").disabled = $("acct-reset-confirm").value.trim() !== "RESET"; };
$("acct-reset-go").onclick = async () => {
  const msg = $("acct-reset-msg"), btn = $("acct-reset-go");
  msg.classList.remove("err"); msg.textContent = t("Saving a backup and resetting…"); btn.disabled = true;
  let r;
  try { r = await post("/api/account/reset", { confirm: "RESET" }); }
  catch (e) { r = { error: t("Couldn't reach Flare — is it still running?") }; }
  if (!r || r.error) { msg.classList.add("err"); msg.textContent = t((r && r.error) || "Couldn't reset the account"); btn.disabled = false; return; }
  $("acct-reset-cancel").onclick();
  msg.textContent = `${t("Your account was reset.")}${r.backup ? ` ${t("Logbook backup saved to")} ${r.backup}` : ""}${r.note ? ` ${t(r.note)}` : ""}`;
  HG.list = null;
  renderApp(r);
  setTimeout(() => location.reload(), 6000);                  // the logbook is empty now: start the page afresh
};
$("copy-fid").onclick = () => { try { navigator.clipboard.writeText($("my-fid").textContent); } catch (e) {} };
function renderVisibility(visible) {
  $("private-pill").style.display = visible ? "none" : "";
  const b = $("vis-toggle");
  b.classList.toggle("private", !visible);
  b.innerHTML = visible ? `<i></i> <span>${t("Visible to Flare pilots")}</span><small>${t("Go private")}</small>`
    : `<i></i> <span>${t("Private mode")}</span><small>${t("Go visible")}</small>`;
}
async function setVisible(on) {
  renderApp(await post("/api/settings", { share_position: on }));
  if (MAP.map) setTimeout(pollNetworks, 1500);
}
$("vis-toggle").onclick = () => setVisible(!(appInfo && appInfo.settings && appInfo.settings.share_position !== false));
$("private-pill").onclick = () => setVisible(true);
$("pause-tod").onchange = async () => renderApp(await post("/api/settings", { pause_tod: $("pause-tod").checked }));
$("hold-end").onchange = async () => renderApp(await post("/api/settings", { hold_to_end: $("hold-end").checked }));
$("autosave-on").onchange = async () => renderApp(await post("/api/settings", { autosave: $("autosave-on").checked }));
$("autosave-every").onchange = async () => renderApp(await post("/api/settings", { autosave_every: Number($("autosave-every").value) }));
$("discord-on").onchange = async () => renderApp(await post("/api/settings", { discord: $("discord-on").checked }));
$("share-position").onchange = async () => renderApp(await post("/api/settings", { share_position: $("share-position").checked }));
$("weight-units").onchange = async () => { renderApp(await post("/api/settings", { weight_units: $("weight-units").value }));
  if (typeof loadLog === "function") loadLog(); if (current) renderReport(current); };
$("vatsim-cid").onchange = async () => renderApp(await post("/api/settings", { vatsim_cid: $("vatsim-cid").value.replace(/\D/g, "").slice(0, 10) }));
$("callsign").onchange = async () => renderApp(await post("/api/settings", { callsign: $("callsign").value.trim().toUpperCase().replace(/[^A-Z0-9-]/g, "").slice(0, 10) }));
$("mapbox-token").onchange = async () => { mapboxFailed = false; renderApp(await post("/api/settings", { mapbox_token: $("mapbox-token").value.trim() })); if (MAP.map) mapTiles(); };
$("sim-select").onchange = async () => renderApp(await post("/api/settings", { simulator: $("sim-select").value }));
$("xp-host").onchange = async () => renderApp(await post("/api/settings", { xplane_host: $("xp-host").value.trim() || "127.0.0.1" }));
$("lang-select").onchange = async () => { await post("/api/settings", { language: $("lang-select").value }); location.reload(); };
$("ac-profile").onchange = async () => renderApp(await post("/api/settings", { aircraft_profile: $("ac-profile").value }));
$("rw-update").onclick = async () => renderApp(await post("/api/runways/update"));

// ------------------------------------------------------------------ views: home & report
let homeStats = null, simStatus = "";
function showView(v) {
  document.body.classList.remove("friend-report");          // a friend's report sets it again (friends.js)
  document.body.classList.toggle("view-friends", v === "friends");
  document.body.classList.toggle("view-teams", v === "teams");
  document.body.classList.toggle("view-home", v === "home");
  document.body.classList.toggle("view-report", v === "report");
  document.body.classList.toggle("view-badges", v === "badges");
  document.body.classList.toggle("view-stats", v === "stats");
  document.body.classList.toggle("view-map", v === "map");
  document.body.classList.toggle("view-lb", v === "lb");
  document.body.classList.toggle("view-efb", v === "efb");
  document.body.classList.toggle("view-events", v === "events");
  document.body.classList.toggle("view-hangar", v === "hangar");
  document.body.classList.toggle("view-profile", v === "profile");
  document.querySelectorAll(".rail .rb[data-view]").forEach((b) => b.classList.toggle("on", b.dataset.view === v ||
    (v === "report" && b.dataset.view === "home")));
  if (v === "profile") { renderProfile(); window.scrollTo(0, 0); return; }
  if (v === "hangar") { renderHangar(); window.scrollTo(0, 0); return; }
  if (v === "friends") { renderFriends(); window.scrollTo(0, 0); return; }
  if (v === "teams") { renderTeams(); window.scrollTo(0, 0); return; }
  if (v === "events") { renderEvents(); window.scrollTo(0, 0); return; }
  if (v === "efb") { renderEfb(); window.scrollTo(0, 0); return; }
  if (v === "lb") { renderLeaderboard(); window.scrollTo(0, 0); return; }
  if (v === "map") { openMap(); return; }
  if (v === "report") requestAnimationFrame(drawCharts);
  else if (v === "badges") renderBadges();
  else if (v === "stats") renderStatsView();
  else { selectedId = null; renderLog(); renderHome(); }
  window.scrollTo(0, 0);
}
async function openLanding(id, back) {
  selectedId = id; selectedDep = null; reportBack = back || null; renderLog();
  const r = await (await fetch(`/api/landings/${id}`)).json();
  showView("report"); renderReport(r);
}
$("btn-home").onclick = () => showView("home");
$("btn-stats").onclick = () => showView("stats");
$("btn-lb").onclick = () => showView("lb");
// header buttons: icon + label; narrow windows show just the icon (the label stays as a tooltip)
document.querySelectorAll("header .hbtn").forEach((b) => {
  const m = b.textContent.trim().match(/^(\S+)\s+(.+)$/);
  if (!m || b.querySelector(".lbl")) return;
  if (!b.title) b.title = m[2];
  b.innerHTML = `${m[1]} <span class="lbl">${m[2]}</span>`;
});
$("btn-efb").onclick = () => showView("efb");
$("btn-events").onclick = () => showView("events");
$("btn-map").onclick = () => { MAP.flight = null; showView("map"); };
$("btn-badges").onclick = async () => { await loadBadges(); showView("badges"); };
$("brand").onclick = () => { MAP.flight = null; showView("map"); };
$("btn-hangar").onclick = () => showView("hangar");

function greeting() {
  const h = new Date().getHours();
  return h < 5 ? "Good evening" : h < 12 ? "Good morning" : h < 18 ? "Good afternoon" : "Good evening";
}
function renderHome() {
  if (!document.body.classList.contains("view-home")) return;
  const info = appInfo || {}, f = info.flight, st = homeStats || {};
  const recent = rows.slice(0, 6);
  const last = recent[0];
  const flown = f && last && last.flight_id && last.flight_id === f.id;
  let next;
  if (f) {
    next = `<div class="tile"><h3>${flown ? "Last flight plan — already flown" : "Your next flight"}</h3>
      <div class="route">${esc(f.origin)}<span class="arrow">→</span>${esc(f.destination)}</div>
      <div class="sub" style="font-size:14px;margin-top:4px">${esc(f.flight || f.callsign || "")} · ${esc(f.aircraft_name || f.aircraft || "")} ${esc(f.registration || "")}</div>
      <div class="kv">
        <div><small>Departure runway</small>${esc(f.origin_rwy || "—")}</div>
        <div><small>Arrival runway</small>${esc(f.destination_rwy || "—")}</div>
        <div><small>Alternate</small>${esc(f.alternate || "—")}</div>
        <div><small>Enroute</small>${f.ete_min ? `${Math.floor(f.ete_min / 60)}h ${String(f.ete_min % 60).padStart(2, "0")}m` : "—"}</div>
        <div><small>Cruise</small>${f.cruise_alt ? "FL" + Math.round(f.cruise_alt / 100) : "—"}</div>
        <div><small>Planned landing weight</small>${f.planned_ldw ? fmtW(f.planned_ldw, planUnit(f.units)) : "—"}</div>
      </div>
      <div class="row" style="margin-top:14px">
        <button class="btn ${flown ? "primary" : ""}" id="home-reimport">${flown ? "Import my next flight from SimBrief" : "Re-import from SimBrief"}</button>
      </div>
      <div class="msg" style="margin-top:8px">${flown ? "Generate your next OFP on SimBrief, then import it here." :
        "Load up in MSFS and fly — your landing is analysed automatically and checked against this plan."}</div>
    </div>`;
  } else {
    next = `<div class="tile"><h3>Your next flight</h3>
      <div style="font-size:18px;font-weight:700">Plan with SimBrief, fly in MSFS</div>
      <div class="msg" style="margin:6px 0 12px">Import your SimBrief flight plan to tag each landing with the flight and check you landed where and on the runway you planned.</div>
      <div class="row"><input type="text" id="home-sb" placeholder="SimBrief username or pilot ID" value="${esc((info.settings || {}).simbrief_user || "")}"
        style="background:var(--panel);border:1px solid var(--line);color:var(--text);border-radius:8px;padding:7px 10px;font:inherit;flex:1;min-width:0">
        <button class="btn primary" id="home-import">Import</button></div>
      <div class="msg" style="margin-top:10px">Or just fly — Flare analyses every landing either way.</div>
    </div>`;
  }
  const connected = /connected/i.test(simStatus) && !/dis/i.test(simStatus);
  const panels = ((info.msfs_panel || {}).sims || []);
  const panelOk = panels.some((c) => c.installed);
  const ready = `<div class="tile"><h3>Ready check</h3><div class="checks">
      <div><span>${connected || /demo/i.test(simStatus) ? "🟢" : "🟡"}</span><span>${esc(simStatus || "Waiting for the simulator…")}</span></div>
      <div><span>${info.runways ? "🟢" : "🟡"}</span><span>${info.runways ? `${info.runways.toLocaleString()} runways loaded` : "Runway database not loaded"}</span></div>
      <div><span>${f ? "🟢" : "⚪"}</span><span>${f ? "SimBrief plan imported" : "No SimBrief plan (optional)"}</span></div>
      ${panels.length ? `<div><span>${panelOk ? "🟢" : "⚪"}</span><span>${panelOk ? "In-sim panel installed" : "In-sim panel not installed"}</span>
        ${panelOk ? "" : `<a href="#" id="home-panel" style="color:var(--accent)">Install</a>`}</div>` : ""}
    </div></div>`;
  const lastTile = last ? `<div class="tile"><h3>Last landing</h3>
      <div class="flex"><div class="grow">
        <div style="font-size:34px;font-weight:800;color:${vsColor(last.vs_fpm)}">${fmt(last.vs_fpm)} <span style="font-size:14px;color:var(--muted);font-weight:500">fpm</span></div>
        <div class="sub">${esc([last.airport, last.runway].filter(Boolean).join(" ") || "Unknown runway")} · ${esc(last.flight || last.aircraft || "")} · ${esc(last.created_at.replace("T", " ").slice(0, 16))}</div></div>
        <div style="text-align:center"><b style="font-size:26px;color:${scoreColor(last.score)}">${esc(last.grade)}</b><div class="sub">${last.score}/100</div></div></div>
      <div class="row" style="margin-top:12px"><button class="btn" data-open="${last.id}">View analysis</button>
        <button class="btn" id="home-share" data-id="${last.id}">Share</button></div></div>` : "";
  const ds = depStats || {};
  const ta = (typeof flightStats !== "undefined" && flightStats && flightStats.top_aircraft) || [];
  const mostFlown = ta.length ? `<div class="sub" style="margin:12px 0 6px">${t("Most flown aircraft")}</div><div class="mf-home">
      ${ta.map((r, i) => `<div class="mf-row"><span class="mf-rank">${i + 1}</span><b class="mf-name" title="${esc(r.name)}">${esc(r.name)}</b>
        <span class="mf-n">${r.flights} ${t(r.flights === 1 ? "flight" : "flights")} · ${hm(r.block_min)}</span>
        <div class="mf-bar"><i style="width:${Math.max(4, Math.round(100 * r.flights / ta[0].flights))}%"></i></div></div>`).join("")}</div>` : "";
  const stats = (st.n || ds.n || ta.length) ? `<div class="tile"><h3>Your stats</h3>
      ${st.n ? `<div class="sub" style="margin-bottom:4px">Landings</div><div class="statrow">
      <div><b>${st.n}</b><small>Landings</small></div><div><b>${fmt(st.avg_vs)}</b><small>Avg fpm</small></div>
      <div><b>${fmt(st.best_vs)}</b><small>Softest fpm</small></div><div><b>${fmt(st.avg_score)}</b><small>Avg score</small></div></div>` : ""}
      ${ds.n ? `<div class="sub" style="margin:12px 0 4px">Departures</div><div class="statrow">
      <div><b>${ds.n}</b><small>Departures</small></div><div><b>${fmt(ds.avg_rotation, 1)}°/s</b><small>Avg rotation</small></div>
      <div><b>${fmt(ds.avg_centerline)} ft</b><small>Avg C/L dev</small></div><div><b>${fmt(ds.avg_score)}</b><small>Avg score</small></div></div>` : ""}
      ${mostFlown}
    </div>` : "";
  const lf = flights[0];
  const flightTile = lf ? `<div class="tile"><h3>Last flight</h3>
      <div class="flex"><div class="grow">
        <div class="route" style="font-size:26px">${esc(lf.origin || "—")}<span class="arrow">→</span>${esc(lf.destination || "—")}</div>
        <div class="sub">${esc(lf.flight_no || lf.aircraft || "")} · block ${hm(lf.block_min)} · ${fmt(lf.distance_nm)} nm · ${esc(lf.created_at.replace("T", " ").slice(0, 16))}</div></div>
        <div style="text-align:center"><b style="font-size:26px;color:${lf.grade ? scoreColor(lf.score) : "var(--muted)"}">${esc(lf.grade || "—")}</b><div class="sub">${lf.grade ? `${lf.score}/100` : t("Imported")}</div></div></div>
      <div class="row" style="margin-top:12px"><button class="btn" data-openflight="${lf.id}">View flight</button>
        <button class="btn" data-flightmap="${lf.id}">🗺 Map</button></div></div>` : "";
  const ld = deps[0];
  const depTile = ld ? `<div class="tile"><h3>Last departure</h3>
      <div class="flex"><div class="grow">
        <div style="font-size:28px;font-weight:800">${esc([ld.airport, ld.runway].filter(Boolean).join(" ") || "Unknown runway")}</div>
        <div class="sub">Vr ${fmt(ld.vr_kt)} kt · rotation <span style="color:${rotColor(ld.rotation_rate)}">${ld.rotation_rate === null ? "—" : fmt(ld.rotation_rate, 1) + "°/s"}</span>
          · ${esc(ld.flight || ld.aircraft || "")} · ${esc(ld.created_at.replace("T", " ").slice(0, 16))}</div></div>
        <div style="text-align:center"><b style="font-size:26px;color:${scoreColor(ld.score)}">${esc(ld.grade)}</b><div class="sub">${ld.score}/100</div></div></div>
      <div class="row" style="margin-top:12px"><button class="btn" data-opendep="${ld.id}">View analysis</button>
        <button class="btn" id="home-share-dep" data-id="${ld.id}">Share</button></div></div>` : "";
  const rec = recent.length > 1 ? `<div class="tile"><h3>Previous landings</h3><div class="recent">${recent.map((r) =>
      `<button data-open="${r.id}"><span class="rv" style="color:${vsColor(r.vs_fpm)}">${fmt(r.vs_fpm)}</span>
        <span class="rm">${esc([r.airport, r.runway].filter(Boolean).join(" ") || "—")} · ${esc(r.flight || r.aircraft || "")}</span>
        <b style="color:${scoreColor(r.score)}">${esc(r.grade)}</b><span class="sub">${esc(r.created_at.slice(5, 10))}</span></button>`).join("")}</div></div>` : "";
  $("home").innerHTML = `<div class="hello">${greeting()}${f && f.callsign ? ", " + esc(f.callsign) : ""}</div>
    <div class="hello-sub">${last ? "Ready for your next flight? Your last landing is below." : "Welcome to Flare — fly an approach and touch down to get your first landing analysis."}</div>
    <div class="home-grid">
      <div style="display:grid;gap:16px;align-content:start">${next}${flightTile}${lastTile}${depTile}</div>
      <div style="display:grid;gap:16px;align-content:start">${ready}${badgesTile()}${stats}${rec}</div>
    </div>`;
  $("home").querySelectorAll("[data-open]").forEach((b) => b.onclick = () => openLanding(+b.dataset.open));
  $("home").querySelectorAll("[data-opendep]").forEach((b) => b.onclick = () => openDeparture(+b.dataset.opendep));
  $("home").querySelectorAll("[data-openflight]").forEach((b) => b.onclick = () => openFlight(+b.dataset.openflight));
  $("home").querySelectorAll("[data-flightmap]").forEach((b) => b.onclick = () => openFlightMap(+b.dataset.flightmap));
  const hsd = $("home-share-dep"); if (hsd) hsd.onclick = async () => openShare(await (await fetch(`/api/departures/${hsd.dataset.id}`)).json());
  const ri = $("home-reimport"); if (ri) ri.onclick = async () => renderApp(await post("/api/simbrief/fetch"));
  const hi = $("home-import"); if (hi) hi.onclick = async () => {
    await post("/api/settings", { simbrief_user: $("home-sb").value.trim() });
    renderApp(await post("/api/simbrief/fetch"));
  };
  const hb = $("home-badges"); if (hb) hb.onclick = () => showView("badges");
  const hp = $("home-panel"); if (hp) hp.onclick = (e) => { e.preventDefault(); $("modal").classList.add("show"); };
  const hs = $("home-share"); if (hs) hs.onclick = async () => openShare(await (await fetch(`/api/landings/${hs.dataset.id}`)).json());
}

$("frame-custom").onchange = async () => renderApp(await post("/api/settings", { window_frame: $("frame-custom").checked ? "custom" : "windows" }));
// ---- Flare's own title bar (Windows): drag the top bar to move, double-click it to maximise, drag an edge to resize
function winAction(act, body) { return post("/api/window/" + act, body || {}).then((r) => {
  if (r && r.maximized !== undefined) document.body.classList.toggle("win-max", !!r.maximized); }).catch(() => {}); }
document.querySelector("header").addEventListener("mousedown", (e) => {
  if (e.button !== 0 || !document.body.classList.contains("custom-frame")) return;
  if (e.target.closest("button, a, input, select, textarea, label, [data-nodrag]")) return;
  if (e.detail === 2) return;                                         // the second click of a double-click
  winAction("move");
});
document.querySelector("header").addEventListener("dblclick", (e) => {
  if (!document.body.classList.contains("custom-frame") || e.target.closest("button, a, input, select, textarea")) return;
  winAction("maximize");
});
document.querySelectorAll("[data-win]").forEach((b) => b.onclick = () => winAction(b.dataset.win));
document.querySelectorAll("#win-edges [data-edge]").forEach((el) => el.addEventListener("mousedown", (e) => {
  if (e.button === 0) { e.preventDefault(); winAction("resize", { edge: el.dataset.edge }); } }));

// ------------------------------------------------------------------ add-on scenery installed in the sims
let SCENERY = { airports: {}, packages: [], status: "idle", n_airports: 0 };
async function loadScenery() {
  try { SCENERY = await (await fetch("/api/scenery")).json(); } catch (e) { return; }
  renderScenery();
  if (typeof sceneryLayerSync === "function") sceneryLayerSync();
  if (typeof renderFlightCard === "function" && document.body.classList.contains("view-map")) renderFlightCard(true);
}
// the add-on packages for an airport, or null
function sceneryFor(icao) { const s = icao && SCENERY.airports && SCENERY.airports[String(icao).toUpperCase()]; return s && s.length ? s : null; }
function sceneryTitle(icao) {
  const s = sceneryFor(icao); if (!s) return "";
  return `${t("Add-on scenery")}: ` + s.map((p) => `${p.title}${p.creator ? ` (${p.creator})` : ""} · ${p.sim}`).join("; ");
}
function renderScenery() {
  if (!$("sc-text")) return;
  const s = SCENERY;
  $("sc-text").textContent = s.status === "scanning" ? t("Looking for add-on scenery…")
    : s.status === "off" ? t("Not available") : s.n_airports
      ? `${s.n_airports} ${t(s.n_airports === 1 ? "airport" : "airports")} ${t("in")} ${s.packages.length} ${t(s.packages.length === 1 ? "package" : "packages")}`
      : s.scanned_at ? t("No add-on airports found") : "—";
  $("sc-rescan").disabled = s.status === "scanning" || s.status === "off";
  const pk = [...(s.packages || [])].sort((a, b) => (a.airports[0] || "").localeCompare(b.airports[0] || ""));
  $("sc-list").innerHTML = pk.length ? `<details><summary>${t("Show the list")}</summary><div class="sc-rows">${pk.map((p) =>
    `<div class="sc-row"><b>${p.airports.slice(0, 6).map(esc).join(" ")}${p.airports.length > 6 ? ` +${p.airports.length - 6}` : ""}</b>
      <span class="grow">${esc(p.title)}${p.creator ? ` <span class="sub">${esc(p.creator)}</span>` : ""}</span><span class="sub">${esc(p.sim)}</span></div>`).join("")}</div></details>` : "";
}
$("sc-rescan").onclick = async () => {
  await post("/api/scenery/rescan"); SCENERY.status = "scanning"; renderScenery();
};
