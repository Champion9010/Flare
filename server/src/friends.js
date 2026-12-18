// Friends: pilots who have added each other's Flare ID can see each other's flight history and reports.
// Pure SQL helpers over the Durable Object's SQLite handle (same shape as stats.js / premium.js).
//
// A friendship counts only when it is mutual: adding someone's Flare ID on its own shows them nothing of yours
// until they add you back. Each pilot also chooses whether their flights are shared with friends at all.
import { isPremium } from "./stats.js";

const MAX_FRIENDS = 200;
const MAX_SHARED = 300;                    // newest flights kept per pilot
const MAX_DATA = 200 * 1024;               // one flight's full report (flight + departure + landing)
const MAX_SUMMARY = 2048;
const FID = (v) => { const n = Number(v); return Number.isInteger(n) && n >= 10000000 && n <= 99999999 ? n : null; };

function hasColumn(sql, table, col) {
  return sql.exec(`PRAGMA table_info(${table})`).toArray().some((c) => c.name === col);
}

export function migrate(sql) {
  sql.exec(`CREATE TABLE IF NOT EXISTS friends (fid INTEGER, friend INTEGER, added INTEGER, PRIMARY KEY (fid, friend))`);
  sql.exec(`CREATE INDEX IF NOT EXISTS friends_back ON friends (friend)`);
  sql.exec(`CREATE TABLE IF NOT EXISTS shared_flights (fid INTEGER, uid TEXT, ended INTEGER, summary TEXT, data TEXT,
    PRIMARY KEY (fid, uid))`);
  sql.exec(`CREATE INDEX IF NOT EXISTS shared_flights_ended ON shared_flights (fid, ended)`);
  if (!hasColumn(sql, "users", "share_friends")) sql.exec(`ALTER TABLE users ADD COLUMN share_friends INTEGER DEFAULT 1`);
}

function ensureUser(sql, fid, now) {
  if (!sql.exec("SELECT 1 FROM users WHERE fid = ?", fid).toArray().length) {
    sql.exec("INSERT INTO users (fid, name, hidden, created, seen) VALUES (?, '', 0, ?, ?)", fid, now, now);
  }
}

export function isMutual(sql, a, b) {
  return sql.exec(`SELECT COUNT(*) AS c FROM friends WHERE (fid = ? AND friend = ?) OR (fid = ? AND friend = ?)`, a, b, b, a).one().c === 2;
}

function sharing(sql, fid) {
  const u = sql.exec("SELECT share_friends FROM users WHERE fid = ?", fid).toArray()[0];
  return !!(u && u.share_friends !== 0);
}

/**
 * Replace a pilot's friend list (Flare IDs; other numbers such as VATSIM CIDs are ignored) and, if given, whether
 * their flights are shared with friends. Returns everyone on the list with whether the friendship is mutual,
 * plus pilots who added you that you haven't added back.
 */
export function sync(sql, fid, { friends, share } = {}, now = Date.now()) {
  ensureUser(sql, fid, now);
  if (Array.isArray(friends)) {
    const want = [...new Set(friends.map(FID).filter((f) => f && f !== fid))].slice(0, MAX_FRIENDS);
    const have = new Set(sql.exec("SELECT friend FROM friends WHERE fid = ?", fid).toArray().map((r) => r.friend));
    for (const f of have) if (!want.includes(f)) sql.exec("DELETE FROM friends WHERE fid = ? AND friend = ?", fid, f);
    for (const f of want) if (!have.has(f)) sql.exec("INSERT INTO friends (fid, friend, added) VALUES (?, ?, ?)", fid, f, now);
  }
  if (share !== undefined) {
    sql.exec("UPDATE users SET share_friends = ? WHERE fid = ?", share ? 1 : 0, fid);
    if (!share) sql.exec("DELETE FROM shared_flights WHERE fid = ?", fid);       // stop sharing = forget what was shared
  }
  return list(sql, fid);
}

export function list(sql, fid, now = Date.now()) {
  const rows = sql.exec(`SELECT f.friend AS fid, u.name AS name, u.color AS color,
      u.premium AS premium, u.premium_until AS premium_until, u.paid_until AS paid_until,
      EXISTS (SELECT 1 FROM friends b WHERE b.fid = f.friend AND b.friend = f.fid) AS mutual,
      COALESCE(u.share_friends, 1) AS shares,
      (SELECT COUNT(*) FROM shared_flights s WHERE s.fid = f.friend) AS flights,
      (SELECT MAX(ended) FROM shared_flights s WHERE s.fid = f.friend) AS last
    FROM friends f LEFT JOIN users u ON u.fid = f.friend WHERE f.fid = ? ORDER BY f.added`, fid).toArray();
  const requests = sql.exec(`SELECT b.fid AS fid, u.name AS name FROM friends b LEFT JOIN users u ON u.fid = b.fid
    WHERE b.friend = ? AND NOT EXISTS (SELECT 1 FROM friends f WHERE f.fid = ? AND f.friend = b.fid) ORDER BY b.added DESC LIMIT 50`,
  fid, fid).toArray();
  return {
    fid, share: sharing(sql, fid),
    friends: rows.map((r) => {
      const mutual = !!r.mutual, shares = mutual && r.shares !== 0;
      return { fid: r.fid, name: mutual ? r.name || "" : "", mutual, shares, premium: mutual && isPremium(r, now),
        flights: shares ? r.flights : 0, last: shares ? r.last || null : null };
    }),
    requests: requests.map((r) => ({ fid: r.fid, name: r.name || "" })),
  };
}

