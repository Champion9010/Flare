// Screenshots on the map: a pilot posts a screenshot from their flight, tagged with where their aircraft was. It shows
// as a camera on everyone's live map until that flight is over (the pilot's app says so when it logs the flight; at
// most MAP_HOURS if it never does), and anyone can like it with a heart. The pilot's own app asks for its
// screenshots' like counts, so the most liked ones can lead its profile. Pure SQL helpers over the Durable Object's
// SQLite handle (like friends.js).
//
// Each screenshot comes in one request (at most 1 MB): a small preview for the map and a larger picture for the
// viewer, both already made smaller by the app. Pictures are dropped after KEEP_DAYS; the row and its likes stay.

export const MAP_HOURS = 24;            // shown on the map at most this long (a flight that never ended: app closed, crash)
export const KEEP_DAYS = 30;            // pictures kept this long
export const PER_DAY = 30;              // screenshots a pilot can post in a day
const MAX_DATA = 700 * 1024, MAX_THUMB = 90 * 1024;   // base64 characters
const MAX_CAPTION = 200, LIST_MAX = 500;
const ID = /^[0-9a-f]{12}$/;
const HOUR = 3600000, DAY = 24 * HOUR;

export function migrate(sql) {
  sql.exec(`CREATE TABLE IF NOT EXISTS map_shots (id TEXT PRIMARY KEY, fid INTEGER, created INTEGER, lat REAL, lon REAL,
    alt INTEGER, caption TEXT, meta TEXT, likes INTEGER DEFAULT 0, thumb TEXT, data TEXT)`);
  sql.exec(`CREATE INDEX IF NOT EXISTS map_shots_created ON map_shots (created)`);
  sql.exec(`CREATE INDEX IF NOT EXISTS map_shots_fid ON map_shots (fid)`);
  // when the flight it was taken on ended (off the map from then on, still on the pilot's profile)
  if (!sql.exec("PRAGMA table_info(map_shots)").toArray().some((c) => c.name === "ended")) {
    sql.exec("ALTER TABLE map_shots ADD COLUMN ended INTEGER");
  }
  sql.exec(`CREATE TABLE IF NOT EXISTS map_shot_likes (id TEXT, fid INTEGER, at INTEGER, PRIMARY KEY (id, fid))`);
}

/** What a picture's base64 starts with: JPEG, PNG or WebP only. */
function isPicture(b64) {
  return /^\/9j\//.test(b64) || /^iVBORw0KGgo/.test(b64) || /^UklGR[A-Za-z0-9+/]{6}XRUJQ/.test(b64);
}
function picture(v, max) {
  const b64 = String(v || "").replace(/^data:image\/[a-z]+;base64,/, "");
  if (!b64) return [null, "No picture"];
  if (b64.length > max) return [null, "That picture is too big"];
  if (!/^[A-Za-z0-9+/]+=*$/.test(b64) || !isPicture(b64)) return [null, "Use a JPG, PNG or WebP picture"];
  return [b64, null];
}
const short = (v, n) => String(v ?? "").replace(/[\u0000-\u001f]/g, "").trim().slice(0, n);
const num = (v) => (typeof v === "number" && Number.isFinite(v) ? v : Number.NaN);

function newId() {
  const b = new Uint8Array(6);
  crypto.getRandomValues(b);
  return [...b].map((x) => x.toString(16).padStart(2, "0")).join("");
}

/**
 * Post a screenshot: {lat, lon, alt, caption, meta: {callsign, type, dep, arr, on_ground}, thumb, data}.
 * Returns {ok, id, shot}.
 */
export function post(sql, fid, b = {}, now = Date.now()) {
  const lat = num(b.lat), lon = num(b.lon);
  if (!(lat >= -90 && lat <= 90 && lon >= -180 && lon <= 180)) return { error: "No position for this screenshot" };
  const [thumb, e1] = picture(b.thumb, MAX_THUMB);
  if (e1) return { error: e1 };
  const [data, e2] = picture(b.data, MAX_DATA);
  if (e2) return { error: e2 };
  const today = sql.exec("SELECT COUNT(*) AS n FROM map_shots WHERE fid = ? AND created > ?", fid, now - DAY).toArray()[0];
  if (today && today.n >= PER_DAY) return { error: `You can post ${PER_DAY} screenshots a day` };
  const m = b.meta && typeof b.meta === "object" ? b.meta : {};
  const meta = { callsign: short(m.callsign, 12).toUpperCase(), type: short(m.type, 8).toUpperCase(),
    dep: short(m.dep, 4).toUpperCase(), arr: short(m.arr, 4).toUpperCase(), on_ground: !!m.on_ground };
  const alt = Number.isFinite(num(b.alt)) ? Math.max(-2000, Math.min(99999, Math.round(b.alt))) : null;
  const id = newId();
  sql.exec(`INSERT INTO map_shots (id, fid, created, lat, lon, alt, caption, meta, likes, thumb, data)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?)`, id, fid, now, Math.round(lat * 1e5) / 1e5, Math.round(lon * 1e5) / 1e5,
  alt, short(b.caption, MAX_CAPTION), JSON.stringify(meta), thumb, data);
  return { ok: true, id, shot: row(sql, fid, { id, fid, created: now, lat, lon, alt, caption: short(b.caption, MAX_CAPTION),
    meta: JSON.stringify(meta), likes: 0 }) };
}

