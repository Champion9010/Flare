// Flare — what's new, setup wizard, share card, live connection and start-up (loads last). Classic script: shares globals with the other files in js/.
// ------------------------------------------------------------------ changelog / what's new
function mdInline(s) {
  return esc(s).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>").replace(/`([^`]+)`/g, "<code>$1</code>");
}
function renderChangelog(entries) {
  return entries.map((e) => `<div class="ver"><h3>Flare ${esc(e.version)}${e.date ? `<small>${esc(e.date)}</small>` : ""}</h3>
    ${e.sections.map((sec) => `<h4>${esc(t(sec.title))}</h4><ul>${sec.items.map((it) => `<li class="l${it.level}">${mdInline(it.text)}</li>`).join("")}</ul>`).join("")}</div>`).join("")
    || `<div class="msg">${t("No changes recorded.")}</div>`;
}
async function showChangelog(since) {
  const r = await (await fetch("/api/changelog" + (since !== undefined ? `?since=${encodeURIComponent(since)}` : ""))).json();
  if (since !== undefined && !r.entries.length) return false;
  $("wn-title").textContent = since !== undefined ? `${t("What's new in Flare")} ${r.current}` : t("Changelog");
  $("wn-body").innerHTML = renderChangelog(r.entries);
  $("whatsnew").classList.add("show");
  return true;
}
async function whatsNewAfterUpdate() {
  const st = (appInfo && appInfo.settings) || {}, cur = appInfo && appInfo.version;
  if (!cur || st.last_seen_version === cur) return;
  if (st.tour_done) {
    // upgrading users who never had this setting see just the current release's notes
    const since = st.last_seen_version || ((await (await fetch("/api/changelog")).json()).entries[1] || {}).version || "0";
    await showChangelog(since);
  }
  renderApp(await post("/api/settings", { last_seen_version: cur }));
}
$("wn-close").onclick = () => $("whatsnew").classList.remove("show");
$("whatsnew").onclick = (e) => { if (e.target === $("whatsnew")) $("whatsnew").classList.remove("show"); };
$("changelog-btn").onclick = () => { $("modal").classList.remove("show"); showChangelog(); };

