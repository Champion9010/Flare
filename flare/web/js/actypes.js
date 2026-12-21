// Flare — aircraft icons by type. Each ICAO type designator maps to a family of silhouettes (drawn here from a few
// measurements, nose up in a 24×24 box) and a size, so an A380 looks bigger than a Cessna on the map.
// Pure data and functions plus Path2D/SVG output; classic script sharing globals with the other files in js/.

// ---- the silhouettes: shapes are lists of polygons/ellipses/rings, built from simple measurements
function _wing(cx, y, root, tip, span, sweep, w) {              // a pair of wings (or tailplanes) as two polygons
  const l = [[cx - w / 2, y], [cx - span / 2, y + sweep], [cx - span / 2, y + sweep + tip], [cx - w / 2, y + root]];
  return [l, l.map(([x, yy]) => [2 * cx - x, yy])];
}
function _fuse(cx, y0, y1, w, tail = 0.35) {                    // a fuselage: round nose, tapering tail
  const r = w / 2, n = [];
  for (let a = 180; a <= 360; a += 20) n.push([cx + r * Math.cos(a * Math.PI / 180), y0 + r + r * 1.2 * Math.sin(a * Math.PI / 180)]);
  return [...n, [cx + r, y1 - w * 1.4], [cx + r * tail, y1], [cx - r * tail, y1], [cx - r, y1 - w * 1.4]];
}
const _rect = (x, y, w, h) => [[x, y], [x + w, y], [x + w, y + h], [x, y + h]];
const _pods = (xs, y, w, h) => xs.flatMap((x) => [_rect(12 + x - w / 2, y, w, h), _rect(12 - x - w / 2, y, w, h)]);

