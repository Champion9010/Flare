import { test } from "node:test";
import assert from "node:assert/strict";
import * as stats from "../src/stats.js";
import * as premium from "../src/premium.js";
import { flareId } from "../src/presence.js";

let DatabaseSync = null;
try { ({ DatabaseSync } = await import("node:sqlite")); } catch { /* older Node */ }
const skip = !DatabaseSync;

function db() {
  const d = new DatabaseSync(":memory:");
  const sql = { exec(q, ...b) {
    const st = d.prepare(q);
    const rows = /^\s*(SELECT|WITH|PRAGMA)/i.test(q) ? st.all(...b) : (st.run(...b), []);
    return { toArray: () => rows.map((r) => ({ ...r })), one: () => ({ ...rows[0] }) };
  } };
  stats.migrate(sql); premium.migrate(sql);
  return sql;
}
const A = "a".repeat(32), B = "b".repeat(32);
const ENV = { LS_STORE_ID: "1", LS_PRODUCT_ID: "9", LS_CHECKOUT_MONTHLY: "https://flaresim.lemonsqueezy.com/buy/m-uuid",
  LS_CHECKOUT_YEARLY: "https://flaresim.lemonsqueezy.com/buy/y-uuid", LS_WEBHOOK_SECRET: "whsec" };

