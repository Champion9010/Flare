// Flare — badges, replay, stats, backup, theme. Classic script: shares globals with the other files in js/.
// ------------------------------------------------------------------ badges
const TIER = { bronze: "#cd7f32", silver: "#c0c7d0", gold: "#ffd34d", platinum: "#8be9ff" };
let badges = { earned: 0, total: 0, items: [], milestones: [], events: [], streak: null };
async function loadBadges() {
  try { badges = await (await fetch("/api/achievements")).json(); } catch (e) {}
  badges.milestones = badges.milestones || []; badges.events = badges.events || [];
  renderHome();
  if (document.body.classList.contains("view-badges")) renderBadges();
  if (typeof renderFlightCard === "function" && typeof FC !== "undefined" && !FC.holding) renderFlightCard();
}
const fmtDay = (d) => d ? new Date(d.slice(0, 10) + "T12:00:00Z").toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" }) : "";
// a milestone's name and the description of one of its levels (n = that level's number), translated
function msText(id, name, one, many, n) {
  const x = LANG !== "en" && (I18N_BADGES[LANG] || {})[id];
  if (x && x.length === 3) [name, one, many] = x;
  return { name, desc: n === 1 ? one : (many || "").replace("{n}", Number(n).toLocaleString()) };
}
// a level unlock ("landings:3") as a badge: the milestone's name and that level's description
function tLevel(b) {
  if (!b.milestone) return tBadge(b);
  const m = (badges.milestones || []).find((x) => x.id === b.milestone) || {};
  const tx = msText(b.milestone, b.name, m.one || b.desc, m.many || b.desc, b.target);
  return { ...b, name: `${tx.name} · ${t("Level")} ${b.level}`, desc: m.one ? tx.desc : b.desc };
}
function srcLink(b) {
  return b.ev_id ? ` · <a data-src="${b.ev_type}:${b.ev_id}">${b.ev_type === "departure" ? t("departure") : t("landing")} #${b.ev_id}</a>` : "";
}
function badgeCard(b) {
  b = tBadge(b);
  const pct = b.target && !b.unlocked_at ? Math.round(100 * (b.progress || 0) / b.target) : null;
  return `<div class="badge ${b.unlocked_at ? "" : "locked"}" style="--tier:${TIER[b.tier]}" title="${esc(t(b.tier))}">
    <div class="bi">${b.icon}</div><b>${esc(b.name)}</b><div class="bd">${esc(b.desc)}</div>
    ${b.unlocked_at ? `<div class="bm">${t("Earned")} ${esc(b.unlocked_at.replace("T", " ").slice(0, 16))}${srcLink(b)}</div>`
      : pct !== null ? `<div class="bp"><div style="width:${pct}%"></div></div><div class="bm">${b.progress || 0} / ${b.target}</div>` : ""}
  </div>`;
}
// a milestone badge: its level, progress to the next level, and a pip for each level
function milestoneCard(m) {
  const cur = msText(m.id, m.name, m.one, m.many, m.level ? m.levels[m.level - 1] : m.levels[0]);
  const nxt = m.next ? msText(m.id, m.name, m.one, m.many, m.next) : null;
  const pct = m.next ? Math.round(100 * (m.progress || 0)) : 100;
  const unit = m.id === "streak" ? ` ${t("days in a row (best)")}` : "";
  return `<div class="badge ms ${m.level ? "" : "locked"}" style="--tier:${TIER[m.tier]}">
    <div class="bi">${m.icon}${m.level ? `<i class="lv">${m.level}</i>` : ""}</div>
    <b>${esc(cur.name)}</b>
    <div class="bd">${m.level ? `${t("Level")} ${m.level} ${t("of")} ${m.max_level} · ${esc(cur.desc)}` : esc(cur.desc)}</div>
    ${nxt ? `<div class="bp"><div style="width:${pct}%"></div></div>
      <div class="bm">${Number(m.value).toLocaleString()} / ${Number(m.next).toLocaleString()}${unit}${m.level ? ` · ${t("Next")}: ${esc(nxt.desc)}` : ""}</div>`
      : `<div class="bm">${Number(m.value).toLocaleString()}${unit} · ${t("Every level earned")}</div>`}
    <div class="lvpips">${m.unlocks.map((u) => {
      const tx = msText(m.id, m.name, m.one, m.many, u.target);
      return `<span class="${u.unlocked_at ? "on" : ""}" style="--tier:${TIER[u.tier]}" title="${t("Level")} ${u.level} · ${esc(tx.desc)}${u.unlocked_at ? " · " + t("Earned") + " " + esc(fmtDay(u.unlocked_at)) : ""}"${u.ev_id ? ` data-src="${u.ev_type}:${u.ev_id}"` : ""}></span>`;
    }).join("")}</div>
  </div>`;
}
function tEvent(e) {
  const x = LANG !== "en" && (I18N_BADGES[LANG] || {})[e.id];
  return x ? { ...e, name: x[0], desc: x[1] } : e;
}
// a seasonal event: what it asks, how far you are, and when it ends
function eventCard(e) {
  e = tEvent(e);
  const bar = (k, label) => {
    const p = e[k], pct = Math.min(100, Math.round(100 * p.have / p.need));
    return `<div class="evbar"><div class="flex"><span class="grow">${t(label)}</span><b>${Math.min(p.have, p.need)} / ${p.need}</b></div>
      <div class="bp"><div style="width:${pct}%"></div></div></div>`;
  };
  const last = new Date(new Date(e.end + "T00:00:00Z") - 86400000).toISOString().slice(0, 10);
  return `<div class="badge ev ${e.unlocked_at ? "" : "locked"}" style="--tier:${TIER[e.tier]}">
    <div class="bi">${e.icon}</div><b>${esc(e.name)}</b><div class="bd">${esc(e.desc)}</div>
    ${e.unlocked_at ? `<div class="bm">${t("Earned")} ${esc(e.unlocked_at.replace("T", " ").slice(0, 16))}${srcLink(e)} · ${t("This badge is yours to keep.")}</div>`
      : `${bar("airports", "Airports")}${bar("countries", "Countries")}
         <div class="bm">${e.running ? `${t("Runs until")} ${esc(fmtDay(last))}` : `${t("Starts")} ${esc(fmtDay(e.start))}`} · ${t("Unlocks as soon as you land the last one.")}</div>`}
    ${e.airports.list.length ? `<div class="bm evaps">${e.airports.list.map(esc).join(" · ")}</div>` : ""}
  </div>`;
}
function renderBadges() {
  const cats = [];
  badges.items.forEach((b) => { if (!cats.includes(b.category)) cats.push(b.category); });
  const pct = badges.total ? Math.round(100 * badges.earned / badges.total) : 0;
  const ms = badges.milestones, st = badges.streak;
  const lv = ms.reduce((a, m) => a + m.level, 0), lvAll = ms.reduce((a, m) => a + m.max_level, 0);
  $("badges").innerHTML = `<div class="hello">${t("Badges")}</div>
    <div class="hello-sub">${badges.earned} ${t("of")} ${badges.total} ${t("earned — earned automatically from your landings and departures.")}</div>
    <div class="bprog"><div style="width:${pct}%"></div></div>
    ${st && st.best ? `<div class="bstreak">🔥 <b>${st.current}</b> ${st.current === 1 ? t("day streak") : t("days in a row")}${st.current ? "" : ` — ${t("land today to start a new one")}`}
      <span class="sub">· ${t("best")} ${st.best}</span></div>` : ""}
    ${badges.events.length ? `<div class="bcat"><h3>${t("Events")}</h3><div class="bgrid ev">${badges.events.map(eventCard).join("")}</div></div>` : ""}
    ${ms.length ? `<div class="bcat"><h3>${t("Milestones")} · ${t("level")} ${lv}/${lvAll}</h3>
      <div class="bgrid">${ms.slice().sort((a, b) => (b.level > 0) - (a.level > 0)).map(milestoneCard).join("")}</div></div>` : ""}
    ${cats.map((c) => {
      const list = badges.items.filter((b) => b.category === c).sort((a, b) => (!!b.unlocked_at) - (!!a.unlocked_at));
      return `<div class="bcat"><h3>${esc(t(c))} · ${list.filter((b) => b.unlocked_at).length}/${list.length}</h3>
        <div class="bgrid">${list.map(badgeCard).join("")}</div></div>`;
    }).join("")}`;
  $("badges").querySelectorAll("[data-src]").forEach((a) => a.onclick = () => {
    const [k, id] = a.dataset.src.split(":");
    k === "departure" ? openDeparture(+id) : openLanding(+id);
  });
}
// everything you've earned, newest first: one-off badges, milestone levels and events
function earnedList() {
  const out = badges.items.filter((b) => b.unlocked_at).map(tBadge);
  badges.milestones.forEach((m) => m.unlocks.filter((u) => u.unlocked_at).forEach((u) => out.push(tLevel({
    ...u, id: `${m.id}:${u.level}`, milestone: m.id, name: m.name, icon: m.icon, desc: "" }))));
  badges.events.filter((e) => e.unlocked_at).forEach((e) => out.push(tEvent(e)));
  return out.sort((a, b) => (b.unlocked_at > a.unlocked_at ? 1 : -1));
}
function badgesTile() {
  if (!badges.total) return "";
  const earned = earnedList();
  // next up: the milestone closest to its next level, else the one-off badge closest to done
  const m = badges.milestones.filter((x) => x.next).sort((a, b) => b.progress - a.progress)[0];
  const one = badges.items.filter((b) => !b.unlocked_at && b.target)
    .map((b) => ({ ...tBadge(b), f: (b.progress || 0) / b.target })).sort((a, b) => b.f - a.f)[0];
  const next = m ? { icon: m.icon, name: msText(m.id, m.name, m.one, m.many, m.next).name + ` · ${t("Level")} ${m.level + 1}`, progress: m.value, target: m.next } : one;
  const ev = badges.events.find((e) => e.running && !e.unlocked_at);
  return `<div class="tile"><h3>${t("Badges")}</h3>
    <div class="flex"><div class="grow"><b style="font-size:22px">${badges.earned}</b> <span class="sub">${t("of")} ${badges.total} ${t("earned")}</span></div>
      <button class="btn" id="home-badges">${t("View all")}</button></div>
    ${earned.length ? `<div class="bmini">${earned.slice(0, 8).map((b) => `<span style="--tier:${TIER[b.tier]}" title="${esc(b.name)} — ${esc(b.desc)}">${b.icon}</span>`).join("")}</div>`
      : `<div class="msg" style="margin-top:6px">${t("Land or take off to earn your first badge.")}</div>`}
    ${next ? `<div class="msg" style="margin-top:10px">${t("Next up")}: <b>${next.icon} ${esc(next.name)}</b> — ${Number(next.progress || 0).toLocaleString()} / ${Number(next.target).toLocaleString()}</div>` : ""}
    ${ev ? `<div class="msg" style="margin-top:6px">${ev.icon} <b>${esc(tEvent(ev).name)}</b> — ${Math.min(ev.airports.have, ev.airports.need)}/${ev.airports.need} ${t("airports")}, ${Math.min(ev.countries.have, ev.countries.need)}/${ev.countries.need} ${t("countries")}</div>` : ""}
  </div>`;
}
function badgeToast(list) {
  list.forEach((b0, i) => setTimeout(() => {
    const b = b0.event ? tEvent(b0) : tLevel(b0);
    const el = document.createElement("div");
    el.className = "bt"; el.style.setProperty("--tier", TIER[b.tier]);
    el.innerHTML = `<div class="bi">${b.icon}</div><div><small>${b0.level ? t("New level") : t("Badge unlocked")} · ${esc(t(b.tier))}</small><b>${esc(b.name)}</b><div class="sub">${esc(b.desc)}</div></div>`;
    el.onclick = async () => { await loadBadges(); showView("badges"); };
    $("btoast").appendChild(el);
    setTimeout(() => el.remove(), 9000);
  }, 2500 + i * 900));
}
const TIP_ICON = { good: "✅", tip: "💡", warn: "⚠️" };
function coachingSection(r) {
  const tips = r.coaching || [];
  const ac = r.aircraft_class;
  if (!tips.length && !ac) return "";
  return `<div class="section"><h3>${t("Coaching")}${ac ? ` · ${esc(t(ac.label))}${ac.auto ? "" : " (" + t("set in Settings") + ")"}` : ""}</h3>
    <div class="gates">${tips.length ? tips.map((tp) => `<div class="gate tip-${tp.level}"><span style="flex:none">${TIP_ICON[tp.level] || "💡"}</span><div>${esc(tTip(tp))}</div></div>`).join("")
      : `<div class="gate"><span>✅</span><div>Nothing to improve on this one — well flown.</div></div>`}</div></div>`;
}
// an overweight landing against its OFP: what was heavier than planned (overweight.py)
const OW_ROWS = { zfw: "Zero fuel weight", takeoff_fuel: "Take-off fuel", tow: "Take-off weight", burn: "Trip fuel burned",
  landing_fuel: "Fuel at landing", ldw: "Landing weight" };