function _jet({ len = 22, w = 2.6, wingY = 8.6, span = 21, root = 5.2, tip = 1.4, sweep = 4.6, tailSpan = 8.4,
  engines = [4.6], engW = 1.5, engH = 3.2, rear = false }) {
  const y0 = (24 - len) / 2, y1 = y0 + len;
  const polys = [_fuse(12, y0, y1, w), ..._wing(12, wingY, root, tip, span, sweep, w * 0.9),
    ..._wing(12, y1 - 4.4, 3, 1.2, tailSpan, 2.2, w * 0.5)];
  polys.push(...(rear ? _pods([w / 2 + 0.75], y1 - 7.6, engW, engH) : _pods(engines, wingY + 0.6, engW, engH)));
  return { polys };
}
function _prop({ len = 19, w = 2.4, wingY = 8, span = 22, chord = 3, tailSpan = 8.2, nacelles = [5], high = false, props = true, nose = false }) {
  const y0 = (24 - len) / 2 + (nose ? 0.6 : 0), y1 = y0 + len;
  const polys = [_fuse(12, y0, y1, w, 0.25), ..._wing(12, wingY, chord, chord * 0.7, span, 0.25, w * 0.9),
    ..._wing(12, y1 - 3.6, 2.4, 1.4, tailSpan, 0.6, w * 0.4)];
  const blades = [];
  if (nacelles.length) {
    polys.push(..._pods(nacelles, wingY - 1.6, 1.6, chord + 2.8));
    if (props) for (const x of nacelles) for (const s of [-1, 1]) blades.push(_rect(12 + s * x - 2.6, wingY - 2.1, 5.2, 0.5));
  }
  if (nose) blades.push(_rect(12 - 3.2, y0 - 0.7, 6.4, 0.55));
  return { polys: high ? [...polys.slice(1), polys[0]] : polys, blades };
}
const AC_SHAPES = {
  narrow: _jet({}),
  wide: _jet({ w: 3.2, wingY: 8.2, span: 22.5, root: 5.8, tip: 1.5, sweep: 5.2, tailSpan: 9, engines: [5.4], engW: 2.1, engH: 3.6 }),
  quad: _jet({ w: 3.3, wingY: 8.2, span: 23, root: 6, tip: 1.4, sweep: 5.6, tailSpan: 9, engines: [4.6, 8], engW: 1.7, engH: 3.1 }),
  rearjet: _jet({ len: 22, w: 2.3, wingY: 10.2, span: 19, root: 4.4, tip: 1.3, sweep: 3.6, tailSpan: 7, rear: true, engW: 1.6, engH: 3.4 }),
  bizjet: _jet({ len: 20, w: 2.3, wingY: 10, span: 19.5, root: 4.2, tip: 1.3, sweep: 3, tailSpan: 7, rear: true, engW: 1.7, engH: 3 }),
  turboprop: _prop({ len: 21, w: 2.3, wingY: 8.2, span: 22.5, chord: 2.8, nacelles: [4.6], high: true }),
  turboprop4: _prop({ len: 21, w: 2.8, wingY: 8, span: 23, chord: 3.2, nacelles: [4, 7.6], high: true }),
  twin: _prop({ len: 17, w: 2.2, wingY: 8.4, span: 20, chord: 2.8, tailSpan: 7.4, nacelles: [3.8] }),
  single: _prop({ len: 17, w: 2.2, wingY: 7.6, span: 21, chord: 3, tailSpan: 7.4, nacelles: [], nose: true }),
  glider: { polys: [_fuse(12, 4, 21, 1.4, 0.3), ..._wing(12, 9, 1.6, 0.9, 23.5, 0.2, 1.2), ..._wing(12, 18.6, 1.6, 1, 6.4, 0.3, 0.6)] },
  fighter: { polys: [_fuse(12, 1, 23, 2.4, 0.6), [[12, 7], [19.5, 16.5], [19.5, 18], [12, 17]], [[12, 7], [4.5, 16.5], [4.5, 18], [12, 17]],
    ..._wing(12, 18.5, 3, 1.5, 9, 2.2, 1.4)] },
  delta: { polys: [_fuse(12, 0.6, 23.4, 1.9, 0.5), [[12, 6], [19, 20.5], [19, 21.6], [12, 21]], [[12, 6], [5, 20.5], [5, 21.6], [12, 21]]] },
  heli: { polys: [[...Array(18)].map((_, i) => [12 + 2.6 * Math.cos(i * Math.PI / 9), 9.8 + 3.8 * Math.sin(i * Math.PI / 9)]),
    _rect(11.45, 12.5, 1.1, 9), _rect(9.8, 20.2, 4.4, 1.1), [[3.5, 2], [4.2, 1.3], [20.5, 17.6], [19.8, 18.3]],
    [[20.5, 2], [19.8, 1.3], [3.5, 17.6], [4.2, 18.3]]], rings: [[12, 9.8, 10]] },
  balloon: { polys: [[...Array(24)].map((_, i) => [12 + 9 * Math.cos(i * Math.PI / 12), 12 + 9 * Math.sin(i * Math.PI / 12)])],
    lines: [[[12, 3], [12, 21]], [[3, 12], [21, 12]], [[5.6, 5.6], [18.4, 18.4]], [[18.4, 5.6], [5.6, 18.4]]] },
  airship: { polys: [[...Array(24)].map((_, i) => [12 + 3.6 * Math.cos(i * Math.PI / 12), 12 + 10.5 * Math.sin(i * Math.PI / 12)]),
    ..._wing(12, 19, 2.6, 2.2, 9, 0.6, 2)] },
  drone: { polys: [_rect(9.5, 9.5, 5, 5), [[10, 10], [5.2, 4.6], [4.6, 5.2], [9.6, 10.4]], [[14, 10], [18.8, 4.6], [19.4, 5.2], [14.4, 10.4]],
    [[10, 14], [5.2, 19.4], [4.6, 18.8], [9.6, 13.6]], [[14, 14], [18.8, 19.4], [19.4, 18.8], [14.4, 13.6]]],
    rings: [[5, 5, 3], [19, 5, 3], [5, 19, 3], [19, 19, 3]] },
};
// ---- per-type silhouettes, built from each aircraft's real measurements (metres) and scaled into the 24×24 box.
// L length, S span, W fuselage width; sw wing sweep (°), wy wing root leading edge (fraction of L), rc root chord (fraction
// of S), tr taper; eng = underwing engine offsets from the centreline (d wide, el long); rear = tail-mounted pods
// [offset, d, el, front as fraction of L]; pair = two engines side by side in each pod; centre = a third engine on the fin; props = propeller diameter (turboprops and
// singles); ts/tc/tail = tailplane span (fraction of S), root chord (fraction of L) and leading edge (fraction of L)
function _air({ L, S, W, sw = 25, wy = 0.38, rc = 0.18, tr = 0.27, ts = 0.34, tc = 0.1, tsw = 30, tail, tcf = 0.24, nl = 1.4,
  eng = [], d = 2, el = 4.5, rear = null, centre = false, props = 0, nacW = 0, kink = sw > 12, pair = false }) {
  const k = 22.6 / Math.max(L, S), y0 = 12 - L * k / 2, X = (x) => 12 + x * k, Y = (y) => y0 + y * k;
  const P = (pts) => pts.map(([x, y]) => [X(x), Y(y)]), both = (pts) => [P(pts), P(pts.map(([x, y]) => [-x, y]))];
  const r = W / 2, nose = [];
  for (let a = 0; a <= 90; a += 15) nose.push([r * Math.sin(a * Math.PI / 180), r * nl * (1 - Math.cos(a * Math.PI / 180))]);
  const half = [...nose, [r, L * (1 - tcf)], [r * 0.28, L]];
  const body = P([...half, ...half.reverse().map(([x, y]) => [-x, y])]);
  // a wing (or tailplane): leading edge swept back, trailing edge straight across inboard of the kink
  const wing = (y, span, root, taper, sweep, inner, kinked) => {
    const t = Math.tan(sweep * Math.PI / 180), semi = span / 2, tipLE = y + t * (semi - inner), xk = inner + 0.34 * (semi - inner);
    const pts = [[inner * 0.98, y], [semi, tipLE], [semi, tipLE + root * taper]];
    if (kinked && y + t * (xk - inner) + root * taper * 1.4 < y + root) pts.push([xk, y + root]);
    pts.push([inner * 0.98, y + root]);
    return { pts, le: (x) => y + t * (Math.max(x, inner) - inner) };
  };
  const w = wing(wy * L, S, rc * S, tr, sw, r * 0.9, kink);
  const tChord = tc * L, tY = tail ?? 1 - tc - 0.035;
  const tp = wing(tY * L, Math.max(ts * S, W * 1.6), tChord, 0.45, tsw, r * 0.45, false);
  const polys = [body, ...both(w.pts), ...both(tp.pts)], blades = [];
  const pod = (x, y, dd, len) => [[x - dd / 2, y + dd * 0.15], [x - dd * 0.35, y], [x + dd * 0.35, y], [x + dd / 2, y + dd * 0.15],
    [x + dd * 0.4, y + len], [x - dd * 0.4, y + len]];
  for (const x of eng) {
    const front = w.le(x) - el * (props ? 0.42 : 0.62), dd = nacW || d;
    if (pair) polys.push(...both(pod(x - dd * 0.52, front, dd, el)), ...both(pod(x + dd * 0.52, front, dd, el)));   // two engines to a pod
    else polys.push(...both(pod(x, front, dd, el)));
    if (props) blades.push(...both([[x - props / 2, front - 0.35], [x + props / 2, front - 0.35], [x + props / 2, front - 0.05], [x - props / 2, front - 0.05]]));
  }
  if (props && !eng.length) blades.push(P([[-props / 2, -0.32], [props / 2, -0.32], [props / 2, -0.04], [-props / 2, -0.04]]));
  if (rear) {
    const [x, dd, len, f] = rear;
    polys.push(...both(pod(x, f * L, dd, len)), ...both([[r * 0.6, f * L + len * 0.35], [x, f * L + len * 0.35], [x, f * L + len * 0.65], [r * 0.6, f * L + len * 0.65]]));
  }
  if (centre) {                                                  // the third engine on the fin, with its intake shown dark
    const f = tY * L - d * 0.9;
    polys.push(P(pod(0, f, d * 1.05, d * 2.8)));
    blades.push(P([[-d * 0.36, f + 0.1], [d * 0.36, f + 0.1], [d * 0.36, f + 0.75], [-d * 0.36, f + 0.75]]));
  }
  return { polys, blades };
}
// a helicopter from its rotor diameter R, blade count n, length L (nose to tail rotor) and cabin width W
function _rotor({ R, n, L, W }) {
  const hub = 0.3 * L, top = Math.min(0, hub - R / 2), bot = Math.max(L, hub + R / 2), k = 22.6 / Math.max(bot - top, R);
  const y0 = 12 - (top + bot) / 2 * k, X = (x) => 12 + x * k, Y = (y) => y0 + y * k;
  const cabin = [...Array(20)].map((_, i) => [X(W / 2 * Math.cos(i * Math.PI / 10)), Y(hub + 0.2 * L * Math.sin(i * Math.PI / 10) * (i < 10 ? 1.25 : 1.1))]);
  const boom = [[X(-W * 0.13), Y(hub)], [X(W * 0.13), Y(hub)], [X(W * 0.09), Y(L)], [X(-W * 0.09), Y(L)]];
  const fin = [[X(-W * 0.75), Y(L * 0.9)], [X(W * 0.75), Y(L * 0.9)], [X(W * 0.75), Y(L * 0.94)], [X(-W * 0.75), Y(L * 0.94)]];
  const blades = [...Array(n)].map((_, i) => {
    const a = (i * 2 * Math.PI) / n + Math.PI / 4, c = Math.cos(a), s = Math.sin(a), q = 0.32, rr = R / 2 * k;
    return [[12 - s * q, Y(hub) + c * q], [12 + c * rr - s * q, Y(hub) + s * rr + c * q], [12 + c * rr + s * q, Y(hub) + s * rr - c * q], [12 + s * q, Y(hub) - c * q]];
  });
  return { polys: [cabin, boom, fin, ...blades], rings: [[12, Y(hub), R / 2 * k]] };
}
// any outline given as one half (x ≥ 0) in metres, nose at y = 0, mirrored
function _outline(L, S, ...halves) {
  const k = 22.6 / Math.max(L, S), y0 = 12 - L * k / 2;
  return { polys: halves.flatMap((h) => [h.map(([x, y]) => [12 + x * k, y0 + y * k]), h.map(([x, y]) => [12 - x * k, y0 + y * k])]) };
}
const _fighterBody = (L, W, tailW = 0.6) => [[0, 0], [W * 0.3, L * 0.06], [W / 2, L * 0.2], [W / 2, L * 0.9], [tailW / 2, L], [0, L]];

