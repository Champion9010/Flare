// Flare — Friends page: your friends, who added you, and a friend's flights with their full reports.
// Classic script: shares globals with the other files in js/ (load after efb.js, before start.js).
const FR = { list: null, fid: null, name: "", color: null, offset: 0, data: null, open: null, q: "" };
const FR_PAGE = 50;

function frLocale() { return typeof LANG === "string" && LANG !== "en" ? LANG : undefined; }
function frDate(ms, iso) {
  if (iso) return String(iso).replace("T", " ").slice(0, 16);
  return ms ? new Date(ms).toISOString().replace("T", " ").slice(0, 16) : "";
}
function frWhen(ms) {                                           // "2 days ago", in your language
  if (!ms) return "";
  const s = Math.min(0, (ms - Date.now()) / 1000), units = [["year", 31536000], ["month", 2592000], ["week", 604800], ["day", 86400], ["hour", 3600], ["minute", 60]];
  try {
    const rtf = new Intl.RelativeTimeFormat(frLocale(), { numeric: "auto" });
    for (const [u, n] of units) if (Math.abs(s) >= n) return rtf.format(Math.round(s / n), u);
    return rtf.format(0, "minute");
  } catch (e) { return frDate(ms); }
}
function frDay(ms, iso) {                                       // {d: "4", m: "Dec"} for the date chip
  const dt = iso ? new Date(String(iso)) : new Date(ms || 0);
  if (isNaN(dt)) return { d: "—", m: "" };
  try { return { d: dt.getDate(), m: dt.toLocaleDateString(frLocale(), { month: "short" }), y: dt.getFullYear() }; }
  catch (e) { return { d: dt.getDate(), m: dt.getMonth() + 1, y: dt.getFullYear() }; }
}
function frName(f) { return f.name || `${t("Flare pilot")} ${f.fid}`; }
function frHue(fid) { return Math.round(((Number(fid) || 7) * 137.508) % 360); }
function frPremTag(f) { return f.premium ? `<span class="fr-tag prem-tag">${premiumBadge(13)} ${t("Premium")}</span>` : ""; }
function frAvatar(f, size = "", live = false) {
  const name = frName(f);
  const ini = String(name).replace(/[^\p{L}\p{N} ]/gu, "").split(" ").filter(Boolean).map((w) => w[0]).join("").slice(0, 2).toUpperCase() || "✈";
  const bg = f.color ? esc(f.color) : `linear-gradient(135deg, hsl(${frHue(f.fid)} 55% 52%), hsl(${(frHue(f.fid) + 40) % 360} 50% 36%))`;
  return `<div class="fr-av ${size}${f.premium ? " prem-on" : ""}" style="background:${bg}">${esc(ini)}${live ? `<i class="fr-live" title="${t("flying now")}"></i>` : ""}</div>`;
}
function frSkeleton(n, cls) { return Array.from({ length: n }, () => `<div class="${cls} fr-skel"></div>`).join(""); }