function overweightSection(r) {
  const o = r.overweight_why; if (!o || !(o.reasons || []).length) return "";
  const w = (v) => fmtW(v, o.unit);
  // burning less than planned makes you heavier, so that row's colours are the other way round
  const row = (x) => { const d = x.actual - x.plan, bad = x.k === "burn" ? d < 0 : d > 0;
    return `<tr${x.k === "ldw" ? ` class="ow-sum"` : ""}><td>${esc(t(OW_ROWS[x.k] || x.k))}</td><td class="r">${w(x.plan)}</td><td class="r">${w(x.actual)}</td>
      <td class="r ${bad ? "ofp-bad" : "ofp-ok"}">${fmtW(d, o.unit, true)}</td></tr>`; };
  return `<div class="section ow-why"><h3>${esc(t("Why it was overweight"))} · ${esc(t("OFP"))}${o.flight ? " " + esc(o.flight) : ""}</h3>
    <div class="gates">${o.reasons.map((tp) => `<div class="gate tip-${tp.level === "warn" ? "warn" : "tip"}"><span style="flex:none">⚖️</span><div>${esc(tTip(tp))}</div></div>`).join("")}</div>
    <table class="ow-table"><thead><tr><th></th><th class="r">${esc(t("OFP"))}</th><th class="r">${esc(t("Actual"))}</th><th class="r">${esc(t("Difference"))}</th></tr></thead>
      <tbody>${(o.rows || []).map(row).join("")}
      <tr><td>${esc(t("Maximum landing weight"))}</td><td class="r">${w(o.max)}</td><td></td><td class="r ofp-bad">${esc(t("{0} over").replace("{0}", w(o.over_by)))}</td></tr></tbody></table></div>`;
}
function weatherSection(r) {
  const w = r.weather; if (!w) return "";
  const chips = [w.gust_kt ? `🌀 ${t("gusting")} ${w.gust_kt} kt` : null, w.visibility_m !== null ? `👁 ${w.visibility_m >= 9999 ? "10 km+" : (w.visibility_m / 1000).toFixed(1) + " km"}` : null,
    w.temp_c !== null ? `🌡 ${fmt(w.temp_c)}°C` : null, w.qnh_hpa ? `QNH ${w.qnh_hpa}` : null,
    w.precip === "RA" ? `🌧 ${t("rain")}` : w.precip === "SN" ? `❄ ${t("snow")}` : null, w.in_cloud ? `☁ ${t("in cloud")}` : null].filter(Boolean);
  return `<div class="section"><h3>Weather at touchdown</h3><div class="metar">${esc(w.metar)}</div>
    ${chips.length ? `<div class="wxchips">${chips.map((c) => `<span>${esc(c)}</span>`).join("")}</div>` : ""}</div>`;
}
function bestsSection(r) {
  const b = r.personal_bests || []; if (!b.length) return "";
  return `<div class="section"><h3>Personal best!</h3><div class="gates">${b.map((x) =>
    `<div class="gate pb"><span>🏅</span><div>New ${esc(x.what)}: <b>${esc(x.value)}</b> <span class="sub">(was ${esc(x.previous)})</span></div></div>`).join("")}</div></div>`;
}
function pbToast(r) {
  (r.personal_bests || []).forEach((b, i) => setTimeout(() => {
    const el = document.createElement("div");
    el.className = "bt"; el.style.setProperty("--tier", "#ff7a00");
    el.innerHTML = `<div class="bi">🏅</div><div><small>Personal best</small><b>New ${esc(b.what)}</b><div class="sub">${esc(b.value)} (was ${esc(b.previous)})</div></div>`;
    $("btoast").appendChild(el); setTimeout(() => el.remove(), 9000);
  }, 1500 + i * 900));
}
function earnedSection(r) {
  const list = r.badges_earned || [];
  if (!list.length) return "";
  return `<div class="section"><h3>Badges earned</h3><div class="bmini">${list.map((b) => b.event ? tEvent(b) : tLevel(b)).map((b) =>
    `<span style="--tier:${TIER[b.tier]};width:auto;border-radius:18px;padding:0 10px 0 6px;gap:6px;display:flex;font-size:13px">${b.icon} ${esc(b.name)}</span>`).join("")}</div></div>`;
}