// ------------------------------------------------------------------ first-run setup wizard
const WIZ_ALL = ["welcome", "pilot", "sim", "simbrief", "panel", "autostart", "done"];
let WIZ = WIZ_ALL, tourStep = 0;
// every pilot needs a name: friends, the leaderboard and the live map show it (not "Flare pilot 12345678")
const cleanName = (v) => String(v || "").trim().replace(/\s+/g, " ").slice(0, 20);
const nameOk = (v) => cleanName(v).length >= 2;
const sel = (id, opts, val) => `<select id="${id}" class="wiz-input">${opts.map(([v, l]) => `<option value="${v}" ${v === val ? "selected" : ""}>${esc(t(l))}</option>`).join("")}</select>`;
function wizStep(step) {
  const info = appInfo || { settings: {} }, st = info.settings || {}, mp = info.msfs_panel || { sims: [] };
  const sims = mp.sims || [];
  switch (WIZ[step]) {
    case "welcome": return ["🛬", t("Welcome to Flare"),
      `<p>${t("Flare analyses every landing and takeoff you make, scores it and coaches you to get better. Let's get you set up — it takes a minute.")}</p>
       <label class="wiz-row"><span>${t("Language")}</span>${sel("wiz-lang", [["auto", "Automatic (Windows language)"], ["en", "English"], ["de", "Deutsch"], ["fr", "Français"], ["es", "Español"]], st.language || "auto")}</label>`];
    case "pilot": return ["🧑‍✈️", t("Your pilot name"),
      `<p>${t("This is the name your friends see, and it shows on the leaderboard and the live map. You can change it later in your profile.")}</p>
       <label class="wiz-row"><span>${t("Pilot name")}</span><input id="wiz-name" class="wiz-input" maxlength="20" autocomplete="off" spellcheck="false"
         placeholder="${esc(t("e.g. Alex Hill"))}" value="${esc(st.pilot_name || "")}"></label>
       <div class="wiz-found" id="wiz-name-msg">${t("At least 2 characters.")}</div>`];
    case "sim": return ["🎮", t("Your simulator"),
      `<p>${t("Flare can read Microsoft Flight Simulator and X-Plane. Leave it on automatic and it follows whichever you fly.")}</p>
       <label class="wiz-row"><span>${t("Simulator")}</span>${sel("wiz-sim", [["auto", "Detect automatically"], ["msfs", "Microsoft Flight Simulator 2020 / 2024"], ["xplane", "X-Plane 12 / 11"]], st.simulator || "auto")}</label>
       <div class="wiz-found">${sims.length ? sims.map((c) => `<div>✅ ${esc(c.sim)} ${t("found")}</div>`).join("") : `<div>${t("No MSFS installation found on this PC.")}</div>`}</div>
       <label class="wiz-row" id="wiz-xp-row" style="${(st.simulator || "auto") === "msfs" ? "display:none" : ""}"><span>${t("X-Plane address")}</span>
         <input id="wiz-xp" class="wiz-input" value="${esc(st.xplane_host || "127.0.0.1")}"></label>`];
    case "simbrief": {
      const f = info.flight, sb = info.simbrief_status || "idle";
      return ["📋", t("Bring your SimBrief plan"),
        `<p>${t("Add your SimBrief username so Flare can tag each landing with your flight and check you landed where — and on the runway — you planned. You can skip this.")}</p>
         <div class="wiz-row"><input id="wiz-sb" class="wiz-input" style="flex:1" placeholder="${esc(t("SimBrief username or pilot ID"))}" value="${esc(st.simbrief_user || "")}">
           <button class="btn primary" id="wiz-sb-go">${t("Import")}</button></div>
         <div class="wiz-found" id="wiz-sb-msg">${sb === "fetching" ? t("Fetching your latest OFP from SimBrief…")
           : sb.startsWith("error") ? `<span style="color:var(--bad)">${esc(sb.replace(/^error: /, ""))}</span>`
           : f ? `✅ <b>${esc(f.flight || f.callsign || "")}</b> ${esc(f.origin)} → ${esc(f.destination)} · ${esc(f.aircraft_name || f.aircraft || "")}` : ""}</div>`];
    }
    case "panel": return ["🧭", t("See Flare inside the sim"),
      `<p>${t("Install the in-sim panel to get a Flare button in the MSFS toolbar with live data and your last landing — great in VR. Restart MSFS after installing.")}</p>
       <div class="wiz-list">${sims.length ? sims.map((c, i) => `<div class="wiz-row"><span><b>${esc(c.sim)}</b><br><small>${c.installed ? (c.up_to_date ? t("Installed ✓") : t("Update available")) : t("Not installed")}</small></span>
         <button class="btn ${c.installed && c.up_to_date ? "" : "primary"}" data-wiz-install="${i}">${t(c.installed ? (c.up_to_date ? "Reinstall" : "Update") : "Install")}</button></div>`).join("")
         : `<div class="wiz-found">${t("No MSFS installation found on this PC — you can skip this step.")}</div>`}</div>
       <div class="wiz-found" id="wiz-panel-msg"></div>`];
    case "autostart": {
      const can = mp.can_autostart;
      return ["⚡", t("Start automatically"),
        `<p>${t("So you never forget to open it: Flare can start by itself, in the background.")}</p>
         ${can ? `${sims.map((c, i) => `<label class="wiz-check"><input type="checkbox" data-wiz-auto="${i}" ${c.autostart ? "checked" : ""}> ${t("Start Flare when")} <b>${esc(c.sim)}</b> ${t("starts")}</label>`).join("")}
         <label class="wiz-check"><input type="checkbox" id="wiz-win" ${mp.windows_autostart ? "checked" : ""}> ${t("Start Flare with Windows (minimised)")}</label>
         <div class="wiz-found" id="wiz-auto-msg"></div>`
         : `<div class="wiz-found">${t("Auto-start is available in the installed Flare.exe.")}</div>`}`];
    }
    case "done": {
      const f = info.flight, panelOk = sims.some((c) => c.installed), auto = sims.some((c) => c.autostart) || mp.windows_autostart;
      const row = (ok, txt) => `<div>${ok ? "✅" : "⚪"} ${t(txt)}</div>`;
      return ["✈️", t("You're ready to fly"),
        `<div class="wiz-found" style="text-align:left;display:inline-block">
           ${row(true, "Simulator: " + ({ auto: "automatic", msfs: "MSFS", xplane: "X-Plane" }[st.simulator || "auto"]))}
           ${row(!!f, f ? "SimBrief plan imported" : "No SimBrief plan (optional)")}
           ${sims.length ? row(panelOk, panelOk ? "In-sim panel installed" : "In-sim panel not installed") : ""}
           ${row(auto, auto ? "Starts automatically" : "Starts manually")}
           ${row(!!info.runways, info.runways ? "Runway database loaded" : "Runway database downloading…")}</div>
         <p style="margin-top:12px">${t("Each landing and takeoff gets its own analysis, replay and coaching, joined into whole flights. Earn badges, beat your personal bests and share your best landings.")}</p>`];
    }
  }
}
function showTour(step = 0) {
  tourStep = step;
  const [icon, title, body] = wizStep(step);
  $("tour-icon").textContent = icon; $("tour-title").textContent = title; $("tour-body").innerHTML = body;
  $("tour-dots").innerHTML = WIZ.length < 2 ? "" : WIZ.map((_, i) => `<i class="${i === step ? "on" : ""}"></i>`).join("");
  $("tour-back").style.display = step ? "" : "none";
  $("tour-skip").style.display = step === WIZ.length - 1 || WIZ[step] === "pilot" ? "none" : "";
  $("tour-skip").textContent = t(step ? "Skip this step" : "Skip setup");
  $("tour-next").textContent = t(WIZ.length === 1 ? "Save" : step === WIZ.length - 1 ? "Let's fly" : "Next");
  $("tour-next").disabled = false;
  $("tour").classList.add("show");
  wizWire(WIZ[step]);
}
function wizWire(name) {
  const save = async (k, v) => { renderApp(await post("/api/settings", { [k]: v })); };
  if (name === "welcome") $("wiz-lang").onchange = async () => {
    await save("language", $("wiz-lang").value);
    sessionStorage.setItem("flare-wizard-step", "1"); location.reload();      // re-render in the new language
  };
  if (name === "pilot") {
    const inp = $("wiz-name"), check = () => { $("tour-next").disabled = !nameOk(inp.value); };
    inp.oninput = check; check();
    inp.onkeydown = (e) => { if (e.key === "Enter" && nameOk(inp.value)) $("tour-next").click(); };
    setTimeout(() => inp.focus(), 50);
  }
  if (name === "sim") {
    $("wiz-sim").onchange = async () => { await save("simulator", $("wiz-sim").value); $("wiz-xp-row").style.display = $("wiz-sim").value === "msfs" ? "none" : ""; };
    $("wiz-xp").onchange = () => save("xplane_host", $("wiz-xp").value.trim() || "127.0.0.1");
  }
  if (name === "simbrief") {
    const go = async () => {
      const u = $("wiz-sb").value.trim(); if (!u) return;
      $("wiz-sb-msg").textContent = t("Fetching your latest OFP from SimBrief…");
      await post("/api/settings", { simbrief_user: u });
      await post("/api/simbrief/fetch");
      for (let i = 0; i < 40; i++) {                    // wait for the import to finish
        await new Promise((r) => setTimeout(r, 500));
        const info = await (await fetch("/api/app")).json();
        if (info.simbrief_status !== "fetching") { renderApp(info); break; }
      }
      showTour(tourStep);
    };
    $("wiz-sb-go").onclick = go;
    $("wiz-sb").onkeydown = (e) => { if (e.key === "Enter") go(); };
  }
  if (name === "panel") $("tour-body").querySelectorAll("[data-wiz-install]").forEach((b) => b.onclick = async () => {
    const c = appInfo.msfs_panel.sims[+b.dataset.wizInstall];
    b.disabled = true;
    const r = await post("/api/msfs-panel/install", { path: c.path });
    if (r.error) { $("wiz-panel-msg").innerHTML = `<span style="color:var(--bad)">${esc(r.error)}</span>`; b.disabled = false; return; }
    renderApp(r); showTour(tourStep);
  });
  if (name === "autostart") {
    const report = (r) => { if (r.error) $("wiz-auto-msg").innerHTML = `<span style="color:var(--bad)">${esc(r.error)}</span>`; else renderApp(r); };
    $("tour-body").querySelectorAll("[data-wiz-auto]").forEach((cb) => cb.onchange = async () => {
      const c = appInfo.msfs_panel.sims[+cb.dataset.wizAuto];
      report(await post("/api/autostart", { target: "msfs", path: c.path, enabled: cb.checked }));
    });
    const w = $("wiz-win"); if (w) w.onchange = async () => report(await post("/api/autostart", { target: "windows", enabled: w.checked }));
  }
}
const hasName = () => nameOk(((appInfo && appInfo.settings) || {}).pilot_name);
async function endTour() {
  if (!hasName()) return showTour(WIZ.indexOf("pilot"));       // skipping setup still asks for your name
  $("tour").classList.remove("show");
  const nameOnly = WIZ.length === 1;
  WIZ = WIZ_ALL;
  if (!nameOnly) renderApp(await post("/api/settings", { tour_done: true }));
}
$("tour-next").onclick = async () => {
  if (WIZ[tourStep] === "pilot") {                              // save the name before moving on
    const v = cleanName($("wiz-name").value);
    if (!nameOk(v)) return;
    $("tour-next").disabled = true;
    try { renderApp(await post("/api/settings", { pilot_name: v })); }
    catch (e) { $("wiz-name-msg").textContent = t("Couldn't reach Flare — is it still running?"); $("tour-next").disabled = false; return; }
  }
  tourStep < WIZ.length - 1 ? showTour(tourStep + 1) : endTour();
};
$("tour-back").onclick = () => showTour(Math.max(0, tourStep - 1));
$("tour-skip").onclick = () => tourStep === 0 ? endTour() : showTour(tourStep + 1);
$("tour-again").onclick = () => { $("modal").classList.remove("show"); WIZ = WIZ_ALL; showTour(0); };
/** Pilots who set Flare up before names were required: just ask for the name. */
function askPilotName() { WIZ = ["pilot"]; showTour(0); }

