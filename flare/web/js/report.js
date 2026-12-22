// Flare — landing report card and charts. Classic script: shares globals with the other files in js/.
// ------------------------------------------------------------------ report card
let current = null, selectedId = null;
let reportBack = null;       // {flight, label}: a departure or landing opened from its flight's report

function showReportBack(r) {
  const b = $("btn-back"), on = !!(reportBack && (r.type !== "flight" || reportBack.fn));
  b.style.display = on ? "" : "none";
  if (on) {
    b.textContent = "← " + reportBack.label;
    const fid = reportBack.flight, fn = reportBack.fn;       // fn: a friend's report goes back its own way (friends.js)
    b.onclick = () => fn ? fn() : openFlight(fid);
  }
}

function renderReport(r) {
  showReportBack(r);
  $("btn-flightmap").style.display = "none";
  $("btn-share").style.display = ""; $("btn-replay").style.display = r.profile && r.profile.t ? "" : "none";
  if (r.type === "flight") return renderFlight(r);
  if (r.type === "departure") return renderDeparture(r);
  current = r;
  const t = r.touchdown, rw = r.runway, fl = r.flare, ro = r.rollout, sc = r.score;
  const circ = 2 * Math.PI * 40, off = circ * (1 - sc.total / 100);
  $("r-title").textContent = r.kind === "preliminary" ? "Touchdown (rollout in progress…)" :
    `Landing #${r.id ?? ""} · ${r.created_at.replace("T", " ")}`;
  const xw = t.crosswind_kt;
  let h = `
  <div class="hero">
    <div>
      <div class="vs" style="color:${vsColor(t.vs_fpm)}">${fmt(t.vs_fpm)}<small> fpm</small></div>
      <div class="label">${esc(t.label)}</div>
      <div class="sub">${esc(r.aircraft || "")}${rw ? ` · ${esc(rw.airport)} ${esc(rw.ident)}` : ""}
        · <span title="${t.vs_source === "simulator" ? "The landing rate MSFS records at the moment the wheels touch, the figure landing-rate tools use. The V/S needle reads differently around touchdown (it jumps as the gear compresses), so it isn't shown here." : "This simulator doesn't record a touchdown rate, so Flare uses the vertical speed at contact."}" style="cursor:help;border-bottom:1px dotted currentColor">${t.vs_source === "simulator" ? "landing rate from MSFS" : "vertical speed at contact"}</span>${onlineTag(r)}</div>
    </div>
    <div class="ring"><svg width="92" height="92"><circle cx="46" cy="46" r="40" fill="none" stroke="${css("--panel2")}" stroke-width="8"/>
      <circle cx="46" cy="46" r="40" fill="none" stroke="${scoreColor(sc.total)}" stroke-width="8" stroke-linecap="round"
        stroke-dasharray="${circ}" stroke-dashoffset="${off}"/></svg>
      <div class="g"><div><b>${sc.grade}</b><small>${sc.total}/100</small></div></div></div>
  </div>
  ${r.flight ? flightLine(r) : limitsLine(r)}
  ${overweightSection(r)}
  ${coachingSection(r)}
  <div class="grid">
    <div><small>Peak G</small><b>${fmt(t.g_peak, 2)}</b></div>
    <div><small>IAS / GS</small><b>${fmt(t.ias_kt)} / ${fmt(t.gs_kt)} kt</b></div>
    <div><small>Bounces</small><b style="color:${r.bounces.length ? css("--bad") : "inherit"}">${r.bounces.length}</b></div>
    <div><small>Pitch</small><b>${fmt(t.pitch_deg, 1)}°</b></div>
    <div><small>Bank</small><b>${Math.abs(t.bank_deg) < 0.05 ? "0.0" : fmt(Math.abs(t.bank_deg), 1)}° ${t.bank_deg > 0.05 ? "R" : t.bank_deg < -0.05 ? "L" : ""}</b></div>
    <div><small>Drift (crab)</small><b>${signed(t.drift_deg, 1)}°</b></div>
    <div><small>Wind</small><b>${fmt(t.wind_dir_deg).padStart(3, "0")}° / ${fmt(t.wind_kt)} kt</b></div>
    <div><small>${t.headwind_kt >= 0 ? "Headwind" : "Tailwind"}</small><b style="color:${t.headwind_kt < -3 ? css("--warn") : "inherit"}">${fmt(Math.abs(t.headwind_kt), 1)} kt</b></div>
    <div><small>Crosswind</small><b>${fmt(Math.abs(xw), 1)} kt ${xw > 0.5 ? "from R" : xw < -0.5 ? "from L" : ""}</b></div>
  </div>`;

  if (rw) {
    const tdz = rw.touchdown_distance_ft;
    h += `<div class="section"><h3>Runway ${esc(rw.airport)} ${esc(rw.ident)} · ${fmt(rw.length_ft)} × ${fmt(rw.width_ft)} ft</h3>
    <div class="grid" style="margin-top:0">
      <div><small>Touchdown from threshold</small><b style="color:${tdz < 0 ? css("--bad") : rw.in_tdz ? "inherit" : css("--warn")}">${fmt(tdz)} ft</b></div>
      <div><small>Centerline</small><b>${fmt(Math.abs(rw.centerline_offset_ft), 1)} ft ${rw.centerline_offset_ft > 0.5 ? "R" : rw.centerline_offset_ft < -0.5 ? "L" : ""}</b></div>
      <div><small>Threshold height</small><b>${fmt(rw.threshold_crossing_height_ft)} ft</b></div>
      ${ro ? `<div><small>Rollout to ${fmt(ro.taxi_speed_kt ?? 30)} kt</small><b>${fmt(ro.distance_to_taxi_ft ?? ro.distance_to_30kt_ft)} ft</b></div>
      <div><small>Runway remaining</small><b>${fmt(ro.runway_remaining_ft)} ft</b></div>
      <div><small>Max decel</small><b>${fmt(ro.max_decel_kt_s, 1)} kt/s</b></div>` : ""}
    </div></div>`;
  } else if (ro) {
    h += `<div class="section"><h3>Rollout</h3><div class="grid" style="margin-top:0">
      <div><small>Distance to ${fmt(ro.taxi_speed_kt ?? 30)} kt</small><b>${fmt(ro.distance_to_taxi_ft ?? ro.distance_to_30kt_ft)} ft</b></div>
      <div><small>Time</small><b>${fmt(ro.time_to_taxi_s ?? ro.time_to_30kt_s, 1)} s</b></div>
      <div><small>Max decel</small><b>${fmt(ro.max_decel_kt_s, 1)} kt/s</b></div></div></div>`;
  }

  h += `<div class="section"><h3>Flare</h3><div class="grid" style="margin-top:0">
    <div><small>Approach sink</small><b>${fmt(fl.approach_vs_fpm)} fpm</b></div>
    <div><small>Flare height</small><b>${fmt(fl.flare_height_ft)} ft</b></div>
    <div><small>Sink reduced</small><b>${fmt(fl.vs_reduction_pct)}%</b></div>
    <div><small>50 ft → touchdown</small><b>${fmt(fl.time_from_50ft_s, 1)} s</b></div>
    <div><small>Float distance</small><b style="color:${fl.dist_from_50ft_ft > 2500 ? css("--warn") : "inherit"}">${fmt(fl.dist_from_50ft_ft)} ft</b></div>
    <div><small>Flare duration</small><b>${fmt(fl.flare_time_s, 1)} s</b></div>
  </div></div>`;

  if (r.bounces.length) {
    h += `<div class="section"><h3>Bounces</h3><div class="gates">${r.bounces.map((b, i) =>
      `<div class="gate"><span class="dot" style="background:var(--bad)"></span><div>#${i + 2} contact at +${fmt(b.t_rel, 1)} s:
       ${fmt(b.vs_fpm)} fpm, ${fmt(b.g_peak, 2)} G — airborne ${fmt(b.air_time_s, 1)} s, up to ${fmt(b.max_height_ft, 1)} ft</div></div>`).join("")}</div></div>`;
  }

  const gpNote = r.approach.glidepath_source && r.approach.glidepath_source !== "default"
    ? ` <small style="color:var(--muted);font-weight:normal" title="${r.approach.glidepath_source === "ils" ? "The glideslope angle of the ILS you flew" : "This approach's published angle"}">· ${fmtGp(gpDeg(r))}° ${r.approach.glidepath_source === "ils" ? "ILS" : "published"} glidepath</small>` : "";
  h += `<div class="section"><h3>Stabilised approach${gpNote}</h3><div class="gates">${r.approach.gates.map((g) => {
    const c = !g.reached ? css("--muted") : g.stable ? css("--good") : css("--bad");
    const txt = !g.reached ? "Not flown (approach started below this height)" :
      g.stable ? `Stable — ${g.at_gate.ias_kt} kt, ${g.at_gate.vs_fpm} fpm, gear ${g.at_gate.gear_down ? "down" : "UP"}, flaps ${g.at_gate.flaps_pct}%`
               : g.violations.map((v) => esc(tViol(v))).join(" · ");
    return `<div class="gate"><span class="dot" style="background:${c}"></span><div><b>${g.gate_ft} ft</b> ${txt}</div></div>`;
  }).join("")}</div></div>`;

  const names = { landing_rate: "Landing rate", g_force: "G-force", bounces: "Bounces", alignment: "Alignment",
                  touchdown_zone: "Touchdown zone", centerline: "Centerline", stability: "Stability" };
  h += `<div class="section"><h3>Score breakdown</h3><div class="bars">${Object.entries(sc.breakdown).map(([k, v]) =>
    `<div class="bar"><span>${names[k] || k}</span><div class="track"><div class="fill" style="width:${100 * v.points / v.max}%;background:${scoreColor(100 * v.points / v.max)}"></div></div><span>${fmt(v.points, 1)}/${fmt(v.max)}</span></div>`).join("")}</div></div>`;

  h += bestsSection(r) + weatherSection(r);
  h += earnedSection(r);
  $("r-body").innerHTML = h;
  drawCharts();
}