// ------------------------------------------------------------------ replay
const RP = { r: null, t0: 0, t1: 0, t: 0, playing: false, last: 0, zoom: false, idx: [] };
function rpSeries(r) {
  const p = r.profile, dep = r.type === "departure";
  return { t: p.t, h: dep ? p.hab : p.hat, vs: p.vs, ias: p.ias, gs: p.gs, pitch: p.pitch, bank: p.bank,
           g: p.g || null, along: p.along, cross: p.cross, dep };
}
function rpAt(S, key, t) {
  const ts = S.t, ys = S[key];
  if (!ys) return null;
  let lo = 0, hi = ts.length - 1;
  if (t <= ts[0]) return ys[0];
  if (t >= ts[hi]) return ys[hi];
  while (hi - lo > 1) { const m = (lo + hi) >> 1; ts[m] <= t ? lo = m : hi = m; }
  const a = ys[lo], b = ys[hi];
  if (a === null || b === null) return a ?? b;
  return a + (b - a) * (t - ts[lo]) / (ts[hi] - ts[lo] || 1);
}
function openReplay(r) {
  if (!r || !r.profile || !r.profile.t) return;
  RP.r = r; RP.S = rpSeries(r); RP.zoom = false; RP.playing = false;
  const S = RP.S;
  RP.t0 = Math.max(S.t[0], S.dep ? -((r.roll && r.roll.time_s) || 40) - 3 : -90);
  RP.t1 = Math.min(S.t.at(-1), S.dep ? 40 : 15);
  RP.t = RP.t0;
  $("rp-title").textContent = S.dep ? `Takeoff replay · ${r.runway ? r.runway.airport + " " + r.runway.ident : ""}`
                                     : `Approach replay · ${r.runway ? r.runway.airport + " " + r.runway.ident : ""}`;
  $("rp-zoom").textContent = S.dep ? "Rotation" : "Final 30 s";
  $("replay").classList.add("show");
  $("rp-play").textContent = "▶";
  requestAnimationFrame(() => rpDraw());
}
function rpWindow() {
  const S = RP.S;
  if (!RP.zoom) return [RP.t0, RP.t1];
  return S.dep ? [-12, 12] : [-30, Math.min(RP.t1, 8)];
}
function rpPlane(ctx, x, y, deg, color, size = 22) {
  ctx.save(); ctx.translate(x, y); ctx.rotate(-deg * Math.PI / 180);
  ctx.fillStyle = color; ctx.beginPath();
  ctx.moveTo(size, 0); ctx.quadraticCurveTo(size * 0.8, -size * 0.18, size * 0.3, -size * 0.16);
  ctx.lineTo(-size * 0.75, -size * 0.12); ctx.lineTo(-size, -size * 0.55); ctx.lineTo(-size * 1.05, -size * 0.55);
  ctx.lineTo(-size * 0.95, size * 0.1); ctx.lineTo(size * 0.6, size * 0.14); ctx.closePath(); ctx.fill();
  ctx.fillStyle = "rgba(0,0,0,.35)"; ctx.fillRect(-size * 0.2, size * 0.02, size * 0.45, size * 0.09);
  ctx.restore();
}
function rpDraw() {
  const r = RP.r, S = RP.S, [w0, w1] = rpWindow(), t = Math.max(w0, Math.min(w1, RP.t));
  const useDist = !!S.along, xOf = (tt) => useDist ? rpAt(S, "along", tt) : tt;
  const ids = S.t.map((tt, i) => i).filter((i) => S.t[i] >= w0 && S.t[i] <= w1);
  const xs = ids.map((i) => useDist ? S.along[i] : S.t[i]);
  let X0 = Math.min(...xs), X1 = Math.max(...xs);
  if (X1 - X0 < 1) X1 = X0 + 1;
  const hmax = Math.max(60, ...ids.map((i) => S.h[i])) * 1.15;
  // ---- side view
  {
    const { ctx, w, h } = setup($("rp-side"));
    const pad = { l: 50, r: 20, t: 16, b: 34 };
    const X = (v) => pad.l + (v - X0) / (X1 - X0) * (w - pad.l - pad.r);
    const Y = (v) => h - pad.b - Math.max(0, v) / hmax * (h - pad.t - pad.b);
    ctx.fillStyle = "#2a2a2f"; ctx.fillRect(0, Y(0), w, h - Y(0));                          // ground
    if (useDist && r.runway) {                                                             // runway + threshold
      const L = (r.runway.length_ft || 8000) - (r.runway.displaced_ft || 0);
      const ra = S.dep ? 0 : 0, rb = S.dep ? r.runway.length_ft : L;
      ctx.fillStyle = "#3f3f46"; ctx.fillRect(X(Math.max(ra, X0)), Y(0) - 3, Math.max(0, X(Math.min(rb, X1)) - X(Math.max(ra, X0))), 6);
      if (!S.dep && X0 < 0 && X1 > 0) { ctx.fillStyle = "#fff"; ctx.fillRect(X(0) - 1, Y(0) - 8, 3, 11);
        ctx.fillStyle = "#cfd8e3"; ctx.font = "11px system-ui"; ctx.textAlign = "center"; ctx.fillText("THR", X(0), Y(0) + 18); }
      if (!S.dep) {                                                                        // glidepath to the 984 ft (300 m) aim point
        const tan3 = Math.tan(gpDeg(r) * Math.PI / 180);
        ctx.setLineDash([6, 6]); ctx.strokeStyle = "rgba(255,255,255,.35)"; ctx.beginPath();
        ctx.moveTo(X(X0), Y((AIM_FT - X0) * tan3)); ctx.lineTo(X(Math.min(AIM_FT, X1)), Y(Math.max(0, (AIM_FT - Math.min(AIM_FT, X1)) * tan3))); ctx.stroke();
        ctx.setLineDash([]);
      }
    }
    ctx.fillStyle = "#a1a1aa"; ctx.font = "11px system-ui"; ctx.textAlign = "right";
    nice(0, hmax, 4).forEach((v) => { ctx.fillText(`${v} ft`, pad.l - 6, Y(v) + 4); });
    ctx.textAlign = "center";
    nice(X0, X1, 6).forEach((v) => ctx.fillText(useDist ? `${(v / 6076).toFixed(1)} nm` : `${v}s`, X(v), h - 10));
    // flown path so far (bright) and remaining (faint)
    const past = ids.filter((i) => S.t[i] <= t), future = ids.filter((i) => S.t[i] >= t);
    ctx.lineWidth = 2;
    ctx.strokeStyle = "rgba(255,255,255,.18)"; ctx.beginPath();
    future.forEach((i, k) => { const px = X(useDist ? S.along[i] : S.t[i]), py = Y(S.h[i]); k ? ctx.lineTo(px, py) : ctx.moveTo(px, py); }); ctx.stroke();
    ctx.strokeStyle = "#ffa21a"; ctx.beginPath();
    past.forEach((i, k) => { const px = X(useDist ? S.along[i] : S.t[i]), py = Y(S.h[i]); k ? ctx.lineTo(px, py) : ctx.moveTo(px, py); }); ctx.stroke();
    ctx.lineWidth = 1;
    const cx = X(xOf(t)), cy = Y(rpAt(S, "h", t));
    rpPlane(ctx, cx, cy - 4, rpAt(S, "pitch", t) || 0, "#ffffff", 20);
    if (!S.dep && t >= 0 && t < 3) { ctx.fillStyle = "#3fcf6a"; ctx.font = "bold 13px system-ui"; ctx.fillText(window.t("TOUCHDOWN"), cx, cy - 26); }
    if (S.dep && t >= 0 && t < 3) { ctx.fillStyle = "#3fcf6a"; ctx.font = "bold 13px system-ui"; ctx.fillText(window.t("LIFTOFF"), cx, cy - 26); }
  }
  // ---- top view
  {
    const { ctx, w, h } = setup($("rp-top"));
    const pad = { l: 50, r: 20 };
    const X = (v) => pad.l + (v - X0) / (X1 - X0) * (w - pad.l - pad.r);
    const width = (r.runway && r.runway.width_ft) || 150, Y = (c) => h / 2 + Math.max(-1.6, Math.min(1.6, c / (width / 2))) * (h / 2 - 14) / 1.6;
    if (useDist && r.runway) {
      const L = S.dep ? r.runway.length_ft : (r.runway.length_ft - (r.runway.displaced_ft || 0));
      const a = X(Math.max(0, X0)), b = X(Math.min(L, X1));
      ctx.fillStyle = "#3f3f46"; ctx.fillRect(a, Y(-width / 2), Math.max(0, b - a), Y(width / 2) - Y(-width / 2));
      ctx.setLineDash([14, 12]); ctx.strokeStyle = "rgba(255,255,255,.7)"; ctx.beginPath(); ctx.moveTo(a, h / 2); ctx.lineTo(b, h / 2); ctx.stroke(); ctx.setLineDash([]);
      if (!S.dep && X0 < 0) { ctx.fillStyle = "#fff"; ctx.fillRect(X(0) - 2, Y(-width / 2), 4, Y(width / 2) - Y(-width / 2)); }
    } else { ctx.fillStyle = "#a1a1aa"; ctx.font = "12px system-ui"; ctx.textAlign = "center"; ctx.fillText("Runway not identified", w / 2, h / 2); }
    if (S.cross) {
      const past = ids.filter((i) => S.t[i] <= t);
      ctx.strokeStyle = "#ffa21a"; ctx.lineWidth = 2; ctx.beginPath();
      past.forEach((i, k) => { const px = X(S.along[i]), py = Y(S.cross[i]); k ? ctx.lineTo(px, py) : ctx.moveTo(px, py); }); ctx.stroke(); ctx.lineWidth = 1;
      const px = X(rpAt(S, "along", t)), py = Y(rpAt(S, "cross", t));
      ctx.save(); ctx.translate(px, py); ctx.fillStyle = "#fff"; ctx.beginPath();
      ctx.moveTo(10, 0); ctx.lineTo(-6, -8); ctx.lineTo(-3, 0); ctx.lineTo(-6, 8); ctx.closePath(); ctx.fill(); ctx.restore();
    }
  }
  // ---- readouts
  const v = (k, d = 0) => { const x = rpAt(S, k, t); return x === null || x === undefined ? "—" : Number(x).toFixed(d); };
  const along = S.along ? rpAt(S, "along", t) : null;
  $("rp-read").innerHTML = [
    [S.dep ? "Since liftoff" : "To touchdown", `${t >= 0 ? "+" : "−"}${Math.abs(t).toFixed(1)} s`],
    [S.dep ? "Height" : "Height", `${v("h")} ft`], ["V/S", `${v("vs")} fpm`], ["IAS", `${v("ias")} kt`], ["GS", `${v("gs")} kt`],
    ["Pitch", `${v("pitch", 1)}°`], ["Bank", `${v("bank", 1)}°`],
    S.g ? ["G", v("g", 2)] : ["Distance", along === null ? "—" : `${Math.round(along).toLocaleString()} ft`],
  ].map(([k, val]) => `<div><small>${k}</small><b>${val}</b></div>`).join("");
  $("rp-scrub").value = Math.round(1000 * (RP.t - RP.t0) / (RP.t1 - RP.t0));
  $("rp-time").textContent = `${(RP.t - RP.t0).toFixed(0)} / ${(RP.t1 - RP.t0).toFixed(0)} s`;
}
function rpLoop(now) {
  if (!RP.playing) return;
  const dt = (now - RP.last) / 1000; RP.last = now;
  RP.t += dt * +$("rp-speed").value;
  const [, w1] = rpWindow();
  if (RP.t >= Math.min(RP.t1, w1)) { RP.t = Math.min(RP.t1, w1); RP.playing = false; $("rp-play").textContent = "↺"; }
  rpDraw();
  if (RP.playing) requestAnimationFrame(rpLoop);
}
$("rp-play").onclick = () => {
  const [w0, w1] = rpWindow();
  if (!RP.playing && RP.t >= Math.min(RP.t1, w1) - 0.05) RP.t = Math.max(RP.t0, w0);
  RP.playing = !RP.playing; $("rp-play").textContent = RP.playing ? "❚❚" : "▶";
  if (RP.playing) { RP.last = performance.now(); requestAnimationFrame(rpLoop); }
};
$("rp-scrub").oninput = () => { RP.t = RP.t0 + (RP.t1 - RP.t0) * $("rp-scrub").value / 1000; rpDraw(); };
$("rp-zoom").onclick = () => {
  RP.zoom = !RP.zoom; $("rp-zoom").classList.toggle("primary", RP.zoom);
  const [w0, w1] = rpWindow(); if (RP.t < w0 || RP.t > w1) RP.t = w0; rpDraw();
};
$("rp-close").onclick = () => { RP.playing = false; $("replay").classList.remove("show"); };
$("replay").onclick = (e) => { if (e.target === $("replay")) { RP.playing = false; $("replay").classList.remove("show"); } };
document.addEventListener("keydown", (e) => {
  if (!$("replay").classList.contains("show")) return;
  if (e.key === "Escape") { RP.playing = false; $("replay").classList.remove("show"); }
  if (e.key === " ") { e.preventDefault(); $("rp-play").click(); }
});
$("btn-replay").onclick = () => current && openReplay(current);
$("btn-flightmap").onclick = () => { if (current && current.type === "flight") { MAP.flight = current; showView("map"); } };
window.addEventListener("resize", () => { if ($("replay").classList.contains("show")) rpDraw(); });