// ------------------------------------------------------------------ shareable landing card
function roundRect(c, x, y, w, h, r) { c.beginPath(); c.moveTo(x + r, y); c.arcTo(x + w, y, x + w, y + h, r);
  c.arcTo(x + w, y + h, x, y + h, r); c.arcTo(x, y + h, x, y, r); c.arcTo(x, y, x + w, y, r); c.closePath(); }
const WORDMARK = new Image();
WORDMARK.src = "/assets/wordmark.png";
function drawBrand(c, label, FONT) {
  // Flare wordmark top-left, report label beside it, orange swoosh along the bottom edge
  let x = 60;
  if (WORDMARK.complete && WORDMARK.naturalWidth) {
    const h = 62, w = WORDMARK.naturalWidth * h / WORDMARK.naturalHeight;
    c.drawImage(WORDMARK, 48, 22, w, h); x = 48 + w + 14;
  } else {
    c.fillStyle = "#f4f4f5"; c.font = `800 30px ${FONT}`; c.fillText("Flare", 60, 70); x = 60 + c.measureText("Flare").width + 14;
  }
  c.fillStyle = "#a1a1aa"; c.font = `600 18px ${FONT}`; c.textBaseline = "alphabetic"; c.fillText(t(label), x, 62);
  const sg = c.createLinearGradient(0, 0, 1200, 0);
  sg.addColorStop(0, "#ff7a00"); sg.addColorStop(0.45, "#ffa21a"); sg.addColorStop(1, "rgba(255,122,0,0)");
  c.fillStyle = sg; c.fillRect(0, 624, 1200, 6);
}
function drawCard(cv, r) {
  if (r.type === "departure") return drawDepCard(cv, r);
  const c = cv.getContext("2d"), W = 1200, H = 630, t = r.touchdown, rw = r.runway, f = r.flight, sc = r.score;
  const FONT = '"Segoe UI", system-ui, -apple-system, sans-serif';
  const vcol = (v) => { const a = Math.abs(v); return a <= 200 ? "#3fb950" : a <= 300 ? "#a3e635" : a <= 450 ? "#d29922" : a <= 600 ? "#e3873a" : "#f85149"; };
  const gcol = (s) => s >= 88 ? "#3fb950" : s >= 65 ? "#d29922" : "#f85149";
  // background
  const g = c.createLinearGradient(0, 0, W, H); g.addColorStop(0, "#0c0c0d"); g.addColorStop(1, "#1f1f23");
  c.fillStyle = g; c.fillRect(0, 0, W, H);
  c.globalAlpha = 0.07; c.strokeStyle = "#ffffff"; c.lineWidth = 2;               // perspective runway lines
  for (let i = -6; i <= 6; i++) { c.beginPath(); c.moveTo(W * 0.78 + i * 6, 0); c.lineTo(W * 0.78 + i * 120, H); c.stroke(); }
  c.globalAlpha = 1;
  drawBrand(c, "LANDING REPORT", FONT);
  // big landing rate
  c.fillStyle = vcol(t.vs_fpm); c.font = `800 168px ${FONT}`;
  const vs = String(t.vs_fpm); c.fillText(vs, 52, 250);
  const vw = c.measureText(vs).width; c.fillStyle = "#a1a1aa"; c.font = `500 40px ${FONT}`; c.fillText("fpm", 64 + vw, 250);
  c.fillStyle = "#f4f4f5"; c.font = `700 52px ${FONT}`; c.fillText(window.t(t.label), 60, 316);
  // where / what
  const where = [rw ? `${rw.airport} ${rw.ident}` : null, r.aircraft || (f && f.aircraft), f && f.flight ? `${f.flight} ${f.origin}→${f.destination}` : null]
    .filter(Boolean).join("  ·  ");
  c.fillStyle = "#d4d4d8"; c.font = `500 26px ${FONT}`; c.fillText(where.length > 70 ? where.slice(0, 69) + "…" : where, 60, 362);
  // grade ring
  if (sc && r.kind !== "preliminary") {
    const cx = 1040, cy = 170, R = 96;
    c.lineWidth = 16; c.strokeStyle = "rgba(255,255,255,0.08)"; c.beginPath(); c.arc(cx, cy, R, 0, Math.PI * 2); c.stroke();
    c.strokeStyle = gcol(sc.total); c.lineCap = "round"; c.beginPath();
    c.arc(cx, cy, R, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * sc.total / 100); c.stroke(); c.lineCap = "butt";
    c.textAlign = "center"; c.fillStyle = "#f4f4f5"; c.font = `800 64px ${FONT}`; c.fillText(sc.grade, cx, cy + 14);
    c.fillStyle = "#a1a1aa"; c.font = `600 22px ${FONT}`; c.fillText(`${sc.total}/100`, cx, cy + 48); c.textAlign = "left";
  }
  // metric tiles
  const wind = `${String(Math.round(t.wind_dir_deg)).padStart(3, "0")}°/${Math.round(t.wind_kt)} kt`;
  const tiles = [["G-FORCE", t.g_peak.toFixed(2)], ["IAS", `${Math.round(t.ias_kt)} kt`], ["WIND", wind],
    rw ? ["FROM THRESHOLD", `${Number(rw.touchdown_distance_ft).toLocaleString()} ft`] : ["PITCH", `${t.pitch_deg.toFixed(1)}°`],
    rw ? ["CENTERLINE", `${Math.abs(rw.centerline_offset_ft).toFixed(0)} ft ${rw.centerline_offset_ft > 0.5 ? "R" : rw.centerline_offset_ft < -0.5 ? "L" : ""}`]
       : ["CROSSWIND", `${Math.abs(t.crosswind_kt).toFixed(0)} kt`],
    ["BOUNCES", String(r.bounces.length)]];
  const tw = (W - 120 - 5 * 14) / 6;
  tiles.forEach(([k, v], i) => {
    const tx = 60 + i * (tw + 14), ty = 400;
    c.fillStyle = "rgba(255,255,255,0.06)"; roundRect(c, tx, ty, tw, 92, 14); c.fill();
    c.fillStyle = "#a1a1aa"; c.font = `600 15px ${FONT}`; c.fillText(window.t(k), tx + 16, ty + 32);
    c.fillStyle = k === "BOUNCES" && r.bounces.length ? "#f85149" : "#f4f4f5"; c.font = `700 28px ${FONT}`; c.fillText(v, tx + 16, ty + 72);
  });
  // runway strip with touchdown point
  const sy = 530, sx = 60, sw = W - 120, sh = 34;
  c.fillStyle = "rgba(255,255,255,0.08)"; roundRect(c, sx, sy, sw, sh, 6); c.fill();
  if (rw) {
    const L = rw.length_ft - rw.displaced_ft, X = (a) => sx + Math.max(0, Math.min(1, a / L)) * sw;
    c.fillStyle = "rgba(63,185,80,0.22)"; c.fillRect(X(0), sy, X(Math.min(3000, L / 3)) - X(0), sh);
    c.setLineDash([16, 14]); c.strokeStyle = "rgba(255,255,255,0.35)"; c.lineWidth = 2;
    c.beginPath(); c.moveTo(sx + 10, sy + sh / 2); c.lineTo(sx + sw - 10, sy + sh / 2); c.stroke(); c.setLineDash([]);
    const off = Math.max(-1, Math.min(1, rw.centerline_offset_ft / (rw.width_ft / 2)));
    c.fillStyle = vcol(t.vs_fpm); c.beginPath(); c.arc(X(rw.touchdown_distance_ft), sy + sh / 2 + off * (sh / 2 - 6), 10, 0, Math.PI * 2); c.fill();
    c.fillStyle = "#a1a1aa"; c.font = `600 16px ${FONT}`; c.fillText(rw.ident, sx + 8, sy + sh + 24);
    c.textAlign = "right"; c.fillText(`${Number(L).toLocaleString()} ft`, sx + sw, sy + sh + 24); c.textAlign = "left";
  } else {
    c.fillStyle = "#a1a1aa"; c.font = `500 16px ${FONT}`; c.fillText("Runway not identified", sx + 14, sy + 23);
  }
  // footer
  c.fillStyle = "#71717a"; c.font = `500 16px ${FONT}`; c.textAlign = "center";
  c.fillText(`${(r.created_at || "").replace("T", " ").slice(0, 16)}  ·  github.com/Champion9010/Flare`, W / 2, sy + sh + 24);
  c.textAlign = "left";
}
function drawDepCard(cv, r) {
  const c = cv.getContext("2d"), W = 1200, H = 630, lo = r.liftoff, rw = r.runway, f = r.flight, sc = r.score, rot = r.rotation, cl = r.climb;
  const FONT = '"Segoe UI", system-ui, -apple-system, sans-serif';
  const gcol = (s) => s >= 88 ? "#3fb950" : s >= 65 ? "#d29922" : "#f85149";
  const rcol = (v) => v === null ? "#f4f4f5" : v >= 1.5 && v <= 3.5 ? "#3fb950" : v < 1 || v > 4.5 ? "#f85149" : "#d29922";
  const g = c.createLinearGradient(0, 0, W, H); g.addColorStop(0, "#0c0c0d"); g.addColorStop(1, "#1f1f23");
  c.fillStyle = g; c.fillRect(0, 0, W, H);
  c.globalAlpha = 0.08; c.strokeStyle = "#ffffff"; c.lineWidth = 3;                 // climb-out streak
  c.beginPath(); c.moveTo(620, 560); c.quadraticCurveTo(820, 520, 1180, 120); c.stroke(); c.globalAlpha = 1;
  drawBrand(c, "DEPARTURE REPORT", FONT);
  c.fillStyle = "#f4f4f5"; c.font = `800 120px ${FONT}`;
  c.fillText(rw ? `${rw.airport} ${rw.ident}` : "Departure", 52, 220);
  const rotLbl = t("Rotation") + " ";
  c.font = `700 46px ${FONT}`; c.fillStyle = "#a1a1aa"; c.fillText(rotLbl, 60, 294);
  const rx = 60 + c.measureText(rotLbl).width; c.fillStyle = rcol(rot.rotation_rate_dps);
  c.fillText(rot.rotation_rate_dps === null ? "—" : `${rot.rotation_rate_dps.toFixed(1)}°/s`, rx, 294);
  const what = [r.aircraft || (f && f.aircraft), f && f.flight ? `${f.flight} ${f.origin}→${f.destination}` : null].filter(Boolean).join("  ·  ");
  c.fillStyle = "#d4d4d8"; c.font = `500 26px ${FONT}`; c.fillText(what.length > 70 ? what.slice(0, 69) + "…" : what, 60, 345);
  const cx = 1040, cy = 170, R = 96;
  c.lineWidth = 16; c.strokeStyle = "rgba(255,255,255,0.08)"; c.beginPath(); c.arc(cx, cy, R, 0, Math.PI * 2); c.stroke();
  c.strokeStyle = gcol(sc.total); c.lineCap = "round"; c.beginPath();
  c.arc(cx, cy, R, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * sc.total / 100); c.stroke(); c.lineCap = "butt";
  c.textAlign = "center"; c.fillStyle = "#f4f4f5"; c.font = `800 64px ${FONT}`; c.fillText(sc.grade, cx, cy + 14);
  c.fillStyle = "#a1a1aa"; c.font = `600 22px ${FONT}`; c.fillText(`${sc.total}/100`, cx, cy + 48); c.textAlign = "left";
  const tiles = [["VR", rot.vr_kt === null ? "—" : `${rot.vr_kt} kt`], ["LIFTOFF", `${lo.ias_kt} kt`],
    ["PITCH AT LIFTOFF", `${rot.pitch_at_liftoff_deg.toFixed(1)}°`],
    rw ? ["MAX C/L DEV", `${Math.round(rw.max_centerline_dev_ft)} ft`] : ["CROSSWIND", `${Math.abs(lo.crosswind_kt).toFixed(0)} kt`],
    ["TO 1000 FT", cl.time_to_1000ft_s === null ? "—" : `${cl.time_to_1000ft_s.toFixed(0)} s`],
    ["GEAR UP", cl.gear_up_s === null ? (cl.retractable_gear ? "—" : "fixed") : `${cl.gear_up_s.toFixed(1)} s`]];
  const tw = (W - 120 - 5 * 14) / 6;
  tiles.forEach(([k, v], i) => {
    const tx = 60 + i * (tw + 14), ty = 400;
    c.fillStyle = "rgba(255,255,255,0.06)"; roundRect(c, tx, ty, tw, 92, 14); c.fill();
    c.fillStyle = "#a1a1aa"; c.font = `600 15px ${FONT}`; c.fillText(window.t(k), tx + 16, ty + 32);
    c.fillStyle = "#f4f4f5"; c.font = `700 28px ${FONT}`; c.fillText(v, tx + 16, ty + 72);
  });
  const sy = 530, sx = 60, sw = W - 120, sh = 34;
  c.fillStyle = "rgba(255,255,255,0.08)"; roundRect(c, sx, sy, sw, sh, 6); c.fill();
  if (rw) {
    const X = (a) => sx + Math.max(0, Math.min(1, a / rw.length_ft)) * sw;
    c.fillStyle = "rgba(255,138,31,0.28)"; c.fillRect(X(rw.roll_start_ft), sy, X(rw.liftoff_at_ft) - X(rw.roll_start_ft), sh);
    c.fillStyle = "#3fb950"; c.beginPath(); c.arc(X(rw.liftoff_at_ft), sy + sh / 2, 10, 0, Math.PI * 2); c.fill();
    c.fillStyle = "#a1a1aa"; c.font = `600 16px ${FONT}`; c.fillText(rw.ident, sx + 8, sy + sh + 24);
    c.textAlign = "right"; c.fillText(`${Number(rw.remaining_at_liftoff_ft).toLocaleString()} ft left at liftoff`, sx + sw, sy + sh + 24); c.textAlign = "left";
  }
  c.fillStyle = "#71717a"; c.font = `500 16px ${FONT}`; c.textAlign = "center";
  c.fillText(`${(r.created_at || "").replace("T", " ").slice(0, 16)}  ·  github.com/Champion9010/Flare`, W / 2, sy + sh + 24);
  c.textAlign = "left";
}
let shareReport = null, shareFolder = null;
function shareText(r) {
  if (r.type === "departure") {
    const rw = r.runway, rot = r.rotation, f = r.flight;
    return [`🛫 Departure ${rw ? rw.airport + " " + rw.ident : ""}`.trim(),
      rot.rotation_rate_dps !== null ? `rotation ${rot.rotation_rate_dps.toFixed(1)}°/s` : null,
      rot.vr_kt !== null ? `Vr ${rot.vr_kt} kt` : null, `pitch at liftoff ${rot.pitch_at_liftoff_deg.toFixed(1)}°`,
      rw ? `${Math.round(rw.max_centerline_dev_ft)} ft max off centerline` : null,
      `Score ${r.score.grade} ${r.score.total}/100`, f && f.flight ? `${f.flight} ${f.origin}→${f.destination}` : null,
      r.aircraft || null].filter(Boolean).join(" · ") + " — Flare";
  }
  const t = r.touchdown, rw = r.runway, f = r.flight;
  return [`🛬 ${t.vs_fpm} fpm — ${t.label}`, `${t.g_peak.toFixed(2)} G`,
    rw ? `${rw.airport} ${rw.ident}, ${rw.touchdown_distance_ft} ft past the threshold, ${Math.abs(rw.centerline_offset_ft).toFixed(0)} ft off centerline` : null,
    r.bounces.length ? `${r.bounces.length} bounce${r.bounces.length > 1 ? "s" : ""}` : null,
    r.score && r.kind !== "preliminary" ? `Score ${r.score.grade} ${r.score.total}/100` : null,
    f && f.flight ? `${f.flight} ${f.origin}→${f.destination}` : null, r.aircraft || null]
    .filter(Boolean).join(" · ") + " — Flare landing analyzer";
}
function openShare(r) {
  $("share-title").textContent = r.type === "departure" ? "Share departure" : "Share landing";
  shareReport = r; drawCard($("share-canvas"), r);
  $("share-msg").textContent = ""; $("share-open").style.display = "none";
  $("share").classList.add("show");
}
$("btn-share").onclick = () => current && openShare(current);
$("share-close").onclick = () => $("share").classList.remove("show");
$("share").onclick = (e) => { if (e.target === $("share")) $("share").classList.remove("show"); };
$("share-copy").onclick = () => $("share-canvas").toBlob(async (blob) => {
  try { await navigator.clipboard.write([new ClipboardItem({ "image/png": blob })]); $("share-msg").textContent = "Image copied — paste it with Ctrl+V."; }
  catch (e) { $("share-msg").textContent = "Couldn't copy the image here — use Save PNG instead."; }
}, "image/png");
$("share-text").onclick = async () => {
  try { await navigator.clipboard.writeText(shareText(shareReport)); $("share-msg").textContent = "Text copied."; }
  catch (e) { $("share-msg").textContent = shareText(shareReport); }
};
$("share-save").onclick = async () => {
  const r = shareReport, rw = r.runway;
  const kind = r.type === "departure" ? "departure" : "landing";
  const name = `flare-${kind}-${r.id || ""}-${rw ? rw.airport + "-" + rw.ident : ""}`;
  const res = await post("/api/share/save", { name, png: $("share-canvas").toDataURL("image/png") });
  if (res.path) { $("share-msg").textContent = `Saved to ${res.path}`; shareFolder = res.folder; $("share-open").style.display = res.can_open ? "" : "none"; }
  else $("share-msg").textContent = res.error || "Save failed";
};
$("share-open").onclick = () => post("/api/share/open-folder");
document.addEventListener("keydown", (e) => { if (e.key === "Escape") $("share").classList.remove("show"); });

