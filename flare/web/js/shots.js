// ------------------------------------------------------------------ screenshots on the map
// Post a screenshot from your flight: it goes into your profile's gallery, tagged with where your aircraft is, and
// (unless you untick it) onto the live map as a camera for every Flare pilot. Hover a camera for a preview with who
// posted it and when; click it to see it big and give it a heart. Paste (Ctrl+V) a screenshot anywhere on the map,
// drop one on the dialog, or pick a file.
const SHOTS = { list: [], layer: null, timer: null, file: null, here: null, view: null, busy: false };

const CAM_SVG = `<svg viewBox="0 0 24 24" width="15" height="15" aria-hidden="true"><path fill="currentColor"
  d="M9.2 4.5h5.6l1.4 2H19a2 2 0 0 1 2 2V17a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8.5a2 2 0 0 1 2-2h2.8l1.4-2zM12 8.6a3.9 3.9 0 1 0 0 7.8
  3.9 3.9 0 0 0 0-7.8zm0 1.8a2.1 2.1 0 1 1 0 4.2 2.1 2.1 0 0 1 0-4.2z"/></svg>`;
const HEART_SVG = `<svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true"><path fill="currentColor"
  d="M12 21s-7.5-4.6-9.6-9.1C.9 8.6 2.9 4.5 6.8 4.5c2.2 0 3.6 1.2 4.2 2.4h2c.6-1.2 2-2.4 4.2-2.4 3.9 0 5.9 4.1 4.4 7.4C19.5 16.4 12 21 12 21z"/></svg>`;

const shotName = (s) => s.mine ? t("You") : (s.name || s.callsign || t("A Flare pilot"));
function shotRoute(s) {
  const r = [s.callsign, s.dep || s.arr ? `${s.dep || "?"} ${t("to")} ${s.arr || "?"}` : "", s.type].filter(Boolean);
  return r.join(" • ");
}
const likesText = (n) => `${n} ${n === 1 ? t("like") : t("likes")}`;

function shotToast(text) {
  const el = $("shot-toast");
  el.textContent = text; el.classList.add("show");
  clearTimeout(shotToast._t); shotToast._t = setTimeout(() => el.classList.remove("show"), 5000);
}

// ---- the layer
function shotIcon(s) {
  return L.divIcon({ className: "shot-pin" + (s.mine ? " mine" : "") + (s.liked ? " liked" : ""), iconSize: [26, 32], iconAnchor: [13, 32],
    html: `<span class="shot-pin-in">${CAM_SVG}</span>${s.likes ? `<span class="shot-pin-n">${s.likes}</span>` : ""}` });
}
function shotTip(s) {
  return `<div class="shot-tip-img" style="background-image:url(/api/map/shot/${s.id}/thumb)"></div>
    <div class="shot-tip-who"><b>${esc(shotName(s))}</b>, ${esc(frWhen(s.created))}</div>
    ${s.caption ? `<div class="shot-tip-cap">${esc(s.caption)}</div>` : ""}
    <div class="shot-tip-hint">${t("Click to view screenshot")}</div>`;
}
function drawShots() {
  if (!MAP.map) return;
  if (!SHOTS.layer) SHOTS.layer = L.layerGroup().addTo(MAP.map);
  SHOTS.layer.clearLayers();
  if (!$("ml-shots") || !$("ml-shots").checked) return;
  // oldest first, so the newest sits on top where several were taken at the same place
  [...SHOTS.list].reverse().forEach((s, i) => {
    // above aircraft (their balloon sits over the spot, not on it), newest on top
    L.marker([s.lat, s.lon], { icon: shotIcon(s), zIndexOffset: 1200 + i, keyboard: false, riseOnHover: true })
      .bindTooltip(shotTip(s), { direction: "top", offset: [0, -30], className: "shot-tip", opacity: 1 })
      .on("click", (e) => { L.DomEvent.stopPropagation(e); openMapShot(s.id); })
      .addTo(SHOTS.layer);
  });
}
async function loadShots() {
  if (!document.body.classList.contains("view-map") || !$("ml-shots") || !$("ml-shots").checked) return;
  try {
    const d = await (await fetch("/api/map/shots")).json();
    SHOTS.list = (d.shots || []).filter((s) => Number.isFinite(s.lat) && Number.isFinite(s.lon));
  } catch (e) { return; }
  drawShots();
}
/** Posting needs your aircraft's position, so the button only shows while the simulator is connected. */
const simConnected = () => !!MAP.lastSample && /^Connected/.test(MAP.lastStatus || "");
function syncShotBtn() { const b = $("shot-btn"); if (b) b.style.display = simConnected() ? "" : "none"; }
function wireShots() {
  syncShotBtn();
  $("ml-shots").onchange = () => { saveMapOptions(); drawShots(); loadShots(); };
  $("shot-btn").onclick = () => openShotPost();
  clearInterval(SHOTS.timer);
  SHOTS.timer = setInterval(loadShots, 60000);
  loadShots();
}

