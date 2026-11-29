// Public profile + live tracking page for Flare Premium pilots: https://<service>/p/<flare id>
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

export function profilePage(fid) {
  if (!fid) {
    return `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Flare pilot</title><style>body{margin:0;min-height:100vh;display:grid;place-items:center;background:#0f0f10;color:#ededef;
font:15px/1.5 "Segoe UI",system-ui,sans-serif;text-align:center;padding:16px}a{color:#ff7a00}</style></head>
<body><div><h1>No public profile here</h1><p>This Flare pilot doesn't have a public profile, or has switched it off.</p></div></body></html>`;
  }
  return `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Flare pilot ${esc(fid)}</title>
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">
<style>
:root { --bg:#0f0f10; --panel:#18181b; --panel2:#202023; --line:#2e2e33; --text:#ededef; --muted:#a1a1aa; --brand:#ff7a00; }
@media (prefers-color-scheme: light) { :root { --bg:#f6f6f7; --panel:#fff; --panel2:#f2f2f4; --line:#e3e3e7; --text:#18181b; --muted:#71717a; } }
* { box-sizing: border-box; } body { margin:0; background:var(--bg); color:var(--text); font:14px/1.45 "Segoe UI",system-ui,sans-serif; }
.wrap { max-width: 980px; margin: 0 auto; padding: 16px; }
.top { display:flex; gap:16px; align-items:center; background:var(--panel); border:1px solid var(--line); border-radius:14px; padding:18px; }
.av { width:64px; height:64px; border-radius:50%; display:grid; place-items:center; font-size:24px; font-weight:800; color:#fff; flex:none; }
h1 { margin:0; font-size:24px; display:flex; align-items:center; gap:8px; flex-wrap:wrap; }
.muted { color:var(--muted); }
.live { display:inline-block; padding:2px 10px; border-radius:99px; background:#16a34a; color:#fff; font-size:12px; font-weight:700; }
.grid { display:grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap:10px; margin:14px 0; }
.tile { background:var(--panel); border:1px solid var(--line); border-radius:12px; padding:12px 14px; }
.tile b { display:block; font-size:20px; } .tile small { color:var(--muted); text-transform:uppercase; font-size:10px; letter-spacing:.06em; }
#map { height: 380px; border-radius:14px; border:1px solid var(--line); margin:14px 0; background:var(--panel2); }
table { width:100%; border-collapse:collapse; background:var(--panel); border:1px solid var(--line); border-radius:12px; overflow:hidden; }
th, td { padding:9px 12px; text-align:left; border-bottom:1px solid var(--line); font-size:13px; } th { color:var(--muted); font-weight:600; }
footer { text-align:center; color:var(--muted); margin:22px 0; font-size:12px; } footer b { color:var(--brand); }
@media (max-width: 600px) { th:nth-child(4), td:nth-child(4) { display:none; } }
</style></head><body><div class="wrap">
<div class="top"><div class="av" id="av">✈</div><div><h1 id="name">Flare pilot</h1><div class="muted" id="sub"></div><div id="bio"></div></div></div>
<div id="livebox"></div><div id="map" hidden></div>
<div class="grid" id="tiles"></div>
<h3>Recent flights</h3><table><thead><tr><th>Route</th><th>Aircraft</th><th>Block</th><th>Distance</th><th>Landing</th></tr></thead><tbody id="recent"></tbody></table>
<footer>Tracked with <b>Flare</b> — landing analysis and live flight tracking for flight simulators</footer>
</div>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<script>
const FID = ${Number(fid)};
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const hm = (m) => \`\${Math.floor((m || 0) / 60)}h \${String(Math.round(m || 0) % 60).padStart(2, "0")}m\`;
const badge = '<svg width="22" height="22" viewBox="0 0 24 24"><title>Flare Premium</title><path d="M12 1.5l9.1 5.25v10.5L12 22.5l-9.1-5.25V6.75z" fill="#e6b422" stroke="#8a6a0a"/><path d="M6.8 15.6l-1-6.3 3.6 2.6L12 7.2l2.6 4.7 3.6-2.6-1 6.3z" fill="#fff8dc"/><rect x="6.8" y="16.3" width="10.4" height="1.6" rx=".5" fill="#fff8dc"/></svg>';
const plane = (hdg, color) => L.divIcon({ className: "", iconSize: [30, 30], iconAnchor: [15, 15], html: \`<svg width="30" height="30" viewBox="0 0 24 24" style="transform:rotate(\${hdg}deg)"><path fill="\${color}" stroke="rgba(0,0,0,.6)" d="M12 1.5c.8 0 1.3.9 1.3 2v5.6l8.2 4.6v2l-8.2-2.4v4.9l2.3 1.7V21L12 20l-3.6 1v-1.6l2.3-1.7v-4.9l-8.2 2.4v-2l8.2-4.6V3.5c0-1.1.5-2 1.3-2z"/></svg>\` });
let map, marker, trail;
async function load() {
  let d;
  try { d = await (await fetch("/v1/pilot/" + FID)).json(); } catch (e) { return; }
  if (d.error) return;
  const color = d.color || "#ff7a00", name = d.name || "Flare pilot " + FID;
  document.title = name + " · Flare";
  $("av").style.background = color; $("av").textContent = name.split(" ").map((w) => w[0]).join("").slice(0, 2).toUpperCase();
  $("name").innerHTML = \`<span style="color:\${esc(color)}">\${esc(name)}</span> \${badge}\`;
  $("sub").textContent = ["Flare ID " + FID, d.home ? "Home " + d.home : ""].filter(Boolean).join(" · ");
  $("bio").textContent = d.bio || "";
  const m = d.month, a = d.all;
  $("tiles").innerHTML = [["This month", hm(m.minutes)], ["Flights this month", m.flights], ["Rank this month", m.rank ? "#" + m.rank : "—"],
    ["All-time hours", hm(a.minutes)], ["All-time flights", a.flights], ["Distance flown", a.distance_nm.toLocaleString() + " nm"],
    ["Average landing", a.score ?? "—"], ["Smoothest landing", a.smooth_fpm ? "-" + a.smooth_fpm + " fpm" : "—"]]
    .map(([k, v]) => \`<div class="tile"><small>\${k}</small><b>\${v}</b></div>\`).join("");
  $("recent").innerHTML = d.recent.length ? d.recent.map((f) => \`<tr><td><b>\${esc(f.dep || "?")} → \${esc(f.arr || "?")}</b><br><span class="muted">\${new Date(f.ended).toLocaleDateString()}</span></td>
    <td>\${esc(f.type || "—")}</td><td>\${hm(f.block_min)}</td><td>\${Math.round(f.distance_nm)} nm</td><td>\${f.fpm != null ? f.fpm + " fpm" : "—"}\${f.score != null ? " · " + f.score : ""}</td></tr>\`).join("")
    : '<tr><td colspan="5" class="muted">No flights yet.</td></tr>';
  const L_ = d.live;
  $("livebox").innerHTML = L_ ? \`<p><span class="live">● LIVE</span> <b>\${esc(L_.callsign || "")}</b> \${esc(L_.type || "")}
    \${L_.dep || L_.arr ? esc((L_.dep || "?") + " → " + (L_.arr || "?")) : ""} · \${L_.on_ground ? "on the ground" : Math.round(L_.alt).toLocaleString() + " ft · " + Math.round(L_.gs) + " kt"}</p>\` : "";
  $("map").hidden = !L_;
  if (L_) {
    if (!map) {
      map = L.map("map", { worldCopyJump: true }).setView([L_.lat, L_.lon], 7);
      L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 18, attribution: "&copy; OpenStreetMap contributors" }).addTo(map);
      trail = L.polyline([], { color, weight: 3 }).addTo(map);
      marker = L.marker([L_.lat, L_.lon], { icon: plane(L_.hdg, color) }).addTo(map);
    }
    marker.setLatLng([L_.lat, L_.lon]).setIcon(plane(L_.hdg, color));
    trail.addLatLng([L_.lat, L_.lon]);
    map.panTo([L_.lat, L_.lon]);
    setTimeout(() => map.invalidateSize(), 50);
  }
}
load(); setInterval(load, 15000);
</script></body></html>`;
}