async function renderFriends() {
  document.body.classList.remove("friend-report");
  if (FR.fid) return renderFriendFlights();
  $("fr-detail").style.display = "none"; $("fr-main").style.display = "";
  $("fr-myid").textContent = appInfo && appInfo.flare_id ? appInfo.flare_id : "—";
  if (!FR.list) $("fr-list").innerHTML = frSkeleton(3, "fr-card");
  let d;
  try { d = await (await fetch("/api/friends?seen=1")).json(); } catch (e) { d = { error: "Flare service unreachable", friends: [], requests: [] }; }
  FR.list = d;
  $("fr-share").checked = d.share !== false;
  $("fr-profile").checked = ((appInfo && appInfo.settings) || {}).share_profile !== false;
  $("fr-notes").checked = !!d.share_notes; $("fr-notes").disabled = d.share === false;
  $("fr-notes").closest(".fr-switch").classList.toggle("off", d.share === false);
  $("fr-error").textContent = d.error ? t(d.error) : "";
  $("fr-error").style.display = d.error ? "" : "none";
  const reqs = d.requests || [];
  $("fr-requests").innerHTML = reqs.length ? `<div class="fr-sechead"><h3>${t("Added you")} <span class="fr-count">${reqs.length}</span></h3></div>
    <div class="fr-reqs">` + reqs.map((r) => `<div class="fr-req">${frAvatar(r, "sm")}
      <div class="fr-who"><b>${esc(frName(r))}</b><small>${t("add them back to see each other's flights")}</small></div>
      <button class="btn primary" data-fr-add="${r.fid}">＋ ${t("Add back")}</button>
      <button class="fr-ignore" data-fr-ignore="${r.fid}" title="${t("Ignore")}">${t("Ignore")}</button></div>`).join("") + `</div>` : "";
  drawFriendCards();
  setFriendBadge(0);
  document.querySelectorAll("[data-fr-ignore]").forEach((b) => b.onclick = async () => {
    await post("/api/friends/ignore", { fid: +b.dataset.frIgnore }); renderFriends();
  });
  document.querySelectorAll("[data-fr-add]").forEach((b) => b.onclick = async () => { await setFriend(b.dataset.frAdd, true); renderFriends(); });
}

function drawFriendCards() {
  const d = FR.list || {}, all = d.friends || [], q = FR.q.trim().toLowerCase();
  const online = typeof MAP !== "undefined" && MAP.friendsOnline;
  const fl = q ? all.filter((f) => frName(f).toLowerCase().includes(q) || String(f.fid).includes(q)) : all;
  $("fr-count").textContent = all.length || "";
  $("fr-q").style.display = all.length > 6 ? "" : "none";
  if (!all.length) {
    $("fr-list").innerHTML = `<div class="fr-empty"><div class="fr-empty-ic">👥</div><b>${t("No friends yet")}</b>
      <span>${t("No friends yet. Add a friend's Flare ID above — once they add yours too, you can see each other's flights.")}</span></div>`;
    return;
  }
  // friends you can open first, then by most recent flight
  const rank = (f) => (f.mutual && f.shares ? 2 : f.mutual ? 1 : 0);
  fl.sort((a, b) => rank(b) - rank(a) || (b.last || 0) - (a.last || 0));
  $("fr-list").innerHTML = fl.length ? fl.map((f) => {
    const where = online && online.get(String(f.fid));
    const open = f.mutual && f.shares;
    let badge, body;
    if (f.mutual === null) { badge = `<span class="fr-tag">${t("Offline")}</span>`; body = t("Can't check right now"); }
    else if (!f.mutual) { badge = `<span class="fr-tag pending">⏳ ${t("Pending")}</span>`; body = t("Waiting for them to add you back"); }
    else if (!f.shares) { badge = `<span class="fr-tag">🔒 ${t("Private")}</span>`; body = t("Doesn't share their flights"); }
    else {
      badge = `<span class="fr-tag ok">✓ ${t("Friends")}</span>`;
      body = `<div class="fr-mini"><div><b>${f.flights}</b><small>${t(f.flights === 1 ? "flight" : "flights")}</small></div>
        <div><b>${f.last ? esc(frWhen(f.last)) : "—"}</b><small>${t("last flight")}</small></div></div>`;
    }
    return `<div class="fr-card${open ? " open" : ""}" data-fr="${f.fid}" data-fr-name="${esc(f.name || "")}" style="--h:${frHue(f.fid)}">
      <button class="fr-x" data-fr-del="${f.fid}" title="${t("Remove friend")}">✕</button>
      <div class="fr-cardtop">${frAvatar(f, "", !!where)}<div class="fr-who"><div class="fr-nm"><b>${esc(frName(f))}</b>${f.premium ? premiumBadge(16) : ""}</div><small>${t("Flare ID")} ${f.fid}</small></div></div>
      ${where ? `<div class="fr-flying"><span>✈ ${t("flying now")} · <b>${esc(where[0].callsign || "")}</b></span>
        <button class="fr-mapbtn" data-fr-map="${f.fid}">📍 ${t("Show on map")}</button></div>` : ""}
      <div class="fr-cardmid">${badge}${frPremTag(f)}</div>
      <div class="fr-cardbody">${body}</div>
      ${open ? `<div class="fr-cta">${t("View flights")} <span>→</span></div>` : ""}
    </div>`;
  }).join("") : `<div class="fr-empty"><span>${t("No friends match your search.")}</span></div>`;
  $("fr-list").querySelectorAll("[data-fr-map]").forEach((b) => b.onclick = (e) => { e.stopPropagation(); showFriendOnMap(b.dataset.frMap); });
  $("fr-list").querySelectorAll(".fr-card.open").forEach((el) => el.onclick = (e) => {
    if (e.target.closest("[data-fr-del], [data-fr-map]")) return;
    openFriend(+el.dataset.fr, el.dataset.frName);
  });
  $("fr-list").querySelectorAll("[data-fr-del]").forEach((b) => b.onclick = async (e) => {
    e.stopPropagation();
    if (!confirm(t("Remove this friend?"))) return;
    await setFriend(b.dataset.frDel, false); renderFriends();
  });
}