// ---- posting one
async function openShotPost(file) {
  SHOTS.file = null;
  const m = $("shot-post");
  m.innerHTML = `<div class="sp-head"><b>${t("Post a screenshot")}</b><button class="hbtn" id="sp-x" title="${t("Close")}">✕</button></div>
    <label class="sp-drop" id="sp-drop">
      <input type="file" id="sp-file" accept="image/jpeg,image/png,image/webp" hidden>
      <span class="sp-empty">${CAM_SVG}<b>${t("Drop a screenshot here, paste it (Ctrl+V) or click to choose one")}</b>
        <small>${t("Tip: take it in the sim, then paste it straight here.")}</small></span>
      <img id="sp-img" alt="" hidden></label>
    <input id="sp-cap" class="wiz-input" maxlength="200" placeholder="${t("Add a caption (optional)")}">
    <div class="sp-where" id="sp-where"><span class="spin"></span></div>
    <label class="mrow sp-share"><input type="checkbox" id="sp-share" checked> <span>${t("Show it on the map for other Flare pilots")}</span></label>
    <div class="sp-foot"><span class="sub" id="sp-msg"></span><button class="btn" id="sp-cancel">${t("Cancel")}</button>
      <button class="btn primary" id="sp-go" disabled>${t("Post")}</button></div>`;
  $("shot-post-modal").classList.add("show");
  $("sp-x").onclick = $("sp-cancel").onclick = closeShotPost;
  $("sp-file").onchange = () => { const f = $("sp-file").files[0]; if (f) setShotFile(f); };
  const drop = $("sp-drop");
  drop.ondragover = (e) => { e.preventDefault(); drop.classList.add("over"); };
  drop.ondragleave = () => drop.classList.remove("over");
  drop.ondrop = (e) => { e.preventDefault(); drop.classList.remove("over");
    const f = [...e.dataTransfer.files].find((x) => /^image\/(jpeg|png|webp)$/.test(x.type)); if (f) setShotFile(f); };
  $("sp-go").onclick = postShot;
  if (file) setShotFile(file);
  let h = {};
  try { h = await (await fetch("/api/map/here")).json(); } catch (e) { /* offline */ }
  SHOTS.here = h;
  const p = h.pos, where = $("sp-where"), share = $("sp-share");
  if (!where) return;
  if (p) {
    const alt = p.on_ground ? t("on the ground") : p.alt >= 18000 ? `FL${Math.round(p.alt / 100)}` : `${Math.round(p.alt).toLocaleString()} ft`;
    const route = shotRoute(p);
    where.innerHTML = `<span class="sp-pin">📍</span><span>${t("Pinned where your aircraft is now")}${route ? `: <b>${esc(route)}</b>` : ""}
      · ${esc(alt)} <small>(${p.lat.toFixed(3)}, ${p.lon.toFixed(3)})</small></span>`;
  } else {
    where.innerHTML = `<span class="sp-pin">📍</span><span>${t("The simulator isn't connected, so it can't be pinned on the map. It'll still go into your profile's gallery.")}</span>`;
  }
  share.disabled = !p || !h.available;
  if (!p) share.nextElementSibling.textContent = t("Show it on the map (connect the simulator first)");
  share.checked = !!p && !!h.available && h.sharing !== false;
  if (p && h.sharing === false) $("sp-msg").textContent = t("You're in private mode: tick the box if you still want to show it.");
}
function closeShotPost() { $("shot-post-modal").classList.remove("show"); SHOTS.file = null; }
function setShotFile(f) {
  if (!/^image\/(jpeg|png|webp)$/.test(f.type)) { $("sp-msg").textContent = t("Use a JPG, PNG or WebP picture"); return; }
  SHOTS.file = f;
  const img = $("sp-img");
  img.src = URL.createObjectURL(f); img.hidden = false;
  $("sp-drop").classList.add("has-img");
  $("sp-go").disabled = false;
}
/** A JPEG of the picture at most `max` px on its longer side, as base64, under `limit` characters (smaller if need be). */
async function shotJpeg(bmp, max, limit) {
  for (const [k, q] of [[1, 0.86], [0.85, 0.78], [0.7, 0.7], [0.55, 0.64]]) {
    const f = Math.min(1, (max * k) / Math.max(bmp.width, bmp.height));
    const c = document.createElement("canvas");
    c.width = Math.round(bmp.width * f); c.height = Math.round(bmp.height * f);
    c.getContext("2d").drawImage(bmp, 0, 0, c.width, c.height);
    const data = c.toDataURL("image/jpeg", q).split(",")[1];
    if (!limit || data.length < limit) return data;
  }
  return null;
}
async function postShot() {
  if (!SHOTS.file || SHOTS.busy) return;
  SHOTS.busy = true; $("sp-go").disabled = true;
  const msg = $("sp-msg"); msg.textContent = t("Posting…");
  try {
    const bmp = await createImageBitmap(SHOTS.file);
    const share = $("sp-share").checked;
    const body = { data: "data:image/jpeg;base64," + await shotJpeg(bmp, 2560), caption: $("sp-cap").value.trim(), share };
    if (share) { body.web = await shotJpeg(bmp, 1600, 680 * 1024); body.thumb = await shotJpeg(bmp, 420, 85 * 1024); }
    const r = await post("/api/map/shot", body);
    if (r.error) { msg.textContent = t(r.error); return; }
    closeShotPost();
    if (typeof loadGallery === "function") loadGallery();
    if (r.on_map) {
      shotToast(`📷 ${t("Posted on the map and added to your profile")}`);
      await loadShots();
    } else {
      shotToast(`📷 ${t("Added to your profile's gallery")}${r.map_error ? ` · ${t(r.map_error)}` : ""}`);
    }
  } catch (e) { msg.textContent = t("That picture couldn't be read"); }
  finally { SHOTS.busy = false; if ($("sp-go")) $("sp-go").disabled = !SHOTS.file; }
}
// paste a screenshot anywhere on the map page (not into a text box)
document.addEventListener("paste", (e) => {
  if (!document.body.classList.contains("view-map") || (e.target && e.target.matches && e.target.matches("input, textarea"))) return;
  const f = [...((e.clipboardData && e.clipboardData.files) || [])].find((x) => /^image\/(jpeg|png|webp)$/.test(x.type));
  if (!f || (!simConnected() && !$("shot-post-modal").classList.contains("show"))) return;
  e.preventDefault();
  if ($("shot-post-modal").classList.contains("show")) setShotFile(f); else openShotPost(f);
});
$("shot-post-modal").onclick = (e) => { if (e.target.id === "shot-post-modal") closeShotPost(); };

