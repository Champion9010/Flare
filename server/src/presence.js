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
  }, null];
}

export class Board {
  constructor(now = () => Date.now()) {
    this.now = now;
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
    return null;
  }

  leave(id) { if (this.pilots.delete(id)) this._snap = null; }

  prune() {
    const cut = this.now() - TTL_MS;
    for (const [id, e] of this.pilots) if (e.seen < cut) { this.pilots.delete(id); this._snap = null; }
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