// the templates the types below are built from, then each type with its name and measurements
const _A32 = { W: 3.95, sw: 25, wy: 0.36, eng: [5.75], d: 2.2, el: 4.3, ts: 0.35 };
const _B73 = { W: 3.76, sw: 25, wy: 0.37, eng: [4.9], d: 2, el: 3.9, ts: 0.39 };
const _B73N = { ..._B73, eng: [4.9], d: 2.1, el: 4.2, tr: 0.22 };
const _B73M = { ..._B73N, d: 2.3, el: 4.6 };
const _EJET = { W: 3.0, sw: 23.5, wy: 0.38, eng: [4.5], d: 1.7, el: 3.6, ts: 0.38 };
const _E2 = { ..._EJET, sw: 26, eng: [5], d: 2.1, el: 4.1, tr: 0.22 };
const _CRJ = { W: 2.7, sw: 26, wy: 0.45, rc: 0.2, tr: 0.3, ts: 0.3, tc: 0.08, tail: 0.89, tsw: 32, rear: [2.4, 1.4, 3.9, 0.72] };
const _ERJ = { W: 2.28, sw: 22.7, wy: 0.42, rc: 0.21, tr: 0.33, ts: 0.38, tc: 0.08, tail: 0.88, rear: [2.1, 1.3, 3.8, 0.7] };
const _A33 = { W: 5.64, sw: 30, wy: 0.36, rc: 0.17, tr: 0.25, eng: [9.4], d: 3.1, el: 6.8, ts: 0.32 };
const _A34 = { ..._A33, eng: [10.4, 19.4], d: 2.6, el: 5.4 };
const _B76 = { W: 5.03, sw: 31.5, wy: 0.37, rc: 0.19, eng: [7.6], d: 2.9, el: 5.6, ts: 0.39 };
const _B77 = { W: 6.2, sw: 31.6, wy: 0.37, rc: 0.2, tr: 0.22, eng: [9.6], d: 3.6, el: 7.2, ts: 0.35 };
const _B78 = { W: 5.77, sw: 32.2, wy: 0.37, rc: 0.17, tr: 0.2, eng: [9.0], d: 3.3, el: 6.8, ts: 0.33 };
const _A35 = { W: 5.96, sw: 31.9, wy: 0.37, rc: 0.18, tr: 0.2, eng: [9.6], d: 3.6, el: 7.2, ts: 0.31 };
const _B74 = { W: 6.5, sw: 37.5, wy: 0.33, rc: 0.23, tr: 0.25, eng: [12.6, 21.1], d: 2.7, el: 5.6, ts: 0.34, tsw: 37 };
const _BIZ = { sw: 27, wy: 0.44, rc: 0.2, tr: 0.3, ts: 0.34, tc: 0.09, tail: 0.88, tsw: 33, nl: 1.9 };
const _DH8 = { W: 2.7, sw: 3, wy: 0.36, rc: 0.1, tr: 0.55, ts: 0.3, tc: 0.08, tail: 0.89, nl: 1.6, el: 5.5, nacW: 1.3, kink: false };
const _GA = { sw: 2, wy: 0.27, rc: 0.14, tr: 0.75, ts: 0.32, tc: 0.13, tcf: 0.55, nl: 0.8, kink: false, tail: 0.84 };
const AC_MODELS = {
  A318: ["Airbus A318", { ..._A32, L: 31.4, S: 34.1 }], A319: ["Airbus A319", { ..._A32, L: 33.8, S: 35.8 }],
  A320: ["Airbus A320", { ..._A32, L: 37.6, S: 35.8 }], A20N: ["Airbus A320neo", { ..._A32, L: 37.6, S: 35.8, d: 2.5, el: 4.8 }],
  A321: ["Airbus A321", { ..._A32, L: 44.5, S: 35.8 }],
  A310: ["Airbus A310", { W: 5.64, sw: 28, wy: 0.37, rc: 0.19, L: 46.7, S: 43.9, eng: [7.2], d: 2.8, el: 5.4, ts: 0.37 }],
  A332: ["Airbus A330-200", { ..._A33, L: 58.8, S: 60.3 }], A333: ["Airbus A330-300", { ..._A33, L: 63.7, S: 60.3 }],
  A338: ["Airbus A330-800neo", { ..._A33, L: 58.8, S: 64, d: 3.5, el: 7.2 }], A339: ["Airbus A330-900neo", { ..._A33, L: 63.7, S: 64, d: 3.5, el: 7.2 }],
  A343: ["Airbus A340-300", { ..._A34, L: 63.7, S: 60.3 }], A346: ["Airbus A340-600", { ..._A34, L: 75.4, S: 63.5, eng: [11, 19.6], d: 3, el: 6 }],
  A359: ["Airbus A350-900", { ..._A35, L: 66.8, S: 64.75 }], A35K: ["Airbus A350-1000", { ..._A35, L: 73.8, S: 64.75 }],
  A388: ["Airbus A380", { W: 7.14, sw: 33.5, wy: 0.3, rc: 0.22, tr: 0.2, L: 72.7, S: 79.75, eng: [15.2, 25.7], d: 3.2, el: 6.8, ts: 0.39, tc: 0.12 }],
  A124: ["Antonov An-124", { W: 7.3, sw: 32, wy: 0.37, rc: 0.2, tr: 0.3, L: 69.1, S: 73.3, eng: [10.2, 18.6], d: 2.5, el: 5.6, ts: 0.34 }],
  A225: ["Antonov An-225", { W: 7.3, sw: 32, wy: 0.37, rc: 0.2, tr: 0.3, L: 84, S: 88.4, eng: [10.2, 16.8, 23.4], d: 2.5, el: 5.6, ts: 0.37 }],
  A400: ["Airbus A400M", { W: 5.6, sw: 15, wy: 0.36, rc: 0.15, tr: 0.4, L: 45.1, S: 42.4, eng: [7.2, 13.6], props: 5.3, nacW: 1.5, el: 6, ts: 0.46, tc: 0.12, kink: false }],
  AN26: ["Antonov An-26", { W: 2.9, sw: 6, wy: 0.37, rc: 0.13, tr: 0.45, L: 23.8, S: 29.2, eng: [4.6], props: 3.9, nacW: 1.6, el: 6, ts: 0.34, tc: 0.12, kink: false }],
  B712: ["Boeing 717", { W: 3.34, sw: 24.5, wy: 0.42, rc: 0.21, L: 37.8, S: 28.4, ts: 0.39, tc: 0.08, tail: 0.89, rear: [2.9, 1.8, 4.6, 0.7] }],
  B733: ["Boeing 737-300", { ..._B73, L: 33.4, S: 28.9 }], B734: ["Boeing 737-400", { ..._B73, L: 36.4, S: 28.9 }],
  B735: ["Boeing 737-500", { ..._B73, L: 31, S: 28.9 }], B736: ["Boeing 737-600", { ..._B73N, L: 31.2, S: 34.3 }],
  B737: ["Boeing 737-700", { ..._B73N, L: 33.6, S: 35.8 }], B738: ["Boeing 737-800", { ..._B73N, L: 39.5, S: 35.8 }],
  B739: ["Boeing 737-900", { ..._B73N, L: 42.1, S: 35.8 }], B37M: ["Boeing 737 MAX 7", { ..._B73M, L: 35.6, S: 35.9 }],
  B38M: ["Boeing 737 MAX 8", { ..._B73M, L: 39.5, S: 35.9 }], B39M: ["Boeing 737 MAX 9", { ..._B73M, L: 42.2, S: 35.9 }],
  B744: ["Boeing 747-400", { ..._B74, L: 70.7, S: 64.4 }], B748: ["Boeing 747-8", { ..._B74, L: 76.3, S: 68.4, d: 3.1, el: 6.2, tr: 0.2 }],
  B752: ["Boeing 757-200", { W: 3.76, sw: 25, wy: 0.35, rc: 0.2, L: 47.3, S: 38.05, eng: [6.4], d: 2.5, el: 5, ts: 0.39 }],
  B753: ["Boeing 757-300", { W: 3.76, sw: 25, wy: 0.37, rc: 0.2, L: 54.4, S: 38.05, eng: [6.4], d: 2.5, el: 5, ts: 0.39 }],
  B762: ["Boeing 767-200", { ..._B76, L: 48.5, S: 47.6 }], B763: ["Boeing 767-300", { ..._B76, L: 54.9, S: 47.6 }],
  B764: ["Boeing 767-400", { ..._B76, L: 61.4, S: 51.9, tr: 0.2 }],
  B772: ["Boeing 777-200", { ..._B77, L: 63.7, S: 60.9 }], B77L: ["Boeing 777-200LR", { ..._B77, L: 63.7, S: 64.8, d: 3.9, tr: 0.18 }],
  B773: ["Boeing 777-300", { ..._B77, L: 73.9, S: 60.9 }], B77W: ["Boeing 777-300ER", { ..._B77, L: 73.9, S: 64.8, d: 3.9, tr: 0.18 }],
  B788: ["Boeing 787-8", { ..._B78, L: 56.7, S: 60.1 }], B789: ["Boeing 787-9", { ..._B78, L: 62.8, S: 60.1 }],
  B78X: ["Boeing 787-10", { ..._B78, L: 68.3, S: 60.1 }],
  BCS1: ["Airbus A220-100", { W: 3.7, sw: 25, wy: 0.38, L: 35, S: 35.1, eng: [5.4], d: 2.3, el: 4.5, ts: 0.34, tr: 0.22 }],
  BCS3: ["Airbus A220-300", { W: 3.7, sw: 25, wy: 0.39, L: 38.7, S: 35.1, eng: [5.4], d: 2.3, el: 4.5, ts: 0.34, tr: 0.22 }],
  E170: ["Embraer 170", { ..._EJET, L: 29.9, S: 26 }], E175: ["Embraer 175", { ..._EJET, L: 31.7, S: 28.65 }],
  E190: ["Embraer 190", { ..._EJET, L: 36.2, S: 28.7, eng: [5], d: 1.9, el: 3.9 }], E195: ["Embraer 195", { ..._EJET, L: 38.7, S: 28.7, eng: [5], d: 1.9, el: 3.9 }],
  E290: ["Embraer E190-E2", { ..._E2, L: 36.2, S: 33.7 }], E295: ["Embraer E195-E2", { ..._E2, L: 41.5, S: 35.1 }],
  E135: ["Embraer ERJ-135", { ..._ERJ, L: 26.3, S: 20 }], E145: ["Embraer ERJ-145", { ..._ERJ, L: 29.9, S: 20 }],
  CRJ2: ["Bombardier CRJ200", { ..._CRJ, L: 26.8, S: 21.2 }], CRJ7: ["Bombardier CRJ700", { ..._CRJ, L: 32.5, S: 23.2, rear: [2.5, 1.5, 4, 0.73] }],
  CRJ9: ["Bombardier CRJ900", { ..._CRJ, L: 36.4, S: 24.9, rear: [2.5, 1.5, 4, 0.75] }], CRJX: ["Bombardier CRJ1000", { ..._CRJ, L: 39.1, S: 26.2, rear: [2.5, 1.5, 4, 0.76] }],
  MD80: ["McDonnell Douglas MD-80", { W: 3.34, sw: 24.5, wy: 0.44, rc: 0.2, L: 45.1, S: 32.9, ts: 0.37, tc: 0.07, tail: 0.9, rear: [2.8, 1.7, 5, 0.72] }],
  MD11: ["McDonnell Douglas MD-11", { W: 6, sw: 35, wy: 0.33, rc: 0.21, L: 61.6, S: 51.7, eng: [8.6], d: 3, el: 6, ts: 0.36, centre: true, tc: 0.08, tail: 0.86 }],
  DC10: ["McDonnell Douglas DC-10", { W: 6, sw: 35, wy: 0.33, rc: 0.22, L: 55.5, S: 50.4, eng: [8.6], d: 3, el: 6, ts: 0.4, centre: true, tc: 0.09, tail: 0.85 }],
  C17: ["Boeing C-17 Globemaster III", { W: 6.85, sw: 25, wy: 0.33, rc: 0.21, tr: 0.3, L: 53, S: 51.75, eng: [7.8, 14.2], d: 2.2, el: 5.2, ts: 0.38, tc: 0.1, tail: 0.86 }],
  IL76: ["Ilyushin Il-76", { W: 4.8, sw: 25, wy: 0.38, rc: 0.2, tr: 0.3, L: 46.6, S: 50.5, eng: [7.8, 14.2], d: 1.9, el: 5, ts: 0.34, tc: 0.1, tail: 0.86 }],
  B52: ["Boeing B-52 Stratofortress", { W: 3.7, sw: 35, wy: 0.33, rc: 0.21, tr: 0.32, L: 48.5, S: 56.4, eng: [8.3, 16.4], d: 1.45, el: 5.2, pair: true, ts: 0.27, tc: 0.11, tcf: 0.18 }],
  C130: ["Lockheed C-130 Hercules", { W: 4.3, sw: 0, wy: 0.34, rc: 0.12, tr: 0.5, L: 29.8, S: 40.4, eng: [4.9, 9.9], props: 4.1, nacW: 1.2, el: 5.4, ts: 0.39, tc: 0.13, kink: false, tcf: 0.32 }],
  DH8A: ["De Havilland Dash 8-100", { ..._DH8, L: 22.3, S: 25.9, eng: [3.9], props: 4 }], DH8C: ["De Havilland Dash 8-300", { ..._DH8, L: 25.7, S: 27.4, eng: [3.9], props: 4 }],
  DH8D: ["De Havilland Dash 8-400", { ..._DH8, L: 32.8, S: 28.4, eng: [4.1], props: 4.1, wy: 0.4, nacW: 1.45, el: 6.5 }],
  B350: ["Beechcraft King Air 350", { ..._GA, W: 1.6, L: 14.2, S: 17.65, wy: 0.33, rc: 0.15, tr: 0.5, eng: [2.6], props: 2.5, nacW: 0.85, el: 3.6, ts: 0.32, tc: 0.1, tail: 0.88, tcf: 0.4, nl: 1.6 }],
  BE58: ["Beechcraft Baron 58", { ..._GA, W: 1.3, L: 9.1, S: 11.5, wy: 0.3, rc: 0.17, tr: 0.55, eng: [1.75], props: 1.9, nacW: 0.75, el: 2.9, ts: 0.36, nl: 1.6 }],
  DA42: ["Diamond DA42", { ..._GA, W: 1.1, L: 8.6, S: 13.6, wy: 0.27, rc: 0.11, tr: 0.6, eng: [1.65], props: 1.9, nacW: 0.7, el: 2.6, ts: 0.27, tail: 0.88, tc: 0.1, nl: 1.6 }],
  DA40: ["Diamond DA40", { ..._GA, W: 1.1, L: 8, S: 11.9, wy: 0.3, rc: 0.12, tr: 0.6, props: 1.8, ts: 0.3, tail: 0.88, tc: 0.1 }],
  C152: ["Cessna 152", { ..._GA, W: 1.05, L: 7.3, S: 10.1, props: 1.75, ts: 0.34 }],
  C172: ["Cessna 172 Skyhawk", { ..._GA, W: 1.1, L: 8.3, S: 11, props: 1.9, ts: 0.31 }],
  C208: ["Cessna 208 Caravan", { ..._GA, W: 1.6, L: 11.5, S: 15.9, wy: 0.3, rc: 0.13, props: 2.7, ts: 0.39, tc: 0.12 }],
  SR22: ["Cirrus SR22", { ..._GA, W: 1.27, L: 7.9, S: 11.7, wy: 0.3, rc: 0.12, tr: 0.55, props: 2, ts: 0.33 }],
  PC12: ["Pilatus PC-12", { ..._GA, W: 1.6, L: 14.4, S: 16.3, wy: 0.33, rc: 0.15, tr: 0.5, props: 2.7, ts: 0.32, tc: 0.1, tail: 0.88, tcf: 0.45, nl: 1.6 }],
  C510: ["Cessna Citation Mustang", { ..._BIZ, W: 1.6, sw: 10, L: 12.4, S: 13.2, ts: 0.4, rear: [1.25, 0.65, 2.1, 0.62] }],
  C750: ["Cessna Citation X", { ..._BIZ, W: 2.2, sw: 37, L: 22, S: 19.4, rear: [1.65, 1.05, 3.3, 0.66] }],
  CL60: ["Bombardier Challenger 600", { ..._BIZ, W: 2.7, sw: 25, L: 20.9, S: 19.6, ts: 0.32, rear: [1.95, 1.15, 3.5, 0.66] }],
  GL5T: ["Bombardier Global 5000", { ..._BIZ, W: 2.7, sw: 35, L: 29.5, S: 28.7, ts: 0.3, rear: [2.15, 1.35, 4.1, 0.68] }],
  GLF5: ["Gulfstream G550", { ..._BIZ, W: 2.4, sw: 27, L: 29.4, S: 28.5, ts: 0.35, rear: [2.05, 1.25, 3.9, 0.67] }],
  GLF6: ["Gulfstream G650", { ..._BIZ, W: 2.7, sw: 36, L: 30.4, S: 30.4, ts: 0.34, rear: [2.25, 1.35, 4.1, 0.67] }],
  PC24: ["Pilatus PC-24", { ..._BIZ, W: 2, sw: 10, L: 16.9, S: 17, ts: 0.36, rear: [1.6, 0.95, 2.9, 0.64] }],
  B06: ["Bell 206 JetRanger", { shape: _rotor({ R: 10.2, n: 2, L: 9.5, W: 1.3 }) }],
  H160: ["Airbus H160", { shape: _rotor({ R: 13.4, n: 5, L: 13.5, W: 1.9 }) }],
  F16: ["General Dynamics F-16", { shape: _outline(15.06, 9.45, _fighterBody(15.06, 1.5, 0.9), [[0.6, 3.2], [1.3, 6.6], [4.73, 10.6], [4.73, 11.4], [0.7, 11.4]],
    [[0.6, 12.3], [2.8, 14.1], [2.8, 15], [0.6, 15]]) }],
  F18: ["Boeing F/A-18 Hornet", { shape: _outline(17.1, 12.3, _fighterBody(17.1, 1.6, 1.4), [[0.65, 3.6], [1.6, 7.5], [6.15, 10.6], [6.15, 11.7], [1.2, 11.9]],
    [[0.7, 13.3], [3.3, 15.6], [3.3, 16.6], [0.7, 16.6]]) }],
  F35: ["Lockheed Martin F-35", { shape: _outline(15.7, 10.7, _fighterBody(15.7, 1.9, 1.3), [[0.9, 6.6], [5.35, 10.6], [5.35, 11.5], [0.9, 11.5]],
    [[0.9, 12.7], [3.4, 14.7], [3.4, 15.6], [0.7, 15.6]]) }],
  CONC: ["Concorde", { shape: _outline(61.7, 25.6, _fighterBody(61.7, 2.9, 0.4), [[1.4, 19], [3.2, 29], [5.8, 36], [9.5, 42.5], [12.8, 50.5], [12.8, 53], [1.4, 55]],
    [[2.9, 45.5], [5.6, 45.5], [5.6, 56.5], [2.9, 56.5]]) }],
};
// other designators drawn with one of the types above
const AC_MODEL_ALIASES = { A19N: "A319", A21N: "A321", A342: "A343", A345: "A346", B731: "B733", B732: "B733", B742: "B744", B741: "B744",
  B743: "B744", B74S: "B744", B74R: "B744", B3XM: "B39M", B778: "B77W", B779: "B77W", A337: "A332", E75L: "E175", E75S: "E175",
  CRJ1: "CRJ2", CRJ5: "CRJ7", E35L: "E135", E45X: "E145", MD81: "MD80", MD82: "MD80", MD83: "MD80", MD87: "MD80", MD88: "MD80",
  MD90: "MD80", C30J: "C130", DH8B: "DH8A", GLF4: "GLF5", GLEX: "GL5T", GL6T: "GL5T", B06T: "B06", F18H: "F18", F18S: "F18",
  C150: "C152", C77R: "C172", SR20: "SR22", S22T: "SR22", BE55: "BE58", G58: "BE58", BE20: "B350", BE30: "B350", A220: "BCS3" };