function openFriend(fid, name) {
  FR.fid = fid; FR.name = name || ""; FR.offset = 0; FR.data = null;
  const f = ((FR.list || {}).friends || []).find((x) => x.fid === fid);
  FR.color = f ? f.color || null : null;
  FR.premium = !!(f && f.premium);
  showView("friends");
}

function frBanner() {
  const h = frHue(FR.fid), p = FR.profile && FR.profile.fid === FR.fid ? FR.profile : null;
  const img = (slot) => p && (p.images || []).find((i) => i.slot === slot);
  const url = (i) => `/api/friends/profile/img?fid=${FR.fid}&slot=${i.slot}&v=${i.ver}`;
  const bg = img("background"), av = img("avatar");
  // no background picture: their colour, deepened towards the bottom so the name card and the page below sit well on it
  $("fr-banner").style.background = bg ? `url(${url(bg)}) center / cover`
    : FR.color ? `radial-gradient(120% 140% at 100% 0%, color-mix(in srgb, ${FR.color} 70%, transparent), transparent 60%), linear-gradient(150deg, color-mix(in srgb, ${FR.color} 55%, #111), #121214 80%)`
      : `radial-gradient(120% 140% at 100% 0%, hsl(${h} 60% 45% / .75), transparent 60%), linear-gradient(150deg, hsl(${(h + 50) % 360} 45% 24%), #121214 80%)`;
  $("fr-banner").classList.toggle("has-bg", !!bg);
  $("fr-bav").innerHTML = av ? `<span class="pf-av" style="background-image:url(${url(av)})"></span>`
    : `<span class="pf-av" style="background:${FR.color ? esc(FR.color) : `linear-gradient(135deg, hsl(${h} 55% 52%), hsl(${(h + 40) % 360} 50% 36%))`}">${esc(frInitials(FR.name || ""))}</span>`;
  $("fr-title").textContent = FR.name || `${t("Flare pilot")} ${FR.fid}`;
  if (FR.premium) $("fr-title").insertAdjacentHTML("beforeend", ` ${premiumBadge(24)}`);
  frBannerChips();
}
function frInitials(name) {
  return String(name).replace(/[^\p{L}\p{N} ]/gu, "").split(" ").filter(Boolean).map((w) => w[0]).join("").slice(0, 2).toUpperCase() || "✈";
}
/** Under the name: their streak, Flare ID, when they last flew and their best badges; then their bio. */
function frBannerChips() {
  const p = FR.profile && FR.profile.fid === FR.fid && FR.profile.shared ? FR.profile : null, m = (p && p.meta) || {};
  const streak = frStreakAlive(m), items = (FR.data && FR.data.fid === FR.fid && FR.data.items) || [];
  $("fr-bsub").innerHTML = (streak ? `<span class="pf-chip hot" title="${t("Daily streak")}">🔥 ${streak} ${t("days in a row")}</span>` : "")
    + `<span class="pf-chip">${t("Flare ID")} ${FR.fid}</span>`
    + (items.length && !FR.offset ? `<span class="pf-chip">${t("last flight")} ${esc(frWhen(items[0].ended))}</span>` : "")
    + (m.badges || []).map((b) => `<span class="pf-chip tier" style="--tier:${TIER[b.tier] || "#888"}" title="${esc(t(b.name))} · ${t("Level")} ${b.level}/${b.max}">${esc(b.icon)} ${esc(t(b.name))} <b>${b.level}</b></span>`).join("");
  $("fr-bbio").textContent = (p && p.bio) || "";
  $("fr-bbio").style.display = p && p.bio ? "" : "none";
}
/** A friend's profile: their bio, streak, best badges and top screenshots (if they share it). */
function frStreakAlive(m) {
  if (!m || !m.streak || !m.last_day) return 0;
  const last = new Date(m.last_day + "T00:00:00Z"), now = new Date(), today = Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate());
  return today - last.getTime() <= 86400000 ? m.streak : 0;           // landed today or yesterday
}
async function renderFriendProfile() {
  const fid = FR.fid, box = $("fr-prof");
  box.innerHTML = "";
  let p;
  try { p = await (await fetch(`/api/friends/profile?fid=${fid}`)).json(); } catch (e) { return; }
  if (FR.fid !== fid || !p || p.error || !p.shared) return;
  FR.profile = p;
  frBanner();
  const shots = (p.images || []).filter((i) => i.slot.startsWith("shot"));
  const url = (i) => `/api/friends/profile/img?fid=${fid}&slot=${i.slot}&v=${i.ver}`;
  box.innerHTML = shots.length ? `<div class="pf-sec"><h3>${t("Top screenshots")}</h3></div>
    ${pfMosaic(shots.map((i, n) => ({ url: url(i), caption: i.caption, likes: i.likes, key: n })), "n")}` : "";
  box.querySelectorAll("[data-n]").forEach((b) => b.onclick = () => frShot(shots, +b.dataset.n, url));
}
function frShot(shots, n, url) {
  const i = shots[n];
  $("pf-shot-sheet").innerHTML = `<div class="pf-big" style="background-image:url(${url(i)})">
      <button class="pf-nav l" id="pf-prev" ${n > 0 ? "" : "disabled"}>‹</button><button class="pf-nav r" id="pf-next" ${n < shots.length - 1 ? "" : "disabled"}>›</button>
      <button class="pf-x" id="pf-x" title="${t("Close")}">✕</button></div>
    ${i.caption ? `<div class="pf-edit"><b>${esc(i.caption)}</b></div>` : ""}`;
  $("pf-shot-modal").classList.add("show");
  $("pf-prev").onclick = () => frShot(shots, n - 1, url);
  $("pf-next").onclick = () => frShot(shots, n + 1, url);
  $("pf-x").onclick = () => $("pf-shot-modal").classList.remove("show");
}

