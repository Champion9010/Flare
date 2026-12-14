// Leaderboard storage (SQLite inside the Durable Object). Pure SQL helpers taking a `sql` handle with
// exec(query, ...bindings) -> cursor (.toArray(), .one()), as Cloudflare's ctx.storage.sql provides.

export const PERIODS = ["today", "week", "month", "year", "all"];
export const USER_SORTS = { time: "SUM(f.block_min)", flights: "COUNT(*)", distance: "SUM(f.distance_nm)",
  score: "AVG(f.score)", smooth: "MIN(ABS(f.fpm))" };
const NAME = /^[\p{L}\p{N} _.\-']{3,20}$/u;
const AIRPORT = /^[A-Z0-9]{3,4}$/;
const MAX_BATCH = 50;

export function migrate(sql) {
  sql.exec(`CREATE TABLE IF NOT EXISTS users (
    fid INTEGER PRIMARY KEY, name TEXT, hidden INTEGER DEFAULT 0, premium INTEGER DEFAULT 0,
    premium_until INTEGER DEFAULT 0, created INTEGER, seen INTEGER)`);
  sql.exec(`CREATE TABLE IF NOT EXISTS flights (
    fid INTEGER, uid TEXT, ended INTEGER, block_min REAL, distance_nm REAL, score INTEGER, fpm INTEGER,
    type TEXT, dep TEXT, arr TEXT, sim TEXT, PRIMARY KEY (fid, uid))`);
  sql.exec(`CREATE INDEX IF NOT EXISTS flights_ended ON flights (ended)`);
  // landing details for the worst landings board (null for flights uploaded before 1.14)
  for (const col of ["bounces", "unstable"]) {
    if (!sql.exec("PRAGMA table_info(flights)").toArray().some((c) => c.name === col)) {
      sql.exec(`ALTER TABLE flights ADD COLUMN ${col} INTEGER`);
    }
  }
}

export function periodStart(period, now = Date.now()) {
  const d = new Date(now);
  const day = Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate());
  switch (period) {
    case "today": return day;
    case "week": return day - ((d.getUTCDay() + 6) % 7) * 86400000;          // Monday, UTC
    case "month": return Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), 1);
    case "year": return Date.UTC(d.getUTCFullYear(), 0, 1);
    default: return 0;
  }
}

export function cleanName(v) {
  const s = String(v ?? "").trim().replace(/\s+/g, " ");
  return NAME.test(s) ? s : "";
}

export function isPremium(u, now = Date.now()) {
  if (!u) return false;
  return !!((u.premium && (!u.premium_until || u.premium_until > now)) || (u.paid_until && u.paid_until > now));
}

/** Create or update a user's profile; only writes when something changed. */
export function upsertUser(sql, fid, profile, now = Date.now()) {
  const u = sql.exec("SELECT * FROM users WHERE fid = ?", fid).toArray()[0];
  const name = profile.name === undefined ? (u ? u.name : "") : cleanName(profile.name);
  const hidden = profile.hidden === undefined ? (u ? u.hidden : 0) : (profile.hidden ? 1 : 0);
  if (!u) {
    sql.exec("INSERT INTO users (fid, name, hidden, created, seen) VALUES (?, ?, ?, ?, ?)", fid, name, hidden, now, now);
    return { fid, name, hidden, premium: 0, premium_until: 0 };
  }
  if (u.name !== name || u.hidden !== hidden || now - (u.seen || 0) > 86400000) {
    sql.exec("UPDATE users SET name = ?, hidden = ?, seen = ? WHERE fid = ?", name, hidden, now, fid);
  }
  return { ...u, name, hidden };
}

