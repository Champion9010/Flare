// ------------------------------------------------------------------ Profile: you, your stats, badges, flights and screenshots
// Your name, a few lines about you, a background and a profile picture; your top screenshots; then tabs for your
// statistics, badges, flights (searchable, e.g. "EGKK-KMCO") and your screenshot gallery. Pictures stay on this PC.
const PR = { tab: lsGet("flare.pftab") || "stats", q: "", newest: true, editing: false, shots: [], bg: null, avatar: null };

async function loadGallery() {
  try { const d = await (await fetch("/api/gallery")).json(); PR.shots = d.shots || []; PR.bg = d.background; PR.avatar = d.avatar; }
  catch (e) { /* keep what we had */ }
  paintMeAvatar();
}
const shotUrl = (s) => `/api/gallery/${s.id}`;
/** Your top screenshots: the ones you starred, then the most liked on the map, then the newest. */
function topShots(n = 3) {
  return [...PR.shots].sort((a, b) => (!!b.top - !!a.top) || ((b.likes || 0) - (a.likes || 0)) || (b.created - a.created)).slice(0, n);
}
const likesBadge = (s) => s.likes ? `<span class="pf-likes" title="${t("Likes on the map")}"><i>♥</i>${s.likes}</span>` : "";
const pfInitials = (name) => name ? name.split(/\s+/).slice(0, 2).map((w) => w[0]).join("").toUpperCase() : "✈";
const n0 = (x) => Number(x || 0).toLocaleString();
/** The headline numbers under a profile's cover: [icon, value, label, colour?] each. Shared with a friend's page. */
function pfKpis(items, id) {
  return `<div class="pf-kpis"${id ? ` id="${id}"` : ""}>${items.map(([ic, v, l, c]) => `<div class="pf-kpi"><span class="pf-kpi-ic">${ic}</span>
    <div><b${c ? ` style="color:${c}"` : ""}>${v}</b><small>${t(l)}</small></div></div>`).join("")}</div>`;
}
/** Top screenshots as a mosaic: the first one large, the others stacked beside it, each with its caption and,
 *  once screenshots can be liked, its ♥ count. Items: {url, caption, likes, star, key}; `attr` names the data attribute. */
function pfMosaic(items, attr) {
  if (!items.length) return "";
  return `<div class="pf-mosaic n${Math.min(items.length, 3)}">${items.slice(0, 3).map((s) => `<button class="pf-tile" data-${attr}="${esc(String(s.key))}"
      title="${esc(s.caption || "")}"><i style="background-image:url(${s.url})"></i>${s.star ? `<span class="pf-star">★</span>` : ""}
      <span class="pf-tile-foot"><span class="pf-tile-cap">${esc(s.caption || "")}</span>
        ${Number.isFinite(s.likes) ? `<span class="pf-heart" title="${t("Likes")}">♥ ${s.likes.toLocaleString()}</span>` : ""}</span></button>`).join("")}</div>`;
}
/** The Profile button at the bottom of the rail shows your picture once you've set one. */
function paintMeAvatar() {
  const av = $("me-av"); if (!av) return;
  av.style.backgroundImage = PR.avatar ? `url(/api/profile/avatar?v=${PR.avatar})` : "";
  av.classList.toggle("pic", !!PR.avatar);
  if (av.firstChild && av.firstChild.nodeType === 3)
    av.firstChild.nodeValue = PR.avatar ? "" : pfInitials(((appInfo && appInfo.settings) || {}).pilot_name || "");
}

/** A picture from the PC, made smaller before it's sent: a JPEG at most `max` px on its longer side
 *  (square: cropped to a square, for the profile picture). */
async function shrinkImage(file, max, square) {
  const img = await createImageBitmap(file);
  let sx = 0, sy = 0, sw = img.width, sh = img.height;
  if (square) { const s = Math.min(sw, sh); sx = (sw - s) / 2; sy = (sh - s) / 2; sw = sh = s; }
  const k = Math.min(1, max / Math.max(sw, sh));
  const c = document.createElement("canvas");
  c.width = Math.round(sw * k); c.height = Math.round(sh * k);
  c.getContext("2d").drawImage(img, sx, sy, sw, sh, 0, 0, c.width, c.height);
  return c.toDataURL("image/jpeg", 0.9);
}
function pickFiles(multiple) {
  return new Promise((res) => {
    const i = document.createElement("input");
    i.type = "file"; i.accept = "image/jpeg,image/png,image/webp"; i.multiple = !!multiple;
    i.onchange = () => res([...(i.files || [])]);
    i.click();
  });
}
async function setProfileImage(kind, file) {
  const data = file ? await shrinkImage(file, kind === "avatar" ? 512 : 2560, kind === "avatar") : null;
  const r = await post(`/api/profile/${kind}`, { data });
  if (r.error) alert(t(r.error));
  await loadGallery(); renderProfile();
}
async function uploadShots(files, flightId) {
  const note = $("pf-upmsg");
  let n = 0;
  for (const f of files) {
    if (note) note.textContent = `${t("Uploading")} ${++n} / ${files.length}…`;
    try {
      const r = await post("/api/gallery", { data: await shrinkImage(f, 2560), flight_id: flightId || null });
      if (r.error) { alert(`${f.name}: ${t(r.error)}`); }
    } catch (e) { alert(`${f.name}: ${t("That picture couldn't be read")}`); }
  }
  await loadGallery(); renderProfile();
}

