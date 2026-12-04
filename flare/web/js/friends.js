// Flare — Friends page: your friends, who added you, and a friend's flights with their full reports.
// Classic script: shares globals with the other files in js/ (load after efb.js, before start.js).
const FR = { list: null, fid: null, name: "", offset: 0, data: null, open: null };
const FR_PAGE = 50;

function frDate(ms, iso) {
  if (iso) return String(iso).replace("T", " ").slice(0, 16);
  return ms ? new Date(ms).toISOString().replace("T", " ").slice(0, 16) : "";
}
function frName(f) { return f.name || `${t("Flare pilot")} ${f.fid}`; }

async function renderFriends() {
  document.body.classList.remove("friend-report");
  if (FR.fid) return renderFriendFlights();
  $("fr-detail").style.display = "none"; $("fr-main").style.display = "";
  $("fr-myid").textContent = appInfo && appInfo.flare_id ? appInfo.flare_id : "—";
  if (!FR.list) $("fr-list").innerHTML = `<div class="lb-empty">${t("Loading…")}</div>`;
  let d;
  try { d = await (await fetch("/api/friends")).json(); } catch (e) { d = { error: "Flare service unreachable", friends: [], requests: [] }; }
  FR.list = d;
  $("fr-share").checked = d.share !== false;
  $("fr-error").textContent = d.error ? t(d.error) : "";
  $("fr-error").style.display = d.error ? "" : "none";
  const online = typeof MAP !== "undefined" && MAP.friendsOnline;
  const reqs = d.requests || [];
  $("fr-requests").innerHTML = reqs.length ? `<h3>${t("Added you")}</h3>` + reqs.map((r) => `<div class="lb-row">${avatar(frName(r), r.fid)}
      <div class="lb-name"><div><span class="nm">${esc(frName(r))}</span><small>${t("Flare ID")} ${r.fid} · ${t("add them back to see each other's flights")}</small></div></div>
      <button class="btn primary" data-fr-add="${r.fid}">＋ ${t("Add back")}</button></div>`).join("") : "";
  const fl = d.friends || [];
  $("fr-list").innerHTML = fl.length ? fl.map((f) => {
    const where = online && online.get(String(f.fid));
    const live = where ? ` · <span style="color:#22c55e">● ${t("flying now")} ${esc(where[0].callsign || "")}</span>` : "";
    let sub, act = "";
    if (f.mutual === null) sub = t("Can't check right now");
    else if (!f.mutual) sub = t("Waiting for them to add you back");
    else if (!f.shares) sub = t("Doesn't share their flights");
    else {
      sub = `${f.flights} ${t(f.flights === 1 ? "flight" : "flights")}${f.last ? ` · ${t("last")} ${frDate(f.last)}` : ""}`;
      act = `<span class="sub">${t("View flights")} →</span>`;
    }
    return `<div class="lb-row${f.mutual && f.shares ? " fr-open" : ""}" data-fr="${f.fid}" data-fr-name="${esc(f.name || "")}">${avatar(frName(f), f.fid, f.color)}
      <div class="lb-name"><div><span class="nm">${esc(frName(f))}</span><small>${t("Flare ID")} ${f.fid} · ${sub}${live}</small></div></div>
      ${act}<button class="btn" data-fr-del="${f.fid}" title="${t("Remove friend")}">✕</button></div>`;
  }).join("") : `<div class="lb-empty">${t("No friends yet. Add a friend's Flare ID above — once they add yours too, you can see each other's flights.")}</div>`;
  $("fr-list").querySelectorAll(".fr-open").forEach((el) => el.onclick = (e) => {
    if (e.target.closest("[data-fr-del]")) return;
    openFriend(+el.dataset.fr, el.dataset.frName);
  });
  document.querySelectorAll("[data-fr-del]").forEach((b) => b.onclick = async (e) => {
    e.stopPropagation();
    if (!confirm(t("Remove this friend?"))) return;
    await setFriend(b.dataset.frDel, false); renderFriends();
  });
  document.querySelectorAll("[data-fr-add]").forEach((b) => b.onclick = async () => { await setFriend(b.dataset.frAdd, true); renderFriends(); });
}

function openFriend(fid, name) {
  FR.fid = fid; FR.name = name || ""; FR.offset = 0; FR.data = null;
  showView("friends");
}

