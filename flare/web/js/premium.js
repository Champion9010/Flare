// Flare — Flare Premium. Classic script: shares globals with the other files in js/.
// ------------------------------------------------------------------ premium badge
// Shown next to Flare Premium members (set on the Flare live service).
function premiumBadge(size = 18) {
  return `<span class="prem" title="${t("Flare Premium")}"><svg width="${size}" height="${size}" viewBox="0 0 24 24">
    <path d="M12 1.5l9.1 5.25v10.5L12 22.5l-9.1-5.25V6.75z" fill="#e6b422" stroke="#8a6a0a" stroke-width="1"/>
    <path d="M6.8 15.6l-1-6.3 3.6 2.6L12 7.2l2.6 4.7 3.6-2.6-1 6.3z" fill="#fff8dc"/>
    <rect x="6.8" y="16.3" width="10.4" height="1.6" rx=".5" fill="#fff8dc"/></svg></span>`;
}
function medal(rank) {
  const c = { 1: ["#e6b422", "#8a6a0a"], 2: ["#b8b8c2", "#5c5c66"], 3: ["#d0763a", "#7a3e14"] }[rank];
  return `<svg width="26" height="26" viewBox="0 0 24 24"><path d="M12 1.5l9.1 5.25v10.5L12 22.5l-9.1-5.25V6.75z" fill="${c[0]}" stroke="${c[1]}"/>
    <path d="M12 6.5l4.8 2.8v5.4L12 17.5l-4.8-2.8V9.3z" fill="rgba(255,255,255,.28)"/></svg>`;
}