async function renderFriendFlights() {
  $("fr-main").style.display = "none"; $("fr-detail").style.display = "";
  if (!FR.profile || FR.profile.fid !== FR.fid) { FR.profile = null; renderFriendProfile(); }
  frBanner();
  const live = typeof MAP !== "undefined" && MAP.friendsOnline && MAP.friendsOnline.get(String(FR.fid));
  $("fr-bmap").style.display = live ? "" : "none";
  $("fr-bmap").onclick = () => showFriendOnMap(FR.fid);
  $("fr-totals").innerHTML = `<div class="pf-kpis">${frSkeleton(5, "pf-kpi")}</div>`;
  $("fr-flights").innerHTML = frSkeleton(4, "fr-flight");
  let d;
  try { d = await (await fetch(`/api/friends/flights?fid=${FR.fid}&offset=${FR.offset}`)).json(); } catch (e) { d = { error: "Flare service unreachable" }; }
  if (!FR.fid) return;                                          // went back while loading
  FR.data = { ...d, fid: FR.fid };
  if (d.name) FR.name = d.name;
  if (d.color) FR.color = d.color;
  if (d.premium !== undefined) FR.premium = !!d.premium;
  frBanner();
  if (d.error) {
    $("fr-totals").innerHTML = "";
    $("fr-flights").innerHTML = `<div class="fr-empty"><div class="fr-empty-ic">🔒</div><span>${esc(t(d.error))}</span></div>`;
    $("fr-pager").style.display = "none"; return;
  }
  const tt = d.totals || {}, items = d.items || [];
  const smooth = tt.smooth_fpm !== null && tt.smooth_fpm !== undefined;
  $("fr-totals").innerHTML = pfKpis([["✈", (tt.flights ?? 0).toLocaleString(), "Flights"], ["⏱", hm(tt.minutes || 0), "Block time"],
    ["🌍", `${Math.round(tt.distance_nm || 0).toLocaleString()} nm`, "Distance"],
    ["🎯", tt.score ?? "—", "Avg landing", tt.score !== null && tt.score !== undefined ? scoreColor(tt.score) : ""],
    ["🧈", smooth ? `-${tt.smooth_fpm} fpm` : "—", "Smoothest", smooth ? vsColor(-tt.smooth_fpm) : ""]]);
  const has = (v) => v !== null && v !== undefined;
  $("fr-flights").innerHTML = items.length ? items.map((f) => {
    const day = frDay(f.ended, f.created_at);
    return `<div class="fr-flight" data-uid="${esc(f.uid)}">
      <div class="fr-date"><b>${esc(day.d)}</b><small>${esc(day.m)}</small></div>
      <div class="fr-route">
        <div class="fr-ap"><b>${esc(f.origin || "—")}</b><small>${esc(f.origin_rwy || "")}</small></div>
        <div class="fr-line"><span>${hm(f.block_min)}</span><i></i><em>✈</em><i></i><span>${f.distance_nm ? Math.round(f.distance_nm) + " nm" : ""}</span></div>
        <div class="fr-ap"><b>${esc(f.destination || "—")}</b><small>${esc(f.destination_rwy || "")}</small></div>
      </div>
      <div class="fr-meta">${f.flight_no ? `<span class="fr-chip strong">${esc(f.flight_no)}</span>` : ""}${f.aircraft ? `<span class="fr-chip">${esc(f.aircraft)}</span>` : ""}
        ${f.remarks ? `<div class="fr-remark" title="${esc(f.remarks)}">💬 ${esc(f.remarks)}</div>` : ""}</div>
      <div class="fr-rate" style="--c:${has(f.fpm) ? vsColor(f.fpm) : "var(--muted)"}"><b>${has(f.fpm) ? Math.round(f.fpm) : "—"}</b><small>fpm</small></div>
      <div class="fr-grade" style="--c:${has(f.score) ? scoreColor(f.score) : "var(--muted)"}"><b>${esc(f.grade || "—")}</b><small>${has(f.score) ? f.score : ""}</small></div>
      <span class="fr-chev">›</span></div>`;
  }).join("") : `<div class="fr-empty"><div class="fr-empty-ic">🛫</div><span>${t("No flights shared yet.")}</span></div>`;
  $("fr-flights").querySelectorAll(".fr-flight[data-uid]").forEach((el) => el.onclick = () => openFriendFlight(FR.fid, el.dataset.uid));
  $("fr-pager").style.display = d.total > FR_PAGE ? "" : "none";
  $("fr-prev").disabled = FR.offset === 0; $("fr-next").disabled = FR.offset + items.length >= d.total;
  $("fr-page").textContent = items.length ? `${FR.offset + 1}–${FR.offset + items.length} / ${d.total}` : "";
}

