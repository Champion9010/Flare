// Flare live service on Cloudflare Workers. One Durable Object holds:
//   - everyone's latest position, in memory (live map)
//   - pilots' completed flights and profiles, in its SQLite storage (leaderboard, premium status)
//
//   POST   /v1/position     {key, lat, lon, ...}          -> {id, fid, pilots}
//   DELETE /v1/position     {key}
//   GET    /v1/traffic                                     -> {pilots}
//   POST   /v1/flights      {key, name?, hidden?, flights: [...]}  -> {accepted, fid}
//   POST   /v1/profile      {key, name?, hidden?}           -> profile
//   POST   /v1/me           {key, period, sort}             -> own totals, rank, premium
//   GET    /v1/leaderboard?board=users|airports|aircraft&period=&sort=&limit=&offset=
//   POST   /v1/admin/premium  {fid, premium, until}  (Authorization: Bearer <ADMIN_TOKEN secret>)
//   GET    /v1/health
// Keys never leave the service: pilots are identified by a one-way hash and an 8-digit Flare ID.
import { Board, clean, flareId, publicId } from "./presence.js";
import * as stats from "./stats.js";

const HEADERS = { "Content-Type": "application/json", "Cache-Control": "no-store",
  "Access-Control-Allow-Origin": "*", "Access-Control-Allow-Methods": "GET, POST, DELETE",
  "Access-Control-Allow-Headers": "Content-Type, Authorization" };
const json = (obj, status = 200, extra = {}) => new Response(JSON.stringify(obj), { status, headers: { ...HEADERS, ...extra } });
const KEY = /^[0-9a-f]{32,64}$/;

function sameSecret(a, b) {
  if (!a || !b || a.length !== b.length) return false;
  let d = 0;
  for (let i = 0; i < a.length; i++) d |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return d === 0;
}

export class Presence {
  constructor(state, env) {
    this.env = env;
    this.board = new Board();
    this.sql = state.storage.sql;
    stats.migrate(this.sql);
    this._premium = null;
    this._premiumAt = 0;
    this._boardCache = new Map();
  }

  premium() {
    if (!this._premium || Date.now() - this._premiumAt > 300_000) {
      this._premium = stats.premiumSet(this.sql);
      this._premiumAt = Date.now();
    }
    return this._premium;
  }

  traffic() {
    const prem = this.premium();
    return this.board.snapshot().map((p) => (prem.has(p.fid) ? { ...p, premium: true } : p));
  }

  async body(request) {
    const text = await request.text();
    if (text.length > 64 * 1024) throw new Error("too large");
    return JSON.parse(text);
  }

  async fetch(request) {
    const url = new URL(request.url);
    const path = url.pathname, method = request.method;
    const ip = request.headers.get("CF-Connecting-IP") || "local";

    if (path === "/v1/traffic" && method === "GET") return json({ pilots: this.traffic() });

    if (path === "/v1/leaderboard" && method === "GET") {
      const q = Object.fromEntries(url.searchParams);
      const ck = JSON.stringify([q.board, q.period, q.sort, q.limit, q.offset]);
      const hit = this._boardCache.get(ck);
      if (hit && Date.now() - hit.at < 60_000) return json(hit.data);
      const data = stats.board(this.sql, q);
      if (this._boardCache.size > 200) this._boardCache.clear();
      this._boardCache.set(ck, { at: Date.now(), data });
      return json(data);
    }

    if (path === "/v1/admin/premium" && method === "POST") {
      const auth = (request.headers.get("Authorization") || "").replace(/^Bearer\s+/i, "");
      if (!this.env.ADMIN_TOKEN || !sameSecret(auth, this.env.ADMIN_TOKEN)) return json({ error: "forbidden" }, 403);
      let b;
      try { b = await this.body(request); } catch { return json({ error: "bad json" }, 400); }
      const fid = Number(b.fid);
      if (!Number.isInteger(fid) || fid < 10000000 || fid > 99999999) return json({ error: "bad fid" }, 400);
      const u = stats.setPremium(this.sql, fid, !!b.premium, b.until);
      this._premium = null; this._boardCache.clear();
      return json({ ok: true, user: u });
    }

    if (method !== "POST" && method !== "DELETE") return json({ error: "not found" }, 404);
    if (this.board.rateLimited(ip)) return json({ error: "rate limited" }, 429);
    let b;
    try { b = await this.body(request); } catch { return json({ error: "bad json" }, 400); }
    if (!b || typeof b.key !== "string" || !KEY.test(b.key)) return json({ error: "bad key" }, 400);
    const id = await publicId(b.key), fid = await flareId(b.key);

    if (path === "/v1/position") {
      if (method === "DELETE") { this.board.leave(id); return json({ ok: true }); }
      if (JSON.stringify(b).length > 2048) return json({ error: "too large" }, 413);
      const [pilot, err] = clean(b);
      if (err) return json({ error: err }, 400);
      const problem = this.board.report(id, { ...pilot, fid });
      if (problem === "full") return json({ error: "server full" }, 503);
      return json({ id, fid, pilots: this.traffic() });
    }
    if (method !== "POST") return json({ error: "not found" }, 404);
    if (path === "/v1/flights") {
      stats.upsertUser(this.sql, fid, { name: b.name, hidden: b.hidden });
      const accepted = stats.addFlights(this.sql, fid, b.flights);
      if (accepted) this._boardCache.clear();
      return json({ accepted, fid });
    }
    if (path === "/v1/profile") {
      const u = stats.upsertUser(this.sql, fid, { name: b.name, hidden: b.hidden });
      this._boardCache.clear();
      return json({ fid, name: u.name, hidden: !!u.hidden, premium: stats.isPremium(u) });
    }
    if (path === "/v1/me") return json(stats.me(this.sql, fid, { period: b.period, sort: b.sort }));
    return json({ error: "not found" }, 404);
  }
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (request.method === "OPTIONS") return new Response(null, { headers: HEADERS });
    if (url.pathname === "/v1/health") return json({ ok: true, service: "flare-live" });
    if (url.pathname === "/") return json({ service: "flare-live", docs: "https://github.com/Champion9010/Flare" });
    if (!url.pathname.startsWith("/v1/")) return json({ error: "not found" }, 404);
    return env.PRESENCE.get(env.PRESENCE.idFromName("global")).fetch(request);
  },
};