/** Validate one uploaded flight. Returns a row or null. */
export function cleanFlight(f, now = Date.now()) {
  if (!f || typeof f !== "object") return null;
  const uid = String(f.uid ?? "").slice(0, 64);
  const block = Number(f.block_min), dist = Number(f.distance_nm);
  if (!uid || !Number.isFinite(block) || block < 3 || block > 24 * 60) return null;
  if (!Number.isFinite(dist) || dist < 0 || dist > 9000) return null;
  if (dist / (block / 60) > 750) return null;                                // faster than any airliner
  let ended = Number(f.ended);
  if (!Number.isFinite(ended) || ended > now + 3600000) ended = now;
  if (ended < now - 5 * 365 * 86400000) return null;
  const score = Number.isFinite(Number(f.score)) && f.score !== null ? Math.max(0, Math.min(100, Math.round(f.score))) : null;
  const fpm = Number.isFinite(Number(f.fpm)) && f.fpm !== null && Math.abs(f.fpm) <= 3000 ? Math.round(f.fpm) : null;
  const bounces = f.bounces === null || f.bounces === undefined || !Number.isFinite(Number(f.bounces)) ? null
    : Math.max(0, Math.min(20, Math.round(f.bounces)));
  const unstable = f.unstable === null || f.unstable === undefined ? null : f.unstable ? 1 : 0;
  const ap = (v) => { const s = String(v ?? "").toUpperCase(); return AIRPORT.test(s) ? s : ""; };
  return { uid, ended: Math.round(ended), block_min: Math.round(block * 10) / 10, distance_nm: Math.round(dist * 10) / 10,
    score, fpm, bounces, unstable, type: String(f.type ?? "").replace(/[^\p{L}\p{N} \-_./()]/gu, "").trim().slice(0, 40),
    dep: ap(f.dep), arr: ap(f.arr), sim: ["msfs", "xplane"].includes(f.sim) ? f.sim : "other" };
}

export function addFlights(sql, fid, flights, now = Date.now()) {
  let accepted = 0;
  for (const raw of (Array.isArray(flights) ? flights : []).slice(0, MAX_BATCH)) {
    const f = cleanFlight(raw, now);
    if (!f) continue;
    const exists = sql.exec("SELECT 1 FROM flights WHERE fid = ? AND uid = ?", fid, f.uid).toArray().length;
    if (exists) { accepted++; continue; }
    sql.exec(`INSERT INTO flights (fid, uid, ended, block_min, distance_nm, score, fpm, bounces, unstable, type, dep, arr, sim)
      VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`, fid, f.uid, f.ended, f.block_min, f.distance_nm, f.score, f.fpm,
      f.bounces, f.unstable, f.type, f.dep, f.arr, f.sim);
    accepted++;
  }
  return accepted;
}

function userQuery(sort) {
  const expr = USER_SORTS[sort] || USER_SORTS.time;
  const where = sort === "score" ? "AND f.score IS NOT NULL" : sort === "smooth" ? "AND f.fpm IS NOT NULL" : "";
  const having = sort === "score" ? "HAVING COUNT(*) >= 3" : "";
  const dir = sort === "smooth" ? "ASC" : "DESC";
  return { expr, where, having, dir };
}

/** One page of a leaderboard. */
export function board(sql, { board: kind = "users", period = "month", sort = "time", limit = 25, offset = 0 }, now = Date.now()) {
  const since = periodStart(PERIODS.includes(period) ? period : "month", now);
  limit = Math.max(1, Math.min(100, Number(limit) || 25));
  offset = Math.max(0, Math.min(10000, Number(offset) || 0));
  if (kind === "airports") {
    const rows = sql.exec(`SELECT icao, COUNT(*) AS flights FROM (
        SELECT dep AS icao FROM flights f JOIN users u USING (fid) WHERE f.ended >= ? AND dep != '' AND u.hidden = 0
        UNION ALL SELECT arr FROM flights f JOIN users u USING (fid) WHERE f.ended >= ? AND arr != '' AND u.hidden = 0)
      GROUP BY icao ORDER BY flights DESC, icao LIMIT ? OFFSET ?`, since, since, limit, offset).toArray();
    return { rows: rows.map((r, i) => ({ rank: offset + i + 1, name: r.icao, value: r.flights, flights: r.flights })) };
  }
  if (kind === "aircraft") {
    const rows = sql.exec(`SELECT f.type AS type, COUNT(*) AS flights, SUM(f.block_min) AS minutes FROM flights f JOIN users u USING (fid)
      WHERE f.ended >= ? AND f.type != '' AND u.hidden = 0 GROUP BY f.type ORDER BY flights DESC, minutes DESC LIMIT ? OFFSET ?`,
      since, limit, offset).toArray();
    return { rows: rows.map((r, i) => ({ rank: offset + i + 1, name: r.type, value: r.flights, flights: r.flights, minutes: Math.round(r.minutes) })) };
  }
  if (kind === "rough") return roughBoard(sql, sort, since, limit, offset, now);
  const q = userQuery(sort);
  const rows = sql.exec(`SELECT f.fid AS fid, u.name AS name, u.premium AS premium, u.premium_until AS premium_until,
      u.paid_until AS paid_until, u.color AS color,
      ${q.expr} AS value, COUNT(*) AS flights FROM flights f JOIN users u USING (fid)
      WHERE f.ended >= ? AND u.hidden = 0 ${q.where} GROUP BY f.fid ${q.having}
      ORDER BY value ${q.dir}, flights DESC LIMIT ? OFFSET ?`, since, limit, offset).toArray();
  return { rows: rows.map((r, i) => ({ rank: offset + i + 1, fid: r.fid, name: r.name || "", premium: isPremium(r, now),
    color: isPremium(r, now) ? r.color || null : null,
    value: Math.round(r.value * 10) / 10, flights: r.flights })) };
}