// ---- the page
async function renderProfile() {
  const [, stats, ach, log] = await Promise.all([loadGallery(),
    fetch("/api/flights/stats").then((r) => r.json()).catch(() => ({})),
    fetch("/api/achievements").then((r) => r.json()).catch(() => ({})),
    fetch("/api/logbook").then((r) => r.json()).catch(() => [])]);
  PR.stats = stats; PR.ach = ach;
  PR.flights = (Array.isArray(log) ? log : []).filter((e) => e.kind === "flight");
  const st = (appInfo && appInfo.settings) || {};
  const name = (st.pilot_name || "").trim(), bio = (st.bio || "").trim();
  const streak = (ach.streak || {}).current || 0;
  const prem = typeof PREM !== "undefined" && PREM && PREM.active;
  const top = topShots();
  const fid = appInfo && appInfo.flare_id;
  const v = $("profile-view");
  v.innerHTML = `<div class="pf-cover ${PR.bg ? "has-bg" : ""}" style="${PR.bg ? `background-image:url(/api/profile/background?v=${PR.bg})` : ""}">
      <div class="pf-shade"></div>
      <div class="pf-topbar"><span></span><button class="pf-ib" id="pf-menu-btn" title="${t("Edit your profile")}">✎ ${t("Edit profile")}</button></div>
      <div class="pf-glass">
        <button class="pf-ring ${prem ? "prem" : ""}" id="pf-av" title="${t("Change your profile picture")}"><span class="pf-av"
          style="${PR.avatar ? `background-image:url(/api/profile/avatar?v=${PR.avatar})` : ""}">${PR.avatar ? "" : esc(pfInitials(name))}</span>
          ${prem ? `<span class="pf-prem">${premiumBadge(22)}</span>` : ""}</button>
        <div class="pf-id">${PR.editing ? `
          <input id="pf-name" class="wiz-input" maxlength="20" value="${esc(name)}" placeholder="${t("Your name")}">
          <textarea id="pf-bio" class="wiz-input" maxlength="300" rows="2" placeholder="${t("A few words about you: where you fly, your favourite aircraft…")}">${esc(bio)}</textarea>
          <div class="row" style="margin:0;gap:6px"><button class="btn primary" id="pf-save">${t("Save")}</button><button class="btn" id="pf-cancel">${t("Cancel")}</button>
            <span class="sub">${t("Your name is shown on the leaderboard, the live map and to your friends.")}</span></div>`
          : `<div class="pf-name">${esc(name || t("Set your name"))}</div>
          <div class="pf-chips">${streak ? `<span class="pf-chip hot" title="${t("Daily streak")}: ${streak} ${t("days in a row")}">🔥 ${streak}d</span>` : ""}
            ${st.callsign ? `<span class="pf-chip mono">${esc(st.callsign)}</span>` : ""}${prem ? `<span class="pf-chip gold">${t("Flare Premium")}</span>` : ""}
            ${fid ? `<span class="pf-chip">${t("Flare ID")} ${esc(fid)}</span>` : ""}</div>
          ${bio ? `<div class="pf-bio">${esc(bio)}</div>` : ""}`}</div>
      </div>
    </div>
    ${pfKpis([["✈", n0(PR.stats.n), "Flights"], ["⏱", fmtHours(PR.stats.block_min), "Flight time"],
      ["🌍", `${n0(Math.round(PR.stats.distance_nm || 0))} nm`, "Distance"],
      ["🎯", PR.stats.avg_score != null ? Math.round(PR.stats.avg_score) : "—", "Average score", PR.stats.avg_score != null ? scoreColor(PR.stats.avg_score) : ""],
      ["🔥", `${streak}`, "Daily streak"]])}
    <div class="pf-body">
      ${top.length ? `<div class="pf-sec"><h3>${t("Top screenshots")}</h3><button class="pf-link" id="pf-seeall">${t("See all")} ›</button></div>
        ${pfMosaic(top.map((s) => ({ url: shotUrl(s), caption: s.caption, likes: s.likes, star: s.top, key: s.id })), "shot")}` : ""}
      <div class="pf-tabs">${[["stats", "Statistics"], ["badges", "Badges"], ["flights", "Flights"], ["gallery", "Gallery"]]
        .map(([k, l]) => `<button data-tab="${k}" class="${PR.tab === k ? "on" : ""}">${t(l)}${k === "gallery" && PR.shots.length ? ` <small>${PR.shots.length}</small>` : ""}</button>`).join("")}</div>
      <div id="pf-tab"></div>
    </div>`;
  if ($("pf-seeall")) $("pf-seeall").onclick = () => { PR.tab = "gallery"; lsSet("flare.pftab", PR.tab); renderProfile(); };
  v.querySelectorAll("[data-tab]").forEach((b) => b.onclick = () => { PR.tab = b.dataset.tab; lsSet("flare.pftab", PR.tab); renderProfile(); });
  v.querySelectorAll(".pf-mosaic [data-shot]").forEach((b) => b.onclick = () => openShot(b.dataset.shot));
  $("pf-menu-btn").onclick = (e) => { e.stopPropagation(); profileMenu(); };
  $("pf-av").onclick = async () => { const [f] = await pickFiles(false); if (f) setProfileImage("avatar", f); };
  if (PR.editing) {
    $("pf-name").focus();
    $("pf-cancel").onclick = () => { PR.editing = false; renderProfile(); };
    const nm = () => $("pf-name").value.trim().replace(/\s+/g, " ").slice(0, 20);
    $("pf-name").oninput = () => { $("pf-save").disabled = nm().length < 2; };      // a pilot name is required
    $("pf-save").onclick = async () => {
      if (nm().length < 2) return;
      renderApp(await post("/api/settings", { pilot_name: nm(), bio: $("pf-bio").value.trim().slice(0, 300) }));
      PR.editing = false; renderProfile();
    };
    $("pf-name").onkeydown = (e) => { if (e.key === "Enter") $("pf-save").click(); if (e.key === "Escape") $("pf-cancel").click(); };
  }
  ({ stats: pfStats, badges: pfBadges, flights: pfFlights, gallery: pfGallery }[PR.tab] || pfStats)();
  queueProfileShare();
  refreshLikes();
}
/** Likes on your screenshots from the map are fetched in the background: look again shortly, and redraw if they changed. */
function refreshLikes() {
  if (!PR.shots.some((s) => s.map_id) || Date.now() - (PR.likesAt || 0) < 60000) return;
  PR.likesAt = Date.now();
  const before = JSON.stringify(PR.shots.map((s) => s.likes || 0));
  setTimeout(async () => {
    await loadGallery();
    if (JSON.stringify(PR.shots.map((s) => s.likes || 0)) !== before && document.body.classList.contains("view-profile")
        && !$("pf-shot-modal").classList.contains("show") && !PR.editing) renderProfile();
  }, 2500);
}

