// Flare Premium: Lemon Squeezy subscriptions and licence keys, portable accounts, and the
// premium-only data (profile style, cloud logbook, flight parties). Pure functions over the
// Durable Object's SQLite handle; network calls are passed in so tests can fake them.
import { flareId, publicId } from "./presence.js";

export const GRACE_MS = 3 * 86400000;          // keep premium for 3 days past a renewal date / licence check
const LICENCE_RECHECK_MS = 12 * 3600000;
const HEX = /^#[0-9a-f]{6}$/i;
const ICAO = /^[A-Z0-9]{3,4}$/;
const PARTY_CODE = /^[A-HJ-NP-Z2-9]{6}$/;
const MAX_CLOUD_FLIGHTS = 5000;
const MAX_CLOUD_BYTES = 256 * 1024;
const MAX_PARTY = 50;

function hasColumn(sql, table, col) {
  return sql.exec(`PRAGMA table_info(${table})`).toArray().some((c) => c.name === col);
}

export function migrate(sql) {
  for (const [col, def] of [["paid_until", "INTEGER DEFAULT 0"], ["color", "TEXT"], ["bio", "TEXT"], ["home", "TEXT"],
                            ["public", "INTEGER DEFAULT 0"], ["party", "TEXT"], ["claim", "TEXT"]]) {
    if (!hasColumn(sql, "users", col)) sql.exec(`ALTER TABLE users ADD COLUMN ${col} ${def}`);
  }
  sql.exec(`CREATE UNIQUE INDEX IF NOT EXISTS users_claim ON users (claim)`);
  sql.exec(`CREATE TABLE IF NOT EXISTS aliases (id TEXT PRIMARY KEY, fid INTEGER)`);
  for (const [col, def] of [["lkey", "TEXT"], ["created", "INTEGER DEFAULT 0"]]) {
    if (!hasColumn(sql, "aliases", col)) sql.exec(`ALTER TABLE aliases ADD COLUMN ${col} ${def}`);
  }
  sql.exec(`CREATE TABLE IF NOT EXISTS subscriptions (sub_id TEXT PRIMARY KEY, fid INTEGER, status TEXT, until INTEGER,
    renews_at INTEGER, ends_at INTEGER, portal TEXT, portal_at INTEGER, variant TEXT, updated INTEGER)`);
  sql.exec(`CREATE TABLE IF NOT EXISTS licences (lkey TEXT PRIMARY KEY, fid INTEGER, until INTEGER DEFAULT 0, checked INTEGER DEFAULT 0)`);
  sql.exec(`CREATE TABLE IF NOT EXISTS cloud_flights (fid INTEGER, uid TEXT, ended INTEGER, data TEXT, PRIMARY KEY (fid, uid))`);
  sql.exec(`CREATE TABLE IF NOT EXISTS parties (code TEXT PRIMARY KEY, owner INTEGER, name TEXT, created INTEGER)`);
  sql.exec(`CREATE TABLE IF NOT EXISTS saves (fid INTEGER, sid TEXT, created INTEGER, meta TEXT, data TEXT, PRIMARY KEY (fid, sid))`);
}

// ------------------------------------------------------------------ identity
/** The account a key belongs to: its own Flare ID, unless a licence moved it onto an existing account. */
export async function resolve(sql, key) {
  const id = await publicId(key);
  const a = sql.exec("SELECT fid FROM aliases WHERE id = ?", id).toArray()[0];
  return { id, fid: a ? a.fid : await flareId(key) };
}

export function user(sql, fid) {
  return sql.exec("SELECT * FROM users WHERE fid = ?", fid).toArray()[0] || null;
}

export function ensureUser(sql, fid, now = Date.now()) {
  if (!user(sql, fid)) sql.exec("INSERT INTO users (fid, name, hidden, created, seen) VALUES (?, '', 0, ?, ?)", fid, now, now);
  return user(sql, fid);
}

/**
 * Secret per-pilot token put in checkout links. Payments are matched to pilots by this token, never by
 * Flare ID: Flare IDs are public, so trusting them would let someone attach a purchase (and then a
 * licence key) to another pilot's account.
 */
export function claimFor(sql, fid, now = Date.now()) {
  const u = ensureUser(sql, fid, now);
  if (u.claim) return u.claim;
  const b = crypto.getRandomValues(new Uint8Array(18));
  const claim = [...b].map((x) => x.toString(16).padStart(2, "0")).join("");
  sql.exec("UPDATE users SET claim = ? WHERE fid = ?", claim, fid);
  return claim;
}

