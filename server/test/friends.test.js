import { test } from "node:test";
import assert from "node:assert/strict";
import * as stats from "../src/stats.js";
import * as premium from "../src/premium.js";
import * as friends from "../src/friends.js";

let DatabaseSync = null;
try { ({ DatabaseSync } = await import("node:sqlite")); } catch { /* older Node: these tests are skipped */ }
const skip = !DatabaseSync;

function db() {
  const d = new DatabaseSync(":memory:");
  const sql = { exec(q, ...b) {
    const st = d.prepare(q);
    const rows = /^\s*(SELECT|WITH|PRAGMA)/i.test(q) ? st.all(...b) : (st.run(...b), []);
    return { toArray: () => rows.map((r) => ({ ...r })), one: () => ({ ...rows[0] }) };
  } };
  stats.migrate(sql); premium.migrate(sql); friends.migrate(sql);
  return sql;
}
const A = 11111111, B = 22222222, C = 33333333;
const flight = (uid, ended, extra = {}) => ({ uid, ended,
  summary: JSON.stringify({ origin: "EGLL", destination: "LFPG", block_min: 70, distance_nm: 200, landing_score: 90, fpm: -150, ...extra }),
  data: JSON.stringify({ flight: { origin: "EGLL", destination: "LFPG" }, landing: { touchdown: { vs_fpm: -150 } } }) });

test("a friendship counts only once both pilots have added each other", { skip }, () => {
  const sql = db();
  stats.upsertUser(sql, B, { name: "Bravo" });
  let a = friends.sync(sql, A, { friends: [B, 1234567, "x", A] });    // a VATSIM CID, junk and yourself are ignored
  assert.deepEqual(a.friends.map((f) => f.fid), [B]);
  assert.equal(a.friends[0].mutual, false);
  assert.equal(a.friends[0].name, "", "a pending friend's name isn't shown");
  let b = friends.sync(sql, B, {});
  assert.deepEqual(b.requests.map((r) => r.fid), [A], "B sees that A added them");
  friends.share(sql, B, [flight("b1", Date.now())]);
  assert.match(friends.flights(sql, A, B).error, /added you back/);
  assert.match(friends.flight(sql, A, B, "b1").error, /added you back/);

  b = friends.sync(sql, B, { friends: [A] });
  assert.equal(b.requests.length, 0);
  a = friends.list(sql, A);
  assert.equal(a.friends[0].mutual, true);
  assert.equal(a.friends[0].name, "Bravo");
  assert.equal(a.friends[0].flights, 1);
  const list = friends.flights(sql, A, B);
  assert.equal(list.total, 1);
  assert.equal(list.items[0].uid, "b1");
  assert.equal(list.items[0].origin, "EGLL");
  assert.equal(list.totals.flights, 1);
  assert.equal(list.totals.minutes, 70);
  assert.equal(list.totals.smooth_fpm, 150);
  const one = friends.flight(sql, A, B, "b1");
  assert.equal(JSON.parse(one.data).landing.touchdown.vs_fpm, -150);
  assert.match(friends.flight(sql, A, B, "nope").error, /isn't shared/);
  assert.match(friends.flights(sql, C, B).error, /added you back/, "strangers see nothing");

  friends.sync(sql, B, { friends: [] });                               // B removes A: A can't see B's flights any more
  assert.equal(friends.list(sql, A).friends[0].mutual, false);
  assert.ok(friends.flights(sql, A, B).error);
});

test("turning sharing off hides and forgets your shared flights", { skip }, () => {
  const sql = db();
  friends.sync(sql, A, { friends: [B] });
  friends.sync(sql, B, { friends: [A] });
  friends.share(sql, B, [flight("b1", 1), flight("b2", 2)]);
  friends.sync(sql, B, { share: false });
  assert.match(friends.flights(sql, A, B).error, /doesn't share/);
  assert.equal(friends.share(sql, B, [flight("b3", 3)]).stored, 0);
  assert.equal(friends.list(sql, A).friends[0].shares, false);
  friends.sync(sql, B, { share: true });
  assert.equal(friends.flights(sql, A, B).total, 0);
});

test("bad uploads are skipped, the newest flights are kept, and account deletion forgets everything", { skip }, () => {
  const sql = db();
  const now = Date.now();
  const r = friends.share(sql, A, [flight("ok", now), { uid: "x", summary: "{}", data: "not json" },
    { uid: "y", summary: "{}", data: "x".repeat(300 * 1024) }, null, { uid: "", summary: "{}", data: "{}" }], now);
  assert.equal(r.stored, 1);
  for (let i = 0; i < 13; i++) friends.share(sql, A, Array.from({ length: 25 }, (_, j) => flight(`f${i}-${j}`, i * 100 + j)), now);
  assert.equal(sql.exec("SELECT COUNT(*) AS c FROM shared_flights WHERE fid = ?", A).one().c, 300);
  assert.equal(sql.exec("SELECT COUNT(*) AS c FROM shared_flights WHERE fid = ? AND uid = 'ok'", A).one().c, 1, "the newest is kept");
  friends.unshare(sql, A, "ok");
  assert.equal(sql.exec("SELECT COUNT(*) AS c FROM shared_flights WHERE fid = ? AND uid = 'ok'", A).one().c, 0);
  friends.sync(sql, A, { friends: [B] });
  friends.sync(sql, B, { friends: [A] });
  premium.deleteAccount(sql, A);
  friends.forget(sql, A);
  assert.equal(sql.exec("SELECT COUNT(*) AS c FROM shared_flights WHERE fid = ?", A).one().c, 0);
  assert.equal(friends.list(sql, B).friends.length, 0);
});

test("friends show whether they have Flare Premium, once the friendship is mutual", { skip }, () => {
  const sql = db();
  stats.upsertUser(sql, B, { name: "Bravo" });
  stats.upsertUser(sql, C, { name: "Charlie" });
  const now = Date.now();
  sql.exec("UPDATE users SET paid_until = ? WHERE fid = ?", now + 86400000, B);
  sql.exec("UPDATE users SET paid_until = ? WHERE fid = ?", now + 86400000, C);
  friends.sync(sql, A, { friends: [B, C] });
  let a = friends.sync(sql, A, {});
  assert.deepEqual(a.friends.map((f) => f.premium), [false, false], "nothing is shown before they add you back");
  friends.sync(sql, B, { friends: [A] });
  friends.sync(sql, C, { friends: [A] });
  sql.exec("UPDATE users SET paid_until = ? WHERE fid = ?", now - 1000, C);     // C's subscription ran out
  a = friends.sync(sql, A, {});
  assert.deepEqual(a.friends.map((f) => [f.fid, f.premium]), [[B, true], [C, false]]);
  assert.equal(friends.flights(sql, A, B).premium, true);
  assert.equal(friends.flights(sql, A, C).premium, false);
});