function profileMenu() {
  closeProfileMenu();
  const m = document.createElement("div");
  m.className = "fc-menu pf-menu"; m.id = "pf-menu";
  m.innerHTML = `<button data-a="edit">${t("Edit name and bio")}</button>
    <button data-a="avatar">${t("Change profile picture")}</button>
    ${PR.avatar ? `<button data-a="noavatar">${t("Remove profile picture")}</button>` : ""}
    <button data-a="bg">${t("Change background")}</button>
    ${PR.bg ? `<button data-a="nobg">${t("Remove background")}</button>` : ""}
    <button data-a="shots">${t("Add screenshots")}</button>
    <button data-a="settings">${t("Account settings")}</button>`;
  document.querySelector("#profile-view .pf-topbar").appendChild(m);
  m.querySelectorAll("[data-a]").forEach((b) => b.onclick = async (e) => {
    e.stopPropagation(); closeProfileMenu();
    const a = b.dataset.a;
    if (a === "edit") { PR.editing = true; renderProfile(); }
    else if (a === "avatar" || a === "bg") { const [f] = await pickFiles(false); if (f) setProfileImage(a === "bg" ? "background" : "avatar", f); }
    else if (a === "noavatar") setProfileImage("avatar", null);
    else if (a === "nobg") setProfileImage("background", null);
    else if (a === "shots") { const fs = await pickFiles(true); if (fs.length) { PR.tab = "gallery"; await uploadShots(fs); } }
    else if (a === "settings") { $("btn-settings").onclick(); setTimeout(() => $("acct-section").scrollIntoView({ block: "start" }), 0); }
  });
}
function closeProfileMenu() { const m = $("pf-menu"); if (m) m.remove(); }
document.addEventListener("click", (e) => { if (!e.target.closest("#pf-menu")) closeProfileMenu(); });