const AC_MODEL_SHAPES = {};
for (const [code, [, spec]] of Object.entries(AC_MODELS)) AC_MODEL_SHAPES[code] = spec.shape || _air(spec);
// how big a type draws (1 = an A320), from its real size: an A380 draws nearly twice an A320, a C172 about a third
const _modelDim = (spec) => spec.shape ? { B06: 10.2, H160: 13.4, F16: 15.06, F18: 17.1, F35: 15.7, CONC: 61.7 }[Object.keys(AC_MODELS).find((c) => AC_MODELS[c][1] === spec)] : Math.max(spec.L, spec.S);
const AC_MODEL_SIZES = Object.fromEntries(Object.entries(AC_MODELS).map(([c, [, spec]]) => [c, +Math.max(0.36, Math.min(1.85, (_modelDim(spec) / 37.6) ** 0.8)).toFixed(2)]));
function acModel(type) { const d = acDesignator(type); return AC_MODELS[d] ? d : AC_MODEL_ALIASES[d] || null; }

// how big each family draws (1 = an A320)
const AC_SIZES = { narrow: 1, wide: 1.55, quad: 1.75, rearjet: 0.82, bizjet: 0.7, turboprop: 0.8, turboprop4: 1.15, twin: 0.55,
  single: 0.5, glider: 0.55, fighter: 0.6, delta: 1.4, heli: 0.6, balloon: 0.5, airship: 1.4, drone: 0.45 };