const phaseNames = { unknown: "—", ground: "On ground", air: "Airborne", landing: "Landing" };
function connect() {
  const es = new EventSource("/events");
  es.addEventListener("telemetry", (e) => {
    const s = JSON.parse(e.data);
    $("status").textContent = s.status; $("status").classList.add("live");
    if (s.status !== simStatus) { simStatus = s.status; renderHome(); }
    $("phase").textContent = phaseNames[s.state] || s.state;
    $("l-agl").textContent = s.on_ground ? "GND" : fmt(s.agl_ft);
    $("l-vs").textContent = fmt(s.vs_fpm); $("l-ias").textContent = fmt(s.ias_kt); $("l-gs").textContent = fmt(s.gs_kt);
    $("l-g").textContent = fmt(s.g_force, 2);
    $("l-wind").textContent = `${fmt(s.wind_dir_deg).padStart(3, "0")}/${fmt(s.wind_kt)}`;
    if ($("fc-alt")) { $("fc-alt").textContent = fcAlt(s); $("fc-gs").textContent = fcGs(s); $("fc-vs").textContent = fcVs(s); }
  });
  const onMap = () => document.body.classList.contains("view-map");
  es.addEventListener("touchdown", (e) => { const r = JSON.parse(e.data); toast(r); if (onMap()) return; selectedId = null; reportBack = null; showView("report"); renderReport(r); });
  es.addEventListener("departure", (e) => { const r = JSON.parse(e.data); toastDeparture(r); pbToast(r); loadLog(); if (onMap()) return;
    selectedDep = r.id; selectedId = null; reportBack = null; showView("report"); renderReport(r); });
  es.addEventListener("landing", (e) => { const r = JSON.parse(e.data); pbToast(r); loadLog(); loadBadges(); if (onMap()) return; selectedId = r.id; reportBack = null; showView("report"); renderReport(r); });
  // its OFP came in from SimBrief after the landing was logged: redraw the report if it's the one on screen
  es.addEventListener("landing_update", (e) => { const r = JSON.parse(e.data); if (!onMap() && selectedId === r.id && current && current.id === r.id && !reportBack) renderReport(r); });
  es.addEventListener("app", (e) => renderApp(JSON.parse(e.data)));
  es.addEventListener("scenery", () => loadScenery());
  es.addEventListener("window", (e) => document.body.classList.toggle("win-max", !!JSON.parse(e.data).maximized));
  es.addEventListener("notice", (e) => {
    const n = JSON.parse(e.data), el = document.createElement("div");
    el.className = "notice-toast";
    el.innerHTML = `<b>${n.kind === "tod" ? "⏸ " : n.kind === "atis" ? "📻 " : ""}${esc(t(n.kind === "tod" ? "Top of descent" : n.kind === "atis" ? "New ATIS" : "Flare"))}</b><div class="sub">${esc(n.kind === "atis" ? atisNotice(n) : n.text)}</div>`;
    if (n.kind === "atis") pollNetMe();
    el.onclick = () => el.remove();
    $("btoast").appendChild(el); setTimeout(() => el.remove(), 60000);
  });
  es.addEventListener("flight", (e) => {
    const r = JSON.parse(e.data);
    $("toast").innerHTML = `<div class="vs" style="font-size:30px">${esc(r.origin || "—")} → ${esc(r.destination || "—")} · <span style="color:${scoreColor(r.score.total)}">${r.score.grade}</span></div>
      <div class="sub">Flight complete · block ${hm(r.times.block_min)} · ${fmt(r.distance.flown_nm)} nm${r.fuel.block_lb ? ` · ${fmtW(r.fuel.block_lb)} fuel` : ""}</div>`;
    $("toast").classList.add("show"); clearTimeout(toast._t); toast._t = setTimeout(() => $("toast").classList.remove("show"), 10000);
    loadLog();
    lsSet("flare.free", "0"); FC.mode = null; HG.list = null;      // the flight is over: the card starts fresh
    loadApp();
  });
  es.addEventListener("achievement", (e) => { badgeToast(JSON.parse(e.data).badges); loadBadges(); });
  friendEvents(es);
  webEvents(es);
  es.onopen = () => loadApp();
  es.onerror = () => { $("status").textContent = "Disconnected — retrying"; $("status").classList.remove("live"); };
}

(async () => {
  showView("map");                       // the map is where you plan, start and follow a flight
  await loadApp();
  applyTheme(((appInfo && appInfo.settings) || {}).theme || "auto");
  startTranslation(pickLanguage(appInfo && appInfo.settings && appInfo.settings.language));
  const resume = sessionStorage.getItem("flare-wizard-step");
  if (resume !== null) { sessionStorage.removeItem("flare-wizard-step"); showTour(+resume); }
  else if (appInfo && appInfo.settings && !appInfo.settings.tour_done) showTour(0);
  else if (appInfo && appInfo.settings && !hasName()) askPilotName();
  whatsNewAfterUpdate();
  await loadBadges();
  await loadLog();
  connect();
  loadScenery();
  loadTeams();
})();