// ---- tabs
function pfStats() {
  const s = PR.stats || {}, ach = PR.ach || {}, vals = Object.fromEntries((ach.milestones || []).map((m) => [m.id, m.value]));
  const streak = ach.streak || {};
  const IC = { "Flights": "✈", "Flight time": "⏱", "Distance": "🌍", "Landings": "🛬", "Airports": "🛫", "Countries": "🗺", "Aircraft types": "🛩",
    "Average score": "🎯", "Daily streak": "🔥", "Smooth landings": "🧈", "Days flown": "📅", "Screenshots": "📷" };
  const tile = (label, v, sub) => `<div class="pf-stat"><i>${IC[label] || ""}</i><small>${t(label)}</small><b>${v}</b>${sub ? `<span>${sub}</span>` : ""}</div>`;
  const n = (x) => Number(x || 0).toLocaleString();
  const top = (s.top_aircraft || [])[0];
  // imported flights have no tracked landing: count their airports and aircraft too
  const fl = PR.flights || [];
  const airports = Math.max(vals.airports || 0, new Set(fl.flatMap((f) => [f.origin, f.destination]).filter(Boolean)).size);
  const types = Math.max(vals.types || 0, new Set(fl.map((f) => f.aircraft).filter(Boolean)).size);
  $("pf-tab").innerHTML = `<div class="pf-stats">
    ${tile("Flights", n(s.n))}
    ${tile("Flight time", fmtHours(s.block_min), s.air_min ? `${fmtHours(s.air_min)} ${t("in the air")}` : "")}
    ${tile("Distance", `${n(Math.round(s.distance_nm || 0))} nm`)}
    ${tile("Landings", n(vals.landings))}
    ${tile("Airports", n(airports))}
    ${tile("Countries", n(vals.countries))}
    ${tile("Aircraft types", n(types), top ? `${t("Most flown")}: ${esc(top.name)}` : "")}
    ${tile("Average score", s.avg_score != null ? Math.round(s.avg_score) : "—", s.best_score != null ? `${t("Best")}: ${Math.round(s.best_score)}` : "")}
    ${tile("Daily streak", `${streak.current || 0}`, `${t("Best")}: ${streak.best || 0} ${t("days")}`)}
    ${tile("Smooth landings", n(vals.smooth_count), t("150 fpm or softer"))}
    ${tile("Days flown", n(vals.days))}
    ${tile("Screenshots", n(PR.shots.length))}
  </div>
  <div class="pf-chart" id="pf-chart"></div>
  <div class="row" style="margin-top:12px"><button class="btn" id="pf-allstats">📈 ${t("All your stats")}</button></div>`;
  $("pf-allstats").onclick = () => showView("stats");
  pfMonthChart();
}