// ---- viewing one: the picture, who and where, and a heart
function openMapShot(id) {
  const i = SHOTS.list.findIndex((x) => x.id === id), s = SHOTS.list[i];
  if (!s) return;
  SHOTS.view = id;
  const v = $("shot-view");
  v.innerHTML = `${shotRoute(s) ? `<div class="sv-chip">✈ ${esc(shotRoute(s))}</div>` : ""}
    <div class="sv-frame"><img src="/api/map/shot/${s.id}/full" alt="">
      <button class="sv-nav l" id="sv-prev" ${i > 0 ? "" : "disabled"} title="${t("Newer")}">‹</button>
      <button class="sv-nav r" id="sv-next" ${i < SHOTS.list.length - 1 ? "" : "disabled"} title="${t("Older")}">›</button>
      <button class="sv-x" id="sv-x" title="${t("Close")}">✕</button></div>
    <div class="sv-foot">
      <div class="sv-who"><b>${esc(shotName(s))}</b><span>${esc(frWhen(s.created))}${s.on_ground ? "" : s.alt ? ` · ${Math.round(s.alt).toLocaleString()} ft` : ""}</span>
        ${s.caption ? `<div class="sv-cap">${esc(s.caption)}</div>` : ""}</div>
      ${s.mine ? `<button class="sv-link" id="sv-del">${t("Take it off the map")}</button>` : ""}
      <button class="sv-like ${s.liked ? "on" : ""}" id="sv-like" ${s.mine ? `disabled title="${t("Likes from other pilots")}"` : `title="${s.liked ? t("Unlike") : t("Like")}"`}>
        ${HEART_SVG}<span>${likesText(s.likes || 0)}</span></button></div>`;
  $("shot-view-modal").classList.add("show");
  $("sv-x").onclick = closeMapShot;
  $("sv-prev").onclick = () => openMapShot(SHOTS.list[i - 1].id);
  $("sv-next").onclick = () => openMapShot(SHOTS.list[i + 1].id);
  if (!s.mine) $("sv-like").onclick = async () => {
    const on = !s.liked;
    s.liked = on; s.likes = Math.max(0, (s.likes || 0) + (on ? 1 : -1));        // straight away; corrected by the answer
    openMapShot(s.id); drawShots();
    const r = await post(`/api/map/shot/${s.id}/like`, { like: on });
    if (r.error) { s.liked = !on; s.likes = Math.max(0, s.likes + (on ? -1 : 1)); shotToast(t(r.error)); }
    else { s.likes = r.likes; s.liked = r.liked; }
    if (SHOTS.view === s.id) openMapShot(s.id);
    drawShots();
  };
  if ($("sv-del")) $("sv-del").onclick = async () => {
    if (!confirm(t("Take this screenshot off the map? It stays in your profile's gallery."))) return;
    const r = await post(`/api/map/shot/${s.id}`, null, "DELETE");
    if (r.error) { shotToast(t(r.error)); return; }
    SHOTS.list = SHOTS.list.filter((x) => x.id !== s.id);
    closeMapShot(); drawShots();
  };
}
function closeMapShot() { $("shot-view-modal").classList.remove("show"); SHOTS.view = null; }
$("shot-view-modal").onclick = (e) => { if (e.target.id === "shot-view-modal") closeMapShot(); };
document.addEventListener("keydown", (e) => {
  if (e.target.matches("input, textarea, select")) return;
  if ($("shot-post-modal").classList.contains("show") && e.key === "Escape") closeShotPost();
  if (!$("shot-view-modal").classList.contains("show")) return;
  if (e.key === "Escape") closeMapShot();
  if (e.key === "ArrowLeft" && !$("sv-prev").disabled) $("sv-prev").click();
  if (e.key === "ArrowRight" && !$("sv-next").disabled) $("sv-next").click();
});
