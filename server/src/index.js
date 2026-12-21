// Flare live service on Cloudflare Workers. One Durable Object holds:
//   - everyone's latest position, in memory (live map)
//   - pilots' completed flights and profiles, in its SQLite storage (leaderboard, premium status)
//
//   POST   /v1/position     {key, lat, lon, ...}          -> {id, fid, pilots}
//   DELETE /v1/position     {key}
//   GET    /v1/traffic                                     -> {pilots}
//   GET    /v1/track?net=flare&id=<pilot id>               -> {track: [[lat, lon, alt], ...]}  (this flight's path)
//   POST   /v1/flights      {key, name?, hidden?, flights: [...]}  -> {accepted, fid}
//   POST   /v1/profile      {key, name?, hidden?}           -> profile
//   POST   /v1/me           {key, period, sort}             -> own totals, rank, premium
//   GET    /v1/leaderboard?board=users|airports|aircraft&period=&sort=&limit=&offset=
//   GET    /v1/airport?icao=                               -> {top, month, week, today}  (Flare flights there)
//   POST   /v1/account/delete {key, confirm: "DELETE"}  -> {ok, deleted}   (wipes the account)
//   POST   /v1/admin/premium  {fid, premium, until}  (Authorization: Bearer <ADMIN_TOKEN secret>)
//   POST   /v1/billing/lemonsqueezy     Lemon Squeezy webhook (X-Signature, LS_WEBHOOK_SECRET)
//   POST   /v1/premium/status {key}      premium state, profile, party
//   POST   /v1/premium/free {key, on}    turn Premium on or off (it's free)
//   POST   /v1/premium/activate {key, licence}   /v1/premium/deactivate {key, licence, instance}
//   POST   /v1/premium/style {key, color, bio, home, public}        (premium)
//   POST   /v1/cloud/put {key, flights} · /v1/cloud/list {key, offset}  (premium)
//   POST   /v1/party {key, action: create|join|leave, code?, name?}  (create: premium)
//   POST   /v1/friends {key, friends?: [flare id], share?}   -> {share, friends: [{fid, name, mutual, ...}], requests}
//   POST   /v1/friends/share {key, flights: [{uid, ended, summary, data}]} · /v1/friends/unshare {key, uid}
//   POST   /v1/friends/flights {key, fid, offset} · /v1/friends/flight {key, fid, uid}   (mutual friends only)
//   POST   /v1/friends/profile/put {key, bio, meta, images: [{slot, ver, caption}] | clear} -> {missing: [slot]}
//   POST   /v1/friends/profile/image {key, slot, ver, caption, data}   one picture (base64 JPEG/PNG/WebP)
//   POST   /v1/friends/profile/get {key, fid} · /v1/friends/profile/img {key, fid, slot}   (mutual friends only)
//   POST   /v1/shots/post {key, name?, lat, lon, alt, caption, meta, thumb, data} -> {id, shot}   a screenshot on the map
//   POST   /v1/shots/list {key} -> {shots}  ·  /v1/shots/img {key, id, size: thumb|full} -> {data}
//   POST   /v1/shots/like {key, id, like} -> {likes, liked}  ·  /v1/shots/mine {key}  ·  /v1/shots/delete {key, id}
//   POST   /v1/shots/end {key} -> {ended}   your flight is over: its screenshots come off the map
//   POST   /v1/teams {key} -> {teams: [{id, name, tag, color, role, members, fids}]}
//   POST   /v1/teams/create|join|leave|get|update|kick|role|delete {key, team, ...}   (see teams.js)
//   GET    /v1/leaderboard?board=teams&period=&sort=        public team rankings
//   GET    /p/<flare id>  ·  /v1/pilot/<flare id>   public profile + live tracking (premium, opt-in)
//   GET    /v1/health
// Keys never leave the service: pilots are identified by a one-way hash and an 8-digit Flare ID.
import { Board, clean } from "./presence.js";
import * as stats from "./stats.js";
import * as premium from "./premium.js";
import * as friends from "./friends.js";
import * as friendprofile from "./friendprofile.js";
import * as teams from "./teams.js";
import * as mapshots from "./mapshots.js";
import { profilePage } from "./pages.js";
export { Tracks } from "./tracks.js";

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
    this.sql = state.storage.sql;
    stats.migrate(this.sql);
    premium.migrate(this.sql);
    friends.migrate(this.sql);
    friendprofile.migrate(this.sql);
    teams.migrate(this.sql);
    mapshots.migrate(this.sql);
    // Live positions and paths are kept in storage too: Cloudflare restarts Durable Objects now and then, and
    // with them only in memory everyone vanished from the map until their next report.
    this.started = Date.now();
    this.sql.exec(`CREATE TABLE IF NOT EXISTS live (id TEXT PRIMARY KEY, pilot TEXT NOT NULL, seen INTEGER NOT NULL)`);
    this.sql.exec(`CREATE TABLE IF NOT EXISTS live_track (id TEXT PRIMARY KEY, track TEXT NOT NULL, seen INTEGER NOT NULL)`);
    const sql = this.sql;
    let lastPrune = 0;
    this.board = new Board(() => Date.now(), {
      save: (id, pilot, seen) => sql.exec("INSERT OR REPLACE INTO live (id, pilot, seen) VALUES (?, ?, ?)", id, JSON.stringify(pilot), seen),
      saveTrack: (id, tr) => sql.exec("INSERT OR REPLACE INTO live_track (id, track, seen) VALUES (?, ?, ?)", id, JSON.stringify(tr), tr.seen),
      drop: (id) => { sql.exec("DELETE FROM live WHERE id = ?", id); sql.exec("DELETE FROM live_track WHERE id = ?", id); },
      dropOlder: (cut, tcut) => {
        if (Date.now() - lastPrune < 60_000) return;
        lastPrune = Date.now();
        sql.exec("DELETE FROM live WHERE seen < ?", cut);
        sql.exec("DELETE FROM live_track WHERE seen < ?", tcut);
      },
    });
    try {
      this.board.restore(
        sql.exec("SELECT id, pilot, seen FROM live").toArray().map((r) => ({ id: r.id, pilot: JSON.parse(r.pilot), seen: r.seen })),
        sql.exec("SELECT id, track FROM live_track").toArray().map((r) => ({ id: r.id, track: JSON.parse(r.track) })));
    } catch (e) { console.log("Couldn't restore the live map:", e); }
    this._premium = null;
    this._parties = null;
    this._premiumAt = 0;
    this._boardCache = new Map();
    this._limits = new Map();          // "what|ip" -> {hour, count}
  }

  premium() {
    if (!this._premium || Date.now() - this._premiumAt > 120_000) {
      this._premium = premium.premiumStyles(this.sql);
      this._parties = premium.partyMap(this.sql);
      // pilot names for the map's flight card (not for pilots hidden from the leaderboard)
      this._names = new Map(this.sql.exec("SELECT fid, name FROM users WHERE hidden = 0 AND name IS NOT NULL AND name != ''")
        .toArray().map((r) => [r.fid, r.name]));
      this._premiumAt = Date.now();
    }
    return this._premium;
  }

  /** Per-IP hourly limits for sensitive actions (licence activation, admin password attempts). */
  limited(what, ip, max) {
    const hour = Math.floor(Date.now() / 3600000), k = what + "|" + ip;
    const e = this._limits.get(k);
    if (!e || e.hour !== hour) {
      if (this._limits.size > 5000) this._limits.clear();
      this._limits.set(k, { hour, count: 0 });
    }
    return this._limits.get(k).count >= max;
  }
  hit(what, ip) { const e = this._limits.get(what + "|" + ip); if (e) e.count++; }

  dirty() { this._premium = null; this._boardCache.clear(); }

  traffic() {
    const prem = this.premium(), parties = this._parties, names = this._names;
    return this.board.snapshot().map((p) => {
      const st = prem.get(p.fid), party = parties.get(p.fid), name = names.get(p.fid);
      return st || party || name ? { ...p, ...(st ? { premium: true, color: st.color } : {}), ...(party ? { party } : {}),
        ...(name ? { name } : {}) } : p;
    });
  }

  async body(request) {
    const text = await request.text();
    if (text.length > 1024 * 1024) throw new Error("too large");
    return JSON.parse(text);
  }

  async fetch(request) {
    const url = new URL(request.url);
    const path = url.pathname, method = request.method;
    const ip = request.headers.get("CF-Connecting-IP") || "local";

    if (path === "/v1/traffic" && method === "GET") return json({ pilots: this.traffic(), started: this.started });
    if (path === "/v1/track" && method === "GET") {
      const id = String(url.searchParams.get("id") || "");
      return json({ track: /^[0-9a-f]{16}$/.test(id) ? this.board.track(id) || [] : [] });
    }

    // public profile + live tracking (premium pilots who switched it on)
    const pm = path.match(/^\/(p|v1\/pilot)\/(\d{8})$/);
    if (pm && method === "GET") {
      const fid = Number(pm[2]), u = premium.user(this.sql, fid);
      const visible = u && u.public && !u.hidden && premium.isPremium(u);
      if (pm[1] === "p") return new Response(profilePage(visible ? fid : null), { status: visible ? 200 : 404,
        headers: { "Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store" } });
      if (!visible) return json({ error: "not found" }, 404);
      const live = this.traffic().find((x) => x.fid === fid) || null;
      const month = stats.me(this.sql, fid, { period: "month", sort: "time" }), all = stats.me(this.sql, fid, { period: "all", sort: "time" });
      const recent = this.sql.exec(`SELECT ended, block_min, distance_nm, score, fpm, type, dep, arr FROM flights WHERE fid = ?
        ORDER BY ended DESC LIMIT 10`, fid).toArray();
      return json({ fid, name: u.name || "", color: u.color || null, bio: u.bio || "", home: u.home || "", premium: true,
        live: live && { lat: live.lat, lon: live.lon, alt: live.alt, hdg: live.hdg, gs: live.gs, callsign: live.callsign,
          type: live.type, dep: live.dep, arr: live.arr, on_ground: live.on_ground },
        month: { ...month.totals, rank: month.rank }, all: all.totals, recent });
    }

    if (path === "/v1/billing/lemonsqueezy" && method === "POST") {
      const raw = await request.text();
      if (!(await premium.verifySignature(this.env.LS_WEBHOOK_SECRET, raw, request.headers.get("X-Signature") || ""))) {
        return json({ error: "bad signature" }, 401);
      }
      let payload;
      try { payload = JSON.parse(raw); } catch { return json({ error: "bad json" }, 400); }
      const fid = premium.applyWebhook(this.sql, payload, this.env);
      this.dirty();
      return json({ ok: true, fid });
    }

    if (path === "/v1/airport" && method === "GET") {
      const icao = String(url.searchParams.get("icao") || "").toUpperCase();
      const ck = "airport:" + icao, hit = this._boardCache.get(ck);
      if (hit && Date.now() - hit.at < 60_000) return json(hit.data);
      const data = stats.airport(this.sql, icao);
      if (this._boardCache.size > 200) this._boardCache.clear();
      this._boardCache.set(ck, { at: Date.now(), data });
      return json(data);
    }
    if (path === "/v1/leaderboard" && method === "GET") {
      const q = Object.fromEntries(url.searchParams);
      const ck = JSON.stringify([q.board, q.period, q.sort, q.limit, q.offset]);
      const hit = this._boardCache.get(ck);
      if (hit && Date.now() - hit.at < 60_000) return json(hit.data);
      const data = q.board === "teams" ? teams.board(this.sql, q) : stats.board(this.sql, q);
      if (this._boardCache.size > 200) this._boardCache.clear();
      this._boardCache.set(ck, { at: Date.now(), data });
      return json(data);
    }

    if (path === "/v1/admin/premium" && method === "POST") {
      if (this.limited("admin", ip, 5)) return json({ error: "too many attempts" }, 429);
      const auth = (request.headers.get("Authorization") || "").replace(/^Bearer\s+/i, "");
      if (!this.env.ADMIN_TOKEN || this.env.ADMIN_TOKEN.length < 16 || !sameSecret(auth, this.env.ADMIN_TOKEN)) {
        this.hit("admin", ip);
        return json({ error: "forbidden" }, 403);
      }
      let b;
      try { b = await this.body(request); } catch { return json({ error: "bad json" }, 400); }
      const fid = Number(b.fid);
      if (!Number.isInteger(fid) || fid < 10000000 || fid > 99999999) return json({ error: "bad fid" }, 400);
      const u = stats.setPremium(this.sql, fid, !!b.premium, b.until);
      this.dirty();
      return json({ ok: true, user: u });
    }

    if (method !== "POST" && method !== "DELETE") return json({ error: "not found" }, 404);
    if (this.board.rateLimited(ip)) return json({ error: "rate limited" }, 429);
    let b;
    try { b = await this.body(request); } catch { return json({ error: "bad json" }, 400); }
    if (!b || typeof b.key !== "string" || !KEY.test(b.key)) return json({ error: "bad key" }, 400);
    const { id, fid } = await premium.resolve(this.sql, b.key);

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
    if (path === "/v1/premium/status") {
      await premium.recheckLicences(this.sql, fid, this.env);
      return json(premium.status(this.sql, fid, this.env));
    }
    if (path === "/v1/premium/free") {
      premium.setFree(this.sql, fid, b.on !== false);
      this.dirty();
      return json(premium.status(this.sql, fid, this.env));
    }
    if (path === "/v1/premium/activate") {
      if (this.limited("activate", ip, 10)) return json({ error: "Too many licence attempts — try again in an hour" }, 429);
      this.hit("activate", ip);
      const r = await premium.activateLicence(this.sql, b.key, b.licence, this.env);
      this.dirty();
      return json(r.error ? r : { ...r, status: premium.status(this.sql, r.fid, this.env) }, r.error ? 400 : 200);
    }
    if (path === "/v1/premium/deactivate") {
      const r = await premium.deactivateLicence(this.sql, b.key, b.licence, b.instance);
      return json(r, r.error ? 400 : 200);
    }
    if (path === "/v1/premium/style") {
      const r = premium.setStyle(this.sql, fid, b);
      this.dirty();
      return json(r, r.error ? 402 : 200);
    }
    if (path === "/v1/saves/put") { const r = premium.savePut(this.sql, fid, b.sid, b.meta, b.data); return json(r, r.error ? 402 : 200); }
    if (path === "/v1/saves/list") return json(premium.saveList(this.sql, fid));
    if (path === "/v1/saves/get") { const r = premium.saveGet(this.sql, fid, b.sid); return json(r, r.error ? 404 : 200); }
    if (path === "/v1/saves/delete") return json(premium.saveDelete(this.sql, fid, b.sid));
    if (path === "/v1/cloud/put") { const r = premium.cloudPut(this.sql, fid, b.flights); return json(r, r.error ? 402 : 200); }
    if (path === "/v1/cloud/list") { const r = premium.cloudList(this.sql, fid, b.offset, b.limit); return json(r, r.error ? 402 : 200); }
    if (path === "/v1/friends") return json(friends.sync(this.sql, fid, { friends: b.friends, share: b.share }));
    if (path === "/v1/friends/share") return json(friends.share(this.sql, fid, b.flights));
    if (path === "/v1/friends/unshare") return json(friends.unshare(this.sql, fid, b.uid));
    if (path === "/v1/friends/flights") {
      const r = friends.flights(this.sql, fid, b.fid, { offset: b.offset, limit: b.limit });
      return json(r, r.error ? 403 : 200);
    }
    if (path === "/v1/friends/flight") {
      const r = friends.flight(this.sql, fid, b.fid, b.uid);
      return json(r, r.error ? (r.error.startsWith("That flight") ? 404 : 403) : 200);
    }
    if (path === "/v1/friends/profile/put") { const r = friendprofile.put(this.sql, fid, b); return json(r, r.error ? 400 : 200); }
    if (path === "/v1/friends/profile/image") { const r = friendprofile.putImage(this.sql, fid, b); return json(r, r.error ? 400 : 200); }
    if (path === "/v1/friends/profile/get") { const r = friendprofile.get(this.sql, fid, b.fid); return json(r, r.error ? 403 : 200); }
    if (path === "/v1/friends/profile/img") {
      const r = friendprofile.image(this.sql, fid, b.fid, b.slot);
      return json(r, r.error ? (r.error === "not found" ? 404 : 403) : 200);
    }
    if (path.startsWith("/v1/shots/")) {
      const action = path.slice("/v1/shots/".length);
      let r;
      if (action === "post") {
        if (b.name !== undefined) stats.upsertUser(this.sql, fid, { name: b.name });
        r = mapshots.post(this.sql, fid, b);
      } else if (action === "list") return json(mapshots.list(this.sql, fid));
      else if (action === "img") r = mapshots.image(this.sql, b.id, b.size);
      else if (action === "like") r = mapshots.like(this.sql, fid, b.id, b.like !== false);
      else if (action === "mine") return json(mapshots.mine(this.sql, fid));
      else if (action === "delete") r = mapshots.remove(this.sql, fid, b.id);
      else if (action === "end") r = mapshots.end(this.sql, fid);
      else return json({ error: "not found" }, 404);
      return json(r, r.error ? (r.error === "not found" ? 404 : 400) : 200);
    }
    if (path === "/v1/teams") return json(teams.mine(this.sql, fid));
    if (path.startsWith("/v1/teams/")) {
      const action = path.slice("/v1/teams/".length);
      let r;
      if (action === "create") r = teams.create(this.sql, fid, b);
      else if (action === "join") r = teams.join(this.sql, fid, b.code);
      else if (action === "leave") r = teams.leave(this.sql, fid, b.team);
      else if (action === "get") r = teams.detail(this.sql, fid, b.team, { period: b.period, live: this.traffic() });
      else if (action === "update") r = teams.update(this.sql, fid, b.team, b);
      else if (action === "kick") r = teams.kick(this.sql, fid, b.team, b.fid);
      else if (action === "role") r = teams.role(this.sql, fid, b.team, b.fid, b.role);
      else if (action === "messages") return json(teams.messages(this.sql, fid, b.team, b.after));
      else if (action === "post") r = teams.post(this.sql, fid, b.team, b.text);
      else if (action === "unpost") r = teams.unpost(this.sql, fid, b.team, b.id);
      else if (action === "delete") r = b.confirm === "DELETE" ? teams.remove(this.sql, fid, b.team) : { error: "confirm with DELETE" };
      else return json({ error: "not found" }, 404);
      if (r.ok && action !== "post" && action !== "unpost") this._boardCache.clear();
      return json(r, r.error ? 400 : 200);
    }
    if (path === "/v1/account/reset") {
      // start the logbook afresh but keep the account: your leaderboard flights, cloud logbook and the flights you
      // share with friends go; your Flare ID, friends, teams, Premium and saved flights stay
      if (b.confirm !== "RESET") return json({ error: "confirm with RESET" }, 400);
      const r = stats.resetFlights(this.sql, fid);
      friends.forgetFlights(this.sql, fid);
      this._boardCache.clear();
      this.dirty();
      return json(r);
    }
    if (path === "/v1/account/delete") {
      if (b.confirm !== "DELETE") return json({ error: "confirm with DELETE" }, 400);
      const r = premium.deleteAccount(this.sql, fid);
      if (r.error) return json(r, 409);
      friends.forget(this.sql, fid);
      friendprofile.forget(this.sql, fid);
      mapshots.forget(this.sql, fid);
      teams.forget(this.sql, fid);
      this.board.leave(id);
      for (const [pid, e] of this.board.pilots) if (e.pilot && e.pilot.fid === fid) this.board.leave(pid);
      this._boardCache.clear();
      this.dirty();
      return json(r);
    }
    if (path === "/v1/party") {
      const r = premium.party(this.sql, fid, b.action, b);
      this.dirty();
      return json(r, r.error ? (r.error === "premium required" ? 402 : 400) : 200);
    }
    return json({ error: "not found" }, 404);
  }
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (request.method === "OPTIONS") return new Response(null, { headers: HEADERS });
    if (url.pathname === "/v1/health") return json({ ok: true, service: "flare-live" });
    if (url.pathname === "/") return json({ service: "flare-live", docs: "https://github.com/Champion9010/Flare" });
    if (!url.pathname.startsWith("/v1/") && !/^\/p\/\d{8}$/.test(url.pathname)) return json({ error: "not found" }, 404);
    if (url.pathname === "/v1/track" && url.searchParams.get("net") === "flare") {   // Flare pilots' paths live with their positions
      return env.PRESENCE.get(env.PRESENCE.idFromName("global")).fetch(request);
    }
    if (url.pathname === "/v1/track" || url.pathname === "/v1/trails" || url.pathname === "/v1/tracks/status") {
      return env.TRACKS.get(env.TRACKS.idFromName("global")).fetch(request);
    }
    return env.PRESENCE.get(env.PRESENCE.idFromName("global")).fetch(request);
  },
  // once a minute: wake the trail recorder, so it keeps running even if its own timer stops
  async scheduled(event, env, ctx) {
    ctx.waitUntil(env.TRACKS.get(env.TRACKS.idFromName("global")).fetch("https://tracks/v1/tracks/status"));
  },
};