// ---- flights flown per month, January to December of one year (‹ › to step through the years you've flown)
const pfWhen = (f) => new Date(String(f.created_at || "").replace(" ", "T") + (/[zZ+]/.test(f.created_at || "") ? "" : "Z"));
/** How many flights in each month of `year` (your local time). */
function pfPerMonth(flights, year) {
  const m = new Array(12).fill(0);
  for (const f of flights) { const d = pfWhen(f); if (!isNaN(d) && d.getFullYear() === year) m[d.getMonth()]++; }
  return m;
}
/** A smooth line through the points that never overshoots (monotone cubic), so a quiet month never dips below 0. */
function pfSmooth(p) {
  if (p.length < 2) return p.length ? `M${p[0][0]},${p[0][1]}` : "";
  const n = p.length, d = [], m = [];
  for (let i = 0; i < n - 1; i++) d.push((p[i + 1][1] - p[i][1]) / (p[i + 1][0] - p[i][0]));
  m[0] = d[0]; m[n - 1] = d[n - 2];
  for (let i = 1; i < n - 1; i++) m[i] = d[i - 1] * d[i] <= 0 ? 0 : 2 / (1 / d[i - 1] + 1 / d[i]);
  let s = `M${p[0][0]},${p[0][1]}`;
  for (let i = 0; i < n - 1; i++) {
    const h = (p[i + 1][0] - p[i][0]) / 3;
    s += `C${p[i][0] + h},${p[i][1] + m[i] * h} ${p[i + 1][0] - h},${p[i + 1][1] - m[i + 1] * h} ${p[i + 1][0]},${p[i + 1][1]}`;
  }
  return s;
}
function pfMonthChart() {
  const box = $("pf-chart"); if (!box) return;
  const fl = PR.flights || [], now = new Date(), thisYear = now.getFullYear();
  const years = fl.map((f) => pfWhen(f).getFullYear()).filter((y) => !isNaN(y));
  const first = Math.min(thisYear, ...years);
  const year = PR.year = Math.min(thisYear, Math.max(first, PR.year || thisYear));
  const counts = pfPerMonth(fl, year), total = counts.reduce((a, b) => a + b, 0);
  const shown = year === thisYear ? now.getMonth() + 1 : 12;  // months still to come aren't plotted
  const loc = typeof LANG === "string" && LANG !== "en" ? LANG : undefined;
  const mon = (i, long) => new Date(2000, i, 15).toLocaleDateString(loc, { month: long ? "long" : "short" });
  // size the drawing to the box so the text stays crisp
  const W = Math.max(280, box.clientWidth || 640), H = 220, L = 34, R = 12, T = 12, B = 26;
  const peak = Math.max(...counts.slice(0, shown), 1);
  const step = [1, 2, 5, 10, 20, 25, 50, 100, 200, 500, 1000].find((s) => peak / s <= 4) || Math.ceil(peak / 4);
  const top = Math.ceil(peak / step) * step;
  const x = (i) => L + (W - L - R) * i / 11, y = (v) => T + (H - T - B) * (1 - v / top);
  const pts = counts.slice(0, shown).map((v, i) => [x(i), y(v)]);
  const line = pfSmooth(pts);
  const area = pts.length > 1 ? `${line}L${pts[pts.length - 1][0]},${y(0)}L${pts[0][0]},${y(0)}Z` : "";
  const grid = []; for (let v = 0; v <= top; v += step) grid.push(v);
  box.innerHTML = `<div class="pf-ch-head"><div><b>${t("Flights flown")}</b>
      <span class="sub">${total.toLocaleString()} ${total === 1 ? t("flight") : t("flights")} · ${year}</span></div>
      <div class="pf-ch-yr"><button class="btn" id="pf-yr-prev" title="${t("Previous year")}" ${year > first ? "" : "disabled"}>‹</button>
        <span>${year}</span><button class="btn" id="pf-yr-next" title="${t("Next year")}" ${year < thisYear ? "" : "disabled"}>›</button></div></div>
    <div class="pf-ch-plot"><svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img"
        aria-label="${t("Flights flown")} ${year}: ${counts.map((v, i) => `${mon(i)} ${v}`).join(", ")}">
      <defs><linearGradient id="pf-ch-fill" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="var(--brand)" stop-opacity=".45"/><stop offset="1" stop-color="var(--brand)" stop-opacity=".04"/></linearGradient></defs>
      ${grid.map((v) => `<line class="pf-ch-grid" x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}"/>
        <text class="pf-ch-ax" x="${L - 8}" y="${y(v) + 4}" text-anchor="end">${v}</text>`).join("")}
      ${counts.map((_, i) => `<text class="pf-ch-ax ${i < shown ? "" : "later"}" x="${x(i)}" y="${H - 6}" text-anchor="middle">${esc(mon(i))}</text>`).join("")}
      ${area ? `<path d="${area}" fill="url(#pf-ch-fill)"/>` : ""}
      <line class="pf-ch-cross" id="pf-ch-cross" x1="0" x2="0" y1="${T}" y2="${y(0)}" style="display:none"/>
      ${line ? `<path class="pf-ch-line" d="${line}"/>` : ""}
      ${pts.map(([px, py], i) => `<circle class="pf-ch-dot" data-m="${i}" cx="${px}" cy="${py}" r="4"/>`).join("")}
      ${counts.map((_, i) => i < shown ? `<rect class="pf-ch-hit" data-m="${i}" x="${x(i) - (W - L - R) / 22}" y="0" width="${(W - L - R) / 11}" height="${H}"/>` : "").join("")}
    </svg>${total ? "" : `<div class="pf-ch-none sub">${t("No flights this year yet.")}</div>`}<div class="pf-ch-tip" id="pf-ch-tip"></div></div>`;
  $("pf-yr-prev").onclick = () => { PR.year = year - 1; pfMonthChart(); };
  $("pf-yr-next").onclick = () => { PR.year = year + 1; pfMonthChart(); };
  const tip = $("pf-ch-tip"), cross = $("pf-ch-cross");
  const hide = () => { tip.style.display = cross.style.display = "none"; box.querySelectorAll(".pf-ch-dot.on").forEach((d) => d.classList.remove("on")); };
  box.querySelectorAll(".pf-ch-hit").forEach((r) => {
    r.onmouseenter = () => {
      hide(); const i = +r.dataset.m, v = counts[i];
      cross.setAttribute("x1", x(i)); cross.setAttribute("x2", x(i)); cross.style.display = "";
      box.querySelector(`.pf-ch-dot[data-m="${i}"]`).classList.add("on");
      tip.innerHTML = `<small>${esc(mon(i, true))} ${year}</small><b>${v.toLocaleString()}</b> ${v === 1 ? t("flight") : t("flights")}`;
      tip.style.display = "block";
      tip.style.left = `${Math.min(Math.max(x(i), 60), W - 60)}px`; tip.style.top = `${Math.max(y(v) - 12, 0)}px`;
    };
    r.onmouseleave = hide;
  });
}
window.addEventListener("resize", () => {
  clearTimeout(PR.chartT);
  PR.chartT = setTimeout(() => { if ($("pf-chart") && $("pf-chart").offsetParent) pfMonthChart(); }, 150);
});
function pfBadges() {
  const ms = (PR.ach || {}).milestones || [];
  $("pf-tab").innerHTML = ms.length ? `<div class="bgrid">${ms.slice().sort((a, b) => b.level - a.level).map(milestoneCard).join("")}</div>
    <div class="row" style="margin-top:12px"><button class="btn" id="pf-allbadges">🏆 ${t("All badges")}</button></div>`
    : `<div class="empty">${t("Land or take off to earn your first badge.")}</div>`;
  if ($("pf-allbadges")) $("pf-allbadges").onclick = () => showView("badges");
}