async function renderFriendFlights() {
  $("fr-main").style.display = "none"; $("fr-detail").style.display = "";
  $("fr-title").textContent = FR.name || `${t("Flare pilot")} ${FR.fid}`;
  $("fr-totals").innerHTML = "";
  $("fr-flights").innerHTML = `<div class="lb-empty">${t("Loading…")}</div>`;
  let d;
  try { d = await (await fetch(`/api/friends/flights?fid=${FR.fid}&offset=${FR.offset}`)).json(); } catch (e) { d = { error: "Flare service unreachable" }; }
  if (!FR.fid) return;                                          // went back while loading
  FR.data = d;
  if (d.name) { FR.name = d.name; $("fr-title").textContent = d.name; }
  if (d.error) { $("fr-flights").innerHTML = `<div class="lb-empty">${esc(t(d.error))}</div>`; $("fr-pager").style.display = "none"; return; }
  const tt = d.totals || {};
  $("fr-totals").innerHTML = `<div class="lb-me">${avatar(FR.name || String(FR.fid), FR.fid, d.color)}
    <div><div class="big">${esc(FR.name || `${t("Flare pilot")} ${FR.fid}`)}</div><div class="muted" style="font-size:12px">${t("Flare ID")} ${FR.fid}</div></div>
    <div class="stats"><div><b>${tt.flights ?? 0}</b><small>${t("Flights")}</small></div><div><b>${hm(tt.minutes || 0)}</b><small>${t("Block time")}</small></div>
      <div><b>${Math.round(tt.distance_nm || 0).toLocaleString()} nm</b><small>${t("Distance")}</small></div>
      <div><b>${tt.score ?? "—"}</b><small>${t("Avg landing")}</small></div>
      <div><b>${tt.smooth_fpm !== null && tt.smooth_fpm !== undefined ? "-" + tt.smooth_fpm + " fpm" : "—"}</b><small>${t("Smoothest")}</small></div></div></div>`;
  const items = d.items || [];
  $("fr-flights").innerHTML = items.length ? `<table class="fr-table"><thead><tr><th>${t("Date")}</th><th>${t("Route")}</th><th>${t("Aircraft")}</th>
      <th>${t("Block")}</th><th>${t("Distance")}</th><th>${t("Landing")}</th><th>${t("Grade")}</th></tr></thead><tbody>` +
    items.map((f) => `<tr data-uid="${esc(f.uid)}"><td>${esc(frDate(f.ended, f.created_at))}</td>
      <td><b>${esc(f.origin || "—")}</b> → <b>${esc(f.destination || "—")}</b>${f.flight_no ? ` <span class="sub">${esc(f.flight_no)}</span>` : ""}</td>
      <td>${esc(f.aircraft || "")}</td><td>${hm(f.block_min)}</td><td>${f.distance_nm ? Math.round(f.distance_nm) + " nm" : "—"}</td>
      <td style="color:${f.fpm !== null && f.fpm !== undefined ? vsColor(f.fpm) : "inherit"}">${f.fpm !== null && f.fpm !== undefined ? Math.round(f.fpm) + " fpm" : "—"}</td>
      <td>${f.grade ? `<b style="color:${scoreColor(f.score)}">${esc(f.grade)}</b> ${f.score ?? ""}` : "—"}</td></tr>`).join("") + `</tbody></table>`
    : `<div class="lb-empty">${t("No flights shared yet.")}</div>`;
  $("fr-flights").querySelectorAll("tr[data-uid]").forEach((tr) => tr.onclick = () => openFriendFlight(FR.fid, tr.dataset.uid));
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
$("fr-share").onchange = async () => {
  const on = $("fr-share").checked;
  if (!on && !confirm(t("Stop sharing your flights with friends? What you've shared so far is removed."))) { $("fr-share").checked = true; return; }
  await post("/api/friends/share", { share: on });
  renderFriends();
};
$("fr-add-btn").onclick = async () => {
  const v = $("fr-add").value.replace(/[^0-9]/g, "");
  if (v.length !== 8) { $("fr-add-msg").textContent = t("A Flare ID has 8 digits."); return; }
  if (appInfo && String(appInfo.flare_id) === v) { $("fr-add-msg").textContent = t("That's your own Flare ID."); return; }
  $("fr-add").value = ""; $("fr-add-msg").textContent = "";
  await setFriend(v, true); renderFriends();
};
$("fr-add").onkeydown = (e) => { if (e.key === "Enter") $("fr-add-btn").click(); };
$("fr-copy").onclick = () => { if (appInfo && appInfo.flare_id) navigator.clipboard.writeText(String(appInfo.flare_id)); };