// ------------------------------------------------------------------ stats: trends & personal bests
function mostFlownTable(rows) {
  if (!rows.length) return `<div class="msg">${t("Complete a flight to see your aircraft here.")}</div>`;
  const top = rows[0].flights;
  return `<table class="besttbl mostflown"><thead><tr><th>${t("Aircraft")}</th><th>${t("Flights")}</th><th>${t("Block hours")}</th>
    <th>${t("Distance")}</th><th>${t("Avg score")}</th><th>${t("Last flown")}</th></tr></thead>
    <tbody>${rows.map((r, i) => `<tr><td><span class="mf-rank">${i + 1}</span>${esc(r.name)}
      <div class="mf-bar"><i style="width:${Math.max(4, Math.round(100 * r.flights / top))}%"></i></div></td>
      <td><b>${r.flights}</b></td><td>${hm(r.block_min)}</td><td>${fmt(r.distance_nm)} nm</td>
      <td>${r.avg_score === null ? "—" : `<b style="color:${scoreColor(r.avg_score)}">${fmt(r.avg_score)}</b>`}</td>
      <td>${esc((r.last_flown || "").slice(0, 10))}</td></tr>`).join("")}</tbody></table>`;
}
async function renderStatsView() {
  const [trends, bests] = await Promise.all([fetch("/api/trends").then((r) => r.json()), fetch("/api/bests").then((r) => r.json())]);
  const o = bests.overall || {};
  const card = (title, v, sub, onclick) => `<div class="tile" ${onclick ? `style="cursor:pointer" data-go="${onclick}"` : ""}><h3>${title}</h3>
    <div style="font-size:26px;font-weight:800">${v}</div><div class="sub">${sub}</div></div>`;
  const where = (x) => esc([x.airport, x.runway].filter(Boolean).join(" ") || "—") + ` · ${esc(x.aircraft || "")} · ${esc((x.created_at || "").slice(0, 10))}`;
  const tbl = (rows, label) => rows.length ? `<table class="besttbl"><thead><tr><th>${label}</th><th>Landings</th><th>Softest</th><th>Average</th><th>Avg score</th></tr></thead>
    <tbody>${rows.map((r) => `<tr><td>${esc(r.name)}</td><td>${r.n}</td><td style="color:${vsColor(-r.softest)};font-weight:600">-${fmt(r.softest)}</td>
      <td>-${fmt(r.avg_vs)}</td><td><b style="color:${scoreColor(r.avg_score)}">${fmt(r.avg_score)}</b></td></tr>`).join("")}</tbody></table>`
    : `<div class="msg">Nothing yet.</div>`;
  $("stats-view").innerHTML = `<div class="hello">Your stats</div><div class="hello-sub">Personal bests and how you're trending week by week.</div>
    <div class="home-grid" style="grid-template-columns:repeat(4,1fr)">
      ${o.softest ? card("Softest landing", `${fmt(o.softest.vs_fpm)} fpm`, where(o.softest), `landing:${o.softest.id}`) : card("Softest landing", "—", "No landings yet")}
      ${o.best_landing ? card("Best landing", `${o.best_landing.grade} ${o.best_landing.score}`, where(o.best_landing), `landing:${o.best_landing.id}`) : ""}
      ${o.best_departure ? card("Best departure", `${o.best_departure.grade} ${o.best_departure.score}`, where(o.best_departure), `departure:${o.best_departure.id}`) : ""}
      ${o.longest_flight ? card("Longest flight", `${fmt(o.longest_flight.distance_nm)} nm`, `${esc(o.longest_flight.origin || "—")} → ${esc(o.longest_flight.destination || "—")}`, `flight:${o.longest_flight.id}`) : ""}
    </div>
    <div class="stats-grid">
      <div class="tile"><h3>Average score per week</h3><canvas class="c-trend" id="tr-score"></canvas>
        <div class="legend" style="margin-top:6px"><span><i style="background:var(--accent)"></i>Landings</span><span><i style="background:var(--brand)"></i>Departures</span></div></div>
      <div class="tile"><h3>Average landing rate per week (fpm)</h3><canvas class="c-trend" id="tr-vs"></canvas>
        <div class="legend" style="margin-top:6px"><span><i style="background:var(--muted)"></i>Landings per week</span><span><i style="background:var(--good)"></i>Average rate</span></div></div>
    </div>
    <div class="tile" style="margin-bottom:16px"><h3>Most flown aircraft</h3>${mostFlownTable(bests.most_flown || [])}</div>
    <div class="stats-grid">
      <div class="tile"><h3>By aircraft</h3>${tbl(bests.aircraft, "Aircraft")}</div>
      <div class="tile"><h3>By airport</h3>${tbl(bests.airports, "Airport")}</div>
    </div>`;
  $("stats-view").querySelectorAll("[data-go]").forEach((el) => el.onclick = () => {
    const [k, id] = el.dataset.go.split(":");
    ({ landing: openLanding, departure: openDeparture, flight: openFlight })[k](+id);
  });
  drawTrends(trends);
}
function drawTrends(tr) {
  const pad = { l: 40, r: 12, t: 10, b: 28 };
  if (tr.length < 1) { noData($("tr-score"), "Fly a few more to see trends"); noData($("tr-vs"), "Fly a few more to see trends"); return; }
  const xs = tr.map((w, i) => i);
  const lab = (v) => Math.abs(v - Math.round(v)) < 1e-6 && tr[Math.round(v)] ? tr[Math.round(v)].week.slice(5) : "";
  {
    const { ctx, w, h } = setup($("tr-score"));
    const { X, Y } = axes(ctx, w, h, pad, [-0.5, Math.max(0.5, tr.length - 0.5)], [0, 100], lab, (v) => `${v}`);
    line(ctx, xs, tr.map((t) => t.avg_score), X, Y, css("--accent"), 2.5);
    line(ctx, xs, tr.map((t) => t.avg_departure_score), X, Y, css("--brand"), 2.5);
    tr.forEach((t, i) => { if (t.avg_score !== null) marker(ctx, X(i), Y(t.avg_score), css("--accent")); if (t.avg_departure_score !== null) marker(ctx, X(i), Y(t.avg_departure_score), css("--brand")); });
  }
  {
    const { ctx, w, h } = setup($("tr-vs"));
    const vmax = Math.max(300, ...tr.map((t) => t.avg_vs || 0)) * 1.15, nmax = Math.max(1, ...tr.map((t) => t.landings));
    const { X, Y } = axes(ctx, w, h, pad, [-0.5, Math.max(0.5, tr.length - 0.5)], [0, vmax], lab, (v) => `${v}`);
    const bw = Math.max(6, (X(1) - X(0)) * 0.5);
    tr.forEach((t, i) => { const bh = (h - pad.t - pad.b) * t.landings / nmax * 0.6; ctx.fillStyle = css("--line"); ctx.fillRect(X(i) - bw / 2, h - pad.b - bh, bw, bh); });
    line(ctx, xs, tr.map((t) => t.avg_vs), X, Y, css("--good"), 2.5);
    tr.forEach((t, i) => t.avg_vs !== null && marker(ctx, X(i), Y(t.avg_vs), vsColor(-t.avg_vs)));
  }
}

