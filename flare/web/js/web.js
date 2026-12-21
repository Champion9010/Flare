// Flare — the Web dock: a browser panel on the right for charts (Navigraph) and other sites. Classic script.
// In the desktop app each tab is a real Edge browser that Flare places over #wd-view (webpane.py): this file draws
// the toolbar and tabs and tells Flare where the web area is. In a plain browser tab it falls back to an <iframe>.
const WEB_LINKS = [            // [button, address, the name a saved tab of it gets]
  ["Navigraph Charts", "https://charts.navigraph.com/", "Charts"],
  ["SimBrief", "https://dispatch.simbrief.com/", "SimBrief"],
  ["ChartFox", "https://chartfox.org/", "ChartFox"],
  ["SkyVector", "https://skyvector.com/", "SkyVector"],
  ["VATSIM", "https://vatsim.net/", "VATSIM"],
];
const WEB_SAVED_MAX = 6;      // saved tabs each get a button on the map's right-edge bar, which only has so much room
const WEB = { tabs: [], active: "", open: false, width: 560, made: new Set(), sent: "" };

function webNative() { return !!(appInfo && appInfo.can_browser); }
let webWasNative = null;
// renderApp calls this: once Flare says whether it can show real browser tabs, (re)draw the dock
function webAppInfo() {
  const native = webNative();
  if (native === webWasNative) return;
  webWasNative = native; webRender();
  const t = webTab();
  if (WEB.open && t && t.url && (!native || !WEB.made.has(t.id))) webGo(t.url);
}
function webTab(id = WEB.active) { return WEB.tabs.find((t) => t.id === id); }
function webNewId() { return "t" + Date.now().toString(36) + Math.random().toString(36).slice(2, 6); }
function webSave() {
  try {
    localStorage.setItem("flare.web", JSON.stringify({ open: WEB.open, width: WEB.width, active: WEB.active,
      tabs: WEB.tabs.map((t) => ({ id: t.id, url: t.url || "", title: t.title || "", name: t.name || "" })) }));
  } catch (e) { /* storage full or off: the tabs just aren't kept */ }
}
function webLoad() {
  try {
    const s = JSON.parse(localStorage.getItem("flare.web") || "{}");
    WEB.tabs = (s.tabs || []).filter((t) => t && /^[\w-]{1,40}$/.test(t.id)).slice(0, 12);
    let saved = 0;
    for (const t of WEB.tabs) t.name = typeof t.name === "string" && saved < WEB_SAVED_MAX ? (saved++, t.name.slice(0, 16)) : "";
    WEB.active = webTab(s.active) ? s.active : (WEB.tabs[0] || {}).id || "";
    WEB.open = !!s.open; WEB.width = Math.max(320, +s.width || 560);
  } catch (e) { /* first run */ }
  if (!WEB.tabs.length) webAdd("https://charts.navigraph.com/", false);
}
function webHost(url) { try { return new URL(url).hostname.replace(/^www\./, ""); } catch (e) { return ""; } }

function webAdd(url = "", show = true) {
  const t = { id: webNewId(), url, title: url ? webHost(url) : "New tab" };
  WEB.tabs.push(t); WEB.active = t.id;
  if (show) { webRender(); webGo(url); }
  return t;
}
function webSelect(id) { WEB.active = id; webRender(); const t = webTab(); if (t && t.url && !WEB.made.has(id)) webGo(t.url); }
async function webClose(id) {
  const i = WEB.tabs.findIndex((t) => t.id === id);
  if (i < 0 || WEB.tabs[i].name) return;               // a saved tab stays until it's removed with ★
  WEB.tabs.splice(i, 1);
  if (WEB.made.delete(id)) post("/api/browser", { op: "close", id });
  if (!WEB.tabs.length) webAdd("", false);
  if (WEB.active === id) WEB.active = (WEB.tabs[i] || WEB.tabs[i - 1]).id;
  webRender();
  const t = webTab(); if (t && t.url && !WEB.made.has(t.id) && webNative()) webGo(t.url);
}

