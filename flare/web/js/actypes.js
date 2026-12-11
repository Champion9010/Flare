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
// how big each family draws (1 = an A320)
const AC_SIZES = { narrow: 1, wide: 1.2, quad: 1.3, rearjet: 0.9, bizjet: 0.8, turboprop: 0.9, turboprop4: 1.1, twin: 0.72,
  single: 0.66, glider: 0.72, fighter: 0.82, delta: 1.05, heli: 0.75, balloon: 0.62, airship: 1, drone: 0.5 };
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
function acIconFor(type) { const f = acFamily(type) || "narrow"; return { family: f, size: AC_SIZES[f] || 1, known: !!acFamily(type) }; }

// ---- drawing: SVG markup (own aircraft, lists) and cached Path2D (the traffic canvas)
// every polygon wound the same way, so overlapping parts (a wing over the fuselage, a pod under a wing) fill solid
function _cw(pts) { let a = 0; pts.forEach(([x, y], i) => { const [u, v] = pts[(i + 1) % pts.length]; a += x * v - u * y; }); return a < 0 ? [...pts].reverse() : pts; }
const _poly = (pts) => "M" + _cw(pts).map(([x, y]) => `${+x.toFixed(2)} ${+y.toFixed(2)}`).join("L") + "Z";
function acSvgPaths(family) {
  const s = AC_SHAPES[family] || AC_SHAPES.narrow;
  return { body: (s.polys || []).map(_poly).join(""), blades: (s.blades || []).map(_poly).join(""), rings: s.rings || [], lines: s.lines || [] };
}
// an <svg> of a silhouette, nose up, rotated to hdg; the outline is drawn under the fill so only the outside shows
function acSvg(type, hdg = 0, color = "#fff", px = 26) {
  const { family } = acIconFor(type), p = acSvgPaths(family);
  const rings = p.rings.map(([x, y, r]) => `<circle cx="${x}" cy="${y}" r="${r}" fill="none" stroke="${color}" stroke-opacity=".55" stroke-width=".9"/>`).join("");
  const lines = p.lines.map(([[a, b], [c, d]]) => `<line x1="${a}" y1="${b}" x2="${c}" y2="${d}" stroke="rgba(0,0,0,.35)" stroke-width=".6"/>`).join("");
  return `<svg width="${px}" height="${px}" viewBox="0 0 24 24" style="transform:rotate(${hdg || 0}deg)">${rings}
    <path d="${p.body}" fill="none" stroke="rgba(0,0,0,.6)" stroke-width="1.5" stroke-linejoin="round"/>
    ${p.blades ? `<path d="${p.blades}" fill="rgba(0,0,0,.55)"/>` : ""}<path d="${p.body}" fill="${color}"/>${lines}</svg>`;
}
const _acPaths = {};
function acPath2D(family) {
  if (!_acPaths[family]) {
    const p = acSvgPaths(family);
    _acPaths[family] = { body: new Path2D(p.body), blades: p.blades ? new Path2D(p.blades) : null, rings: p.rings };
  }
  return _acPaths[family];
}
// draw onto a canvas context already translated to the aircraft and rotated to its heading, in 24-unit space
function acDraw(ctx, family, color) {
  const p = acPath2D(family);
  ctx.translate(-12, -12);
  for (const [x, y, r] of p.rings) { ctx.beginPath(); ctx.arc(x, y, r, 0, 2 * Math.PI); ctx.globalAlpha *= .5; ctx.strokeStyle = color; ctx.lineWidth = .9; ctx.stroke(); ctx.globalAlpha /= .5; }
  ctx.lineJoin = "round"; ctx.lineWidth = 1.5; ctx.strokeStyle = "rgba(0,0,0,.65)"; ctx.stroke(p.body);
  if (p.blades) { ctx.fillStyle = "rgba(0,0,0,.55)"; ctx.fill(p.blades); }
  ctx.fillStyle = color; ctx.fill(p.body);
}

if (typeof module !== "undefined") module.exports = { acDesignator, acFamily, acTypeFromTitle, acIconFor, AC_FAMILIES, AC_SIZES, AC_SHAPES, acSvgPaths };