// how much smaller an aircraft draws while it's on the ground, and the size limits the map keeps to
const AC_GROUND_SCALE = 0.65, AC_SIZE_MIN = 0.75, AC_GROUND_MIN = 0.58, AC_SIZE_MAX = 1.85;
// on the ground: what the network or sim says, else slower than 40 kt (helicopters hover, so only when told)
function acOnGround(p) {
  if (!p) return false;
  if (typeof p.on_ground === "boolean") return p.on_ground;
  return typeof p.gs === "number" && isFinite(p.gs) && p.gs < 40 && acFamily(p.type) !== "heli";
}
// the scale an aircraft draws at on the map: its type's size, smaller on the ground
function acMapScale(type, onGround = false) {
  const s = Math.max(AC_SIZE_MIN, Math.min(AC_SIZE_MAX, acIconFor(type).size));
  return onGround ? Math.max(AC_GROUND_MIN, s * AC_GROUND_SCALE) : s;
}
const AC_FAMILY_NAMES = { narrow: "Narrow-body jet", wide: "Wide-body twin jet", quad: "Four-engine jet", rearjet: "Regional jet (rear engines)",
  bizjet: "Business jet", turboprop: "Twin turboprop", turboprop4: "Four-engine turboprop", twin: "Light twin", single: "Single-engine",
  glider: "Glider", fighter: "Fighter / military jet", delta: "Delta wing", heli: "Helicopter", balloon: "Balloon", airship: "Airship", drone: "Drone" };