// the glidepath this landing was judged against (3° for landings logged before Flare recorded it)
function gpDeg(r) { return ((r && r.approach) || {}).glidepath_deg || 3; }
function fmtGp(d) { return Math.abs(d - Math.round(d)) < 0.005 ? String(Math.round(d)) : String(+d.toFixed(2)); }

// ------------------------------------------------------------------ charts
function setup(cv) {
  const dpr = window.devicePixelRatio || 1, w = cv.clientWidth, h = cv.clientHeight;
  cv.width = w * dpr; cv.height = h * dpr;
  const ctx = cv.getContext("2d"); ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, w, h);
  ctx.font = "11px system-ui, sans-serif";
  return { ctx, w, h };
}
function nice(lo, hi, n = 5) {
  const span = hi - lo || 1, step0 = span / n, mag = Math.pow(10, Math.floor(Math.log10(step0)));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => span / s <= n) || 10 * mag;
  const out = []; for (let v = Math.ceil(lo / step) * step; v <= hi + 1e-9; v += step) out.push(+v.toFixed(6));
  return out;
}
function axes(ctx, w, h, pad, xr, yr, xl, yl) {
  const X = (v) => pad.l + (v - xr[0]) / (xr[1] - xr[0]) * (w - pad.l - pad.r);
  const Y = (v) => h - pad.b - (v - yr[0]) / (yr[1] - yr[0]) * (h - pad.t - pad.b);
  ctx.strokeStyle = css("--chart-grid"); ctx.fillStyle = css("--muted"); ctx.lineWidth = 1;
  for (const v of nice(yr[0], yr[1], 4)) { ctx.beginPath(); ctx.moveTo(pad.l, Y(v)); ctx.lineTo(w - pad.r, Y(v)); ctx.stroke();
    ctx.textAlign = "right"; ctx.fillText(yl(v), pad.l - 6, Y(v) + 4); }
  ctx.textAlign = "center";
  for (const v of nice(xr[0], xr[1], Math.max(3, Math.floor(w / 90)))) ctx.fillText(xl(v), X(v), h - pad.b + 15);
  return { X, Y };
}
function line(ctx, xs, ys, X, Y, color, width = 2) {
  ctx.strokeStyle = color; ctx.lineWidth = width; ctx.lineJoin = "round"; ctx.beginPath();
  let started = false;
  xs.forEach((x, i) => { if (ys[i] === null || x === null) return; const px = X(x), py = Y(ys[i]);
    if (!started) { ctx.moveTo(px, py); started = true; } else ctx.lineTo(px, py); });
  ctx.stroke();
}
function marker(ctx, x, y, color, label) {
  ctx.fillStyle = color; ctx.beginPath(); ctx.arc(x, y, 4.5, 0, 7); ctx.fill();
  if (label) {
    const cw = ctx.canvas.width / (window.devicePixelRatio || 1);
    ctx.fillStyle = css("--text");
    if (x + 8 + ctx.measureText(label).width > cw - 4) { ctx.textAlign = "right"; ctx.fillText(label, x - 8, y - 6); }
    else { ctx.textAlign = "left"; ctx.fillText(label, x + 8, y - 6); }
    ctx.textAlign = "left";
  }
}
function noData(cv, msg) { const { ctx, w, h } = setup(cv); ctx.fillStyle = css("--muted"); ctx.textAlign = "center"; ctx.fillText(msg, w / 2, h / 2); }