// ------------------------------------------------------------------ a friend's flight, departure and landing reports
function friendRail() {
  document.body.classList.add("friend-report");
  document.querySelectorAll(".rail .rb[data-view]").forEach((b) => b.classList.toggle("on", b.dataset.view === "friends"));
}
function friendTitle(what, r) {
  $("r-title").textContent = `${FR.name || t("Friend")} · ${t(what)} · ${String(r.created_at || "").replace("T", " ")}`;
  $("btn-share").style.display = "none";
}
async function openFriendFlight(fid, uid) {
  const d = await (await fetch(`/api/friends/flight?fid=${fid}&uid=${encodeURIComponent(uid)}`)).json();
  if (d.error) { alert(t(d.error)); return; }
  FR.open = d;
  showFriendPart("flight");
}
function showFriendPart(part) {
  const d = FR.open; if (!d) return;
  selectedId = null; selectedFlight = null; selectedDep = null;
  let r;
  if (part === "flight") {
    r = { ...d.flight, type: "flight", id: null, _friend: true,
      departure_id: d.flight.departure_id && d.departure ? d.flight.departure_id : null,
      landing_id: d.flight.landing_id && d.landing ? d.flight.landing_id : null };
    reportBack = { label: t("Flights"), fn: () => showView("friends") };
  } else {
    r = { ...d[part], type: part === "departure" ? "departure" : d[part].type, id: null, _friend: true };
    reportBack = { label: t("Flight"), fn: () => showFriendPart("flight") };
  }
  showView("report"); friendRail();
  renderReport(r);
  friendTitle(part === "flight" ? "Flight" : part === "departure" ? "Departure" : "Landing", r);
  requestAnimationFrame(drawCharts);
}