function fidForClaim(sql, claim) {
  if (!/^[0-9a-f]{36}$/.test(String(claim || ""))) return null;
  const u = sql.exec("SELECT fid FROM users WHERE claim = ?", String(claim)).toArray()[0];
  return u ? u.fid : null;
}

/** Payments and licences only count for your own live product (and test mode only while testing). */
export function productOk(attrOrMeta, env, testMode = false) {
  if (!env.LS_STORE_ID || !env.LS_PRODUCT_ID) return false;                  // not configured: nothing counts
  if (String(attrOrMeta.store_id) !== String(env.LS_STORE_ID)) return false;
  if (String(attrOrMeta.product_id) !== String(env.LS_PRODUCT_ID)) return false;
  if (testMode && env.LS_TEST_MODE !== "1") return false;
  return true;
}

export function isPremium(u, now = Date.now()) {
  if (!u) return false;
  const manual = u.premium && (!u.premium_until || u.premium_until > now);
  return !!(manual || (u.paid_until && u.paid_until > now));
}

/** Recompute paid_until from the account's subscriptions and licences. */
export function recompute(sql, fid, now = Date.now()) {
  const s = sql.exec("SELECT MAX(until) AS u FROM subscriptions WHERE fid = ?", fid).one();
  const l = sql.exec("SELECT MAX(until) AS u FROM licences WHERE fid = ?", fid).one();
  const until = Math.max(Number(s.u) || 0, Number(l.u) || 0);
  ensureUser(sql, fid, now);
  sql.exec("UPDATE users SET paid_until = ? WHERE fid = ?", until, fid);
  return until;
}