/** Store your own flights for friends to see. Keeps the newest MAX_SHARED. */
export function share(sql, fid, flights, now = Date.now()) {
  ensureUser(sql, fid, now);
  if (!sharing(sql, fid)) return { ok: true, stored: 0, sharing: false };
  let stored = 0;
  for (const f of (Array.isArray(flights) ? flights : []).slice(0, 25)) {
    if (!f || typeof f !== "object") continue;
    const uid = String(f.uid || "").slice(0, 64), data = typeof f.data === "string" ? f.data : "";
    const summary = typeof f.summary === "string" ? f.summary : "";
    if (!uid || !data || data.length > MAX_DATA || !summary || summary.length > MAX_SUMMARY) continue;
    try { JSON.parse(data); JSON.parse(summary); } catch { continue; }
    let ended = Number(f.ended);
    if (!Number.isFinite(ended) || ended > now + 3600000) ended = now;
    sql.exec(`INSERT INTO shared_flights (fid, uid, ended, summary, data) VALUES (?, ?, ?, ?, ?)
      ON CONFLICT(fid, uid) DO UPDATE SET ended = excluded.ended, summary = excluded.summary, data = excluded.data`,
    fid, uid, Math.round(ended), summary, data);
    stored++;
  }
  const extra = sql.exec("SELECT COUNT(*) AS c FROM shared_flights WHERE fid = ?", fid).one().c - MAX_SHARED;
  if (extra > 0) {
    sql.exec(`DELETE FROM shared_flights WHERE fid = ? AND uid IN (SELECT uid FROM shared_flights WHERE fid = ?
      ORDER BY ended ASC LIMIT ?)`, fid, fid, extra);
  }
  return { ok: true, stored, sharing: true };
}

/** Remove one of your shared flights (deleted from your logbook). */
export function unshare(sql, fid, uid) {
  sql.exec("DELETE FROM shared_flights WHERE fid = ? AND uid = ?", fid, String(uid || ""));
  return { ok: true };
}

function canSee(sql, me, friend) {
  if (!isMutual(sql, me, friend)) return { error: "You can only see the flights of friends who have added you back" };
  if (!sharing(sql, friend)) return { error: "This friend doesn't share their flights" };
  return null;
}

/** A friend's flights, newest first, with their totals. */
export function flights(sql, me, friend, { offset = 0, limit = 50 } = {}) {
  friend = FID(friend);
  if (!friend) return { error: "bad fid" };
  const no = canSee(sql, me, friend);
  if (no) return no;
  limit = Math.max(1, Math.min(100, Number(limit) || 50));
  offset = Math.max(0, Math.min(MAX_SHARED, Number(offset) || 0));
  const u = sql.exec("SELECT name, color, premium, premium_until, paid_until FROM users WHERE fid = ?", friend).toArray()[0] || {};
  const total = sql.exec("SELECT COUNT(*) AS c FROM shared_flights WHERE fid = ?", friend).one().c;
  const items = sql.exec("SELECT uid, ended, summary FROM shared_flights WHERE fid = ? ORDER BY ended DESC LIMIT ? OFFSET ?",
    friend, limit, offset).toArray().map((r) => {
    let s = {};
    try { s = JSON.parse(r.summary); } catch { /* skip */ }
    return { ...s, uid: r.uid, ended: r.ended };
  });
  const t = sql.exec(`SELECT COUNT(*) AS flights, COALESCE(SUM(json_extract(summary, '$.block_min')), 0) AS minutes,
      COALESCE(SUM(json_extract(summary, '$.distance_nm')), 0) AS distance, AVG(json_extract(summary, '$.landing_score')) AS score,
      MIN(ABS(json_extract(summary, '$.fpm'))) AS smooth FROM shared_flights WHERE fid = ?`, friend).one();
  return { fid: friend, name: u.name || "", color: u.color || null, premium: isPremium(u), total, items,
    totals: { flights: t.flights, minutes: Math.round(t.minutes), distance_nm: Math.round(t.distance),
      score: t.score === null ? null : Math.round(t.score), smooth_fpm: t.smooth } };
}

/** One of a friend's flights in full. */
export function flight(sql, me, friend, uid) {
  friend = FID(friend);
  if (!friend) return { error: "bad fid" };
  const no = canSee(sql, me, friend);
  if (no) return no;
  const r = sql.exec("SELECT uid, ended, data FROM shared_flights WHERE fid = ? AND uid = ?", friend, String(uid || "")).toArray()[0];
  if (!r) return { error: "That flight isn't shared any more" };
  const u = sql.exec("SELECT name FROM users WHERE fid = ?", friend).toArray()[0] || {};
  return { fid: friend, name: u.name || "", uid: r.uid, ended: r.ended, data: r.data };
}

/** Everything friend-related for an account, for account deletion. */
export function forget(sql, fid) {
  sql.exec("DELETE FROM friends WHERE fid = ? OR friend = ?", fid, fid);
  sql.exec("DELETE FROM shared_flights WHERE fid = ?", fid);
}

/** Stop sharing all of a pilot's flights (their friendships stay). */
export function forgetFlights(sql, fid) {
  sql.exec("DELETE FROM shared_flights WHERE fid = ?", fid);
}