const LANDING_TITLES = { "ch-profile": "Vertical profile", "ch-vs": "Sink rate — last 20 s", "ch-spd": "Speed & G — last 20 s",
  "ch-rwy": "Runway — touchdown & rollout" };
function drawCharts() {
  const r = current;
  const isFlight = !!(r && r.type === "flight");          // a flight's route goes on a real map, not the runway canvas
  $("c-rwy").style.display = isFlight ? "none" : ""; $("rep-map").style.display = isFlight ? "" : "none";
  if (r && r.type === "departure") return drawDepCharts(r);
  if (r && r.type === "flight") return drawFlightCharts(r);
  Object.entries(LANDING_TITLES).forEach(([id, t]) => $(id).textContent = t);
  $("leg-profile").style.display = ""; $("leg-spd").style.display = "";
  if (!r) { ["c-profile", "c-vs", "c-spd", "c-rwy"].forEach((id) => noData($(id), "Waiting for a landing")); return; }
  const p = r.profile, pad = { l: 46, r: 12, t: 10, b: 24 };

  // ---- vertical profile: by distance when the runway is known, else by time
  {
    const { ctx, w, h } = setup($("c-profile"));
    const byDist = !!p.along;
    const xs = byDist ? p.along.map((a) => a / 6076.12) : p.t;
    const idx = xs.map((x, i) => i).filter((i) => (byDist ? xs[i] >= -6 && p.t[i] <= 0.01 : p.t[i] >= -150 && p.t[i] <= 0.01) && p.hat[i] < 2600);
    if (idx.length < 2) noData($("c-profile"), "Not enough approach data");
    else {
      const X0 = Math.min(...idx.map((i) => xs[i])), X1 = byDist ? Math.max(0.6, xs[idx.at(-1)] + 0.3) : 2;
      const Ymax = Math.max(100, ...idx.map((i) => p.hat[i])) * 1.08;
      const { X, Y } = axes(ctx, w, h, pad, [X0, X1], [0, Ymax], (v) => byDist ? `${v.toFixed(1)} nm` : `${v}s`, (v) => `${v}`);
      if (byDist) {
        ctx.setLineDash([5, 5]); const aim = AIM_FT / 6076.12, tanGp = Math.tan(gpDeg(r) * Math.PI / 180) * 6076.12;
        line(ctx, [X0, aim], [(aim - X0) * tanGp, 0], X, Y, css("--muted"), 1.5); ctx.setLineDash([]);
        ctx.strokeStyle = css("--line"); ctx.beginPath(); ctx.moveTo(X(0), Y(0)); ctx.lineTo(X(0), Y(Ymax)); ctx.stroke();
        ctx.fillStyle = css("--muted"); ctx.textAlign = "left"; ctx.fillText("THR", X(0) + 4, pad.t + 10);
      }
      $("gp-leg").style.display = byDist ? "" : "none";
      $("gp-leg").lastChild.textContent = t(`${fmtGp(gpDeg(r))}° glidepath`);
      line(ctx, idx.map((i) => xs[i]), idx.map((i) => p.hat[i]), X, Y, css("--accent"));
      const ti = p.t.findIndex((t) => t >= 0);
      if (ti >= 0) marker(ctx, X(xs[ti]), Y(0), vsColor(r.touchdown.vs_fpm), "TD");
    }
  }
  // ---- sink rate last 20 s
  const win = p.t.map((t, i) => i).filter((i) => p.t[i] >= -20 && p.t[i] <= 6);
  {
    const cv = $("c-vs");
    if (win.length < 2) noData(cv, "No data");
    else {
      const { ctx, w, h } = setup(cv);
      const ys = win.map((i) => p.vs[i]);
      const lo = Math.min(-200, ...ys) * 1.1, hi = Math.max(100, ...ys);
      const { X, Y } = axes(ctx, w, h, { ...pad, l: 50 }, [-20, 6], [lo, hi], (v) => `${v}s`, (v) => `${v}`);
      ctx.strokeStyle = css("--line"); ctx.beginPath(); ctx.moveTo(X(0), Y(lo)); ctx.lineTo(X(0), Y(hi)); ctx.stroke();
      line(ctx, win.map((i) => p.t[i]), ys, X, Y, css("--accent"));
      marker(ctx, X(0), Y(r.touchdown.vs_fpm), vsColor(r.touchdown.vs_fpm), `${r.touchdown.vs_fpm} fpm`);
    }
  }
  // ---- IAS & G
  {
    const cv = $("c-spd");
    if (win.length < 2) noData(cv, "No data");
    else {
      const { ctx, w, h } = setup(cv);
      const ias = win.map((i) => p.ias[i]), g = win.map((i) => p.g[i]);
      const lo = Math.min(...ias) - 5, hi = Math.max(...ias) + 5;
      const { X, Y } = axes(ctx, w, h, { ...pad, r: 34 }, [-20, 6], [lo, hi], (v) => `${v}s`, (v) => `${v}`);
      line(ctx, win.map((i) => p.t[i]), ias, X, Y, css("--accent"));
      const gmax = Math.max(1.6, ...g) + 0.05, gmin = Math.min(0.6, ...g);
      const Yg = (v) => h - pad.b - (v - gmin) / (gmax - gmin) * (h - pad.t - pad.b);
      ctx.fillStyle = css("--warn"); ctx.textAlign = "left";
      [1.0, 1.5].forEach((v) => { if (v < gmax) ctx.fillText(v.toFixed(1), w - 30, Yg(v) + 4); });
      line(ctx, win.map((i) => p.t[i]), g, X, Yg, css("--warn"), 1.5);
    }
  }
  // ---- runway diagram
  {
    const cv = $("c-rwy"), rw = r.runway;
    if (!rw || !p.along) {
      const ri = r.runway_info, n = ri && ri.nearest;
      noData(cv, !ri || !ri.db_size ? "Runway database not loaded — open ⚙ Settings → Runway database"
        : n ? `No runway matched — nearest ${n.airport} ${n.ident}, ${fmt(n.distance_ft)} ft away, heading off by ${fmt(Math.abs(n.heading_diff_deg))}°`
        : "No runway in the database near this touchdown");
      $("rwy-note").textContent = "";
    }
    else {
      const { ctx, w, h } = setup(cv);
      const L = rw.length_ft - rw.displaced_ft, pre = Math.max(600, rw.displaced_ft + 300);
      const X = (a) => 10 + (a + pre) / (L + pre + 200) * (w - 20);
      const halfPx = Math.min(40, h / 2 - 22), mid = h / 2 - 6;
      const scaleY = halfPx / (rw.width_ft / 2);                // lateral exaggerated so offsets are visible
      const Y = (c) => mid + c * scaleY;
      ctx.fillStyle = css("--panel2"); ctx.fillRect(X(-rw.displaced_ft), Y(-rw.width_ft / 2), X(L) - X(-rw.displaced_ft), 2 * halfPx);
      ctx.strokeStyle = css("--line"); ctx.strokeRect(X(-rw.displaced_ft), Y(-rw.width_ft / 2), X(L) - X(-rw.displaced_ft), 2 * halfPx);
      // TDZ (first 3000 ft) and aiming point (300 m)
      ctx.fillStyle = css("--good") + "26";
      ctx.fillRect(X(0), Y(-rw.width_ft / 2), X(Math.min(3000, L / 3)) - X(0), 2 * halfPx);
      ctx.fillStyle = css("--muted");
      [AIM_FT].forEach((a) => { ctx.fillRect(X(a), Y(-rw.width_ft / 2) + 6, X(a + 150) - X(a), 6); ctx.fillRect(X(a), Y(rw.width_ft / 2) - 12, X(a + 150) - X(a), 6); });
      ctx.setLineDash([8, 8]); ctx.strokeStyle = css("--muted"); ctx.beginPath(); ctx.moveTo(X(0), mid); ctx.lineTo(X(L), mid); ctx.stroke(); ctx.setLineDash([]);
      ctx.strokeStyle = css("--text"); ctx.lineWidth = 3; ctx.beginPath(); ctx.moveTo(X(0), Y(-rw.width_ft / 2)); ctx.lineTo(X(0), Y(rw.width_ft / 2)); ctx.stroke();
      // ground track below 100 ft, then the rollout to the turn-off
      const ids = p.t.map((t, i) => i).filter((i) => p.hat[i] < 100 && p.along[i] > -pre);
      const clamp = (c) => Math.max(-rw.width_ft, Math.min(rw.width_ft, c));
      line(ctx, ids.map((i) => Math.min(L + 200, p.along[i])), ids.map((i) => clamp(p.cross[i])), X, Y, css("--accent"), 2);
      marker(ctx, X(rw.touchdown_distance_ft), Y(clamp(rw.centerline_offset_ft)), vsColor(r.touchdown.vs_fpm), `TD ${fmt(rw.touchdown_distance_ft)} ft`);
      r.bounces.forEach((b) => { const i = p.t.findIndex((t) => t >= b.t_rel); if (i >= 0) marker(ctx, X(p.along[i]), Y(clamp(p.cross[i])), css("--bad"), "bounce"); });
      ctx.fillStyle = css("--muted"); ctx.textAlign = "left"; ctx.lineWidth = 1;
      ctx.fillText(rw.ident, X(0) + 4, h - 6); ctx.textAlign = "right"; ctx.fillText("TDZ", X(Math.min(3000, L / 3)) - 4, h - 6);
      $("rwy-note").textContent = "Lateral scale exaggerated. Green: touchdown zone; bars: 984 ft aiming point.";
    }
  }
}
window.addEventListener("resize", () => drawCharts());