// open what was typed (or a link) in the active tab
async function webGo(text) {
  const t = webTab(); if (!t) return;
  text = String(text || "").trim();
  if (!text) { webRender(); return; }
  if (webNative()) {
    const r = await post("/api/browser", { op: "open", id: t.id, url: text });
    if (r.error) { webNote(r.error); return; }
    WEB.made.add(t.id);
    if (r.url) { t.url = r.url; if (!t.title || t.title === "New tab") t.title = webHost(r.url); }
  } else {
    const r = await post("/api/browser", { op: "address", text });
    if (!r.url) { webNote("Only web pages (http and https) open here."); return; }
    t.url = r.url; t.title = webHost(r.url);
  }
  webNote(""); webRender();
}
function webNote(msg) { $("wd-note").textContent = msg; $("wd-note").classList.toggle("show", !!msg); }

function webSavedCount() { return WEB.tabs.filter((x) => x.name).length; }

// saved tabs get their own buttons on the map's right-edge bar, under New Tab
function webRail() {
  const rail = $("side-rail"), nt = $("sr-web");
  if (!rail || !nt) return;
  rail.querySelectorAll(".sr-saved").forEach((b) => b.remove());
  const active = webTab();
  let after = nt;
  for (const x of WEB.tabs.filter((y) => y.name)) {
    const b = document.createElement("button");
    b.className = "sr-b sr-saved" + (WEB.open && x.id === WEB.active ? " on" : "");
    b.dataset.tab = x.id;
    b.title = `${x.name}: your saved tab (${webHost(x.url) || "web"})`;
    b.innerHTML = `<span class="sr-ic">${x.icon ? `<img src="${esc(x.icon)}" alt="">` : "🔖"}</span><span class="sr-l">${esc(x.name)}</span>`;
    after.after(b); after = b;
  }
  nt.classList.toggle("on", WEB.open && !!active && !active.name && !active.url);
}
// a saved tab's button: open the panel on it, or put the panel away when it's already showing
function webOpenSaved(id) {
  if (WEB.open && WEB.active === id) { webToggle(false); return; }
  WEB.active = id;
  webToggle(true);
}
// New Tab on the right-edge bar: a fresh, empty tab (an empty one that's already there is reused); again to put it away
function webNewTab() {
  const t = webTab();
  if (WEB.open && t && !t.name && !t.url) { webToggle(false); return; }
  const blank = WEB.tabs.find((x) => !x.name && !x.url);
  if (blank) WEB.active = blank.id; else webAdd("", false);
  webToggle(true);
  $("wd-url").focus();
}

function webDefaultName(t) {
  const host = webHost(t.url);
  const link = WEB_LINKS.find(([, url]) => webHost(url) === host);
  if (link) return link[2];
  const title = String(t.title || "").trim();
  return (title && title !== host ? title : host.split(".").slice(-2, -1)[0] || host || "Saved").slice(0, 16);
}
function webSaveForm(show) {
  const f = $("wd-saveform");
  if (f.hidden === !show) return;
  f.hidden = !show;
  if (show) { $("wd-name").value = webDefaultName(webTab()); $("wd-name").focus(); $("wd-name").select(); }
  webLayout();
}
function webSaveTab() {
  const t = webTab(); if (!t) return;
  if (t.name) { t.name = ""; webRender(); return; }                    // ★: no longer saved, it's an ordinary tab again
  if (!t.url) return;
  if (webSavedCount() >= WEB_SAVED_MAX) { webNote(`You can save up to ${WEB_SAVED_MAX} tabs. Remove one (★) first.`); return; }
  webSaveForm($("wd-saveform").hidden);
}