function row(sql, me, r) {
  let meta = {};
  try { meta = JSON.parse(r.meta || "{}"); } catch { /* none */ }
  return { id: r.id, fid: r.fid, name: r.name || "", created: r.created, lat: r.lat, lon: r.lon, alt: r.alt,
    caption: r.caption || "", likes: r.likes || 0, liked: !!r.liked, mine: r.fid === me, ...meta };
}

/** The screenshots on the map: those from flights still going (posted in the last MAP_HOURS), newest first, with whether you liked each one. */
export function list(sql, me, now = Date.now()) {
  prune(sql, now);
  return { shots: sql.exec(`SELECT s.id, s.fid, s.created, s.lat, s.lon, s.alt, s.caption, s.meta, s.likes,
      CASE WHEN u.hidden = 1 THEN '' ELSE u.name END AS name,
      EXISTS (SELECT 1 FROM map_shot_likes l WHERE l.id = s.id AND l.fid = ?) AS liked
    FROM map_shots s LEFT JOIN users u ON u.fid = s.fid
    WHERE s.created > ? AND s.ended IS NULL AND s.data IS NOT NULL ORDER BY s.created DESC LIMIT ?`, me, now - MAP_HOURS * HOUR, LIST_MAX)
    .toArray().map((r) => row(sql, me, r)) };
}

/** One screenshot's picture: size "thumb" (the map's preview) or "full" (the viewer). */
export function image(sql, id, size) {
  if (!ID.test(String(id || ""))) return { error: "not found" };
  const r = sql.exec(`SELECT ${size === "thumb" ? "thumb" : "data"} AS data FROM map_shots WHERE id = ?`, id).toArray()[0];
  return r && r.data ? { data: r.data } : { error: "not found" };
}

/** Like (or unlike) someone's screenshot. You can't like your own. */
export function like(sql, me, id, on = true, now = Date.now()) {
  if (!ID.test(String(id || ""))) return { error: "not found" };
  const s = sql.exec("SELECT fid FROM map_shots WHERE id = ?", id).toArray()[0];
  if (!s) return { error: "not found" };
  if (s.fid === me) return { error: "You can't like your own screenshot" };
  const had = sql.exec("SELECT 1 FROM map_shot_likes WHERE id = ? AND fid = ?", id, me).toArray().length > 0;
  if (on && !had) sql.exec("INSERT INTO map_shot_likes (id, fid, at) VALUES (?, ?, ?)", id, me, now);
  if (!on && had) sql.exec("DELETE FROM map_shot_likes WHERE id = ? AND fid = ?", id, me);
  if (on !== had) sql.exec("UPDATE map_shots SET likes = (SELECT COUNT(*) FROM map_shot_likes WHERE id = ?) WHERE id = ?", id, id);
  const n = sql.exec("SELECT likes FROM map_shots WHERE id = ?", id).toArray()[0];
  return { ok: true, id, likes: n ? n.likes : 0, liked: !!on };
}

/** Your own screenshots' likes, all of them (the profile shows the most liked). */
export function mine(sql, me) {
  return { shots: sql.exec("SELECT id, created, likes FROM map_shots WHERE fid = ? ORDER BY created DESC LIMIT 1000", me).toArray()
    .map((r) => ({ id: r.id, created: r.created, likes: r.likes || 0 })) };
}

/** Your flight is over: its screenshots come off the map. They stay on your profile, with their likes. */
export function end(sql, me, now = Date.now()) {
  const n = sql.exec("SELECT COUNT(*) AS n FROM map_shots WHERE fid = ? AND ended IS NULL", me).toArray()[0];
  sql.exec("UPDATE map_shots SET ended = ? WHERE fid = ? AND ended IS NULL", now, me);
  return { ok: true, ended: n ? n.n : 0 };
}

/** Take one of your screenshots off the map (it stays in your gallery). */
export function remove(sql, me, id) {
  if (!ID.test(String(id || ""))) return { error: "not found" };
  const s = sql.exec("SELECT fid FROM map_shots WHERE id = ?", id).toArray()[0];
  if (!s || s.fid !== me) return { error: "not found" };
  sql.exec("DELETE FROM map_shots WHERE id = ?", id);
  sql.exec("DELETE FROM map_shot_likes WHERE id = ?", id);
  return { ok: true };
}

let lastPrune = 0;
/** Pictures older than KEEP_DAYS go (at most once an hour); the rows stay, so likes still count on profiles. */
export function prune(sql, now = Date.now(), force = false) {
  if (!force && now - lastPrune < 3600000) return;
  lastPrune = now;
  sql.exec("UPDATE map_shots SET thumb = NULL, data = NULL WHERE created < ? AND data IS NOT NULL", now - KEEP_DAYS * DAY);
}

export function forget(sql, fid) {
  const liked = sql.exec("SELECT id FROM map_shot_likes WHERE fid = ?", fid).toArray().map((r) => r.id);
  sql.exec("DELETE FROM map_shot_likes WHERE fid = ? OR id IN (SELECT id FROM map_shots WHERE fid = ?)", fid, fid);
  sql.exec("DELETE FROM map_shots WHERE fid = ?", fid);
  for (const id of liked) sql.exec("UPDATE map_shots SET likes = (SELECT COUNT(*) FROM map_shot_likes WHERE id = ?) WHERE id = ?", id, id);
}
