// Teams: groups of pilots (a virtual airline, a squadron, a group of friends) who see each other's flying.
// Pure SQL helpers over the Durable Object's SQLite handle (same shape as stats.js / friends.js).
//
// Anyone can start a team and share its invite code; whoever has the code can join. Members see the team's
// members, who is flying, totals and recent flights, built from the flights each pilot uploads for the leaderboard
// (pilots hidden from the public boards still count for their teams). The owner and admins can rename the team,
// change its colour, make a new invite code and remove members; the owner can also make admins, hand the team over
// and delete it. Teams can appear on the public team leaderboard (on by default).

import { periodStart, PERIODS, cleanName } from "./stats.js";

export const MAX_TEAMS = 10;              // teams a pilot can be in
export const MAX_OWNED = 3;               // teams a pilot can own
export const MAX_MEMBERS = 500;
const CODE_CHARS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789";
const TEAM_NAME = /^[\p{L}\p{N} _.\-'&]{3,30}$/u;
const TAG = /^[A-Z0-9]{2,5}$/;
const COLOR = /^#[0-9a-f]{6}$/i;
const FID = (v) => { const n = Number(v); return Number.isInteger(n) && n >= 10000000 && n <= 99999999 ? n : null; };
const ROLES = ["owner", "admin", "member"];

export function migrate(sql) {
  sql.exec(`CREATE TABLE IF NOT EXISTS teams (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, tag TEXT NOT NULL,
    color TEXT, about TEXT DEFAULT '', code TEXT UNIQUE, owner INTEGER, public INTEGER DEFAULT 1, created INTEGER)`);
  sql.exec(`CREATE TABLE IF NOT EXISTS team_members (team INTEGER, fid INTEGER, role TEXT, joined INTEGER,
    PRIMARY KEY (team, fid))`);
  sql.exec(`CREATE INDEX IF NOT EXISTS team_members_fid ON team_members (fid)`);
  sql.exec(`CREATE TABLE IF NOT EXISTS team_messages (id INTEGER PRIMARY KEY AUTOINCREMENT, team INTEGER, fid INTEGER,
    text TEXT, at INTEGER)`);
  sql.exec(`CREATE INDEX IF NOT EXISTS team_messages_team ON team_messages (team, id)`);
}

function newCode(sql) {
  for (let i = 0; i < 20; i++) {
    const b = new Uint8Array(8);
    crypto.getRandomValues(b);
    const code = [...b].map((x) => CODE_CHARS[x % CODE_CHARS.length]).join("");
    if (!sql.exec("SELECT 1 FROM teams WHERE code = ?", code).toArray().length) return code;
  }
  throw new Error("no code");
}
export const cleanCode = (v) => String(v ?? "").toUpperCase().replace(/[^A-Z0-9]/g, "").slice(0, 8);

function ensureUser(sql, fid, now) {
  if (!sql.exec("SELECT 1 FROM users WHERE fid = ?", fid).toArray().length) {
    sql.exec("INSERT INTO users (fid, name, hidden, created, seen) VALUES (?, '', 0, ?, ?)", fid, now, now);
  }
}

function clean(fields, { partial = false } = {}) {
  const out = {}, err = (e) => ({ error: e });
  if (fields.name !== undefined || !partial) {
    const name = String(fields.name ?? "").trim().replace(/\s+/g, " ");
    if (!TEAM_NAME.test(name)) return err("A team name needs 3 to 30 letters, digits or spaces");
    out.name = name;
  }
  if (fields.tag !== undefined || !partial) {
    const tag = String(fields.tag ?? "").toUpperCase().replace(/[^A-Z0-9]/g, "");
    if (!TAG.test(tag)) return err("A team tag is 2 to 5 letters or digits");
    out.tag = tag;
  }
  if (fields.color !== undefined) {
    if (fields.color && !COLOR.test(String(fields.color))) return err("Pick a colour");
    out.color = fields.color ? String(fields.color).toLowerCase() : null;
  }
  if (fields.about !== undefined) out.about = String(fields.about ?? "").replace(/[\u0000-\u0008\u000b-\u001f]/g, "").trim().slice(0, 300);
  if (fields.public !== undefined) out.public = fields.public ? 1 : 0;
  return out;
}

function nameTaken(sql, name, except = 0) {
  return sql.exec("SELECT 1 FROM teams WHERE LOWER(name) = LOWER(?) AND id != ?", name, except).toArray().length > 0;
}

function membership(sql, team, fid) {
  return sql.exec("SELECT role FROM team_members WHERE team = ? AND fid = ?", team, fid).toArray()[0] || null;
}

/** The teams you're in: [{id, name, tag, color, role, members, fids}]. fids lets the app mark teammates on the map. */
export function mine(sql, fid) {
  const rows = sql.exec(`SELECT t.id, t.name, t.tag, t.color, t.public, m.role,
      (SELECT COUNT(*) FROM team_members x WHERE x.team = t.id) AS members,
      (SELECT MAX(id) FROM team_messages c WHERE c.team = t.id AND c.fid != m.fid) AS chat_last
    FROM team_members m JOIN teams t ON t.id = m.team WHERE m.fid = ? ORDER BY m.joined`, fid).toArray();
  return { fid, teams: rows.map((r) => ({ id: r.id, name: r.name, tag: r.tag, color: r.color || null, role: r.role,
    public: !!r.public, members: r.members, chat_last: r.chat_last || 0,
    fids: sql.exec("SELECT fid FROM team_members WHERE team = ?", r.id).toArray().map((x) => x.fid) })) };
}

export function create(sql, fid, fields, now = Date.now()) {
  ensureUser(sql, fid, now);
  const c = clean(fields);
  if (c.error) return c;
  if (nameTaken(sql, c.name)) return { error: "There's already a team with that name" };
  if (sql.exec("SELECT COUNT(*) AS c FROM teams WHERE owner = ?", fid).one().c >= MAX_OWNED) {
    return { error: `You can start up to ${MAX_OWNED} teams` };
  }
  if (sql.exec("SELECT COUNT(*) AS c FROM team_members WHERE fid = ?", fid).one().c >= MAX_TEAMS) {
    return { error: `You can be in up to ${MAX_TEAMS} teams` };
  }
  const code = newCode(sql);
  sql.exec(`INSERT INTO teams (name, tag, color, about, code, owner, public, created) VALUES (?, ?, ?, ?, ?, ?, ?, ?)`,
    c.name, c.tag, c.color ?? null, c.about ?? "", code, fid, c.public ?? 1, now);
  const id = sql.exec("SELECT id FROM teams WHERE code = ?", code).one().id;
  sql.exec("INSERT INTO team_members (team, fid, role, joined) VALUES (?, ?, 'owner', ?)", id, fid, now);
  return { ok: true, id, code };
}

export function join(sql, fid, code, now = Date.now()) {
  ensureUser(sql, fid, now);
  const t = sql.exec("SELECT id, name FROM teams WHERE code = ?", cleanCode(code)).toArray()[0];
  if (!t) return { error: "No team has that invite code" };
  if (membership(sql, t.id, fid)) return { ok: true, id: t.id, already: true };
  if (sql.exec("SELECT COUNT(*) AS c FROM team_members WHERE fid = ?", fid).one().c >= MAX_TEAMS) {
    return { error: `You can be in up to ${MAX_TEAMS} teams` };
  }
  if (sql.exec("SELECT COUNT(*) AS c FROM team_members WHERE team = ?", t.id).one().c >= MAX_MEMBERS) {
    return { error: "This team is full" };
  }
  sql.exec("INSERT INTO team_members (team, fid, role, joined) VALUES (?, ?, 'member', ?)", t.id, fid, now);
  return { ok: true, id: t.id, name: t.name };
}

function dropTeam(sql, team) {
  sql.exec("DELETE FROM team_messages WHERE team = ?", team);
  sql.exec("DELETE FROM team_members WHERE team = ?", team);
  sql.exec("DELETE FROM teams WHERE id = ?", team);
}

/** Leave a team. An owner who leaves hands it to the longest-serving admin (or member); the last one out deletes it. */
export function leave(sql, fid, team) {
  team = Number(team);
  const m = membership(sql, team, fid);
  if (!m) return { error: "You're not in this team" };
  sql.exec("DELETE FROM team_members WHERE team = ? AND fid = ?", team, fid);
  if (m.role === "owner") {
    const next = sql.exec(`SELECT fid FROM team_members WHERE team = ? ORDER BY CASE role WHEN 'admin' THEN 0 ELSE 1 END, joined
      LIMIT 1`, team).toArray()[0];
    if (!next) { dropTeam(sql, team); return { ok: true, deleted: true }; }
    sql.exec("UPDATE team_members SET role = 'owner' WHERE team = ? AND fid = ?", team, next.fid);
    sql.exec("UPDATE teams SET owner = ? WHERE id = ?", next.fid, team);
  }
  return { ok: true };
}

const canManage = (m) => m && (m.role === "owner" || m.role === "admin");

/** Rename, recolour, describe, list or unlist a team, or give it a new invite code (owner and admins). */
export function update(sql, fid, team, fields) {
  team = Number(team);
  const m = membership(sql, team, fid);
  if (!canManage(m)) return { error: "Only the team's owner and admins can change it" };
  const c = clean(fields, { partial: true });
  if (c.error) return c;
  if (c.name && nameTaken(sql, c.name, team)) return { error: "There's already a team with that name" };
  for (const [k, v] of Object.entries(c)) sql.exec(`UPDATE teams SET ${k} = ? WHERE id = ?`, v, team);
  if (fields.new_code) sql.exec("UPDATE teams SET code = ? WHERE id = ?", newCode(sql), team);
  return { ok: true };
}

/** Remove a member (owner and admins; admins can't remove the owner or other admins). */
export function kick(sql, fid, team, who) {
  team = Number(team); who = FID(who);
  const m = membership(sql, team, fid), w = who && membership(sql, team, who);
  if (!canManage(m)) return { error: "Only the team's owner and admins can remove members" };
  if (!w) return { error: "That pilot isn't in this team" };
  if (who === fid) return { error: "Use Leave team instead" };
  if (w.role === "owner" || (w.role === "admin" && m.role !== "owner")) return { error: "You can't remove this member" };
  sql.exec("DELETE FROM team_members WHERE team = ? AND fid = ?", team, who);
  return { ok: true };
}

/** Make a member an admin or a member again, or hand the team over ("owner"): owner only. */
export function role(sql, fid, team, who, newRole) {
  team = Number(team); who = FID(who);
  const m = membership(sql, team, fid), w = who && membership(sql, team, who);
  if (!m || m.role !== "owner") return { error: "Only the team's owner can change roles" };
  if (!w || who === fid) return { error: "That pilot isn't in this team" };
  if (!ROLES.includes(newRole)) return { error: "bad role" };
  if (newRole === "owner") {
    sql.exec("UPDATE team_members SET role = 'admin' WHERE team = ? AND fid = ?", team, fid);
    sql.exec("UPDATE teams SET owner = ? WHERE id = ?", who, team);
  }
  sql.exec("UPDATE team_members SET role = ? WHERE team = ? AND fid = ?", newRole, team, who);
  return { ok: true };
}

export function remove(sql, fid, team) {
  team = Number(team);
  const m = membership(sql, team, fid);
  if (!m || m.role !== "owner") return { error: "Only the team's owner can delete it" };
  dropTeam(sql, team);
  return { ok: true };
}

/**
 * Everything a member sees: the team, its invite code, members with their totals for the period and whether they're
 * flying (live: the live map's pilots), the team's totals and its latest flights.
 */
export function detail(sql, fid, team, { period = "month", live = [] } = {}, now = Date.now()) {
  team = Number(team);
  const m = membership(sql, team, fid);
  if (!m) return { error: "You're not in this team" };
  const t = sql.exec("SELECT * FROM teams WHERE id = ?", team).one();
  period = PERIODS.includes(period) ? period : "month";
  const since = periodStart(period, now);
  const flying = new Map();
  for (const p of live || []) if (p && p.fid && !flying.has(p.fid)) flying.set(p.fid, p);
  const members = sql.exec(`SELECT m.fid, m.role, m.joined, u.name, u.color,
      COUNT(f.uid) AS flights, COALESCE(SUM(f.block_min), 0) AS minutes, COALESCE(SUM(f.distance_nm), 0) AS distance,
      AVG(f.score) AS score, MIN(ABS(f.fpm)) AS smooth, (SELECT MAX(ended) FROM flights g WHERE g.fid = m.fid) AS last
    FROM team_members m LEFT JOIN users u ON u.fid = m.fid LEFT JOIN flights f ON f.fid = m.fid AND f.ended >= ?
    WHERE m.team = ? GROUP BY m.fid ORDER BY minutes DESC, m.joined`, since, team).toArray().map((r) => {
    const p = flying.get(r.fid);
    return { fid: r.fid, name: cleanName(r.name) || "", color: r.color || null, role: r.role, joined: r.joined,
      flights: r.flights, minutes: Math.round(r.minutes), distance_nm: Math.round(r.distance),
      score: r.score === null ? null : Math.round(r.score), smooth_fpm: r.smooth, last: r.last || null,
      live: p ? { callsign: p.callsign || "", type: p.type || "", dep: p.dep || "", arr: p.arr || "", alt: p.alt ?? null,
        gs: p.gs ?? null, on_ground: !!p.on_ground } : null };
  });
  const tot = members.reduce((a, x) => ({ flights: a.flights + x.flights, minutes: a.minutes + x.minutes,
    distance_nm: a.distance_nm + x.distance_nm }), { flights: 0, minutes: 0, distance_nm: 0 });
  const sc = sql.exec(`SELECT AVG(f.score) AS score, MIN(ABS(f.fpm)) AS smooth, COUNT(DISTINCT f.arr) AS airports
    FROM flights f JOIN team_members m ON m.fid = f.fid AND m.team = ? WHERE f.ended >= ?`, team, since).one();
  const recent = sql.exec(`SELECT f.fid, u.name, f.ended, f.dep, f.arr, f.type, f.block_min, f.distance_nm, f.fpm, f.score
    FROM flights f JOIN team_members m ON m.fid = f.fid AND m.team = ? LEFT JOIN users u ON u.fid = f.fid
    ORDER BY f.ended DESC LIMIT 30`, team).toArray().map((r) => ({ ...r, name: cleanName(r.name) || "" }));
  return {
    team: { id: t.id, name: t.name, tag: t.tag, color: t.color || null, about: t.about || "", public: !!t.public,
      created: t.created, code: t.code, owner: t.owner },
    role: m.role, period, members,
    totals: { ...tot, members: members.length, flying: members.filter((x) => x.live).length,
      score: sc.score === null ? null : Math.round(sc.score), smooth_fpm: sc.smooth, airports: sc.airports },
    recent,
  };
}

/** The public team leaderboard: listed teams by their members' block time (or flights, distance) in the period. */
export function board(sql, { period = "month", sort = "time", limit = 25, offset = 0 } = {}, now = Date.now()) {
  const since = periodStart(PERIODS.includes(period) ? period : "month", now);
  limit = Math.max(1, Math.min(100, Number(limit) || 25));
  offset = Math.max(0, Math.min(10000, Number(offset) || 0));
  const expr = { flights: "COUNT(f.uid)", distance: "COALESCE(SUM(f.distance_nm), 0)" }[sort] || "COALESCE(SUM(f.block_min), 0)";
  const rows = sql.exec(`SELECT t.id, t.name, t.tag, t.color, ${expr} AS value, COUNT(f.uid) AS flights,
      (SELECT COUNT(*) FROM team_members x WHERE x.team = t.id) AS members
    FROM teams t JOIN team_members m ON m.team = t.id LEFT JOIN flights f ON f.fid = m.fid AND f.ended >= ?
    WHERE t.public = 1 GROUP BY t.id HAVING COUNT(f.uid) > 0 ORDER BY value DESC, members DESC LIMIT ? OFFSET ?`,
  since, limit, offset).toArray();
  return { rows: rows.map((r, i) => ({ rank: offset + i + 1, team: r.id, name: r.name, tag: r.tag, color: r.color || null,
    value: Math.round(r.value * 10) / 10, flights: r.flights, members: r.members })) };
}

/** On account deletion: leave every team (handing over the ones owned). */
export function forget(sql, fid) {
  for (const r of sql.exec("SELECT team FROM team_members WHERE fid = ?", fid).toArray()) leave(sql, fid, r.team);
}

// ------------------------------------------------------------------ team chat
export const MAX_MESSAGE = 500;            // characters
export const KEEP_MESSAGES = 300;          // per team; older ones are dropped
const MIN_GAP_MS = 1500;                   // between two messages from the same pilot

/** Messages after `after` (an id), oldest first, the latest 100 at most. Members only. */
export function messages(sql, fid, team, after = 0) {
  team = Number(team);
  const m = membership(sql, team, fid);
  if (!m) return { error: "You're not in this team" };
  const rows = sql.exec(`SELECT c.id, c.fid, c.text, c.at, u.name, u.color FROM team_messages c LEFT JOIN users u ON u.fid = c.fid
    WHERE c.team = ? AND c.id > ? ORDER BY c.id DESC LIMIT 100`, team, Math.max(0, Number(after) || 0)).toArray().reverse();
  return { messages: rows.map((r) => ({ id: r.id, fid: r.fid, name: r.name || "", color: r.color || null, text: r.text, at: r.at,
    mine: r.fid === fid })), role: m.role };
}

/** Post a message to the team's chat. */
export function post(sql, fid, team, text, now = Date.now()) {
  team = Number(team);
  if (!membership(sql, team, fid)) return { error: "You're not in this team" };
  text = String(text ?? "").replace(/[\u0000-\u0008\u000b-\u001f\u007f]/g, "").replace(/\n{3,}/g, "\n\n").trim();
  if (!text) return { error: "Write a message first" };
  if (text.length > MAX_MESSAGE) return { error: `A message can be ${MAX_MESSAGE} characters at most` };
  const last = sql.exec("SELECT MAX(at) AS at FROM team_messages WHERE fid = ?", fid).one().at;
  if (last && now - last < MIN_GAP_MS) return { error: "Slow down a little" };
  sql.exec("INSERT INTO team_messages (team, fid, text, at) VALUES (?, ?, ?, ?)", team, fid, text, now);
  const id = sql.exec("SELECT last_insert_rowid() AS id").one().id;
  sql.exec(`DELETE FROM team_messages WHERE team = ? AND id NOT IN
    (SELECT id FROM team_messages WHERE team = ? ORDER BY id DESC LIMIT ?)`, team, team, KEEP_MESSAGES);
  return { ok: true, id };
}

/** Delete a message: your own, or anyone's if you're the owner or an admin. */
export function unpost(sql, fid, team, id) {
  team = Number(team);
  const m = membership(sql, team, fid);
  if (!m) return { error: "You're not in this team" };
  const msg = sql.exec("SELECT fid FROM team_messages WHERE id = ? AND team = ?", Number(id), team).toArray()[0];
  if (!msg) return { error: "That message is gone" };
  if (msg.fid !== fid && m.role === "member") return { error: "Only the owner and admins can delete other pilots' messages" };
  sql.exec("DELETE FROM team_messages WHERE id = ?", Number(id));
  return { ok: true };
}