$("btn-friends").onclick = () => { FR.fid = null; showView("friends"); };
$("fr-back").onclick = () => { FR.fid = null; FR.open = null; renderFriends(); };
$("fr-prev").onclick = () => { FR.offset = Math.max(0, FR.offset - FR_PAGE); renderFriendFlights(); };
$("fr-next").onclick = () => { FR.offset += FR_PAGE; renderFriendFlights(); };
$("fr-q").oninput = () => { FR.q = $("fr-q").value; drawFriendCards(); };
$("fr-share").onchange = async () => {
  const on = $("fr-share").checked;
  if (!on && !confirm(t("Stop sharing your flights with friends? What you've shared so far is removed."))) { $("fr-share").checked = true; return; }
  await post("/api/friends/share", { share: on });
  renderFriends();
};
$("fr-profile").onchange = async () => {
  const on = $("fr-profile").checked;
  if (!on && !confirm(t("Stop showing your profile to friends? Your pictures and bio are removed from the Flare service."))) { $("fr-profile").checked = true; return; }
  renderApp(await post("/api/settings", { share_profile: on }));
  if (typeof queueProfileShare === "function") queueProfileShare(0);
};
$("fr-notes").onchange = async () => {
  await post("/api/friends/share", { share: $("fr-share").checked, notes: $("fr-notes").checked });
  renderFriends();
};
$("fr-add-btn").onclick = async () => {
  const v = $("fr-add").value.replace(/[^0-9]/g, ""), msg = $("fr-add-msg");
  msg.classList.add("warn");
  if (v.length !== 8) { msg.textContent = t("A Flare ID has 8 digits."); return; }
  if (appInfo && String(appInfo.flare_id) === v) { msg.textContent = t("That's your own Flare ID."); return; }
  $("fr-add").value = ""; msg.textContent = "";
  await setFriend(v, true); renderFriends();
};
$("fr-add").onkeydown = (e) => { if (e.key === "Enter") $("fr-add-btn").click(); };
$("fr-copy").onclick = () => {
  if (!(appInfo && appInfo.flare_id)) return;
  navigator.clipboard.writeText(String(appInfo.flare_id));
  $("fr-copied").textContent = t("Copied!");
  setTimeout(() => $("fr-copied").textContent = t("Give this to friends so they can add you."), 1800);
};

