// Flare — Teams page: your teams, joining and starting one, and a team's members, who's flying, totals and flights.
// Teammates also show on the map in their team's colour (networks.js asks teamOf()).
// Classic script: shares globals with the other files in js/ (load after friends.js, before start.js).
const TM = { mine: null, id: null, data: null, period: "month", form: null, at: 0, chat: null };
const TM_COLORS = ["#ff7a00", "#e11d48", "#7c3aed", "#2563eb", "#0891b2", "#16a34a", "#ca8a04", "#64748b"];
const TM_PERIODS = [["week", "This week"], ["month", "This month"], ["year", "This year"], ["all", "All time"]];

// your teams (cached a minute), for the page and for marking teammates on the map
async function loadTeams(fresh) {
  if (!fresh && TM.mine && Date.now() - TM.at < 60000) return TM.mine;
  try { TM.mine = await (await fetch(`/api/teams${fresh ? "?fresh=1" : ""}`)).json(); } catch (e) { TM.mine = { teams: [], error: "Flare service unreachable" }; }
  TM.at = Date.now();
  tmBadge();
  return TM.mine;
}
// the first of your teams a Flare pilot is in: {id, name, tag, color} or null
function teamOf(fid) {
  if (!fid || !TM.mine) return null;
  return (TM.mine.teams || []).find((x) => (x.fids || []).includes(Number(fid))) || null;
}
function tmColor(team) { return team && team.color ? team.color : "#ff7a00"; }
function tmTag(team, big) {
  return `<span class="tm-tag${big ? " big" : ""}" style="--tc:${esc(tmColor(team))}">${esc(team.tag || "")}</span>`;
}
function tmSeen(id) { return Number(lsGet(`flare.tmseen.${id}`) || 0); }
function tmUnread(team) { return (team.chat_last || 0) > tmSeen(team.id); }
// the count on the Teams button: teams with messages you haven't read
function tmBadge() {
  const n = ((TM.mine && TM.mine.teams) || []).filter((x) => tmUnread(x) && !(TM.chat && TM.chat.team === x.id && TM.id === x.id)).length;
  $("tm-badge").textContent = n ? String(n) : "";
  $("tm-badge").title = n ? t("New messages") : "";
}
function tmRole(role) { return role === "owner" ? t("Owner") : role === "admin" ? t("Admin") : t("Member"); }

async function renderTeams() {
  if (TM.id) return renderTeam();
  $("tm-detail").style.display = "none"; $("tm-main").style.display = "";
  if (!TM.mine) $("tm-list").innerHTML = frSkeleton(2, "fr-card");
  const d = await loadTeams(true);
  $("tm-error").textContent = d.error ? t(d.error) : "";
  $("tm-error").style.display = d.error ? "" : "none";
  const list = d.teams || [];
  $("tm-count").textContent = list.length || "";
  $("tm-list").innerHTML = list.length ? list.map((x) => `<div class="fr-card open tm-card" data-tm="${x.id}" style="--tc:${esc(tmColor(x))}">
      <div class="fr-cardtop"><div class="tm-badge">${esc(x.tag)}</div><div class="fr-who"><b>${esc(x.name)}</b>
        <small>${x.members} ${t(x.members === 1 ? "member" : "members")} · ${tmRole(x.role)}</small></div>
        ${tmUnread(x) ? `<span class="tm-unread" title="${t("New messages")}">💬</span>` : ""}</div>
      <div class="fr-cta">${t("Open team")} <span>→</span></div></div>`).join("")
    : `<div class="fr-empty"><div class="fr-empty-ic">🛡</div><b>${t("You're not in a team yet")}</b>
      <span>${t("Join one with the invite code a teammate gives you, or start your own and share its code.")}</span></div>`;
  $("tm-list").querySelectorAll("[data-tm]").forEach((el) => el.onclick = () => openTeam(+el.dataset.tm));
  drawTeamForm();
}
function openTeam(id) { TM.id = id; TM.data = null; showView("teams"); }