// ------------------------------------------------------------------ backup & restore
$("bk-save").onclick = async () => {
  $("bk-msg").textContent = "Saving backup…";
  const r = await post("/api/backup/save");
  $("bk-msg").textContent = r.path ? `Saved to ${r.path}` : (r.error || "Backup failed");
  $("bk-open").style.display = r.can_open ? "" : "none";
};
$("bk-open").onclick = () => post("/api/backup/open-folder");
$("bk-file").onchange = async () => {
  const f = $("bk-file").files[0]; if (!f) return;
  if (!confirm(`Restore your logbook from ${f.name}? Your current logbook is kept as a copy, and Flare restarts to finish.`)) { $("bk-file").value = ""; return; }
  const buf = new Uint8Array(await f.arrayBuffer());
  let bin = ""; for (let i = 0; i < buf.length; i += 0x8000) bin += String.fromCharCode.apply(null, buf.subarray(i, i + 0x8000));
  const r = await post("/api/restore", { zip_b64: btoa(bin) });
  $("bk-file").value = "";
  if (r.error) { $("bk-msg").textContent = r.error; return; }
  const c = r.counts || {};
  $("bk-msg").textContent = `Backup ready to restore: ${c.flights ?? 0} flights, ${c.landings ?? 0} landings, ${c.departures ?? 0} departures. ` +
    (r.can_restart ? "Restart Flare to finish." : "Close and reopen Flare to finish.");
  $("bk-restart").style.display = r.can_restart ? "" : "none";
};
$("bk-restart").onclick = () => post("/api/restart");