// ---- which family each ICAO type designator belongs to
const AC_FAMILIES = {
  wide: "A306 A30B A310 A332 A333 A337 A338 A339 A359 A35K B762 B763 B764 B772 B773 B77L B77W B778 B779 B788 B789 B78X DC10 MD11 L101 IL86 K35R KC10 A3ST BLCF",
  quad: "A342 A343 A345 A346 A388 B741 B742 B743 B744 B748 B74D B74R B74S IL62 IL96 C17 C5 C5M A124 A225 B52 E3TF E3CF VC10 DC8 B703 B701 K35E E6 IL76",
  narrow: "A318 A319 A320 A321 A19N A20N A21N B731 B732 B733 B734 B735 B736 B737 B738 B739 B37M B38M B39M B3XM B752 B753 B721 B722 C919 MC23 T204 T154 BCS1 BCS3 A220 E170 E175 E190 E195 E290 E295 E390 E75L E75S SU95 AN72 AN74 F28 B461 B462 B463 RJ70 RJ85 RJ1H",
  rearjet: "CRJ1 CRJ2 CRJ7 CRJ9 CRJX CRJ5 E135 E145 E35L E45X MD81 MD82 MD83 MD87 MD88 MD90 DC91 DC93 DC95 DC9 F70 F100 B712 T134 YK42 YK40 BA11",
  bizjet: "C500 C501 C510 C525 C25A C25B C25C C25M C526 C550 C551 C560 C56X C650 C680 C68A C700 C750 E50P E55P E545 E550 HDJT SF50 PC24 LJ23 LJ24 LJ25 LJ31 LJ35 LJ40 LJ45 LJ55 LJ60 LJ70 LJ75 CL30 CL35 CL60 GL5T GL7T GLEX GL6T GLF2 GLF3 GLF4 GLF5 GLF6 G150 G200 G280 FA10 FA20 FA50 FA7X FA8X F900 F2TH ASTR GALX H25A H25B H25C BE40 PRM1 EA50 MU30 WW24 LEG2",
  turboprop: "AT43 AT44 AT45 AT46 AT72 AT73 AT75 AT76 DH8A DH8B DH8C DH8D SF34 SB20 D328 J328 JS31 JS32 JS41 E120 F50 F27 SW4 B190 BE20 BE30 B350 BE9L BE9T BE99 C441 C425 PAY1 PAY2 PAY3 PAY4 DHC6 L410 C212 CN35 C295 AN26 AN24 AN32 Y12 P180 E2 MU2 AC90 AC95 AC11 P68T",
  turboprop4: "C130 C30J L188 P3 AN12 DHC7 A400 C160 IL18",
  twin: "BE58 BE55 BE56 BE60 BE76 BE95 DA42 DA62 PA23 PA27 PA30 PA31 PA34 PA44 PA60 C303 C310 C320 C335 C340 C402 C404 C414 C421 C337 P68 AEST BN2P TOBA G58 VLOT",
  single: "C150 C152 C162 C170 C172 C175 C177 C180 C182 C185 C206 C207 C208 C210 C77R P210 PA18 PA20 PA22 PA24 PA25 PA28 P28A P28B P28R P28S P28T PA32 P32R P32T PA38 PA46 P46T M600 SR20 SR22 S22T DA20 DA40 DA50 DV20 TBM7 TBM8 TBM9 PC6 PC7 PC9 PC12 PC21 KODI M20P M20T BE33 BE35 BE36 A210 A5 AT8T AT6T TEX2 T6 J3 CUB DHC1 DHC2 DHC3 RV3 RV4 RV4T RV6 RV7 RV8 RV9 RV10 RV12 RV14 RV15 G115 VELO SUCO EM10 E300 EXTR ULAC CORS HCAT P47 P51 SPIT HURI SASP GA8 FDCT F8L T28 YK52 BT7 F406 U2 HUNT ME09 BE18 DC3 C47 DC6 DC4 LANC B17 B24 B25 B29 JU52",
  glider: "GLID ASK21 AS21 DG1T DG80 DISC LS8 VENT ARCP NIMB",
  fighter: "F14 F15 F16 F18 F18H F18S F22 F35 F4 F5 F104 F8 EUFI RFAL GRIF JAS39 SU25 SU27 SU30 SU33 SU35 SU57 MG15 MG19 MG21 MG23 MG29 MIR2 MRF1 TOR JAGR HAR HAWK T38 T45 A4 A7 A10 AJ37 FC1 JF17 L39 L159 M339 C101 MB33 STRK KFIR SR71 B1 B2 F117 ALPJ YK13",
  delta: "CONC VULC MIRA SSAB",
  heli: "H60 S70 S76 S92 S61 S64 EC20 EC30 EC35 EC45 EC55 EC75 EC25 H125 H130 H135 H145 H155 H160 H175 H215 H225 AS50 AS55 AS65 AS32 B06 B06T B105 B407 B412 B427 B429 B430 B505 B212 B47G R22 R44 R66 A109 A119 A139 A169 A189 A149 EH10 CH47 H47 MI8 MI17 MI24 MI26 KA50 KA52 KA32 UH1 H64 GAZL LYNX NH90 OH58 AH64 V22 CABR",
  balloon: "BALL", airship: "SHIP", drone: "DRON UAV",
};
const AC_FAMILY = {};
for (const [fam, codes] of Object.entries(AC_FAMILIES)) for (const c of codes.split(/\s+/)) if (c && !AC_FAMILY[c]) AC_FAMILY[c] = fam;

