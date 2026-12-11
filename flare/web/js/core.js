// Flare — shared helpers used by every page. Classic script: shares globals with the other files in js/.
const $ = (id) => document.getElementById(id);
const AIM_FT = 984;      // aiming point from the threshold: 300 m (ICAO)
const css = (v) => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
const fmt = (v, d = 0) => (v === null || v === undefined || Number.isNaN(v)) ? "—" : Number(v).toFixed(d);
const signed = (v, d = 0) => v === null || v === undefined ? "—" : (v > 0 ? "+" : "") + Number(v).toFixed(d);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));

function vsColor(vs) {
  const a = Math.abs(vs);
  return a <= 200 ? css("--good") : a <= 300 ? css("--mid") : a <= 450 ? css("--ok") : a <= 600 ? css("--warn") : css("--bad");
}
function scoreColor(s) { return s >= 88 ? css("--good") : s >= 65 ? css("--ok") : css("--bad"); }
// ---- weight units (⚙ Settings → Units): Flare measures fuel and weight in lb; SimBrief plans come in kgs or lbs
const LB_PER_KG = 2.20462;
function wUnit() { const u = ((typeof appInfo !== "undefined" && appInfo && appInfo.settings) || {}).weight_units; return u === "kg" || u === "lb" ? u : ""; }
function planUnit(units) { return /^lb/i.test(units || "") ? "lb" : "kg"; }
// a weight from the plan (in its own units) or from Flare (lb), as a number in the unit you chose
function wConv(v, from) { if (v === null || v === undefined || v === "" || isNaN(v)) return null;
  const to = wUnit() || from; return from === to ? +v : to === "kg" ? v / LB_PER_KG : v * LB_PER_KG; }
function wShowUnit(from) { return wUnit() || from; }
function fmtW(v, from = "lb", signed = false) {
  const n = wConv(v, from);
  if (n === null) return "—";
  return `${signed && n >= 0 ? "+" : ""}${Math.round(n).toLocaleString()} ${wShowUnit(from)}`;
}