// ------------------------------------------------------------------ notifications: someone added you, or added you back
function setFriendBadge(n) {
  const b = $("fr-badge"); n = Number(n) || 0;
  b.textContent = n > 9 ? "9+" : n ? String(n) : "";
  b.title = n ? `${n} ${t(n === 1 ? "new friend request" : "new friend requests")}` : "";
}
function friendsOpen() { return document.body.classList.contains("view-friends") && !FR.fid; }
function friendToast(kind, f) {
  const el = document.createElement("div"), name = frName(f);
  el.className = "fr-toast";
  const req = kind === "friend_request";
  el.innerHTML = `${frAvatar(f, "sm")}<div class="fr-tbody"><small>${req ? "👥 " + t("New friend request") : "🤝 " + t("New friend")}</small>
    <b>${esc(name)}</b><div class="sub">${req ? t("added you as a friend. Add them back to see each other's flights.")
      : t("added you back. You can now see each other's flights.")}</div>
    <div class="fr-tact">${req ? `<button class="btn primary" data-a="add">＋ ${t("Add back")}</button>` : ""}
      <button class="btn" data-a="view">${req ? t("View") : t("View flights")}</button></div></div>
    <button class="fr-tx" data-a="close" title="${t("Close")}">✕</button>`;
  el.querySelectorAll("[data-a]").forEach((b) => b.onclick = async (e) => {
    e.stopPropagation();
    const a = b.dataset.a;
    el.classList.add("out"); setTimeout(() => el.remove(), 250);
    if (a === "add") { await setFriend(f.fid, true); if (friendsOpen()) renderFriends(); }
    else if (a === "view") { if (req) { FR.fid = null; showView("friends"); } else openFriend(f.fid, f.name || ""); }
  });
  $("btoast").appendChild(el);
  setTimeout(() => { el.classList.add("out"); setTimeout(() => el.remove(), 250); }, 30000);
}
function friendEvents(es) {
  const on = (kind) => es.addEventListener(kind, (e) => {
    const f = JSON.parse(e.data);
    friendToast(kind, f);
    if (friendsOpen()) renderFriends(); else setFriendBadge(f.unseen);
  });
  on("friend_request"); on("friend_accepted");
  es.addEventListener("friends", (e) => setFriendBadge(friendsOpen() ? 0 : JSON.parse(e.data).unseen));
}
fetch("/api/friends/pending").then((r) => r.json()).then((d) => setFriendBadge(d.unseen)).catch(() => {});

