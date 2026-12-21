// Pure presence logic, kept free of Cloudflare APIs so it can be unit-tested with plain Node.

export const TTL_MS = 60_000;          // a pilot disappears 60 s after their last report
export const MIN_INTERVAL_MS = 4_000;  // fastest one client may report
export const IP_LIMIT_PER_MIN = 40;    // reports per minute from one IP (several sims behind one router)
export const MAX_PILOTS = 5_000;

const SIMS = new Set(["msfs", "msfs2020", "msfs2024", "xplane", "other"]);
const CALLSIGN = /^[A-Z0-9-]{2,10}$/;
const ICAO_TYPE = /^[A-Z0-9]{2,4}$/;
const AIRPORT = /^[A-Z0-9]{3,4}$/;
const KEY = /^[0-9a-f]{32,64}$/;
const REG = /^[A-Z0-9-]{2,10}$/;
const URL_RE = /^https:\/\/[^\s"'<>()\\]{4,490}$/;
const url = (v) => { const u = String(v ?? "").trim(); return URL_RE.test(u) ? u : ""; };

/** A Unix time in seconds (block times), or 0 when missing or nonsense. */
function when(v) {
  const n = Number(v);
  return Number.isFinite(n) && n > 1.5e9 && n < 4.2e9 ? Math.round(n) : 0;
}

function num(v, lo, hi) {
  const n = Number(v);
  return Number.isFinite(n) && n >= lo && n <= hi ? n : null;
}
function str(v, re) {
  const s = String(v ?? "").trim().toUpperCase();
  return re.test(s) ? s : "";
}

async function sha256hex(key) {
  const d = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(key));
  return [...new Uint8Array(d)].map((b) => b.toString(16).padStart(2, "0")).join("");
}
export async function publicId(key) {
  return (await sha256hex(key)).slice(0, 16);
}
/** 8-digit Flare ID that friends add (Flare computes the same number locally). */
export async function flareId(key) {
  return Number(BigInt("0x" + (await sha256hex(key)).slice(0, 12)) % 90000000n + 10000000n);
}

/** Validate a client report. Returns [pilot, null] or [null, error]. */
export function clean(body) {
  if (!body || typeof body !== "object") return [null, "bad body"];
  if (!KEY.test(String(body.key ?? ""))) return [null, "bad key"];
  const lat = num(body.lat, -90, 90), lon = num(body.lon, -180, 180);
  if (lat === null || lon === null) return [null, "bad position"];
  return [{
    callsign: str(body.callsign, CALLSIGN) || "FLARE",
    type: str(body.type, ICAO_TYPE),
    lat: Math.round(lat * 1e5) / 1e5,
    lon: Math.round(lon * 1e5) / 1e5,
    alt: Math.round(num(body.alt, -2000, 80000) ?? 0),
    hdg: Math.round(num(body.hdg, 0, 360) ?? 0) % 360,
    gs: Math.round(num(body.gs, 0, 2500) ?? 0),
    dep: str(body.dep, AIRPORT),
    arr: str(body.arr, AIRPORT),
    sim: SIMS.has(String(body.sim)) ? String(body.sim) : "other",
    on_ground: !!body.on_ground,
    version: String(body.version ?? "").slice(0, 16).replace(/[^0-9A-Za-z.+-]/g, ""),
    // for the flight card other pilots see when they hover or click this aircraft (all optional)
    reg: str(body.reg, REG),
    flight: str(body.flight, CALLSIGN),
    off: when(body.off),
    sched_out: when(body.sched_out),
    sched_in: when(body.sched_in),
    // the photo the pilot shows for this aircraft in their hangar (theirs, or Planespotters' with its credit)
    photo: url(body.photo),
    photo_by: String(body.photo_by ?? "").replace(/[\u0000-\u001f<>]/g, "").trim().slice(0, 60),
    photo_link: url(body.photo_link),
    // the filed route, so others can see it drawn to the destination when they hover this aircraft
    route: String(body.route ?? "").toUpperCase().replace(/[^A-Z0-9 /.+-]/g, " ").replace(/\s+/g, " ").trim().slice(0, 600),
  }, null];
}

// Each Flare pilot's flight path, so anyone who clicks them sees the whole flight (not just what their own
// Flare has seen since it started). Kept in memory with the live positions.
export const TRACK_MAX = 2880;          // 12 h at one point every 15 s
export const TRACK_KEEP_MS = 30 * 60_000; // kept 30 min after the pilot's last report (a sim restart keeps the flight)
const TRACK_MIN_MOVE = 0.0002;          // ~20 m: parked aircraft add a point at most once a minute
const TRACK_JUMP = 3;                   // degrees: a teleport starts a new path

