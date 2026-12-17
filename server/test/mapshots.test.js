import { test } from "node:test";
import assert from "node:assert/strict";
import * as stats from "../src/stats.js";
import * as shots from "../src/mapshots.js";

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
  stats.migrate(sql); shots.migrate(sql);
  return sql;
}
const A = 11111111, B = 22222222, C = 33333333;
const JPG = Buffer.from([0xff, 0xd8, 0xff, 0xe0, 1, 2, 3, 4]).toString("base64");
const shot = (extra = {}) => ({ lat: 37.418, lon: -5.893, alt: 120, caption: "Seville", thumb: JPG, data: "data:image/jpeg;base64," + JPG,
  meta: { callsign: "vlg4cb", type: "a320", dep: "lezl", arr: "egll", on_ground: true }, ...extra });

test("a screenshot shows on everyone's map with where it was taken and who took it", { skip }, () => {
  const sql = db();
  stats.upsertUser(sql, A, { name: "Joeyur" });
  const r = shots.post(sql, A, shot());
  assert.ok(r.ok); assert.match(r.id, /^[0-9a-f]{12}$/);
  const seen = shots.list(sql, B).shots;
  assert.equal(seen.length, 1);
  assert.deepEqual([seen[0].name, seen[0].lat, seen[0].lon, seen[0].caption, seen[0].callsign, seen[0].dep, seen[0].arr, seen[0].type],
    ["Joeyur", 37.418, -5.893, "Seville", "VLG4CB", "LEZL", "EGLL", "A320"]);
  assert.equal(seen[0].mine, false); assert.equal(shots.list(sql, A).shots[0].mine, true);
  assert.equal(shots.image(sql, r.id, "thumb").data, JPG);
  assert.equal(shots.image(sql, r.id, "full").data, JPG);
  assert.equal(shots.image(sql, "nope", "full").error, "not found");
});

test("hearts: others can like a screenshot once, and unlike it; your own can't be liked", { skip }, () => {
  const sql = db();
  const { id } = shots.post(sql, A, shot());
  assert.equal(shots.like(sql, B, id).likes, 1);
  assert.equal(shots.like(sql, B, id).likes, 1, "liking twice counts once");
  assert.equal(shots.like(sql, C, id).likes, 2);
  assert.match(shots.like(sql, A, id).error, /own/);
  assert.equal(shots.list(sql, B).shots[0].liked, true);
  assert.equal(shots.list(sql, A).shots[0].liked, false);
  assert.equal(shots.like(sql, B, id, false).likes, 1);
  assert.deepEqual(shots.mine(sql, A).shots.map((s) => [s.id, s.likes]), [[id, 1]]);
});

test("bad posts are refused", { skip }, () => {
  const sql = db();
  assert.match(shots.post(sql, A, shot({ lat: 95 })).error, /position/);
  assert.match(shots.post(sql, A, shot({ lat: "x" })).error, /position/);
  assert.match(shots.post(sql, A, shot({ data: Buffer.from("GIF89a").toString("base64") })).error, /JPG/);
  assert.match(shots.post(sql, A, shot({ data: "/9j/" + "A".repeat(800 * 1024) })).error, /too big/);
  assert.match(shots.post(sql, A, shot({ thumb: "" })).error, /No picture/);
  for (let i = 0; i < shots.PER_DAY; i++) assert.ok(shots.post(sql, A, shot()).ok);
  assert.match(shots.post(sql, A, shot()).error, /a day/);
});

test("the map shows a day at most; pictures go after a month but likes stay; only you can remove yours", { skip }, () => {
  const sql = db(), now = Date.now(), DAY = 86400000;
  const old = shots.post(sql, A, shot(), now - 10 * DAY).id;
  shots.post(sql, A, shot(), now - 25 * 3600000);
  const older = shots.post(sql, A, shot(), now - 40 * DAY).id;
  shots.like(sql, B, older);
  const fresh = shots.post(sql, A, shot(), now).id;
  shots.prune(sql, now, true);
  assert.deepEqual(shots.list(sql, B, now).shots.map((s) => s.id), [fresh]);
  assert.ok(shots.image(sql, old, "full").data, "a 10-day-old picture is still kept");
  assert.equal(shots.image(sql, older, "full").error, "not found");
  assert.equal(shots.mine(sql, A).shots.find((s) => s.id === older).likes, 1);
  assert.equal(shots.remove(sql, B, fresh).error, "not found");
  assert.ok(shots.remove(sql, A, fresh).ok);
  assert.equal(shots.list(sql, B, now).shots.length, 0);
});

test("when the flight is over its screenshots come off the map but stay on the profile, with their likes", { skip }, () => {
  const sql = db(), now = Date.now();
  const a1 = shots.post(sql, A, shot(), now - 3600000).id, a2 = shots.post(sql, A, shot(), now - 60000).id;
  const b1 = shots.post(sql, B, shot(), now - 60000).id;
  shots.like(sql, B, a1);
  assert.equal(shots.list(sql, C, now).shots.length, 3);
  assert.deepEqual(shots.end(sql, A, now), { ok: true, ended: 2 });
  assert.deepEqual(shots.list(sql, C, now).shots.map((s) => s.id), [b1], "the other pilot's flight is still going");
  assert.deepEqual(shots.mine(sql, A).shots.map((s) => [s.id, s.likes]).sort(), [[a1, 1], [a2, 0]].sort());
  assert.equal(shots.image(sql, a2, "full").data, JPG, "the picture is still there for the profile");
  const a3 = shots.post(sql, A, shot(), now).id;                         // the next flight starts afresh
  assert.deepEqual(shots.list(sql, C, now).shots.map((s) => s.id).sort(), [a3, b1].sort());
  assert.equal(shots.end(sql, A, now).ended, 1);
  assert.equal(shots.end(sql, A, now).ended, 0);
});

test("a table from before flights ended gets the column", { skip }, () => {
  const sql = db();
  shots.migrate(sql);                                                    // twice is fine
  assert.ok(sql.exec("PRAGMA table_info(map_shots)").toArray().some((c) => c.name === "ended"));
});

test("deleting an account removes its screenshots and its likes", { skip }, () => {
  const sql = db();
  const a = shots.post(sql, A, shot()).id, b = shots.post(sql, B, shot()).id;
  shots.like(sql, A, b); shots.like(sql, B, a);
  shots.forget(sql, A);
  assert.deepEqual(shots.list(sql, C).shots.map((s) => [s.id, s.likes]), [[b, 0]]);
});