// the start-a-team form (and the same fields for editing a team)
function teamFields(v) {
  v = v || {};
  return `<label><span>${t("Team name")}</span><input class="wiz-input" id="tf-name" maxlength="30" value="${esc(v.name || "")}" placeholder="${t("e.g. Flare Virtual")}"></label>
    <label><span>${t("Tag")}</span><input class="wiz-input" id="tf-tag" maxlength="5" value="${esc(v.tag || "")}" placeholder="FLR" style="text-transform:uppercase;width:90px"></label>
    <label class="wide"><span>${t("About")}</span><input class="wiz-input" id="tf-about" maxlength="300" value="${esc(v.about || "")}" placeholder="${t("What the team flies, where, when (optional)")}"></label>
    <div class="tm-colors wide"><span>${t("Colour")}</span>${TM_COLORS.map((c) => `<button type="button" class="tm-sw${(v.color || TM_COLORS[0]) === c ? " on" : ""}" data-c="${c}" style="background:${c}"></button>`).join("")}</div>
    <label class="tm-check wide"><input type="checkbox" id="tf-public" ${v.public === false ? "" : "checked"}> ${t("Show this team on the public team leaderboard")}</label>`;
}
function wireTeamFields(box) {
  box.querySelectorAll(".tm-sw").forEach((b) => b.onclick = () => { box.querySelectorAll(".tm-sw").forEach((x) => x.classList.toggle("on", x === b)); });
}
function readTeamFields(box) {
  const sw = box.querySelector(".tm-sw.on");
  return { name: $("tf-name").value.trim(), tag: $("tf-tag").value.trim().toUpperCase(), about: $("tf-about").value.trim(),
    color: sw ? sw.dataset.c : TM_COLORS[0], public: $("tf-public").checked };
}
function drawTeamForm() {
  const box = $("tm-form");
  box.style.display = TM.form === "new" ? "" : "none";
  if (TM.form !== "new") { box.innerHTML = ""; return; }
  box.innerHTML = `<b>${t("Start a team")}</b><div class="tm-fields">${teamFields()}</div>
    <div class="tm-btns"><button class="btn primary" id="tf-go">${t("Start team")}</button><button class="btn" id="tf-cancel">${t("Cancel")}</button></div>`;
  wireTeamFields(box);
  $("tf-cancel").onclick = () => { TM.form = null; drawTeamForm(); };
  $("tf-go").onclick = async () => {
    const r = await post("/api/teams/create", readTeamFields(box));
    if (r.error) { tmMsg(r.error, true); return; }
    TM.form = null; drawTeamForm(); tmMsg("");
    await loadTeams(true); openTeam(r.id);
  };
  $("tf-name").focus();
}
function tmMsg(text, bad) { $("tm-msg").textContent = text ? t(text) : ""; $("tm-msg").classList.toggle("warn", !!bad); }
$("tm-new").onclick = () => { TM.form = TM.form === "new" ? null : "new"; drawTeamForm(); };
$("tm-join").onclick = async () => {
  const code = $("tm-code").value.trim();
  if (!code) { $("tm-code").focus(); return; }
  const r = await post("/api/teams/join", { code });
  if (r.error) { tmMsg(r.error, true); return; }
  $("tm-code").value = ""; tmMsg(r.already ? "You're already in this team." : "");
  await loadTeams(true); openTeam(r.id);
};
$("tm-code").onkeydown = (e) => { if (e.key === "Enter") $("tm-join").click(); };
$("btn-teams").onclick = () => { TM.id = null; showView("teams"); };