// ------------------------------------------------------------------ the map: Friends flying (jump to a friend and follow them)
function frIds(p) { return [pilotId(p), p.twin && p.twin.id].filter(Boolean).map(String); }
function mfFind(id) { return [...(MAP.friendTraffic || []), ...(MAP.teamTraffic || [])].find((p) => frIds(p).includes(String(id))); }
function frLabelOf(p) {
  const id = frIds(p).find((x) => x.length === 8);              // a Flare ID: the name they chose, if we know it
  const f = id && ((FR.list || {}).friends || []).find((x) => String(x.fid) === id);
  return (f && f.name) || p.name || p.callsign || id || "";
}
function updateMapFriends() {
  const box = $("map-friends"); if (!box) return;
  if (!FR.list && !FR.loadingList) {                          // friends' names (and whether you can see their flights)
    FR.loadingList = true;
    fetch("/api/friends").then((r) => r.json()).then((d) => { if (!FR.list) FR.list = d; }).catch(() => {});
  }
  const fl = MAP.friendTraffic || [];
  box.style.display = friendSet().size ? "" : "none";
  $("mf-n").textContent = fl.length;
  box.classList.toggle("live", fl.length > 0);
  $("mf-label").textContent = fl.length ? t(fl.length === 1 ? "Friend flying" : "Friends flying") : t("No friends flying");
  const drawn = new Set(fl.flatMap(frIds));
  const notDrawn = [...((MAP.friendsOnline && MAP.friendsOnline.keys()) || [])].filter((id) => !drawn.has(id)).length;
  $("mf-list").innerHTML = (fl.length ? fl.map((p) => {
    const key = frIds(p)[0], on = MAP.followFriend && frIds(p).includes(MAP.followFriend);
    return `<button class="mf-item${on ? " on" : ""}" data-mf="${esc(key)}">
      <span class="mf-dot"></span>
      <span class="mf-main"><b>${esc(frLabelOf(p))}</b><small>${esc(p.callsign || "")}${p.type ? " · " + esc(p.type) : ""}${p.dep || p.arr ? ` · ${esc(p.dep || "?")} → ${esc(p.arr || "?")}` : ""}</small></span>
      <span class="mf-alt"><b>${p.on_ground ? t("On ground") : Math.round(p.alt || 0).toLocaleString() + " ft"}</b><small>${Math.round(p.gs || 0)} kt</small></span>
      <span class="mf-go">${on ? "📍" : "→"}</span></button>`;
  }).join("") : `<div class="mf-empty">${t("None of your friends are flying right now.")}</div>`)
    + (notDrawn ? `<div class="mf-empty">${notDrawn} ${t(notDrawn === 1 ? "more friend is online on a network layer that's turned off." : "more friends are online on network layers that are turned off.")}</div>` : "");
  $("mf-list").querySelectorAll("[data-mf]").forEach((b) => b.onclick = () => { goToFriend(b.dataset.mf); $("map-friends").classList.remove("open"); });
  // following someone: keep them in view as they move, and their card up to date
  if (MAP.pendingFriend) {
    const id = MAP.pendingFriend;
    if (mfFind(id)) { MAP.pendingFriend = null; goToFriend(id); }
    else if (Date.now() - (MAP.pendingAt || 0) > 40000) MAP.pendingFriend = null;      // they've landed or gone offline
  } else if (MAP.followFriend) {
    const p = mfFind(MAP.followFriend);
    if (!p) stopFollowFriend();
    else { MAP.map.panTo([p.lat, p.lon], { animate: true }); if ($("atc-card").style.display !== "none") friendCard(p); }
  }
}
function stopFollowFriend() {
  MAP.followFriend = null;
  const el = document.querySelector("#atc-card .mf-follow"); if (el) el.remove();
  document.querySelectorAll(".mf-item.on").forEach((b) => b.classList.remove("on"));
}
function friendCard(p) {
  showPilot(p);
  const card = $("atc-card"), one = card.querySelector(".atc-one");
  if (!one) return;
  one.insertAdjacentHTML("afterbegin", `<div class="mf-follow"><span class="mf-pulse"></span>${t("Following")} <b>${esc(frLabelOf(p))}</b>
    <button class="hbtn" id="mf-stop">${t("Stop")}</button></div>`);
  $("mf-stop").onclick = () => stopFollowFriend();
  const fid = frIds(p).find((x) => x.length === 8), f = fid && ((FR.list || {}).friends || []).find((x) => String(x.fid) === fid);
  if (f && f.mutual && f.shares) {
    one.insertAdjacentHTML("beforeend", `<button class="btn" id="mf-flights" style="margin-top:8px;width:100%">📒 ${t("Their flights")}</button>`);
    $("mf-flights").onclick = () => openFriend(f.fid, f.name || "");
  }
  const x = card.querySelector(".atc-x"), close = x.onclick;
  x.onclick = () => { stopFollowFriend(); close(); };
}
function goToFriend(id) {
  const p = mfFind(id);
  if (!p || !MAP.map) return;
  if (!MAP.frHooked) { MAP.frHooked = true; MAP.map.on("dragstart", () => stopFollowFriend()); }
  if ($("ml-follow")) $("ml-follow").checked = false;          // stop following your own aircraft
  MAP.followFriend = String(id);
  MAP.map.flyTo([p.lat, p.lon], Math.max(MAP.map.getZoom(), 8), { duration: 1.2 });
  friendCard(p);
  updateMapFriends();
}
/** From the Friends page (or a notification): open the map on a friend who's flying. */
function showFriendOnMap(fid) {
  MAP.pendingFriend = String(fid); MAP.pendingAt = Date.now();
  showView("map");
  if (mfFind(fid)) { MAP.pendingFriend = null; setTimeout(() => goToFriend(String(fid)), 300); }
}
$("mf-btn").onclick = (e) => { e.stopPropagation(); $("map-friends").classList.toggle("open"); };
document.addEventListener("click", (e) => { if (!e.target.closest("#map-friends")) $("map-friends").classList.remove("open"); });
