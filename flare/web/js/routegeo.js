// Flare — route geometry for the map: turns flown at a fixed radius, so SIDs, STARs and plans read like real
// flight paths instead of straight lines between fixes. Pure functions (no DOM, no Leaflet): tests run them in Node.
// Classic script: shares globals with the other files in js/.
const RG_EARTH_NM = 3440.065;
const RG_RAD = Math.PI / 180;

function rgNorm(b) { return ((b % 360) + 360) % 360; }
function rgDiff(to, from) { let d = rgNorm(to - from); if (d > 180) d -= 360; return d; }     // signed, -180..180 (+ = right)
function rgDist(a, b) {                                                                       // great-circle nm
  const p1 = a[0] * RG_RAD, p2 = b[0] * RG_RAD, dp = p2 - p1, dl = (b[1] - a[1]) * RG_RAD;
  const h = Math.sin(dp / 2) ** 2 + Math.cos(p1) * Math.cos(p2) * Math.sin(dl / 2) ** 2;
  return 2 * RG_EARTH_NM * Math.asin(Math.min(1, Math.sqrt(h)));
}
function rgBearing(a, b) {
  const p1 = a[0] * RG_RAD, p2 = b[0] * RG_RAD, dl = (b[1] - a[1]) * RG_RAD;
  return rgNorm(Math.atan2(Math.sin(dl) * Math.cos(p2), Math.cos(p1) * Math.sin(p2) - Math.sin(p1) * Math.cos(p2) * Math.cos(dl)) / RG_RAD);
}
function rgDest(a, brg, nm) {
  const d = nm / RG_EARTH_NM, t = brg * RG_RAD, p1 = a[0] * RG_RAD, l1 = a[1] * RG_RAD;
  const p2 = Math.asin(Math.sin(p1) * Math.cos(d) + Math.cos(p1) * Math.sin(d) * Math.cos(t));
  const l2 = l1 + Math.atan2(Math.sin(t) * Math.sin(d) * Math.cos(p1), Math.cos(d) - Math.sin(p1) * Math.sin(p2));
  return [p2 / RG_RAD, ((l2 / RG_RAD + 540) % 360) - 180];
}

// Turn radius in nm for a ground speed (kt) at a bank angle: r = v² / (g·tan(bank)).
function rgTurnRadius(kt, bank = 25) { return (kt * 1.68781) ** 2 / (32.174 * Math.tan(bank * RG_RAD)) / 6076.12; }

/* The path an aircraft flies through a list of fixes.
   pts: [{lat, lon, flyover}]; opts: {radius (nm), course (initial heading, or null), step (degrees per arc point)}.
   Fly-by fixes: the turn starts before the fix so the aircraft rolls out on the next leg (the corner is cut).
   Fly-over fixes (and the start, when an initial course is given): the aircraft passes over the fix on its course,
   then turns at the radius until it points at the next fix and flies straight to it.
   Returns [[lat, lon], ...]. */
