// Network traffic trails, recorded around the clock like Volanta does: the VATSIM and IVAO feeds
// only give each aircraft's current position, so this Durable Object polls them on an alarm and
// remembers every flight's path (up to 6 hours) for the Flare app to draw. The paths live in memory
// and are checkpointed to storage every few minutes (gzipped, a handful of rows), so an eviction or
// redeploy doesn't wipe everyone's history.

export const FEEDS = {
  vatsim: { url: "https://data.vatsim.net/v3/vatsim-data.json", every: 15_000 },          // the feed regenerates every 15 s
  ivao: { url: "https://api.ivao.aero/v2/tracker/whazzup", every: 60_000 },
};
const MAX_POINTS = 1440;           // 6 h at 15 s
const FORGET_MS = 15 * 60_000;     // gone for 15 minutes: the flight is over
const MIN_MOVE = 0.0002;           // degrees (~20 m): keep every taxi movement, skip parked aircraft for 2 minutes
const JUMP = 3;                    // degrees: reconnected somewhere else, start a new trail
// Cloudflare unloads a Durable Object that's idle for ~10 s, which would throw away everything held in
// memory; ticking every 5 s keeps the recorder loaded (feeds are still only fetched when they're due).
const TICK = 5_000;
const SAVE_EVERY = 2 * 60_000;     // checkpoint to storage this often (counted across restarts)
const CHUNK = 40;                  // aircraft per stored row (keeps each row well under 2 MB)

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

// One aircraft's path, packed as four 32-bit integers per point (lat and lon in 1e-5 degrees,
// altitude in hundreds of feet, seconds since 2020): 16 bytes a point instead of ~80 for nested arrays,
// so six hours of the whole network fits comfortably in a Durable Object's memory.
const SCALE = 100_000;                             // 1e-5 degrees, about a metre: enough to follow taxiways
const EPOCH = 1_577_836_800;                       // 2020-01-01, in seconds
const pack = (lat, lon, alt, t) => [Math.round(lat * SCALE), Math.round(lon * SCALE), alt, Math.round(t / 1000) - EPOCH];
export class Path {
  constructor(flat) {
    this.n = flat ? Math.floor(flat.length / 4) : 0;
    this.buf = new Int32Array(Math.max(16, this.n) * 4);
    if (flat) this.buf.set(flat.slice(0, this.n * 4));
  }
  get length() { return this.n; }
  last() {
    if (!this.n) return null;
    const i = (this.n - 1) * 4, b = this.buf;
    return [b[i] / SCALE, b[i + 1] / SCALE, b[i + 2], (b[i + 3] + EPOCH) * 1000];
  }
  clear() { this.n = 0; }
  push(lat, lon, alt, t) {
    if (this.n === MAX_POINTS) { this.buf.copyWithin(0, 4, this.n * 4); this.n--; }
    else if ((this.n + 1) * 4 > this.buf.length) {
      const b = new Int32Array(Math.min(MAX_POINTS, this.buf.length / 2) * 4);
      b.set(this.buf); this.buf = b;
    }
    this.buf.set(pack(lat, lon, alt, t), this.n * 4); this.n++;
  }
  /** [[lat, lon, alt_ft], ...] for the last n points (all by default) */
  points(n = this.n) {
    const out = [];
    for (let i = Math.max(0, this.n - n); i < this.n; i++) out.push([this.buf[i * 4] / SCALE, this.buf[i * 4 + 1] / SCALE, this.buf[i * 4 + 2] * 100]);
    return out;
  }
  flat() { return Array.from(this.buf.subarray(0, this.n * 4)); }
}

export class TrackBook {
  constructor() { this.nets = { vatsim: new Map(), ivao: new Map() }; this.updated = {}; this.errors = {}; }

  add(net, list, now = Date.now()) {
    const m = this.nets[net];
    for (const p of list) {
      let t = m.get(p.key);
      if (!t || t.id !== p.id) { t = { id: p.id, pts: new Path() }; m.set(p.key, t); }
      t.seen = now;
      const last = t.pts.last();
      const lat = Math.round(p.lat * SCALE) / SCALE, lon = Math.round(p.lon * SCALE) / SCALE, alt = Math.round((p.alt || 0) / 100);
      if (last) {
        const moved = Math.max(Math.abs(lat - last[0]), Math.abs(lon - last[1]));
        if (moved > JUMP) t.pts.clear();
        else if (moved < MIN_MOVE && now - last[3] < 120_000) continue;
      }
      t.pts.push(lat, lon, alt, now);
    }
    for (const [k, t] of m) if (now - t.seen > FORGET_MS) m.delete(k);
    this.updated[net] = now;
  }

