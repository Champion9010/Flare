// Network traffic trails, recorded around the clock like Volanta does: the VATSIM and IVAO feeds
// only give each aircraft's current position, so this Durable Object polls them on an alarm and
// remembers every flight's path (in memory, up to 6 hours) for the Flare app to draw.

export const FEEDS = {
  vatsim: { url: "https://data.vatsim.net/v3/vatsim-data.json", every: 30_000 },
  ivao: { url: "https://api.ivao.aero/v2/tracker/whazzup", every: 60_000 },
};
const MAX_POINTS = 720;            // 6 h at 30 s
const FORGET_MS = 15 * 60_000;     // gone for 15 minutes: the flight is over
const MIN_MOVE = 0.02;             // degrees (~2 km) unless 2 minutes have passed
const JUMP = 3;                    // degrees: reconnected somewhere else, start a new trail

/** [{key, lat, lon, alt}] from a feed. */
export function positions(net, data) {
  const out = [];
  if (net === "vatsim") {
    for (const p of (data && data.pilots) || []) {
      if (p.latitude == null || p.longitude == null || !p.callsign) continue;
      out.push({ key: String(p.callsign), id: String(p.cid || ""), lat: p.latitude, lon: p.longitude, alt: p.altitude || 0 });
    }
  } else if (net === "ivao") {
    for (const p of ((data && data.clients) || {}).pilots || []) {
      const tr = p.lastTrack || {};
      if (tr.latitude == null || tr.longitude == null || !p.callsign) continue;
      out.push({ key: String(p.callsign), id: String(p.userId || ""), lat: tr.latitude, lon: tr.longitude, alt: tr.altitude || 0 });
    }
  }
  return out;
}

export class TrackBook {
  constructor() { this.nets = { vatsim: new Map(), ivao: new Map() }; this.updated = {}; this.errors = {}; }

  add(net, list, now = Date.now()) {
    const m = this.nets[net];
    for (const p of list) {
      let t = m.get(p.key);
      if (!t || t.id !== p.id) { t = { id: p.id, pts: [] }; m.set(p.key, t); }
      t.seen = now;
      const last = t.pts[t.pts.length - 1];
      const lat = Math.round(p.lat * 1000) / 1000, lon = Math.round(p.lon * 1000) / 1000, alt = Math.round((p.alt || 0) / 100);
      if (last) {
        const moved = Math.max(Math.abs(lat - last[0]), Math.abs(lon - last[1]));
        if (moved > JUMP) t.pts = [];
        else if (moved < MIN_MOVE && now - last[3] < 120_000) continue;
      }
      t.pts.push([lat, lon, alt, now]);
      if (t.pts.length > MAX_POINTS) t.pts.splice(0, t.pts.length - MAX_POINTS);
    }
    for (const [k, t] of m) if (now - t.seen > FORGET_MS) m.delete(k);
    this.updated[net] = now;
  }

  /** Full path of one aircraft: [[lat, lon, alt_ft], ...] */
  track(net, key) {
    const t = this.nets[net] && this.nets[net].get(key);
    return t ? t.pts.map((p) => [p[0], p[1], p[2] * 100]) : null;
  }

  /** Recent path of every aircraft (last n points), for drawing all trails at once. */
  recent(net, n = 12) {
    const out = {};
    for (const [k, t] of (this.nets[net] || new Map())) if (t.pts.length > 1) out[k] = t.pts.slice(-n).map((p) => [p[0], p[1], p[2] * 100]);
    return out;
  }

  status() {
    return Object.fromEntries(Object.keys(this.nets).map((n) => [n, { aircraft: this.nets[n].size,
      updated: this.updated[n] || null, error: this.errors[n] || null }]));
  }
}

export class Tracks {
  constructor(state, env) {
    this.state = state;
    this.book = new TrackBook();
    this.next = {};
  }

  async collect(net) {
    try {
      const r = await fetch(FEEDS[net].url, { headers: { "User-Agent": "Flare live traffic (flare-live.flaresim.workers.dev)", Accept: "application/json" } });
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      this.book.add(net, positions(net, await r.json()));
      this.book.errors[net] = null;
    } catch (e) {
      this.book.errors[net] = String(e && e.message || e).slice(0, 120);
    }
  }

  async alarm() {
    const now = Date.now();
    for (const net of Object.keys(FEEDS)) {
      if (!this.next[net] || now >= this.next[net]) {
        this.next[net] = now + FEEDS[net].every - 2000;
        await this.collect(net);
      }
    }
    await this.state.storage.setAlarm(Date.now() + 30_000);
  }

  async ensureRunning() {
    if (!(await this.state.storage.getAlarm())) await this.state.storage.setAlarm(Date.now() + 1000);
  }

  async fetch(request) {
    try { await this.ensureRunning(); } catch { /* alarms unavailable: requests keep the data fresh instead */ }
    // if the timer hasn't run recently, collect now so trails never go stale
    const now = Date.now();
    for (const net of Object.keys(FEEDS)) {
      const last = this.book.updated[net] || 0;
      if (now - last > FEEDS[net].every * 2 && (!this.next[net] || now >= this.next[net])) {
        this.next[net] = now + FEEDS[net].every - 2000;
        await this.collect(net);
      }
    }
    const url = new URL(request.url), net = url.searchParams.get("net") || "vatsim";
    const json = (o, status = 200) => new Response(JSON.stringify(o), { status, headers: { "Content-Type": "application/json",
      "Cache-Control": "no-store", "Access-Control-Allow-Origin": "*" } });
    if (url.pathname === "/v1/tracks/status") return json(this.book.status());
    if (!FEEDS[net]) return json({ error: "unknown network" }, 400);
    if (url.pathname === "/v1/track") {
      const tr = this.book.track(net, String(url.searchParams.get("cs") || "").slice(0, 20));
      return tr ? json({ track: tr }) : json({ track: [] });
    }
    if (url.pathname === "/v1/trails") {
      const n = Math.max(2, Math.min(40, Number(url.searchParams.get("n")) || 12));
      return json({ trails: this.book.recent(net, n), updated: this.book.updated[net] || null });
    }
    return json({ error: "not found" }, 404);
  }
}