function smoothPath(pts, opts = {}) {
  const R = opts.radius || 1.6, step = opts.step || 5;
  const P = (pts || []).filter((p) => p && isFinite(p.lat) && isFinite(p.lon)).map((p) => ({ ll: [p.lat, p.lon], fo: !!p.flyover }));
  if (P.length < 2) return P.map((p) => p.ll);
  const out = [P[0].ll];
  let pos = P[0].ll, crs = opts.course ?? null;
  const push = (ll) => { const l = out[out.length - 1]; if (Math.abs(l[0] - ll[0]) > 1e-9 || Math.abs(l[1] - ll[1]) > 1e-9) out.push(ll); };
  for (let i = 1; i < P.length; i++) {
    const W = P[i].ll;
    // after a fly-over (or from a runway): turn from the course flown until pointing at the next fix
    if (crs !== null && rgDist(pos, W) > 0.05 && Math.abs(rgDiff(rgBearing(pos, W), crs)) > step) {
      const dir = rgDiff(rgBearing(pos, W), crs) > 0 ? 1 : -1;
      const center = rgDest(pos, crs + 90 * dir, R);
      let b = rgNorm(crs - 90 * dir), turned = 0;                  // bearing from the turn's centre to the aircraft
      while (turned < 330) {
        b += dir * step; turned += step;
        const at = rgDest(center, b, R), hdg = rgNorm(b + 90 * dir);
        push(at); pos = at; crs = hdg;
        if (Math.abs(rgDiff(rgBearing(at, W), hdg)) <= step || rgDist(at, W) < R * 0.2) break;
      }
    }
    const N = i + 1 < P.length ? P[i + 1].ll : null;
    const cin = rgBearing(pos, W);
    if (!N || P[i].fo) { push(W); pos = W; crs = cin; continue; }
    const cout = rgBearing(W, N), delta = rgDiff(cout, cin), turn = Math.abs(delta);
    if (turn < 2) { push(W); pos = W; crs = cout; continue; }
    // fly-by: lead the turn; never more than half of either leg, so short legs get a tighter turn
    const sweep = Math.min(turn, 170), half = Math.tan(sweep / 2 * RG_RAD);
    const lead = Math.min(R * half, rgDist(pos, W) * 0.5, rgDist(W, N) * 0.5);
    const r = lead / half, dir = delta > 0 ? 1 : -1;
    const t1 = rgDest(W, rgNorm(cin + 180), lead);
    push(t1);
    const center = rgDest(t1, cin + 90 * dir, r);
    const b0 = rgNorm(cin - 90 * dir), n = Math.max(2, Math.ceil(sweep / step));
    for (let k = 1; k <= n; k++) push(rgDest(center, b0 + dir * sweep * k / n, r));
    pos = out[out.length - 1]; crs = cout;
  }
  return out;
}

/* A procedure's fixes, anchored to the runway where it's known:
   SID: from the runway threshold down the runway and a mile on, then a turn towards the first fix.
   STAR: from its last fix onto a final approach to the runway (a fix ~10 nm out, then the threshold).
   rwy: {lat, lon, heading, length_ft} of the runway's threshold, or null to keep the airport point. */
function procedureFixes(proc, rwy, airport) {
  const pts = ((proc && proc.points) || []).filter((p) => p && p[1] !== null && p[2] !== null)
    .map((p) => ({ ident: p[0], lat: p[1], lon: p[2], flyover: !!(p[3] && p[3].fo), meta: p[3] || null }));
  const isApt = (p) => p && airport && p.ident === airport;
  if (!rwy) return { fixes: pts, course: null };
  const thr = [rwy.lat, rwy.lon], hdg = rwy.heading, len = (rwy.length_ft || 8000) / 6076.12;
  if (proc.kind === "sid") {
    const body = isApt(pts[0]) ? pts.slice(1) : pts;
    const end = rgDest(thr, hdg, len), climb = rgDest(end, hdg, 1);
    return { fixes: [{ ident: "", lat: thr[0], lon: thr[1], flyover: true }, { ident: "", lat: climb[0], lon: climb[1], flyover: true }, ...body],
      course: hdg };
  }
  const body = isApt(pts[pts.length - 1]) ? pts.slice(0, -1) : pts;
  if (!body.length) return { fixes: pts, course: null };
  const last = [body[body.length - 1].lat, body[body.length - 1].lon];
  const back = rgNorm(hdg + 180), out = Math.max(4, Math.min(10, rgDist(last, thr) * 0.6));
  const fap = rgDest(thr, back, out);
  const tail = [{ ident: "", lat: fap[0], lon: fap[1], flyover: false, final: true }, { ident: "", lat: thr[0], lon: thr[1], flyover: true }];
  // coming from the side or from beyond the airport: a base leg first, so the turn onto final is about 90°
  const side = rgDiff(rgBearing(thr, last), back);
  if (Math.abs(side) > 45) {
    const base = rgDest(fap, back + 90 * Math.sign(side), Math.min(4, out * 0.6));
    tail.unshift({ ident: "", lat: base[0], lon: base[1], flyover: false });
  }
  return { fixes: [...body, ...tail], course: null };
}

// The arrow-shaped ILS "feather" off a runway threshold: [[lat, lon], ...] polygon, length nm, half-angle degrees.
function ilsFeather(rwy, nm = 10, half = 2.5) {
  const thr = [rwy.lat, rwy.lon], back = rgNorm(rwy.heading + 180);
  return [thr, rgDest(thr, back - half, nm), rgDest(thr, back, nm * 0.88), rgDest(thr, back + half, nm), thr];
}