// ------------------------------------------------------------------ Lemon Squeezy webhooks
export async function verifySignature(secret, rawBody, signature) {
  if (!secret || !signature) return false;
  const k = await crypto.subtle.importKey("raw", new TextEncoder().encode(secret), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  const mac = new Uint8Array(await crypto.subtle.sign("HMAC", k, new TextEncoder().encode(rawBody)));
  const hex = [...mac].map((b) => b.toString(16).padStart(2, "0")).join("");
  if (hex.length !== signature.length) return false;
  let d = 0;
  for (let i = 0; i < hex.length; i++) d |= hex.charCodeAt(i) ^ signature.toLowerCase().charCodeAt(i);
  return d === 0;
}

const ms = (iso) => { const t = Date.parse(iso || ""); return Number.isFinite(t) ? t : null; };

/** Premium end time for a subscription's current state. */
export function subscriptionUntil(attr, now = Date.now()) {
  const renews = ms(attr.renews_at), ends = ms(attr.ends_at), trialEnds = ms(attr.trial_ends_at);
  switch (attr.status) {
    case "active": case "on_trial": case "past_due":
      return (renews || trialEnds || now + 35 * 86400000) + GRACE_MS;
    case "cancelled":                     // paid up until the end of the period
      return ends || renews || now;
    default:                              // paused, unpaid, expired
      return 0;
  }
}

/** Handle one verified webhook. Returns the account fid it touched, or null. */
export function applyWebhook(sql, payload, env = {}, now = Date.now()) {
  const meta = payload.meta || {}, data = payload.data || {}, attr = data.attributes || {};
  const event = meta.event_name || "";
  const test = !!(meta.test_mode || attr.test_mode);
  const claimed = fidForClaim(sql, (meta.custom_data || {}).claim);
  if (data.type === "subscriptions") {
    if (!productOk(attr, env, test)) return null;
    const prev = sql.exec("SELECT fid FROM subscriptions WHERE sub_id = ?", String(data.id)).toArray()[0];
    const fid = prev ? prev.fid : claimed;
    if (!fid) return null;
    const until = subscriptionUntil(attr, now);
    const portal = (attr.urls || {}).customer_portal || null;
    sql.exec(`INSERT INTO subscriptions (sub_id, fid, status, until, renews_at, ends_at, portal, portal_at, variant, updated)
      VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT(sub_id) DO UPDATE SET status = excluded.status, until = excluded.until,
      renews_at = excluded.renews_at, ends_at = excluded.ends_at, portal = COALESCE(excluded.portal, portal),
      portal_at = CASE WHEN excluded.portal IS NULL THEN portal_at ELSE excluded.portal_at END, variant = excluded.variant,
      updated = excluded.updated`, String(data.id), fid, String(attr.status || ""), until, ms(attr.renews_at), ms(attr.ends_at),
      portal, portal ? now : null, String(attr.variant_name || attr.variant_id || ""), now);
    recompute(sql, fid, now);
    return fid;
  }
  if (data.type === "license-keys" && attr.key && claimed && productOk(attr, env, test)) {
    // the buyer's account owns this key, so activating it on their next PC moves that account over
    sql.exec(`INSERT INTO licences (lkey, fid, until, checked) VALUES (?, ?, 0, 0) ON CONFLICT(lkey) DO NOTHING`, attr.key, claimed);
    return claimed;
  }
  if (event === "order_refunded" && claimed) {
    const items = (attr.first_order_item || {});
    if (items.product_id !== undefined && String(items.product_id) !== String(env.LS_PRODUCT_ID)) return null;
    sql.exec("UPDATE subscriptions SET until = 0, status = 'refunded', updated = ? WHERE fid = ?", now, claimed);
    sql.exec("UPDATE licences SET until = 0, checked = 0 WHERE fid = ?", claimed);
    removeAliases(sql, { fid: claimed });
    recompute(sql, claimed, now);
    return claimed;
  }
  return null;
}

// ------------------------------------------------------------------ licence keys (Lemon Squeezy License API)
export async function lsLicence(action, form) {
  const r = await fetch(`https://api.lemonsqueezy.com/v1/licenses/${action}`, {
    method: "POST", headers: { Accept: "application/json", "Content-Type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams(form).toString() });
  return r.json();
}

function licenceMatches(res, env) {
  return productOk(res.meta || {}, env, !!((res.license_key || {}).test_mode || (res.meta || {}).test_mode));
}

/** Remove PC links made with a licence key (or all links into an account). */
export function removeAliases(sql, { lkey, fid, id } = {}) {
  if (id) sql.exec("DELETE FROM aliases WHERE id = ?", id);
  if (lkey) sql.exec("DELETE FROM aliases WHERE lkey = ?", lkey);
  if (fid) sql.exec("DELETE FROM aliases WHERE fid = ?", fid);
}

function licenceUntil(lk, now) {
  if (!lk || lk.status === "disabled" || lk.status === "expired") return 0;
  const exp = ms(lk.expires_at);
  return exp ? Math.min(exp, now + GRACE_MS) : now + GRACE_MS;
}

/**
 * Activate a licence key on this PC. If the key already belongs to another account, this PC joins
 * that account (same Flare ID, stats and cloud logbook).
 */
export async function activateLicence(sql, key, licenceKey, env, ls = lsLicence, now = Date.now()) {
  licenceKey = String(licenceKey || "").trim();
  if (!env.LS_STORE_ID || !env.LS_PRODUCT_ID) return { error: "Flare Premium licences aren't available yet" };
  if (!/^[A-Za-z0-9-]{8,80}$/.test(licenceKey)) return { error: "That doesn't look like a licence key" };
  const me = await resolve(sql, key);
  const res = await ls("activate", { license_key: licenceKey, instance_name: `Flare ${me.fid}` });
  if (!res || !res.activated) return { error: (res && res.error) || "Lemon Squeezy didn't accept that licence key" };
  if (!licenceMatches(res, env)) return { error: "That licence key isn't for Flare Premium" };
  const until = licenceUntil(res.license_key, now);
  if (!until) return { error: "That licence key has expired" };
  const row = sql.exec("SELECT fid FROM licences WHERE lkey = ?", licenceKey).toArray()[0];
  const account = row ? row.fid : me.fid;
  if (account !== me.fid) {
    sql.exec(`INSERT INTO aliases (id, fid, lkey, created) VALUES (?, ?, ?, ?)
      ON CONFLICT(id) DO UPDATE SET fid = excluded.fid, lkey = excluded.lkey, created = excluded.created`, me.id, account, licenceKey, now);
    // never more linked PCs than the key allows: the oldest links drop off
    const limit = Math.max(1, Number((res.license_key || {}).activation_limit) || 2);
    const links = sql.exec("SELECT id FROM aliases WHERE lkey = ? ORDER BY created DESC", licenceKey).toArray();
    for (const old of links.slice(limit)) sql.exec("DELETE FROM aliases WHERE id = ?", old.id);
  }
  sql.exec(`INSERT INTO licences (lkey, fid, until, checked) VALUES (?, ?, ?, ?)
    ON CONFLICT(lkey) DO UPDATE SET until = excluded.until, checked = excluded.checked`, licenceKey, account, until, now);
  recompute(sql, account, now);
  return { ok: true, fid: account, moved: account !== me.fid, instance_id: (res.instance || {}).id || null };
}

export async function deactivateLicence(sql, key, licenceKey, instanceId, ls = lsLicence) {
  if (!licenceKey || !instanceId) return { error: "missing licence" };
  const res = await ls("deactivate", { license_key: String(licenceKey), instance_id: String(instanceId) });
  if (!res || !res.deactivated) return { error: (res && res.error) || "Couldn't deactivate" };
  // this PC goes back to its own Flare ID
  const me = await resolve(sql, key);
  sql.exec("DELETE FROM aliases WHERE id = ? AND lkey = ?", me.id, String(licenceKey));
  return { ok: true };
}

/** Re-check the account's licences with Lemon Squeezy at most every 12 hours. */
export async function recheckLicences(sql, fid, env, ls = lsLicence, now = Date.now()) {
  const due = sql.exec("SELECT lkey FROM licences WHERE fid = ? AND checked < ?", fid, now - LICENCE_RECHECK_MS).toArray();
  for (const { lkey } of due.slice(0, 3)) {
    let until = 0;
    try {
      const res = await ls("validate", { license_key: lkey });
      if (res && res.valid && licenceMatches(res, env)) until = licenceUntil(res.license_key, now);
    } catch { continue; }                  // Lemon Squeezy unreachable: keep what we had
    sql.exec("UPDATE licences SET until = ?, checked = ? WHERE lkey = ?", until, now, lkey);
    if (!until) removeAliases(sql, { lkey });            // disabled / refunded / expired key: unlink its PCs
  }
  if (due.length) recompute(sql, fid, now);
}

// ------------------------------------------------------------------ status for the app
export function checkoutLinks(env, claim) {
  const link = (url) => {
    if (!url || !env.LS_STORE_ID || !env.LS_PRODUCT_ID) return null;
    try { const u = new URL(url); u.searchParams.set("checkout[custom][claim]", String(claim)); return u.toString(); } catch { return null; }
  };
  const monthly = link(env.LS_CHECKOUT_MONTHLY), yearly = link(env.LS_CHECKOUT_YEARLY);
  let store = null;
  try { store = env.LS_CHECKOUT_MONTHLY ? new URL(env.LS_CHECKOUT_MONTHLY).origin : null; } catch { store = null; }
  return { available: !!(monthly || yearly),
    monthly: monthly && { url: monthly, price: env.LS_PRICE_MONTHLY || "£2.99 / month" },
    yearly: yearly && { url: yearly, price: env.LS_PRICE_YEARLY || "£24.99 / year" },
    billing: store ? store + "/billing" : null };
}

export function status(sql, fid, env, now = Date.now()) {
  const u = ensureUser(sql, fid, now);
  const sub = sql.exec("SELECT * FROM subscriptions WHERE fid = ? ORDER BY until DESC LIMIT 1", fid).toArray()[0];
  const lic = sql.exec("SELECT until FROM licences WHERE fid = ? ORDER BY until DESC LIMIT 1", fid).toArray()[0];
  const manual = u.premium && (!u.premium_until || u.premium_until > now);
  const source = manual ? "manual" : sub && sub.until > now ? "subscription" : lic && lic.until > now ? "licence" : null;
  const links = checkoutLinks(env, claimFor(sql, fid, now));
  const portal = sub && sub.portal && now - (sub.portal_at || 0) < 20 * 3600000 ? sub.portal : links.billing;
  return { fid, premium: isPremium(u, now), source,
    until: manual ? (u.premium_until || null) : (u.paid_until || null),
    plan: sub ? { status: sub.status, renews_at: sub.renews_at, ends_at: sub.ends_at, variant: sub.variant } : null,
    portal, checkout: links,
    profile: { name: u.name || "", color: u.color || null, bio: u.bio || "", home: u.home || "", public: !!u.public },
    party: partyInfo(sql, u.party) };
}

// ------------------------------------------------------------------ profile style (premium)
export function cleanStyle(p) {
  const out = {};
  if (p.color !== undefined) out.color = HEX.test(String(p.color)) ? String(p.color).toLowerCase() : null;
  if (p.bio !== undefined) out.bio = String(p.bio || "").replace(/[<>]/g, "").replace(/\s+/g, " ").trim().slice(0, 140);
  if (p.home !== undefined) { const h = String(p.home || "").toUpperCase().trim(); out.home = ICAO.test(h) ? h : ""; }
  if (p.public !== undefined) out.public = p.public ? 1 : 0;
  return out;
}

export function setStyle(sql, fid, p, now = Date.now()) {
  const u = ensureUser(sql, fid, now);
  if (!isPremium(u, now)) return { error: "premium required" };
  const s = cleanStyle(p);
  for (const [k, v] of Object.entries(s)) sql.exec(`UPDATE users SET ${k} = ? WHERE fid = ?`, v, fid);
  return { ok: true, ...s };
}

// ------------------------------------------------------------------ cloud logbook (premium)
export function cloudPut(sql, fid, flights, now = Date.now()) {
  if (!isPremium(user(sql, fid), now)) return { error: "premium required" };
  const count = sql.exec("SELECT COUNT(*) AS c FROM cloud_flights WHERE fid = ?", fid).one().c;
  let stored = 0;
  for (const f of (Array.isArray(flights) ? flights : []).slice(0, 25)) {
    const uid = String(f && f.uid || "").slice(0, 64), data = typeof f.data === "string" ? f.data : "";
    if (!uid || !data || data.length > MAX_CLOUD_BYTES) continue;
    try { JSON.parse(data); } catch { continue; }
    if (count + stored >= MAX_CLOUD_FLIGHTS) break;
    sql.exec(`INSERT INTO cloud_flights (fid, uid, ended, data) VALUES (?, ?, ?, ?)
      ON CONFLICT(fid, uid) DO UPDATE SET data = excluded.data, ended = excluded.ended`, fid, uid, Number(f.ended) || now, data);
    stored++;
  }
  return { ok: true, stored };
}

export function cloudList(sql, fid, offset = 0, limit = 50, now = Date.now()) {
  if (!isPremium(user(sql, fid), now)) return { error: "premium required" };
  limit = Math.max(1, Math.min(100, Number(limit) || 50));
  offset = Math.max(0, Number(offset) || 0);
  const total = sql.exec("SELECT COUNT(*) AS c FROM cloud_flights WHERE fid = ?", fid).one().c;
  const items = sql.exec("SELECT uid, ended, data FROM cloud_flights WHERE fid = ? ORDER BY ended LIMIT ? OFFSET ?", fid, limit, offset).toArray();
  return { total, items };
}

// ------------------------------------------------------------------ cloud flight saves (crash recovery)
const MAX_SAVES = 5, MAX_SAVE_BYTES = 950 * 1024, SID = /^\d{8}-\d{6}$/;

export function savePut(sql, fid, sid, meta, data, now = Date.now()) {
  if (!isPremium(user(sql, fid), now)) return { error: "premium required" };
  if (!SID.test(String(sid)) || typeof data !== "string" || !data || data.length > MAX_SAVE_BYTES || !/^[A-Za-z0-9+/=]+$/.test(data)) {
    return { error: "bad save" };
  }
  const m = JSON.stringify(meta && typeof meta === "object" ? meta : {}).slice(0, 4000);
  sql.exec(`INSERT INTO saves (fid, sid, created, meta, data) VALUES (?, ?, ?, ?, ?)
    ON CONFLICT(fid, sid) DO UPDATE SET meta = excluded.meta, data = excluded.data`, fid, sid, now, m, data);
  const old = sql.exec("SELECT sid FROM saves WHERE fid = ? ORDER BY sid DESC", fid).toArray().slice(MAX_SAVES);
  for (const o of old) sql.exec("DELETE FROM saves WHERE fid = ? AND sid = ?", fid, o.sid);
  return { ok: true };
}

export function saveList(sql, fid, now = Date.now()) {
  if (!isPremium(user(sql, fid), now)) return { error: "premium required", saves: [] };
  return { saves: sql.exec("SELECT sid, created, meta FROM saves WHERE fid = ? ORDER BY sid DESC", fid).toArray()
    .map((r) => { let meta = {}; try { meta = JSON.parse(r.meta); } catch { /* ignore */ } return { sid: r.sid, created: r.created, meta }; }) };
}

export function saveGet(sql, fid, sid, now = Date.now()) {
  if (!isPremium(user(sql, fid), now)) return { error: "premium required" };
  const r = sql.exec("SELECT meta, data FROM saves WHERE fid = ? AND sid = ?", fid, String(sid)).toArray()[0];
  if (!r) return { error: "That save isn't in the cloud any more" };
  let meta = {};
  try { meta = JSON.parse(r.meta); } catch { /* ignore */ }
  return { meta, data: r.data };
}

export function saveDelete(sql, fid, sid) {
  sql.exec("DELETE FROM saves WHERE fid = ? AND sid = ?", fid, String(sid));
  return { ok: true };
}

// ------------------------------------------------------------------ flight parties
function newCode() {
  const abc = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789";
  const b = crypto.getRandomValues(new Uint8Array(6));
  return [...b].map((x) => abc[x % abc.length]).join("");
}

export function partyInfo(sql, code) {
  if (!code) return null;
  const p = sql.exec("SELECT * FROM parties WHERE code = ?", code).toArray()[0];
  if (!p) return null;
  const members = sql.exec("SELECT fid, name FROM users WHERE party = ? ORDER BY fid", code).toArray().map((m) => ({ fid: m.fid, name: m.name || "" }));
  return { code: p.code, name: p.name, owner: p.owner, members };
}

export function party(sql, fid, action, opts = {}, now = Date.now()) {
  const u = ensureUser(sql, fid, now);
  if (action === "leave") {
    sql.exec("UPDATE users SET party = NULL WHERE fid = ?", fid);
    if (u.party && !sql.exec("SELECT 1 FROM users WHERE party = ?", u.party).toArray().length) sql.exec("DELETE FROM parties WHERE code = ?", u.party);
    return { ok: true, party: null };
  }
  if (action === "create") {
    if (!isPremium(u, now)) return { error: "premium required" };
    let code = newCode();
    while (sql.exec("SELECT 1 FROM parties WHERE code = ?", code).toArray().length) code = newCode();
    const name = String(opts.name || "").replace(/[<>]/g, "").trim().slice(0, 40) || "Flight party";
    sql.exec("INSERT INTO parties (code, owner, name, created) VALUES (?, ?, ?, ?)", code, fid, name, now);
    sql.exec("UPDATE users SET party = ? WHERE fid = ?", code, fid);
    return { ok: true, party: partyInfo(sql, code) };
  }
  if (action === "join") {
    const code = String(opts.code || "").toUpperCase().trim();
    if (!PARTY_CODE.test(code) || !sql.exec("SELECT 1 FROM parties WHERE code = ?", code).toArray().length) return { error: "No party with that code" };
    if (sql.exec("SELECT COUNT(*) AS c FROM users WHERE party = ?", code).one().c >= MAX_PARTY) return { error: "That party is full" };
    sql.exec("UPDATE users SET party = ? WHERE fid = ?", code, fid);
    return { ok: true, party: partyInfo(sql, code) };
  }
  return { error: "unknown action" };
}

/** fid -> party code for everyone in a party (for the live map). */
export function partyMap(sql) {
  return new Map(sql.exec("SELECT fid, party FROM users WHERE party IS NOT NULL").toArray().map((r) => [r.fid, r.party]));
}

/** fid -> {premium, color} for premium pilots (badge and name colour on the map). */
export function premiumStyles(sql, now = Date.now()) {
  return new Map(sql.exec("SELECT fid, premium, premium_until, paid_until, color FROM users WHERE premium = 1 OR paid_until > ?", now)
    .toArray().filter((u) => isPremium(u, now)).map((u) => [u.fid, { color: u.color || null }]));
}

// ------------------------------------------------------------------ account deletion
const BILLING = ["on_trial", "active", "past_due", "unpaid", "paused"];

/**
 * Delete everything stored for an account: profile, leaderboard flights, cloud logbook, saved flights, parties it
 * owns, licences and linked PCs. Refused while a subscription can still charge, since deleting can't cancel it.
 */
export function deleteAccount(sql, fid) {
  const billing = sql.exec(`SELECT 1 FROM subscriptions WHERE fid = ? AND status IN (${BILLING.map(() => "?").join(",")})`,
    fid, ...BILLING).toArray().length;
  if (billing) return { error: "Cancel your Premium subscription first (Premium ▸ Manage billing), then delete your account." };
  for (const code of sql.exec("SELECT code FROM parties WHERE owner = ?", fid).toArray().map((r) => r.code)) {
    sql.exec("UPDATE users SET party = NULL WHERE party = ?", code);
    sql.exec("DELETE FROM parties WHERE code = ?", code);
  }
  const u = user(sql, fid);
  if (u && u.party && !sql.exec("SELECT 1 FROM users WHERE party = ? AND fid != ?", u.party, fid).toArray().length) {
    sql.exec("DELETE FROM parties WHERE code = ?", u.party);
  }
  for (const t of ["flights", "cloud_flights", "saves", "licences", "subscriptions", "aliases", "users"]) {
    sql.exec(`DELETE FROM ${t} WHERE fid = ?`, fid);
  }
  return { ok: true, deleted: fid };
}