// ---- one team
async function renderTeam() {
  $("tm-main").style.display = "none"; $("tm-detail").style.display = "";
  if (!TM.data) $("tm-detail").innerHTML = `<div class="fr-banner tm-banner"><button class="fr-back" id="tm-back">← ${t("Teams")}</button></div>${frSkeleton(4, "fr-tile")}`;
  if ($("tm-back")) $("tm-back").onclick = () => { TM.id = null; renderTeams(); };
  const d = await post("/api/teams/get", { team: TM.id, period: TM.period });
  if (!TM.id) return;
  if (d.error) {
    $("tm-detail").innerHTML = `<div class="fr-banner tm-banner"><button class="fr-back" id="tm-back">← ${t("Teams")}</button></div><div class="fr-msg warn">${esc(t(d.error))}</div>`;
    $("tm-back").onclick = () => { TM.id = null; renderTeams(); };
    return;
  }
  TM.data = d;
  drawTeam();
}
function drawTeam() {
  const draft = $("tm-say") ? $("tm-say").value : "";             // a redraw keeps what you were typing
  const d = TM.data, tm = d.team, tot = d.totals, admin = d.role === "owner" || d.role === "admin";
  const hrs = (m) => fmtMin(m);
  const members = d.members.map((m, i) => {
    const me = appInfo && m.fid === appInfo.flare_id;
    const lv = m.live ? `<span class="tm-live">✈ ${esc(m.live.callsign || t("flying"))}${m.live.dep || m.live.arr ? ` · ${esc(m.live.dep || "?")} → ${esc(m.live.arr || "?")}` : ""}</span>
      <button class="fr-mapbtn" data-tm-map="${m.fid}">📍 ${t("Show on map")}</button>` : "";
    const acts = [];
    if (!me && d.role === "owner") {
      acts.push(m.role === "admin" ? `<button data-tm-role="member:${m.fid}">${t("Remove admin")}</button>` : `<button data-tm-role="admin:${m.fid}">${t("Make admin")}</button>`);
      acts.push(`<button data-tm-role="owner:${m.fid}">${t("Hand over the team")}</button>`);
    }
    if (!me && admin && m.role !== "owner" && !(m.role === "admin" && d.role !== "owner")) acts.push(`<button class="bad" data-tm-kick="${m.fid}">${t("Remove from team")}</button>`);
    return `<div class="tm-row${me ? " me" : ""}"><div class="tm-rank">${i + 1}</div>${frAvatar(m, "sm", !!m.live)}
      <div class="tm-who"><b>${esc(frName(m))}</b>${m.role !== "member" ? `<span class="tm-role">${tmRole(m.role)}</span>` : ""}${me ? ` <small>(${t("you")})</small>` : ""}
        <small>${m.last ? `${t("last flight")} ${esc(frWhen(m.last))}` : t("no flights shared yet")}</small>${lv}</div>
      <div class="tm-num"><b>${hrs(m.minutes)}</b><small>${m.flights} ${t(m.flights === 1 ? "flight" : "flights")}</small></div>
      <div class="tm-num"><b>${m.distance_nm.toLocaleString()} nm</b><small>${m.score != null ? `${t("Avg landing")} ${m.score}` : "—"}</small></div>
      ${acts.length ? `<details class="tm-more"><summary>⋯</summary><div>${acts.join("")}</div></details>` : "<div></div>"}</div>`;
  }).join("");
  const recent = d.recent.length ? d.recent.map((f) => `<div class="tm-fl"><span class="tm-when">${esc(frWhen(f.ended))}</span>
      <b>${esc(f.name || `${t("Flare pilot")} ${f.fid}`)}</b><span>${esc(f.dep || "?")} → ${esc(f.arr || "?")}</span>
      <span class="sub">${esc(f.type || "")}</span><span>${fmtMin(f.block_min)}</span>
      <span style="color:${f.fpm != null ? vsColor(-Math.abs(f.fpm)) : "inherit"}">${f.fpm != null ? `-${Math.abs(f.fpm)} fpm` : "—"}</span></div>`).join("")
    : `<div class="fr-empty"><span>${t("No team flights yet. They show here once members fly.")}</span></div>`;
  $("tm-detail").innerHTML = `
    <div class="fr-banner tm-banner" style="--tc:${esc(tmColor(tm))}">
      <button class="fr-back" id="tm-back">← ${t("Teams")}</button>
      <div class="fr-bannerbody"><div class="tm-badge big">${esc(tm.tag)}</div>
        <div><h1>${esc(tm.name)}</h1><div class="fr-bsub">${tot.members} ${t(tot.members === 1 ? "member" : "members")}${tot.flying ? ` · <b>${tot.flying} ${t("flying now")}</b>` : ""} · ${tmRole(d.role)}</div>
        ${tm.about ? `<div class="tm-about">${esc(tm.about)}</div>` : ""}</div></div>
    </div>
    <div class="tm-invite"><div><small>${t("Invite code")}</small><b id="tm-codeval">${esc(tm.code)}</b></div>
      <button class="btn" id="tm-copy">⧉ ${t("Copy")}</button><span class="sub">${t("Anyone with this code can join.")}</span>
      ${admin ? `<button class="btn" id="tm-newcode" title="${t("The old code stops working")}">↻ ${t("New code")}</button>` : ""}</div>
    <div class="tm-periods">${TM_PERIODS.map(([v, l]) => `<button class="${TM.period === v ? "on" : ""}" data-tm-p="${v}">${t(l)}</button>`).join("")}</div>
    <div class="fr-tiles">
      <div class="fr-tile"><b>${tot.flights.toLocaleString()}</b><small>${t("Flights")}</small></div>
      <div class="fr-tile"><b>${hrs(tot.minutes)}</b><small>${t("Flight time")}</small></div>
      <div class="fr-tile"><b>${tot.distance_nm.toLocaleString()} nm</b><small>${t("Distance")}</small></div>
      <div class="fr-tile"><b>${tot.airports || 0}</b><small>${t("Airports")}</small></div>
      <div class="fr-tile"><b>${tot.score ?? "—"}</b><small>${t("Avg landing")}</small></div>
      <div class="fr-tile"><b>${tot.smooth_fpm != null ? `-${tot.smooth_fpm} fpm` : "—"}</b><small>${t("Smoothest landing")}</small></div>
    </div>
    <div class="fr-sechead"><h3>${t("Team chat")}</h3></div>
    <div class="tm-chat"><div class="tm-msgs" id="tm-msgs"><div class="sub tm-chat-empty">${t("Loading messages…")}</div></div>
      <div class="tm-say"><textarea class="wiz-input" id="tm-say" rows="1" maxlength="500" placeholder="${t("Message your team…")}"></textarea>
        <button class="btn primary" id="tm-send">${t("Send")}</button></div><div class="tm-chat-msg sub" id="tm-chat-msg"></div></div>
    <div class="fr-sechead"><h3>${t("Members")}</h3></div><div class="tm-members">${members}</div>
    <div class="fr-sechead"><h3>${t("Latest flights")}</h3></div><div class="tm-flights">${recent}</div>
    ${admin ? `<div class="fr-sechead"><h3>${t("Team settings")}</h3></div><div class="tm-form"><div class="tm-fields">${teamFields(tm)}</div>
      <div class="tm-btns"><button class="btn primary" id="tf-save">${t("Save")}</button></div></div>` : ""}
    <div class="tm-danger"><button class="btn" id="tm-leave">${t("Leave team")}</button>
      ${d.role === "owner" ? `<button class="btn bad" id="tm-delete">${t("Delete team")}</button>` : ""}</div>`;
  $("tm-back").onclick = () => { TM.id = null; renderTeams(); };
  wireChat(tm.id, admin, draft);
  $("tm-copy").onclick = () => { navigator.clipboard && navigator.clipboard.writeText(tm.code); $("tm-copy").textContent = "✓ " + t("Copied"); };
  if ($("tm-newcode")) $("tm-newcode").onclick = async () => {
    if (!confirm(t("Make a new invite code? The old one stops working."))) return;
    await tmAct("update", { new_code: true });
  };
  document.querySelectorAll("[data-tm-p]").forEach((b) => b.onclick = () => { TM.period = b.dataset.tmP; renderTeam(); });
  document.querySelectorAll("[data-tm-map]").forEach((b) => b.onclick = () => showFriendOnMap(b.dataset.tmMap));
  document.querySelectorAll("[data-tm-kick]").forEach((b) => b.onclick = async () => {
    if (!confirm(t("Remove this pilot from the team?"))) return;
    await tmAct("kick", { fid: +b.dataset.tmKick });
  });
  document.querySelectorAll("[data-tm-role]").forEach((b) => b.onclick = async () => {
    const [role, fid] = b.dataset.tmRole.split(":");
    if (role === "owner" && !confirm(t("Hand the team over to this pilot? You'll become an admin."))) return;
    await tmAct("role", { fid: +fid, role });
  });
  const form = document.querySelector("#tm-detail .tm-form");
  if (form) {
    wireTeamFields(form);
    $("tf-save").onclick = async () => { const r = await tmAct("update", readTeamFields(form)); if (r && r.ok) $("tf-save").textContent = "✓ " + t("Saved"); };
  }
  $("tm-leave").onclick = async () => {
    if (!confirm(d.role === "owner" ? t("Leave this team? It's handed to an admin (or the longest-standing member), or closed if you're the last one.")
      : t("Leave this team?"))) return;
    const r = await post("/api/teams/leave", { team: tm.id });
    if (r.error) { alert(t(r.error)); return; }
    TM.id = null; renderTeams();
  };
  if ($("tm-delete")) $("tm-delete").onclick = async () => {
    if (prompt(t("Type DELETE to delete this team for everyone.")) !== "DELETE") return;
    const r = await post("/api/teams/delete", { team: tm.id, confirm: "DELETE" });
    if (r.error) { alert(t(r.error)); return; }
    TM.id = null; renderTeams();
  };
}
async function tmAct(action, body) {
  const r = await post(`/api/teams/${action}`, { team: TM.id, ...body });
  if (r.error) { alert(t(r.error)); return r; }
  await loadTeams(true);
  await renderTeam();
  return r;
}