// ---- time to the destination along the planned route ----
// The flight card's arrival estimate. Straight-line distance at the current ground speed comes out far too early on a
// long flight: the route is longer than the great circle, cruise tailwinds don't last, and the descent and approach
// are slow. So follow the plan: where SimBrief gave times, the planned time left from here (forecast winds, climb and
// descent included, as the aircraft's FMS does); otherwise the route distance left, with the descent flown slower.
const RG_OFF_ROUTE_NM = 150;                       // further than this from every leg: off the plan (direct, diverting)
function rgLonGap(d) { return ((d % 360) + 540) % 360 - 180; }
// The leg of pts ([[lat, lon], ...]) nearest to here: {i: the leg's first point, f: 0..1 along it, off: nm away}.
function rgAlong(pts, here) {
  let best = null;
  for (let i = 0; i + 1 < pts.length; i++) {
    const a = pts[i], b = pts[i + 1], cos = Math.cos((a[0] + b[0]) / 2 * RG_RAD);
    const bx = rgLonGap(b[1] - a[1]) * cos, by = b[0] - a[0], px = rgLonGap(here[1] - a[1]) * cos, py = here[0] - a[0];
    const len2 = bx * bx + by * by;
    const f = len2 ? Math.max(0, Math.min(1, (px * bx + py * by) / len2)) : 0;
    const off = rgDist(here, [a[0] + f * by, a[1] + f * rgLonGap(b[1] - a[1])]);
    if (!best || off < best.off) best = { i, f, off };
  }
  return best;
}
// nm left along pts from here (null when here is off the route)
function rgRouteLeft(pts, here) {
  const at = rgAlong(pts, here);
  if (!at || at.off > RG_OFF_ROUTE_NM) return null;
  let nm = rgDist(here, pts[at.i + 1]);
  for (let j = at.i + 1; j + 1 < pts.length; j++) nm += rgDist(pts[j], pts[j + 1]);
  return nm;
}
/* Seconds and nm from here to the destination. o: {here: [lat, lon], dest: [lat, lon], gs (kt), alt (ft),
   route: [[lat, lon], ...] (the plan, ending at the destination), navlog: [{lat, lon, time_total (s)}] (SimBrief)}.
   Returns {secs, nm, src: "plan" | "route" | "direct"}, or null without a ground speed to go on. */
function rgTimeToGo(o) {
  const here = o.here, gs = o.gs || 0;
  const route = (o.route || []).filter((p) => p && p[0] != null && p[1] != null);
  const ends = (p) => !o.dest || rgDist(p, o.dest) < 5;      // a plan for somewhere else (a diversion) doesn't count
  const routeNm = route.length > 1 && ends(route[route.length - 1]) ? rgRouteLeft(route, here) : null;
  const nm = routeNm !== null ? routeNm : o.dest ? rgDist(here, o.dest) : null;
  const log = (o.navlog || []).filter((r) => r && r.lat != null && r.lon != null && r.time_total != null);
  if (log.length > 1 && ends([log[log.length - 1].lat, log[log.length - 1].lon])) {
    const pts = log.map((r) => [r.lat, r.lon]), at = rgAlong(pts, here);
    if (at && at.off <= RG_OFF_ROUTE_NM) {
      const a = log[at.i], b = log[at.i + 1];
      let secs = log[log.length - 1].time_total - (a.time_total + at.f * (b.time_total - a.time_total));
      if (at.i === 0 && at.f === 0 && gs > 50) secs += rgDist(here, pts[0]) / gs * 3600;   // not at the first fix yet
      return { secs, nm, src: "plan" };
    }
  }
  if (nm === null || gs <= 50) return null;
  // the descent (3 nm per 1,000 ft, plus the approach) at the average of the ground speed now and ~150 kt on final
  const down = Math.min(nm, Math.max(0, (o.alt || 0) / 1000 * 3) + 10), slow = Math.min(gs, (gs + 150) / 2);
  return { secs: ((nm - down) / gs + down / slow) * 3600, nm, src: routeNm !== null ? "route" : "direct" };
}

if (typeof module !== "undefined") module.exports = { smoothPath, procedureFixes, ilsFeather, rgDist, rgBearing, rgDest, rgDiff, rgTurnRadius,
  rgAlong, rgRouteLeft, rgTimeToGo };