// "H/B744/L", "B738/M", "a320", "A20N-200" → the 2–4 character designator
function acDesignator(type) {
  const parts = String(type || "").toUpperCase().split("/").map((s) => s.trim()).filter(Boolean);
  const main = parts.length > 1 && /^[HLMJS]$/.test(parts[0]) ? parts[1] : parts[0] || "";
  const m = main.match(/^[A-Z0-9]{2,4}/);
  return m ? m[0] : "";
}
// the family for a type: listed designators first, then good guesses from how designators are built
function acFamily(type) {
  const d = acDesignator(type);
  if (!d) return null;
  if (AC_FAMILY[d]) return AC_FAMILY[d];
  if (/^(B74|A34|A38|IL9)/.test(d)) return "quad";
  if (/^(B77|B78|A33|A35|B76)/.test(d)) return "wide";
  if (/^(A3[12]|A2|B73|B3|B75|E1|E2|E7|BCS|C9)/.test(d)) return "narrow";
  if (/^(CRJ|E13|E14|MD8|MD9|DC9)/.test(d)) return "rearjet";
  if (/^(GLF|GL|LJ|CL[36]|FA|C25|C5|C6|C7|E5)/.test(d)) return "bizjet";
  if (/^(AT[4-7]|DH8|SF3|JS|BE[29]|B35)/.test(d)) return "turboprop";
  if (/^(C1[5-9]|C2[01]|PA|P28|SR2|DA[24]|TBM|PC|RV|M20)/.test(d)) return "single";
  if (/^(H|EC|AS|B4|R[246]|MI|KA|S7|S9)/.test(d) && d.length === 4 && /\d/.test(d)) return "heli";
  return null;
}
// the simulator's aircraft title ("Airbus A320 Neo Asobo", "Cessna 172 Skyhawk") → a designator, when there's no plan
const AC_TITLE_HINTS = [[/\bA32NX\b/i, () => "A20N"], [/\b(A3[0-9]{2})(?:\s*-?\s*NEO|N)\b/i, (m) => ({ A319: "A19N", A320: "A20N", A321: "A21N" })[m[1].toUpperCase()] || m[1]],
  [/\b(A3[0-9]{2}|A220|A400)\b/i, (m) => m[1].toUpperCase().replace("A220", "BCS3")], [/\b(?:B|Boeing\s*)?737\s*-?\s*(?:MAX\s*)?([6-9])/i, (m) => /max/i.test(m[0]) ? `B3${m[1]}M` : `B73${m[1]}`],
  [/\b(?:Boeing\s*)?747/i, () => "B744"], [/\b(?:Boeing\s*)?777/i, () => "B77W"], [/\b(?:Boeing\s*)?787/i, () => "B789"],
  [/\b(?:Boeing\s*)?767/i, () => "B763"], [/\b(?:Boeing\s*)?757/i, () => "B752"], [/\bA380/i, () => "A388"], [/\bCRJ/i, () => "CRJ7"],
  [/\bE-?Jet|\bE1[79]5|\bE170|\bE190/i, () => "E190"], [/\bATR/i, () => "AT76"], [/\bDash\s*8|\bQ400/i, () => "DH8D"],
  [/\bKing\s*Air/i, () => "BE20"], [/\bCaravan/i, () => "C208"], [/\bCessna\s*(1[5-8]\d|2[01]\d)/i, (m) => "C" + m[1]],
  [/\bCitation/i, () => "C56X"], [/\bLearjet/i, () => "LJ45"], [/\bGulfstream|\bG-?[4-7]00\b/i, () => "GLF5"],
  [/\bTBM/i, () => "TBM9"], [/\bPC-?12/i, () => "PC12"], [/\bSR2[02]/i, () => "SR22"], [/\bDA-?(4[02]|62|40)/i, (m) => "DA" + m[1]],
  [/\bBaron/i, () => "BE58"], [/\bBonanza/i, () => "BE36"], [/\bPiper|\bCherokee|\bArcher|\bWarrior/i, () => "P28A"],
  [/\bConcorde/i, () => "CONC"], [/\bglider|\bASK\s*21|\bDG-?1000|\bLS8/i, () => "GLID"], [/\bhelicopter|\bH1[23]5|\bEC1[23]5|\bBell\b|\bR44|\bR22|\bR66|\bCabri/i, () => "H135"],
  [/\bF-?(1[4-8]|22|35)\b/i, (m) => "F" + m[1]], [/\bballoon/i, () => "BALL"], [/\bairship|\bzeppelin/i, () => "SHIP"], [/\bdrone/i, () => "DRON"]];