  /** Full path of one aircraft: [[lat, lon, alt_ft], ...] */
  track(net, key) {
    const t = this.nets[net] && this.nets[net].get(key);
    return t ? t.pts.points() : null;
  }

  /** Recent path of every aircraft (last n points), for drawing all trails at once. */
  recent(net, n = 12) {
    const out = {};
    for (const [k, t] of (this.nets[net] || new Map())) if (t.pts.length > 1) out[k] = t.pts.points(n);
    return out;
  }

  /** Serialisable copy: [[net, key, id, seen, packed points], ...] */
  dump() {
    const out = [];
    for (const net of Object.keys(this.nets)) for (const [k, t] of this.nets[net]) out.push([net, k, t.id, t.seen, t.pts.flat()]);
    return out;
  }

  load(rows, now = Date.now()) {
    for (const [net, k, id, seen, flat] of rows || []) {
      if (!this.nets[net] || now - seen > FORGET_MS || !Array.isArray(flat) || Array.isArray(flat[0])) continue;
      const pts = new Path(flat.slice(-MAX_POINTS * 4));
      const cur = this.nets[net].get(k);
      if (cur && cur.pts.length >= pts.length) continue;
      this.nets[net].set(k, { id, seen, pts });
    }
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
    this.saved = 0;                      // last checkpoint, read back from storage on start
    this.started = Date.now();           // reported in /v1/tracks/status, to spot restarts
    this.inst = Math.random().toString(36).slice(2, 8); this.hits = { fetch: 0, alarm: 0 };
    state.blockConcurrencyWhile(() => this.restore().catch(() => {}));
  }

  async restore() {
    this.saved = (await this.state.storage.get("snap2:at")) || 0;
    const n = await this.state.storage.get("snap2:n");
    if (!n) return;
    const rows = [];
    for (let i = 0; i < n; i++) {
      const b = await this.state.storage.get(`snap2:${i}`);
      if (b) rows.push(...JSON.parse(await gunzip(b)));
    }
    this.book.load(rows);
  }

  async save() {
    const rows = this.book.dump(), puts = {};
    let n = 0;
    for (let i = 0; i < rows.length; i += CHUNK) puts[`snap2:${n++}`] = await gzip(JSON.stringify(rows.slice(i, i + CHUNK)));
    const old = (await this.state.storage.get("snap2:n")) || 0;
    puts["snap2:n"] = n;
    puts["snap2:at"] = Date.now();
    await this.state.storage.put(puts);
    if (old > n) await this.state.storage.delete(Array.from({ length: old - n }, (_, i) => `snap2:${n + i}`));
    this.saved = Date.now();
  }

  async maybeSave() {
    if (Date.now() - this.saved < SAVE_EVERY) return;
    try { await this.save(); } catch { /* storage hiccup: try again next time */ }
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
    this.hits.alarm++;
    const now = Date.now();
    for (const net of Object.keys(FEEDS)) {
      if (!this.next[net] || now >= this.next[net]) {
        this.next[net] = now + FEEDS[net].every - 2000;
        await this.collect(net);
      }
    }
    await this.maybeSave();
    await this.state.storage.setAlarm(Date.now() + TICK);
  }

  async ensureRunning() {
    if (!(await this.state.storage.getAlarm())) await this.state.storage.setAlarm(Date.now() + 1000);
  }

  async fetch(request) {
    this.hits.fetch++;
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
    await this.maybeSave();
    const url = new URL(request.url), net = url.searchParams.get("net") || "vatsim";
    const json = (o, status = 200) => new Response(JSON.stringify(o), { status, headers: { "Content-Type": "application/json",
      "Cache-Control": "no-store", "Access-Control-Allow-Origin": "*" } });
    if (url.pathname === "/v1/tracks/status") return json({ ...this.book.status(), started: this.started, saved: this.saved, inst: this.inst, hits: this.hits });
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

async function pipe(data, stream) {
  return new Uint8Array(await new Response(new Blob([data]).stream().pipeThrough(stream)).arrayBuffer());
}
export const gzip = (text) => pipe(new TextEncoder().encode(text), new CompressionStream("gzip"));
export const gunzip = async (bytes) => new TextDecoder().decode(await pipe(bytes, new DecompressionStream("gzip")));