async function sign(secret, body) {
  const k = await crypto.subtle.importKey("raw", new TextEncoder().encode(secret), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  return [...new Uint8Array(await crypto.subtle.sign("HMAC", k, new TextEncoder().encode(body)))].map((b) => b.toString(16).padStart(2, "0")).join("");
}

test("webhook signatures", async () => {
  const body = '{"a":1}';
  assert.equal(await premium.verifySignature("whsec", body, await sign("whsec", body)), true);
  assert.equal(await premium.verifySignature("whsec", body + " ", await sign("whsec", body)), false);
  assert.equal(await premium.verifySignature("", body, "x"), false);
});

test("subscription lifecycle drives premium", { skip }, async () => {
  const sql = db(), fid = await flareId(A), now = Date.UTC(2026, 10, 29);
  const claim = premium.claimFor(sql, fid, now);
  const sub = (status, extra = {}, meta = {}) => ({ meta: { event_name: "subscription_updated", custom_data: { claim }, ...meta },
    data: { type: "subscriptions", id: "77", attributes: { store_id: 1, product_id: 9, status, renews_at: "2026-12-29T00:00:00Z", ends_at: null,
      urls: { customer_portal: "https://flaresim.lemonsqueezy.com/billing?sig=x" }, ...extra } } });
  assert.equal(premium.applyWebhook(sql, sub("active"), ENV, now), fid);
  let st = premium.status(sql, fid, ENV, now);
  assert.equal(st.premium, true); assert.equal(st.source, "subscription");
  assert.ok(st.portal.includes("sig=x"));
  assert.deepEqual([st.checkout.available, st.checkout.monthly, st.checkout.yearly], [false, null, null]);     // nothing for sale
  premium.applyWebhook(sql, sub("cancelled", { ends_at: "2026-12-29T00:00:00Z" }), ENV, now);
  assert.equal(premium.status(sql, fid, ENV, now).premium, true);                  // paid to the end of the period
  assert.equal(premium.status(sql, fid, ENV, Date.UTC(2026, 11, 30)).premium, false);
  premium.applyWebhook(sql, sub("expired", {}, { custom_data: {} }), ENV, now);    // later events found by subscription id
  assert.equal(premium.status(sql, fid, ENV, now).premium, false);
});

test("Premium is free to turn on and off", { skip }, async () => {
  const sql = db(), fid = await flareId(A);
  assert.equal(premium.status(sql, fid, ENV).premium, false);                      // a choice: nobody has it switched on for them
  premium.setFree(sql, fid, true);
  const st = premium.status(sql, fid, ENV);
  assert.deepEqual([st.premium, st.until, st.source], [true, null, "manual"]);
  assert.equal(premium.party(sql, fid, "create").ok, true);
  premium.setFree(sql, fid, false);
  assert.equal(premium.status(sql, fid, ENV).premium, false);
});

test("ATTACK: attaching a purchase to someone else's public Flare ID", { skip }, async () => {
  const sql = db(), now = Date.now(), victim = await flareId(A);
  premium.claimFor(sql, victim, now);
  const forged = (custom) => ({ meta: { event_name: "subscription_created", custom_data: custom },
    data: { type: "subscriptions", id: "1", attributes: { store_id: 1, product_id: 9, status: "active", renews_at: "2027-01-01T00:00:00Z" } } });
  assert.equal(premium.applyWebhook(sql, forged({ fid: String(victim) }), ENV, now), null);          // Flare IDs are ignored
  assert.equal(premium.applyWebhook(sql, forged({ claim: "f".repeat(36) }), ENV, now), null);        // unknown claim
  const key = { meta: { event_name: "license_key_created", custom_data: { fid: String(victim) } },
    data: { type: "license-keys", id: "5", attributes: { store_id: 1, product_id: 9, key: "STOLEN-KEY-0001" } } };
  assert.equal(premium.applyWebhook(sql, key, ENV, now), null);
  assert.equal(sql.exec("SELECT COUNT(*) AS c FROM licences").one().c, 0);                         // key not bound to the victim
});

test("ATTACK: test-mode purchases, other products and other shops", { skip }, async () => {
  const sql = db(), now = Date.now(), fid = await flareId(A), claim = premium.claimFor(sql, fid, now);
  const w = (attrs, meta = {}) => ({ meta: { event_name: "subscription_created", custom_data: { claim }, ...meta },
    data: { type: "subscriptions", id: String(Math.random()), attributes: { store_id: 1, product_id: 9, status: "active",
      renews_at: "2027-01-01T00:00:00Z", ...attrs } } });
  assert.equal(premium.applyWebhook(sql, w({}, { test_mode: true }), ENV, now), null);                // free test card purchase
  assert.equal(premium.applyWebhook(sql, w({ product_id: 5 }), ENV, now), null);                      // another product
  assert.equal(premium.applyWebhook(sql, w({ store_id: 2 }), ENV, now), null);                        // another shop
  assert.equal(premium.applyWebhook(sql, w({}), { ...ENV, LS_PRODUCT_ID: "" }, now), null);           // not configured: nothing counts
  assert.equal(premium.status(sql, fid, ENV, now).premium, false);
  assert.equal(premium.applyWebhook(sql, w({}, { test_mode: true }), { ...ENV, LS_TEST_MODE: "1" }, now), fid);   // only while testing
  const ok = async () => ({ activated: true, license_key: { status: "active", activation_limit: 2 }, instance: { id: "i" }, meta: { store_id: 1, product_id: 9 } });
  assert.match((await premium.activateLicence(sql, A, "SOME-KEY-1234", { LS_STORE_ID: "1" }, ok, now)).error, /aren't available/);
  const testKey = async () => ({ activated: true, license_key: { status: "active", test_mode: true }, meta: { store_id: 1, product_id: 9 } });
  assert.match((await premium.activateLicence(sql, A, "TEST-KEY-1234", ENV, testKey, now)).error, /isn't for Flare Premium/);
});

test("licence key moves the account to a new PC; disabled keys unlink", { skip }, async () => {
  const sql = db(), now = Date.now();
  const fidA = await flareId(A), fidB = await flareId(B), C = "c".repeat(32), D = "d".repeat(32);
  const ls = async (action, form) => action === "activate"
    ? { activated: true, license_key: { status: "active", expires_at: null, activation_limit: 2 }, instance: { id: "inst-" + form.instance_name },
        meta: { store_id: 1, product_id: 9 } }
    : action === "deactivate" ? { deactivated: true } : { valid: true, license_key: { status: "active" }, meta: { store_id: 1, product_id: 9 } };
  const r1 = await premium.activateLicence(sql, A, "LIC-1234-5678", ENV, ls, now);
  assert.equal(r1.fid, fidA); assert.equal(r1.moved, false);
  assert.equal(premium.status(sql, fidA, ENV, now).source, "licence");
  const r2 = await premium.activateLicence(sql, B, "LIC-1234-5678", ENV, ls, now + 1);        // same key on a new PC
  assert.equal(r2.fid, fidA); assert.equal(r2.moved, true);
  assert.equal((await premium.resolve(sql, B)).fid, fidA);
  await premium.activateLicence(sql, C, "LIC-1234-5678", ENV, ls, now + 2);
  await premium.activateLicence(sql, D, "LIC-1234-5678", ENV, ls, now + 3);
  assert.equal(sql.exec("SELECT COUNT(*) AS c FROM aliases WHERE lkey = ?", "LIC-1234-5678").one().c, 2);   // capped at the key's limit
  assert.equal((await premium.resolve(sql, B)).fid, fidB);                                   // oldest link dropped
  assert.equal((await premium.deactivateLicence(sql, D, "LIC-1234-5678", "inst-x", ls)).ok, true);
  assert.equal((await premium.resolve(sql, D)).fid, await flareId(D));                        // deactivated PC is its own account again
  // the owner disables the key (leaked/refunded): after the re-check nobody is linked and premium ends
  await premium.recheckLicences(sql, fidA, ENV, async () => ({ valid: false }), now + 13 * 3600000);
  assert.equal(premium.status(sql, fidA, ENV, now + 13 * 3600000).premium, false);
  assert.equal(sql.exec("SELECT COUNT(*) AS c FROM aliases").one().c, 0);
  assert.equal((await premium.resolve(sql, C)).fid, await flareId(C));
});

test("premium-only features", { skip }, async () => {
  const sql = db(), now = Date.now(), fid = await flareId(A), other = await flareId(B);
  assert.equal(premium.setStyle(sql, fid, { color: "#22c55e" }, now).error, "premium required");
  assert.equal(premium.cloudPut(sql, fid, [{ uid: "x", data: "{}" }], now).error, "premium required");
  assert.equal(premium.party(sql, fid, "create", {}, now).error, "premium required");
  stats.setPremium(sql, fid, true, 0, now);
  assert.deepEqual(premium.setStyle(sql, fid, { color: "#22C55E", bio: "<b>Hi</b>", home: "egjj" }, now),
    { ok: true, color: "#22c55e", bio: "bHi/b", home: "EGJJ" });
  assert.equal(premium.cloudPut(sql, fid, [{ uid: "1", ended: 5, data: '{"a":1}' }, { uid: "2", data: "not json" }], now).stored, 1);
  assert.equal(premium.cloudList(sql, fid, 0, 50, now).items[0].data, '{"a":1}');
  const p = premium.party(sql, fid, "create", { name: "Sunday fly-in" }, now).party;
  assert.match(p.code, /^[A-HJ-NP-Z2-9]{6}$/);
  assert.equal(premium.party(sql, other, "join", { code: p.code.toLowerCase() }, now).party.members.length, 2);   // free pilots can join
  assert.equal(premium.partyMap(sql).get(other), p.code);
  premium.party(sql, other, "leave", {}, now); premium.party(sql, fid, "leave", {}, now);
  assert.equal(premium.partyInfo(sql, p.code), null);                                    // empty parties disappear
  assert.equal(stats.board(sql, { board: "users" }, now).rows.length, 0);
});

test("cloud flight saves: premium only, newest five kept", { skip }, async () => {
  const sql = db(), now = Date.now(), fid = await flareId(A);
  assert.equal(premium.savePut(sql, fid, "20261129-120000", {}, "QUJD", now).error, "premium required");
  stats.setPremium(sql, fid, true, 0, now);
  for (let i = 0; i < 7; i++) assert.equal(premium.savePut(sql, fid, `20261129-12000${i}`, { dep: "EGJJ" }, "QUJD", now).ok, true);
  const list = premium.saveList(sql, fid, now).saves;
  assert.deepEqual(list.map((s) => s.sid), ["20261129-120006", "20261129-120005", "20261129-120004", "20261129-120003", "20261129-120002"]);
  assert.equal(premium.saveGet(sql, fid, "20261129-120006", now).data, "QUJD");
  assert.equal(premium.savePut(sql, fid, "../etc", {}, "QUJD", now).error, "bad save");
  assert.equal(premium.savePut(sql, fid, "20261129-130000", {}, "not base64!", now).error, "bad save");
  premium.saveDelete(sql, fid, "20261129-120006");
  assert.equal(premium.saveList(sql, fid, now).saves.length, 4);
});

test("deleting an account wipes its data but not other pilots'", { skip }, async () => {
  const sql = db(), fa = await flareId(A), fb = await flareId(B), now = Date.now();
  stats.upsertUser(sql, fa, { name: "Alice" }); stats.upsertUser(sql, fb, { name: "Bobby" });
  sql.exec("INSERT INTO flights (fid, uid, ended, block_min) VALUES (?, 'x', ?, 60), (?, 'y', ?, 30)", fa, now, fb, now);
  sql.exec("INSERT INTO cloud_flights (fid, uid, ended, data) VALUES (?, 'x', ?, '{}')", fa, now);
  sql.exec("INSERT INTO parties (code, owner, name, created) VALUES ('ABCDEF', ?, 'p', ?)", fa, now);
  sql.exec("UPDATE users SET party = 'ABCDEF'");
  sql.exec("INSERT INTO subscriptions (sub_id, fid, status, until) VALUES ('s1', ?, 'active', ?)", fa, now + 1e9);
  assert.match(premium.deleteAccount(sql, fa).error, /Cancel your Premium subscription/);
  sql.exec("UPDATE subscriptions SET status = 'cancelled'");
  assert.deepEqual(premium.deleteAccount(sql, fa), { ok: true, deleted: fa });
  for (const t of ["users", "flights", "cloud_flights", "subscriptions"]) {
    assert.equal(sql.exec(`SELECT COUNT(*) AS c FROM ${t} WHERE fid = ?`, fa).one().c, 0, t);
  }
  assert.equal(sql.exec("SELECT COUNT(*) AS c FROM parties").one().c, 0);
  const b = premium.user(sql, fb);
  assert.equal(b.name, "Bobby"); assert.equal(b.party, null);
  assert.equal(sql.exec("SELECT COUNT(*) AS c FROM flights WHERE fid = ?", fb).one().c, 1);
});