function webRender() {
  const t = webTab(), native = webNative();
  document.body.classList.toggle("web-open", WEB.open);
  document.documentElement.style.setProperty("--dock-w", WEB.width + "px");
  $("btn-web").classList.toggle("on", WEB.open);
  $("wd-tabs").innerHTML = WEB.tabs.map((x) => `<div class="wd-tab${x.id === WEB.active ? " on" : ""}${x.name ? " saved" : ""}" data-id="${esc(x.id)}" title="${esc(x.url || x.title)}">
      ${x.icon ? `<img src="${esc(x.icon)}" alt="">` : `<i>${x.loading ? "◌" : "🌐"}</i>`}<span>${esc(x.name || x.title || webHost(x.url) || "New tab")}</span>
      ${x.name ? `<b class="wd-star" title="Saved tab: press ★ above to remove it">★</b>`
               : `<button class="wd-x" data-close="${esc(x.id)}" title="Close tab">×</button>`}</div>`).join("")
    + `<button class="wd-new" id="wd-new" title="New tab">+</button>`;
  webRail();
  const save = $("wd-save");
  save.textContent = t && t.name ? "★" : "☆";
  save.classList.toggle("saved", !!(t && t.name));
  save.disabled = !(t && (t.url || t.name));
  save.title = t && t.name ? `Remove "${t.name}" from your saved tabs (the page stays open as an ordinary tab)`
    : webSavedCount() >= WEB_SAVED_MAX ? `You can save up to ${WEB_SAVED_MAX} tabs: remove one (★) to save this one`
    : "Save this tab: it gets its own button on the bar at the map's right edge and stays until you remove it";
  if (!t || t.name || !t.url) webSaveForm(false);
  if (document.activeElement !== $("wd-url")) $("wd-url").value = (t && t.url) || "";
  $("wd-back").disabled = !(t && t.back); $("wd-fwd").disabled = !(t && t.forward);
  $("wd-reload").disabled = $("wd-ext").disabled = !(t && t.url);
  const blank = !t || !t.url;
  $("wd-start").style.display = blank ? "" : "none";
  const fr = $("wd-frame"), frame = WEB.open && !native && !blank && webWasNative !== null;   // only once the panel is open, and Flare has said which
  fr.style.display = frame ? "" : "none";
  if (frame && fr.dataset.src !== t.url) { fr.dataset.src = t.url; fr.src = t.url; }
  if (!native && blank && fr.dataset.src) { fr.dataset.src = ""; fr.removeAttribute("src"); }
  $("wd-view").classList.toggle("native", native);
  webSave(); webLayout();
}

// where the web area is, so the desktop app can put the tab's browser there (only when it can be seen)
let webLayoutQueued = false;
function webLayout() {
  if (!webNative() || webLayoutQueued) return;
  webLayoutQueued = true;
  requestAnimationFrame(() => { webLayoutQueued = false; webPlace(); });
}
function webPlace() {
  const t = webTab(), r = $("wd-view").getBoundingClientRect();
  const covered = !!document.querySelector(".modal.show, .overlay.show, #share.show");
  const visible = WEB.open && !!t && !!t.url && WEB.made.has(t.id) && !covered && r.width > 0 && r.height > 0;
  const msg = { op: "layout", id: WEB.active, visible, dpr: window.devicePixelRatio || 1,
    rect: { x: r.left, y: r.top, w: r.width, h: r.height } };
  const key = JSON.stringify(msg);
  if (key === WEB.sent) return;
  WEB.sent = key; post("/api/browser", msg);
}

function webEvents(es) {
  es.addEventListener("browser", (e) => {
    const d = JSON.parse(e.data);
    let t = webTab(d.id);
    if (d.opened) {                    // a page opened a new window: it's a new tab, shown straight away
      if (!t) { t = { id: d.id, url: d.url || "", title: webHost(d.url) }; WEB.tabs.push(t); }
      WEB.made.add(d.id); WEB.active = d.id;
      if (!WEB.open) { WEB.open = true; webRefit(); }
    }
    if (!t) return;
    if (d.error) webNote(d.error);
    for (const k of ["url", "title", "back", "forward", "icon", "loading"]) if (d[k] !== undefined) t[k] = d[k];
    if (t.url === "about:blank") t.url = "";
    webRender();
  });
}