// ------------------------------------------------------------------ team chat
// Messages load when the team page opens and every 10 s while it's open; new ones are fetched after the last one seen.
function wireChat(team, admin, draft) {
  if (!TM.chat || TM.chat.team !== team) TM.chat = { team, msgs: [], last: 0, admin };
  TM.chat.admin = admin;
  const say = $("tm-say");
  say.value = draft || "";
  const grow = () => { say.style.height = "auto"; say.style.height = Math.min(say.scrollHeight, 140) + "px"; };
  say.oninput = grow; grow();
  say.onkeydown = (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); sendChat(); } };
  $("tm-send").onclick = sendChat;
  $("tm-msgs").onclick = async (e) => {
    const b = e.target.closest("[data-unpost]"); if (!b) return;
    if (!confirm(t("Delete this message?"))) return;
    const r = await post("/api/teams/unpost", { team, id: +b.dataset.unpost });
    if (r.error) { $("tm-chat-msg").textContent = t(r.error); return; }
    TM.chat.msgs = TM.chat.msgs.filter((m) => m.id !== +b.dataset.unpost); drawChat();
  };
  drawChat();
  loadChat();
  clearInterval(TM.chatTimer);
  TM.chatTimer = setInterval(() => {
    if (!document.body.classList.contains("view-teams") || TM.id !== team || document.hidden) {
      if (TM.id !== team) clearInterval(TM.chatTimer);
      return;
    }
    loadChat();
  }, 10000);
}
async function loadChat() {
  const c = TM.chat; if (!c) return;
  const r = await post("/api/teams/messages", { team: c.team, after: c.last });
  if (!TM.chat || TM.chat !== c) return;
  if (r.error) { if (!c.msgs.length) $("tm-msgs").innerHTML = `<div class="sub tm-chat-empty">${esc(t(r.error))}</div>`; return; }
  const fresh = (r.messages || []).filter((m) => m.id > c.last);
  c.loaded = true;
  if (fresh.length) { c.msgs = [...c.msgs, ...fresh].slice(-300); c.last = fresh[fresh.length - 1].id; }
  if (fresh.length || !c.drawn) drawChat();
  if (c.last > tmSeen(c.team)) { lsSet(`flare.tmseen.${c.team}`, String(c.last)); tmBadge(); }
}
function drawChat() {
  const c = TM.chat, box = $("tm-msgs"); if (!c || !box) return;
  if (!c.loaded) return;
  c.drawn = true;
  const near = box.scrollHeight - box.scrollTop - box.clientHeight < 60;
  if (!c.msgs.length) { box.innerHTML = `<div class="sub tm-chat-empty">${t("No messages yet. Say hello, or plan your next group flight.")}</div>`; return; }
  let prevDay = "", prevFid = null;
  box.innerHTML = c.msgs.map((m) => {
    const d = new Date(m.at), day = d.toDateString();
    const head = day !== prevDay ? `<div class="tm-day">${d.toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short" })}</div>` : "";
    const same = day === prevDay && prevFid === m.fid;
    prevDay = day; prevFid = m.fid;
    const del = m.mine || c.admin ? `<button class="tm-mdel" data-unpost="${m.id}" title="${t("Delete")}">✕</button>` : "";
    return `${head}<div class="tm-m${m.mine ? " mine" : ""}${same ? " cont" : ""}">${same ? `<div class="tm-mgap"></div>` : frAvatar(m, "sm")}
      <div class="tm-mbody">${same ? "" : `<div class="tm-mhead"><b>${esc(frName(m))}</b><span class="sub">${d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}</span></div>`}
        <div class="tm-mtext">${esc(m.text).replace(/\n/g, "<br>")}</div></div>${del}</div>`;
  }).join("");
  if (near || !c.scrolled) { box.scrollTop = box.scrollHeight; c.scrolled = true; }
}
async function sendChat() {
  const c = TM.chat, say = $("tm-say"), text = say.value.trim();
  if (!c || !text) return;
  $("tm-send").disabled = true;
  const r = await post("/api/teams/post", { team: c.team, text });
  $("tm-send").disabled = false;
  if (r.error) { $("tm-chat-msg").textContent = t(r.error); return; }
  $("tm-chat-msg").textContent = "";
  say.value = ""; say.style.height = "auto"; say.focus();
  await loadChat();
  $("tm-msgs").scrollTop = $("tm-msgs").scrollHeight;
}