export const ROUGH_SORTS = ["hard", "bounces", "unstable"];

/** The worst landings board, all in good fun. `hard`: the hardest touchdowns; `bounces`: the bounciest landings
 *  (each row one landing); `unstable`: the pilots with the most unstable approaches. */
function roughBoard(sql, sort, since, limit, offset, now) {
  const who = (r) => ({ fid: r.fid, name: r.name || "", premium: isPremium(r, now), color: isPremium(r, now) ? r.color || null : null });
  const pilot = `f.fid AS fid, u.name AS name, u.premium AS premium, u.premium_until AS premium_until,
      u.paid_until AS paid_until, u.color AS color`;
  if (sort === "unstable") {
    const rows = sql.exec(`SELECT ${pilot}, SUM(f.unstable) AS value, COUNT(*) AS checked FROM flights f JOIN users u USING (fid)
        WHERE f.ended >= ? AND u.hidden = 0 AND f.unstable IS NOT NULL GROUP BY f.fid HAVING SUM(f.unstable) > 0
        ORDER BY value DESC, value * 1.0 / checked DESC, f.fid LIMIT ? OFFSET ?`, since, limit, offset).toArray();
    return { rows: rows.map((r, i) => ({ rank: offset + i + 1, ...who(r), value: r.value, flights: r.checked })) };
  }
  const bouncy = sort === "bounces";
  const rows = sql.exec(`SELECT ${pilot}, f.uid AS uid, f.ended AS ended, f.fpm AS fpm, f.bounces AS bounces, f.unstable AS unstable,
      f.score AS score, f.type AS type, f.arr AS arr FROM flights f JOIN users u USING (fid)
      WHERE f.ended >= ? AND u.hidden = 0 AND ${bouncy ? "f.bounces > 0" : "f.fpm IS NOT NULL AND f.fpm < 0"}
      ORDER BY ${bouncy ? "f.bounces DESC, ABS(COALESCE(f.fpm, 0)) DESC" : "ABS(f.fpm) DESC, f.bounces DESC"}, f.ended DESC
      LIMIT ? OFFSET ?`, since, limit, offset).toArray();
  return { rows: rows.map((r, i) => ({ rank: offset + i + 1, ...who(r), value: bouncy ? r.bounces : Math.abs(r.fpm),
    fpm: r.fpm, bounces: r.bounces, unstable: r.unstable === null ? null : !!r.unstable, score: r.score,
    type: r.type, arr: r.arr, ended: r.ended })) };
}