export const TRACK_SAVE_MS = 60_000;    // a pilot's path is written to storage at most once a minute

// Where the board keeps a copy so a restart of the service doesn't wipe the map (see index.js). No-op by default.
const NO_STORE = { save() {}, saveTrack() {}, drop() {}, dropOlder() {} };

export class Board {
  constructor(now = () => Date.now(), store = NO_STORE) {
    this.now = now;
    this.store = store;
    this.tracks = new Map();   // id -> {pts: [[lat, lon, alt]], t, dep, arr, seen}
    this.pilots = new Map();   // id -> {pilot, seen}
    this.ips = new Map();      // ip -> {minute, count}
    this._snap = null;
  }

  rateLimited(ip) {
    const minute = Math.floor(this.now() / 60_000);
    const e = this.ips.get(ip);
    if (!e || e.minute !== minute) { this.ips.set(ip, { minute, count: 1 }); return false; }
    return ++e.count > IP_LIMIT_PER_MIN;
  }

  /** Store a report. Returns null or an error string. */
  report(id, pilot) {
    const now = this.now();
    const prev = this.pilots.get(id);
    if (prev && now - prev.seen < MIN_INTERVAL_MS) return "too fast";
    if (!prev && this.pilots.size >= MAX_PILOTS) { this.prune(); if (this.pilots.size >= MAX_PILOTS) return "full"; }
    this.pilots.set(id, { pilot: { id, ...pilot }, seen: now });
    this._snap = null;
    this.addTrack(id, pilot, now);
    this.store.save(id, this.pilots.get(id).pilot, now);
    const tr = this.tracks.get(id);
    if (tr && now - (tr.saved || 0) >= TRACK_SAVE_MS) { tr.saved = now; this.store.saveTrack(id, tr); }
    return null;
  }

  /** Put back what the store kept (after the service restarted). */
  restore(pilots, tracks) {
    const now = this.now();
    for (const { id, pilot, seen } of pilots) if (now - seen < TTL_MS) this.pilots.set(id, { pilot, seen });
    for (const { id, track } of tracks) if (now - track.seen < TRACK_KEEP_MS) this.tracks.set(id, track);
    this._snap = null;
  }

  addTrack(id, p, now) {
    let tr = this.tracks.get(id);
    // a new flight plan, or a jump across the map, starts a new path
    if (tr && ((p.dep || p.arr) && (p.dep !== tr.dep || p.arr !== tr.arr))) tr = null;
    if (!tr) { tr = { pts: [], t: 0, dep: p.dep, arr: p.arr, seen: now }; this.tracks.set(id, tr); }
    tr.seen = now;
    const last = tr.pts[tr.pts.length - 1];
    if (last) {
      const moved = Math.max(Math.abs(p.lat - last[0]), Math.abs(p.lon - last[1]));
      if (moved > TRACK_JUMP) tr.pts = [];
      else if (moved < TRACK_MIN_MOVE && now - tr.t < 60_000) return;
    }
    tr.pts.push([p.lat, p.lon, p.alt]);
    tr.t = now;
    if (tr.pts.length > TRACK_MAX) tr.pts.splice(0, tr.pts.length - TRACK_MAX);
  }

  /** The pilot's path so far ([[lat, lon, alt], ...], oldest first), or null. */
  track(id) {
    const tr = this.tracks.get(id);
    return tr && this.pilots.has(id) ? tr.pts : null;
  }

  leave(id) {                 // private mode or the sim closed: gone from the map, and their path with them
    this.tracks.delete(id);
    if (this.pilots.delete(id)) this._snap = null;
    this.store.drop(id);
  }

  prune() {
    const cut = this.now() - TTL_MS;
    for (const [id, e] of this.pilots) if (e.seen < cut) { this.pilots.delete(id); this._snap = null; }
    const tcut = this.now() - TRACK_KEEP_MS;
    for (const [id, tr] of this.tracks) if (tr.seen < tcut) this.tracks.delete(id);
    this.store.dropOlder(cut, tcut);
    const minute = Math.floor(this.now() / 60_000);
    for (const [ip, e] of this.ips) if (e.minute !== minute) this.ips.delete(ip);
  }

  /** Everyone online, rebuilt at most every 2 s. */
  snapshot() {
    const now = this.now();
    if (!this._snap || now - this._snap.at > 2_000) {
      this.prune();
      this._snap = { at: now, pilots: [...this.pilots.values()].map((e) => ({ ...e.pilot, age: Math.round((now - e.seen) / 1000) })) };
    }
    return this._snap.pilots;
  }
}