function acTypeFromTitle(title) {
  const s = String(title || "");
  for (const w of s.toUpperCase().split(/[^A-Z0-9]+/)) if (AC_FAMILY[w] && w.length >= 3 && /\d/.test(w)) return w;
  for (const [rx, fn] of AC_TITLE_HINTS) { const m = s.match(rx); if (m) return fn(m); }
  return "";
}
// the icon for a type: its own silhouette when Flare has one, else its family's; shape is the key acSvgPaths/acDraw take
function acIconFor(type) {
  const f = acFamily(type) || "narrow", m = acModel(type);
  return { family: f, shape: m || f, model: m, size: m ? AC_MODEL_SIZES[m] : AC_SIZES[f] || 1, known: !!(m || acFamily(type)) };
}

// ---- drawing: SVG markup (own aircraft, lists) and cached Path2D (the traffic canvas)
// every polygon wound the same way, so overlapping parts (a wing over the fuselage, a pod under a wing) fill solid
function _cw(pts) { let a = 0; pts.forEach(([x, y], i) => { const [u, v] = pts[(i + 1) % pts.length]; a += x * v - u * y; }); return a < 0 ? [...pts].reverse() : pts; }
const _poly = (pts) => "M" + _cw(pts).map(([x, y]) => `${+x.toFixed(2)} ${+y.toFixed(2)}`).join("L") + "Z";
function acSvgPaths(shape) {
  const s = AC_MODEL_SHAPES[shape] || AC_SHAPES[shape] || AC_SHAPES.narrow;
  return { body: (s.polys || []).map(_poly).join(""), blades: (s.blades || []).map(_poly).join(""), rings: s.rings || [], lines: s.lines || [] };
}
// an <svg> of a silhouette, nose up, rotated to hdg; the outline is drawn under the fill so only the outside shows
function acSvg(type, hdg = 0, color = "#fff", px = 26) {
  const p = acSvgPaths(acIconFor(type).shape);
  const rings = p.rings.map(([x, y, r]) => `<circle cx="${x}" cy="${y}" r="${r}" fill="none" stroke="${color}" stroke-opacity=".55" stroke-width=".9"/>`).join("");
  const lines = p.lines.map(([[a, b], [c, d]]) => `<line x1="${a}" y1="${b}" x2="${c}" y2="${d}" stroke="rgba(0,0,0,.35)" stroke-width=".6"/>`).join("");
  return `<svg width="${px}" height="${px}" viewBox="0 0 24 24" style="transform:rotate(${hdg || 0}deg)">${rings}
    <path d="${p.body}" fill="none" stroke="rgba(0,0,0,.6)" stroke-width="1.5" stroke-linejoin="round"/>
    ${p.blades ? `<path d="${p.blades}" fill="rgba(0,0,0,.55)"/>` : ""}<path d="${p.body}" fill="${color}"/>${lines}</svg>`;
}
const _acPaths = {};
function acPath2D(shape) {
  if (!_acPaths[shape]) {
    const p = acSvgPaths(shape);
    _acPaths[shape] = { body: new Path2D(p.body), blades: p.blades ? new Path2D(p.blades) : null, rings: p.rings };
  }
  return _acPaths[shape];
}
// draw onto a canvas context already translated to the aircraft and rotated to its heading, in 24-unit space
function acDraw(ctx, shape, color) {
  const p = acPath2D(shape);
  ctx.translate(-12, -12);
  for (const [x, y, r] of p.rings) { ctx.beginPath(); ctx.arc(x, y, r, 0, 2 * Math.PI); ctx.globalAlpha *= .5; ctx.strokeStyle = color; ctx.lineWidth = .9; ctx.stroke(); ctx.globalAlpha /= .5; }
  ctx.lineJoin = "round"; ctx.lineWidth = 1.5; ctx.strokeStyle = "rgba(0,0,0,.65)"; ctx.stroke(p.body);
  if (p.blades) { ctx.fillStyle = "rgba(0,0,0,.55)"; ctx.fill(p.blades); }
  ctx.fillStyle = color; ctx.fill(p.body);
}

if (typeof module !== "undefined") module.exports = { acDesignator, acFamily, acModel, acOnGround, acMapScale, AC_GROUND_SCALE, AC_MODELS, AC_MODEL_ALIASES, AC_MODEL_SIZES, AC_MODEL_SHAPES, acTypeFromTitle, acIconFor, AC_FAMILIES, AC_SIZES, AC_SHAPES, acSvgPaths };