/** Flare flights at one airport (to or from it): this month's top pilots there, and the counts this month, week and today. */
export function airport(sql, icao, now = Date.now()) {
  icao = String(icao ?? "").toUpperCase();
  if (!AIRPORT.test(icao)) return { error: "unknown airport", top: [] };
  const since = (p) => periodStart(p, now);
  const count = (p) => sql.exec(`SELECT COUNT(*) AS n FROM flights f JOIN users u USING (fid)
      WHERE f.ended >= ? AND (f.dep = ? OR f.arr = ?) AND u.hidden = 0`, since(p), icao, icao).one().n;
  const top = sql.exec(`SELECT f.fid AS fid, u.name AS name, u.premium AS premium, u.premium_until AS premium_until,
      u.paid_until AS paid_until, u.color AS color, COUNT(*) AS flights FROM flights f JOIN users u USING (fid)
      WHERE f.ended >= ? AND (f.dep = ? OR f.arr = ?) AND u.hidden = 0
      GROUP BY f.fid ORDER BY flights DESC, MAX(f.ended) DESC LIMIT 10`, since("month"), icao, icao).toArray();
  return { icao, month: count("month"), week: count("week"), today: count("today"),
    top: top.map((r, i) => ({ rank: i + 1, fid: r.fid, name: r.name || "", flights: r.flights, premium: isPremium(r, now),
      color: isPremium(r, now) ? r.color || null : null })) };
}

/** A user's own totals and rank on the users board. */
export function me(sql, fid, { period = "month", sort = "time" }, now = Date.now()) {
  const since = periodStart(PERIODS.includes(period) ? period : "month", now);
  const u = sql.exec("SELECT * FROM users WHERE fid = ?", fid).toArray()[0];
  const t = sql.exec(`SELECT COUNT(*) AS flights, COALESCE(SUM(block_min), 0) AS minutes, COALESCE(SUM(distance_nm), 0) AS distance,
      AVG(score) AS score, MIN(ABS(fpm)) AS smooth FROM flights WHERE fid = ? AND ended >= ?`, fid, since).one();
  const q = userQuery(sort);
  let rank = null;
  const mine = sql.exec(`SELECT ${q.expr} AS value, COUNT(*) AS n FROM flights f WHERE f.fid = ? AND f.ended >= ? ${q.where}`, fid, since).one();
  if (mine && mine.value !== null && (sort !== "score" || mine.n >= 3) && !(u && u.hidden)) {
    const cmp = q.dir === "ASC" ? "<" : ">";
    const better = sql.exec(`SELECT COUNT(*) AS c FROM (SELECT ${q.expr} AS value FROM flights f JOIN users u USING (fid)
        WHERE f.ended >= ? AND u.hidden = 0 ${q.where} GROUP BY f.fid ${q.having}) WHERE value ${cmp} ?`, since, mine.value).one();
    rank = better.c + 1;
  }
  return { fid, name: u ? u.name : "", hidden: !!(u && u.hidden), premium: isPremium(u, now),
    premium_until: u && u.premium_until ? u.premium_until : null, rank,
    totals: { flights: t.flights, minutes: Math.round(t.minutes), distance_nm: Math.round(t.distance),
      score: t.score === null ? null : Math.round(t.score), smooth_fpm: t.smooth } };
}

export function setPremium(sql, fid, premium, until = 0, now = Date.now()) {
  upsertUser(sql, fid, {}, now);
  sql.exec("UPDATE users SET premium = ?, premium_until = ? WHERE fid = ?", premium ? 1 : 0, Number(until) || 0, fid);
  return sql.exec("SELECT fid, name, premium, premium_until FROM users WHERE fid = ?", fid).one();
}

/** fid -> premium, for showing the badge on the live map. */
export function premiumSet(sql, now = Date.now()) {
  return new Set(sql.exec("SELECT fid, premium, premium_until, paid_until FROM users WHERE premium = 1 OR paid_until > ?", now).toArray()
    .filter((u) => isPremium(u, now)).map((u) => u.fid));
}

/** Forget a pilot's uploaded flights (the leaderboard's and the cloud logbook's), keeping the pilot. */
export function resetFlights(sql, fid) {
  const n = sql.exec("SELECT COUNT(*) AS n FROM flights WHERE fid = ?", fid).one().n;
  sql.exec("DELETE FROM flights WHERE fid = ?", fid);
  try { sql.exec("DELETE FROM cloud_flights WHERE fid = ?", fid); } catch (e) { /* no cloud logbook table yet */ }
  return { ok: true, flights: n };
}