// ------------------------------------------------------------------ Flare Premium
let PREM = { active: false };
const PREM_COLORS = ["#ff7a00", "#e6b422", "#22c55e", "#14b8a6", "#38bdf8", "#6366f1", "#a855f7", "#ec4899", "#ef4444", "#f4f4f5"];
const PARTY_COLOR = "#a855f7";
function openUrl(url) { if (url) post("/api/open", { url }); }
async function loadPremium(force) {
  try { PREM = force ? await post("/api/premium/refresh", {}) : await (await fetch("/api/premium")).json(); }
  catch (e) { PREM = { active: false, error: "offline" }; }
  renderPremium(); renderParty();
  return PREM;
}
function fmtDate(ms) { return ms ? new Date(ms).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" }) : ""; }
function renderPremium() {
  if (appInfo && appInfo.settings) renderAccount(appInfo);
  const p = PREM || {}, box = $("prem-box");
  if (!box) return;
  const feats = `<ul class="prem-feats">${(p.features || []).map((f) => `<li>${esc(t(f))}</li>`).join("")}</ul>`;
  if (!p.active) {
    box.innerHTML = `<div class="prem-card"><h4>${premiumBadge(22)} ${t("Flare Premium is free")}</h4>
      <div class="msg">${t("Turn it on to get:")}</div>${feats}
      <div class="prem-plans"><button class="btn gold" id="prem-on">${t("Turn on Flare Premium")}</button></div>
      <div class="msg" id="prem-msg">${esc(t(p.error && p.error !== "offline" ? p.error : "Your finished flights are then backed up to the Flare service. You can turn it off at any time."))}</div>
      <div class="prem-sub"><h5>${t("Already have a licence key?")}</h5>
        <div class="row"><input type="text" id="lic-key" class="wiz-input" style="flex:1" placeholder="XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX">
          <button class="btn" id="lic-go">${t("Activate")}</button></div>
        <div class="msg" id="lic-msg">${t("Use this on a new PC: your Flare ID, stats and cloud logbook move with the key.")}</div></div></div>`;
    $("prem-on").onclick = async () => {
      const r = await post("/api/premium/free", { on: true });
      if (r.error) { $("prem-msg").textContent = t(r.error); return; }
      PREM = r; renderPremium(); renderParty();
    };
    $("lic-go").onclick = activateLicence;
    return;
  }
  const pr = p.profile || {}, plan = p.plan || {};
  const how = p.source === "subscription" ? (plan.status === "cancelled" ? t("Cancelled — premium until") + " " + fmtDate(plan.ends_at)
      : t("Subscription active — renews") + " " + fmtDate(plan.renews_at))
    : p.source === "licence" ? t("Licence key active on this PC") : p.source === "manual" ? (p.until ? t("Premium until") + " " + fmtDate(p.until) : t("Free, and on for your account")) : "";
  box.innerHTML = `<div class="prem-card"><h4>${premiumBadge(22)} ${t("You're Flare Premium")}</h4>
    <div class="msg">${esc(how)}</div>
    <div class="row">${p.portal ? `<button class="btn" id="prem-portal">${t("Manage subscription")}</button>` : ""}
      ${p.licence ? `<button class="btn" id="lic-off">${t("Remove licence from this PC")}</button>` : ""}
      ${p.source === "manual" ? `<button class="btn" id="prem-off">${t("Turn off")}</button>` : ""}
      <button class="btn" id="prem-refresh">${t("Refresh")}</button></div>
    <div class="prem-sub"><h5>${t("Your style")}</h5>
      <div class="swatches" id="swatches">${PREM_COLORS.map((c) => `<button data-c="${c}" style="background:${c}" class="${pr.color === c ? "on" : ""}" title="${c}"></button>`).join("")}
        <input type="color" id="prem-color" value="${esc(pr.color || "#ff7a00")}" title="${t("Custom colour")}"></div>
      <div class="row"><input type="text" id="prem-home" class="wiz-input" style="width:120px" maxlength="4" placeholder="${t("Home airport")}" value="${esc(pr.home || "")}">
        <input type="text" id="prem-bio" class="wiz-input" style="flex:1" maxlength="140" placeholder="${t("Short bio for your profile")}" value="${esc(pr.bio || "")}"></div>
      <label class="row"><input type="checkbox" id="prem-public" ${pr.public ? "checked" : ""}> ${t("Public profile with live flight tracking")}</label>
      ${pr.public && p.public_url ? `<div class="row"><code style="font-size:12px">${esc(p.public_url)}</code>
        <button class="btn" id="pub-open">${t("Open")}</button><button class="btn" id="pub-copy">${t("Copy link")}</button></div>` : ""}
      <div class="msg" id="style-msg">${t("Your colour shows on your aircraft and name for other Flare pilots and on the leaderboard.")}</div></div>
    <div class="prem-sub"><h5>${t("Cloud logbook")}</h5>
      <div class="row"><button class="btn" id="cloud-sync">${t("Back up now")}</button><button class="btn" id="cloud-restore">${t("Restore from cloud")}</button></div>
      <div class="msg" id="cloud-msg">${esc(p.cloud_status || t("Every finished flight is backed up automatically."))}</div></div>
    <div class="prem-sub"><h5>${t("Stream overlay")}</h5>
      <div class="row"><code style="font-size:12px" id="ov-url">http://localhost:${location.port || 8765}/stream</code><button class="btn" id="ov-copy">${t("Copy link")}</button></div>
      <div class="msg">${t("Add it to OBS as a Browser Source (width 1920, height 1080). Options: ?theme=light, ?layout=card, ?accent=%23e6b422.")}</div></div>
    <div class="prem-sub"><label class="row"><input type="checkbox" id="early" ${p.early_access ? "checked" : ""}> ${t("Early access: get new versions before everyone else")}</label></div></div>`;
  const style = async (ch) => {
    const r = await post("/api/premium/style", ch);
    if (r.error) $("style-msg").textContent = t(r.error); else { PREM = r; renderPremium(); }
  };
  box.querySelectorAll("#swatches [data-c]").forEach((b) => b.onclick = () => style({ color: b.dataset.c }));
  $("prem-color").onchange = () => style({ color: $("prem-color").value });
  $("prem-home").onchange = () => style({ home: $("prem-home").value });
  $("prem-bio").onchange = () => style({ bio: $("prem-bio").value });
  $("prem-public").onchange = () => style({ public: $("prem-public").checked });
  if ($("pub-open")) $("pub-open").onclick = () => openUrl(p.public_url);
  if ($("pub-copy")) $("pub-copy").onclick = () => { try { navigator.clipboard.writeText(p.public_url); } catch (e) {} };
  if ($("prem-portal")) $("prem-portal").onclick = () => openUrl(p.portal);
  if ($("lic-off")) $("lic-off").onclick = async () => { PREM = await post("/api/premium/deactivate", {}); renderPremium(); };
  if ($("prem-off")) $("prem-off").onclick = async () => { const r = await post("/api/premium/free", { on: false }); if (!r.error) { PREM = r; renderPremium(); renderParty(); } };
  $("prem-refresh").onclick = () => loadPremium(true);
  $("ov-copy").onclick = () => { try { navigator.clipboard.writeText($("ov-url").textContent); } catch (e) {} };
  $("early").onchange = async () => renderApp(await post("/api/settings", { early_access: $("early").checked }));
  $("cloud-sync").onclick = async () => { $("cloud-msg").textContent = t("Backing up…");
    const r = await post("/api/premium/sync", {}); $("cloud-msg").textContent = r.error ? t(r.error) : `${r.sent} ${t("flight(s) backed up")}`; };
  $("cloud-restore").onclick = async () => { $("cloud-msg").textContent = t("Restoring…");
    const r = await post("/api/premium/restore", {});
    $("cloud-msg").textContent = r.error ? t(r.error) : `${r.restored} ${t("flight(s) restored from the cloud")}`;
    if (!r.error && r.restored) { renderLog(); renderHome(); } };
}
async function activateLicence() {
  const k = $("lic-key").value.trim();
  if (!k) return;
  $("lic-msg").textContent = t("Checking your licence…");
  const r = await post("/api/premium/activate", { licence: k });
  if (r.error) { $("lic-msg").textContent = t(r.error); return; }
  PREM = r; renderPremium(); renderParty(); loadApp();
  if (r.moved) alert(t("Licence activated. This PC is now linked to your Flare account — your flights are being restored from the cloud."));
}
function myParty() { return ((PREM || {}).party || null); }
function renderParty() {
  const box = $("party-box");
  if (!box) return;
  const pa = myParty();
  if (pa) {
    box.innerHTML = `<div><b>${esc(pa.name)}</b> · ${pa.members.length} ${t(pa.members.length === 1 ? "pilot" : "pilots")}</div>
      <div class="row" style="margin-top:4px"><span class="party-code">${esc(pa.code)}</span>
        <button class="btn" id="party-copy" style="padding:2px 8px">${t("Copy")}</button><button class="btn" id="party-leave" style="padding:2px 8px">${t("Leave")}</button></div>
      <div>${t("Party members show in purple.")}</div>`;
    $("party-copy").onclick = () => { try { navigator.clipboard.writeText(pa.code); } catch (e) {} };
    $("party-leave").onclick = () => partyAction({ action: "leave" });
    return;
  }
  box.innerHTML = `<div class="row" style="gap:4px"><input type="text" id="party-code" class="wiz-input" style="width:100px;padding:4px 8px" maxlength="6" placeholder="${t("Code")}">
      <button class="btn" id="party-join" style="padding:4px 8px">${t("Join")}</button>
      <button class="btn" id="party-new" style="padding:4px 8px" title="${t("Flare Premium")}">${t("Create")} ${premiumBadge(12)}</button></div>
    <div id="party-msg"></div>`;
  $("party-join").onclick = () => partyAction({ action: "join", code: $("party-code").value });
  $("party-new").onclick = () => {
    if (!PREM.active) { $("party-msg").textContent = t("Turn on Flare Premium in Settings to create a party (it's free). Anyone can join one."); return; }
    partyAction({ action: "create", name: prompt(t("Party name"), t("Flight party")) || "" });
  };
}
async function partyAction(b) {
  const r = await post("/api/premium/party", b);
  if (r.error) { if ($("party-msg")) $("party-msg").textContent = t(r.error); return; }
  PREM = r; renderParty(); pollNetworks();
}