// ------------------------------------------------------------------ theme
function applyTheme(theme) {
  if (theme === "light" || theme === "dark") document.documentElement.dataset.theme = theme;
  else delete document.documentElement.dataset.theme;
  $("btn-theme").innerHTML = `${{ light: "☀", dark: "🌙" }[theme] || "🌓"}<span>${t("Theme")}</span>`;
  $("btn-theme").title = t({ light: "Theme: light", dark: "Theme: dark" }[theme] || "Theme: automatic");
  if (typeof MAP !== "undefined" && MAP.map) { mapTiles(); pollNetworks(); }
  if (current) requestAnimationFrame(drawCharts);
  syncTitlebar();
}
// the desktop window's title bar takes the header's colour, so it blends into Flare's top bar
function syncTitlebar() {
  const m = getComputedStyle(document.querySelector("header")).backgroundColor.match(/\d+/g);
  if (!m || m.length < 3) return;
  const color = "#" + m.slice(0, 3).map((x) => (+x).toString(16).padStart(2, "0")).join("");
  if (syncTitlebar.last === color) return;
  syncTitlebar.last = color;
  post("/api/window/titlebar", { dark: isDark(), color }).catch(() => {});
}
try { window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", syncTitlebar); } catch (e) { /* old engine */ }
$("btn-theme").onclick = async () => {
  const cur = (appInfo && appInfo.settings && appInfo.settings.theme) || "auto";
  const next = { auto: "light", light: "dark", dark: "auto" }[cur];
  applyTheme(next);
  renderApp(await post("/api/settings", { theme: next }));
};
function isDark() {
  const th = document.documentElement.dataset.theme;
  return th ? th === "dark" : !window.matchMedia("(prefers-color-scheme: light)").matches;
}