// the map and other pages change width with the panel: tell them (Leaflet redraws its tiles on a window resize)
function webRefit() {
  requestAnimationFrame(() => {
    window.dispatchEvent(new Event("resize"));
    if (typeof MAP !== "undefined" && MAP && MAP.map) MAP.map.invalidateSize();
  });
}
function webToggle(open = !WEB.open) {
  const was = WEB.open;
  WEB.open = open; webRender();
  if (was !== open) webRefit();
  const t = webTab();
  if (open && t && t.url && !WEB.made.has(t.id)) webGo(t.url);
  if (open && t && !t.url) $("wd-url").focus();
}

// ---- wiring
$("btn-web").onclick = () => webToggle();
if ($("sr-web")) $("sr-web").onclick = () => webNewTab();     // the same panel from the bar on the map's right edge
if ($("side-rail")) $("side-rail").addEventListener("click", (e) => {
  const b = e.target.closest(".sr-saved"); if (b) webOpenSaved(b.dataset.tab);
});
$("wd-save").onclick = () => webSaveTab();
$("wd-save-no").onclick = () => webSaveForm(false);
$("wd-saveform").onsubmit = (e) => {
  e.preventDefault();
  const t = webTab(), name = $("wd-name").value.replace(/\s+/g, " ").trim().slice(0, 16);
  if (!t || !t.url || !name) { $("wd-name").focus(); return; }
  t.name = name; webSaveForm(false); webNote(""); webRender();
};
$("wd-name").onkeydown = (e) => { if (e.key === "Escape") webSaveForm(false); };
$("wd-hide").onclick = () => webToggle(false);
$("wd-form").onsubmit = (e) => { e.preventDefault(); $("wd-url").blur(); webGo($("wd-url").value); };
$("wd-url").onfocus = () => $("wd-url").select();
$("wd-back").onclick = () => post("/api/browser", { op: "back", id: WEB.active });
$("wd-fwd").onclick = () => post("/api/browser", { op: "forward", id: WEB.active });
$("wd-reload").onclick = () => {
  const t = webTab(); if (!t || !t.url) return;
  if (webNative()) post("/api/browser", { op: "reload", id: t.id });
  else { $("wd-frame").src = t.url; }
};
$("wd-ext").onclick = () => { const t = webTab(); if (t && t.url) post("/api/browser", { op: "external", url: t.url }); };
$("wd-tabs").onclick = (e) => {
  const x = e.target.closest("[data-close]");
  if (x) { e.stopPropagation(); webClose(x.dataset.close); return; }
  if (e.target.closest("#wd-new")) { webAdd(""); $("wd-url").focus(); return; }
  const tab = e.target.closest(".wd-tab"); if (tab) webSelect(tab.dataset.id);
};
$("wd-tabs").onauxclick = (e) => { const tab = e.target.closest(".wd-tab"); if (e.button === 1 && tab) webClose(tab.dataset.id); };
$("wd-links").innerHTML = WEB_LINKS.map(([name, url]) => `<button class="btn" data-url="${esc(url)}">${esc(name)}</button>`).join("");
$("wd-links").onclick = (e) => { const b = e.target.closest("[data-url]"); if (b) webGo(b.dataset.url); };

// drag the left edge to resize; the page's browser can't follow the mouse, so it hides while dragging
$("wd-grip").onpointerdown = (e) => {
  e.preventDefault();
  const grip = $("wd-grip"); grip.setPointerCapture(e.pointerId);
  document.body.classList.add("web-resizing");
  const max = () => Math.max(320, window.innerWidth - 72 - 360);
  grip.onpointermove = (m) => {
    WEB.width = Math.round(Math.min(max(), Math.max(320, window.innerWidth - m.clientX)));
    document.documentElement.style.setProperty("--dock-w", WEB.width + "px");
  };
  grip.onpointerup = () => {
    grip.onpointermove = grip.onpointerup = null;
    document.body.classList.remove("web-resizing");
    webRender(); webRefit();                             // the map and charts fit the new width
  };
};

new ResizeObserver(() => webLayout()).observe($("wd-view"));
window.addEventListener("resize", () => webLayout());
// a dialog over the dock hides the tab's browser (it would sit on top of the dialog otherwise)
new MutationObserver(() => webLayout()).observe(document.body, { subtree: true, attributes: true, attributeFilter: ["class"] });
webLoad();
webRender();
