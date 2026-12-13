// Your profile as your friends see it: your bio, a few figures (daily streak, badge levels), and pictures: your
// profile picture, your background and up to three top screenshots. Only friends who've added you back can see it,
// and only while you share it. Pure SQL helpers over the Durable Object's SQLite handle (like friends.js).
//
// Pictures are uploaded one at a time (a request is at most 1 MB), already made smaller by the app. Each has a
// version: the app sends the versions it wants kept, gets back which it still has to upload, and uploads only those.
import { isMutual } from "./friends.js";

export const SLOTS = ["avatar", "background", "shot1", "shot2", "shot3"];
const MAX_IMAGE = 700 * 1024;          // base64 characters (~520 KB of picture)
const MAX_BIO = 300, MAX_CAPTION = 200, MAX_META = 4096;
const VER = /^[a-z0-9]{1,24}$/;
const FID = (v) => { const n = Number(v); return Number.isInteger(n) && n >= 10000000 && n <= 99999999 ? n : null; };

export function migrate(sql) {
  sql.exec(`CREATE TABLE IF NOT EXISTS friend_profiles (fid INTEGER PRIMARY KEY, bio TEXT, meta TEXT, updated INTEGER)`);
  sql.exec(`CREATE TABLE IF NOT EXISTS friend_images (fid INTEGER, slot TEXT, ver TEXT, caption TEXT, data TEXT,
    PRIMARY KEY (fid, slot))`);
}

/** What a picture's base64 starts with: JPEG, PNG or WebP only. */
function isPicture(b64) {
  return /^\/9j\//.test(b64) || /^iVBORw0KGgo/.test(b64) || /^UklGR[A-Za-z0-9+/]{6}XRUJQ/.test(b64);
}

/**
 * Your profile: bio, meta (small JSON) and the pictures you want shown, as [{slot, ver, caption}]. Pictures not
 * listed are removed. Returns the slots whose picture still has to be uploaded. clear: remove everything.
 */
export function put(sql, fid, { bio, meta, images, clear } = {}, now = Date.now()) {
  if (clear) { forget(sql, fid); return { ok: true, cleared: true, missing: [] }; }
  let m = "{}";
  try { m = JSON.stringify(meta && typeof meta === "object" ? meta : {}); } catch { /* keep {} */ }
  if (m.length > MAX_META) return { error: "too large" };
  sql.exec(`INSERT INTO friend_profiles (fid, bio, meta, updated) VALUES (?, ?, ?, ?)
    ON CONFLICT(fid) DO UPDATE SET bio = excluded.bio, meta = excluded.meta, updated = excluded.updated`,
  fid, String(bio || "").slice(0, MAX_BIO), m, now);
  const want = new Map();
  for (const i of Array.isArray(images) ? images : []) {
    if (i && SLOTS.includes(i.slot) && VER.test(String(i.ver || ""))) want.set(i.slot, i);
  }
  const have = new Map(sql.exec("SELECT slot, ver FROM friend_images WHERE fid = ?", fid).toArray().map((r) => [r.slot, r.ver]));
  for (const slot of have.keys()) if (!want.has(slot)) sql.exec("DELETE FROM friend_images WHERE fid = ? AND slot = ?", fid, slot);
  const missing = [];
  for (const [slot, i] of want) {
    if (have.get(slot) === i.ver) sql.exec("UPDATE friend_images SET caption = ? WHERE fid = ? AND slot = ?",
      String(i.caption || "").slice(0, MAX_CAPTION), fid, slot);
    else missing.push(slot);
  }
  return { ok: true, missing };
}

/** One picture: {slot, ver, caption, data (base64)}. */
export function putImage(sql, fid, { slot, ver, caption, data } = {}) {
  if (!SLOTS.includes(slot) || !VER.test(String(ver || ""))) return { error: "bad picture" };
  const b64 = String(data || "").replace(/^data:image\/[a-z]+;base64,/, "");
  if (!b64 || b64.length > MAX_IMAGE) return { error: "That picture is too big" };
  if (!/^[A-Za-z0-9+/]+=*$/.test(b64) || !isPicture(b64)) return { error: "bad picture" };
  if (!sql.exec("SELECT 1 FROM friend_profiles WHERE fid = ?", fid).toArray().length) return { error: "no profile" };
  sql.exec(`INSERT INTO friend_images (fid, slot, ver, caption, data) VALUES (?, ?, ?, ?, ?)
    ON CONFLICT(fid, slot) DO UPDATE SET ver = excluded.ver, caption = excluded.caption, data = excluded.data`,
  fid, slot, String(ver), String(caption || "").slice(0, MAX_CAPTION), b64);
  return { ok: true };
}

function canSee(sql, me, friend) {
  if (me === friend) return null;
  if (!isMutual(sql, me, friend)) return { error: "You can only see the profiles of friends who have added you back" };
  return null;
}

/** A friend's profile, without the pictures themselves (their versions, to fetch the ones you don't have). */
export function get(sql, me, friend) {
  friend = FID(friend);
  if (!friend) return { error: "bad fid" };
  const no = canSee(sql, me, friend);
  if (no) return no;
  const p = sql.exec("SELECT bio, meta, updated FROM friend_profiles WHERE fid = ?", friend).toArray()[0];
  if (!p) return { fid: friend, shared: false, images: [] };
  let meta = {};
  try { meta = JSON.parse(p.meta || "{}"); } catch { /* none */ }
  const images = sql.exec("SELECT slot, ver, caption FROM friend_images WHERE fid = ?", friend).toArray()
    .sort((a, b) => SLOTS.indexOf(a.slot) - SLOTS.indexOf(b.slot));
  return { fid: friend, shared: true, bio: p.bio || "", meta, updated: p.updated, images };
}

export function image(sql, me, friend, slot) {
  friend = FID(friend);
  if (!friend || !SLOTS.includes(slot)) return { error: "not found" };
  const no = canSee(sql, me, friend);
  if (no) return no;
  const r = sql.exec("SELECT ver, data FROM friend_images WHERE fid = ? AND slot = ?", friend, slot).toArray()[0];
  return r ? { ver: r.ver, data: r.data } : { error: "not found" };
}

export function forget(sql, fid) {
  sql.exec("DELETE FROM friend_profiles WHERE fid = ?", fid);
  sql.exec("DELETE FROM friend_images WHERE fid = ?", fid);
}