/** "EGKK-KMCO" (either way round), an airport, aircraft, registration or flight number. */
function pfMatch(f, q) {
  q = q.trim().toUpperCase().replace(/^ROUTE:\s*/, "");
  if (!q) return true;
  const rt = q.match(/^([A-Z0-9]{3,4})\s*[-–>→ ]+\s*([A-Z0-9]{3,4})$/);
  const o = String(f.origin || "").toUpperCase(), d = String(f.destination || "").toUpperCase();
  if (rt) return (o === rt[1] && d === rt[2]) || (o === rt[2] && d === rt[1]);
  return [o, d, f.flight_no, f.aircraft, f.registration].some((x) => String(x || "").toUpperCase().includes(q));
}
function pfFlights() {
  const byFlight = {};
  for (const s of PR.shots) if (s.flight_id) (byFlight[s.flight_id] = byFlight[s.flight_id] || []).push(s);
  const list = (PR.flights || []).filter((f) => pfMatch(f, PR.q));
  if (!PR.newest) list.reverse();
  $("pf-tab").innerHTML = `<div class="pf-search"><input id="pf-q" class="wiz-input" value="${esc(PR.q)}"
      placeholder="${t("Search: a route like EGKK-KMCO, an airport, aircraft or flight number")}">
    <button class="btn" id="pf-sort" title="${PR.newest ? t("Newest first") : t("Oldest first")}">${PR.newest ? "↓" : "↑"}</button></div>
    <div class="pf-count sub">${list.length} ${list.length === 1 ? t("flight") : t("flights")}${PR.q ? ` · <a href="#" id="pf-clear">${t("Clear search")}</a>` : ""}</div>
    <div class="pf-flights">${list.slice(0, 200).map((f) => {
      const shots = byFlight[f.id] || [];
      const when = new Date(String(f.created_at || "").replace(" ", "T") + (/[zZ+]/.test(f.created_at || "") ? "" : "Z"));
      return `<div class="pf-fl" data-f="${f.id}">
        <div class="pf-fl-main"><b>${esc(f.flight_no || [f.origin, f.destination].filter(Boolean).join(" → ") || t("Flight"))}</b>
          <div class="sub"><a href="#" class="pf-route" data-route="${esc(`${f.origin || ""}-${f.destination || ""}`)}" title="${t("Show every flight on this route")}">${esc(f.origin || "?")} → ${esc(f.destination || "?")}</a>
            ${f.block_min ? ` · ${fmtHours(f.block_min)}` : ""}${f.distance_nm ? ` · ${Math.round(f.distance_nm).toLocaleString()} nm` : ""}</div>
          <div class="sub">${esc([f.aircraft, f.registration].filter(Boolean).join(" · ") || "")}</div></div>
        <div class="pf-fl-side"><span class="sub">${isNaN(when) ? "" : when.toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" })}</span>
          ${f.score != null ? `<b style="color:${scoreColor(f.score)}">${esc(f.grade || "")} ${Math.round(f.score)}</b>` : ""}
          <span class="pf-thumbs">${shots.slice(0, 3).map((s) => `<i data-shot="${s.id}" style="background-image:url(${shotUrl(s)})"></i>`).join("")}
            <button class="pf-add" data-add="${f.id}" title="${t("Add screenshots to this flight")}">📷＋</button></span></div>
      </div>`;
    }).join("") || `<div class="empty">${PR.q ? t("No flights match your search.") : t("No flights yet.")}</div>`}</div>`;
  const q = $("pf-q");
  q.oninput = () => { PR.q = q.value; const pos = q.selectionStart; pfFlights(); $("pf-q").focus(); $("pf-q").setSelectionRange(pos, pos); };
  $("pf-sort").onclick = () => { PR.newest = !PR.newest; pfFlights(); };
  if ($("pf-clear")) $("pf-clear").onclick = (e) => { e.preventDefault(); PR.q = ""; pfFlights(); };
  const box = $("pf-tab");
  box.querySelectorAll(".pf-route").forEach((a) => a.onclick = (e) => { e.preventDefault(); e.stopPropagation(); PR.q = a.dataset.route; pfFlights(); });
  box.querySelectorAll("[data-shot]").forEach((i) => i.onclick = (e) => { e.stopPropagation(); openShot(i.dataset.shot); });
  box.querySelectorAll("[data-add]").forEach((b) => b.onclick = async (e) => {
    e.stopPropagation(); const fs = await pickFiles(true); if (fs.length) uploadShots(fs, +b.dataset.add);
  });
  box.querySelectorAll("[data-f]").forEach((r) => r.onclick = () => openFlight(+r.dataset.f));
}
function flightLabel(id) {
  const f = (PR.flights || []).find((x) => x.id === id);
  return f ? `${f.flight_no ? f.flight_no + " · " : ""}${f.origin || "?"} → ${f.destination || "?"}` : "";
}
function pfGallery() {
  $("pf-tab").innerHTML = `<div class="pf-drop" id="pf-drop">
      <button class="btn primary" id="pf-up">＋ ${t("Add screenshots")}</button>
      <span class="sub">${t("or drop pictures here. They stay on this PC.")}</span><span class="sub" id="pf-upmsg"></span></div>
    <div class="pf-grid">${PR.shots.map((s) => `<button class="pf-gi" data-shot="${s.id}" style="background-image:url(${shotUrl(s)})">
        ${s.top ? `<span class="pf-star">★</span>` : ""}${likesBadge(s)}
        <span class="pf-gcap">${esc(s.caption || flightLabel(s.flight_id) || "")}</span></button>`).join("")
      || `<div class="empty" style="grid-column:1/-1">${t("No screenshots yet. Add your best shots from your flights; star them to show them at the top of your profile.")}</div>`}</div>`;
  $("pf-up").onclick = async () => { const fs = await pickFiles(true); if (fs.length) uploadShots(fs); };
  const drop = $("pf-drop");
  drop.ondragover = (e) => { e.preventDefault(); drop.classList.add("over"); };
  drop.ondragleave = () => drop.classList.remove("over");
  drop.ondrop = (e) => { e.preventDefault(); drop.classList.remove("over");
    const fs = [...e.dataTransfer.files].filter((f) => /^image\/(jpeg|png|webp)$/.test(f.type)); if (fs.length) uploadShots(fs); };
  $("pf-tab").querySelectorAll(".pf-gi").forEach((b) => b.onclick = () => openShot(b.dataset.shot));
}

// ---- one screenshot, full size: caption, flight, top screenshot, background, delete
function openShot(id) {
  const i = PR.shots.findIndex((s) => s.id === id);
  const s = PR.shots[i]; if (!s) return;
  const sheet = $("pf-shot-sheet");
  const flights = PR.flights || [];
  sheet.innerHTML = `<div class="pf-big" style="background-image:url(${shotUrl(s)})">
      <button class="pf-nav l" id="pf-prev" ${i > 0 ? "" : "disabled"}>‹</button><button class="pf-nav r" id="pf-next" ${i < PR.shots.length - 1 ? "" : "disabled"}>›</button>
      <button class="pf-x" id="pf-x" title="${t("Close")}">✕</button></div>
    <div class="pf-edit">
      <input id="ps-cap" class="wiz-input" maxlength="200" placeholder="${t("Add a caption")}" value="${esc(s.caption || "")}">
      <select id="ps-fl" class="wiz-input"><option value="">${t("Not linked to a flight")}</option>
        ${flights.map((f) => `<option value="${f.id}" ${f.id === s.flight_id ? "selected" : ""}>${esc(flightLabel(f.id))} · ${esc(String(f.created_at || "").slice(0, 10))}</option>`).join("")}</select>
      <div class="row" style="margin:0;gap:6px;flex-wrap:wrap">
        <button class="btn" id="ps-top">${s.top ? "★ " + t("Top screenshot") : "☆ " + t("Make it a top screenshot")}</button>
        <button class="btn" id="ps-bg">🖼 ${t("Use as background")}</button>
        ${s.flight_id ? `<button class="btn" id="ps-open">📒 ${t("Open the flight")}</button>` : ""}
        <span style="flex:1"></span><button class="btn" id="ps-del" style="color:var(--bad)">${t("Delete")}</button></div>
      <div class="sub">${t("Added")} ${new Date(s.created).toLocaleString()}${s.pos && s.pos.lat != null ? ` · 📍 ${esc([s.pos.callsign,
        s.pos.dep || s.pos.arr ? `${s.pos.dep || "?"} → ${s.pos.arr || "?"}` : "", `${(+s.pos.lat).toFixed(3)}, ${(+s.pos.lon).toFixed(3)}`].filter(Boolean).join(" · "))}` : ""}
        ${s.map_id ? ` · ${t("On the map")} · <b style="color:#ec4899">♥</b> ${s.likes || 0}` : ""}</div></div>`;
  $("pf-shot-modal").classList.add("show");
  const save = async (ch) => { const r = await post(`/api/gallery/${s.id}`, ch); if (r.shot) Object.assign(s, r.shot); };
  $("ps-cap").onchange = () => save({ caption: $("ps-cap").value });
  $("ps-fl").onchange = () => save({ flight_id: $("ps-fl").value ? +$("ps-fl").value : null });
  $("ps-top").onclick = async () => { await save({ top: !s.top }); openShot(s.id); };
  $("ps-bg").onclick = async () => { await post("/api/profile/background", { shot: s.id }); closeShot(); };
  if ($("ps-open")) $("ps-open").onclick = () => { $("pf-shot-modal").classList.remove("show"); openFlight(s.flight_id); };
  $("ps-del").onclick = async () => {
    if (!confirm(s.map_id ? t("Delete this screenshot? It comes off the map too.") : t("Delete this screenshot?"))) return;
    await post(`/api/gallery/${s.id}`, null, "DELETE"); closeShot();
  };
  $("pf-prev").onclick = () => openShot(PR.shots[i - 1].id);
  $("pf-next").onclick = () => openShot(PR.shots[i + 1].id);
  $("pf-x").onclick = closeShot;
}
async function closeShot() {
  $("pf-shot-modal").classList.remove("show");
  if (document.body.classList.contains("view-profile")) { await loadGallery(); renderProfile(); }
}
$("pf-shot-modal").onclick = (e) => { if (e.target.id === "pf-shot-modal") closeShot(); };
document.addEventListener("keydown", (e) => {
  if (!$("pf-shot-modal").classList.contains("show") || e.target.matches("input, textarea, select")) return;
  if (e.key === "Escape") closeShot();
  if (e.key === "ArrowLeft" && !$("pf-prev").disabled) $("pf-prev").click();
  if (e.key === "ArrowRight" && !$("pf-next").disabled) $("pf-next").click();
});
// ---- your profile for friends: bio, a few figures and your pictures, made smaller and sent to the Flare service
// (only friends who've added you back can see it). Runs at start-up and after any change; only changed pictures
// are uploaded again. Turned off (Friends → Share my profile), what was shared is removed.
const SHARE_SIZE = { avatar: [256, true], background: [1600, false], shot: [1280, false] };
async function shareImage(url, max, square) {
  const img = await createImageBitmap(await (await fetch(url)).blob());
  for (const [k, q] of [[1, 0.82], [0.8, 0.72], [0.6, 0.65]]) {
    let sx = 0, sy = 0, sw = img.width, sh = img.height;
    if (square) { const m = Math.min(sw, sh); sx = (sw - m) / 2; sy = (sh - m) / 2; sw = sh = m; }
    const f = Math.min(1, (max * k) / Math.max(sw, sh));
    const c = document.createElement("canvas");
    c.width = Math.round(sw * f); c.height = Math.round(sh * f);
    c.getContext("2d").drawImage(img, sx, sy, sw, sh, 0, 0, c.width, c.height);
    const data = c.toDataURL("image/jpeg", q).split(",")[1];
    if (data.length < 680 * 1024) return data;
  }
  return null;
}
let shareTimer = null, shareBusy = false;
function queueProfileShare(ms = 2000) { clearTimeout(shareTimer); shareTimer = setTimeout(shareProfile, ms); }
async function shareProfile() {
  if (shareBusy || !appInfo) return;
  const st = appInfo.settings || {};
  const hasFriends = String(st.friends || "").split(/[^0-9]+/).some((x) => x.length === 8);
  const on = st.share_profile !== false;
  if (!hasFriends && on) return;                     // nobody to show it to yet
  shareBusy = true;
  try {
    let body = { clear: true };
    if (on) {
      const [ach, flights] = await Promise.all([fetch("/api/achievements").then((r) => r.json()).catch(() => ({})),
        fetch("/api/flights").then((r) => r.json()).catch(() => [])]);
      const route = (id) => { const f = (flights || []).find((x) => x.id === id);
        return f ? [f.flight_no, `${f.origin || "?"} → ${f.destination || "?"}`].filter(Boolean).join(" · ") : ""; };
      const top = topShots();
      const images = [];
      if (PR.avatar) images.push({ slot: "avatar", ver: PR.avatar, url: `/api/profile/avatar?v=${PR.avatar}`, size: SHARE_SIZE.avatar });
      if (PR.bg) images.push({ slot: "background", ver: PR.bg, url: `/api/profile/background?v=${PR.bg}`, size: SHARE_SIZE.background });
      top.forEach((x, i) => images.push({ slot: `shot${i + 1}`, ver: x.id, caption: x.caption || route(x.flight_id), url: shotUrl(x), size: SHARE_SIZE.shot }));
      const sk = ach.streak || {};
      const meta = { streak: sk.current || 0, best: sk.best || 0, last_day: sk.last_day || null,
        likes: PR.shots.reduce((n, x) => n + (x.likes || 0), 0),
        badges: (ach.milestones || []).filter((m) => m.level).sort((a, b) => b.level - a.level).slice(0, 6)
          .map((m) => ({ id: m.id, icon: m.icon, name: m.name, level: m.level, max: m.max_level, tier: m.tier })) };
      body = { bio: (st.bio || "").trim(), meta, images: images.map(({ slot, ver, caption }) => ({ slot, ver, caption: caption || "" })) };
      body._urls = images;
    }
    // sent again at least once a day, so a lost copy on the service comes back and the streak stays current
    const sig = JSON.stringify([new Date().toDateString(), body.clear, body.bio, body.meta, body.images]);
    if (lsGet("flare.pfshare") === sig) return;
    const urls = body._urls || []; delete body._urls;
    const r = await post("/api/profile/share", body);
    if (r.error) return;
    for (const slot of r.missing || []) {
      const i = urls.find((x) => x.slot === slot); if (!i) continue;
      const data = await shareImage(i.url, i.size[0], i.size[1]).catch(() => null);
      if (!data) continue;
      const u = await post("/api/profile/share/image", { slot, ver: i.ver, caption: i.caption || "", data });
      if (u.error) return;                            // try again next time
    }
    lsSet("flare.pfshare", sig);
  } catch (e) { /* the service is unreachable: try again next time */ }
  finally { shareBusy = false; }
}
loadGallery().then(() => queueProfileShare(8000));
