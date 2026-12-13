import { test } from "node:test";
import assert from "node:assert/strict";
import * as stats from "../src/stats.js";
import * as premium from "../src/premium.js";
import * as friends from "../src/friends.js";
import * as fp from "../src/friendprofile.js";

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
  stats.migrate(sql); premium.migrate(sql); friends.migrate(sql); fp.migrate(sql);
  return sql;
}
const A = 11111111, B = 22222222, C = 33333333;
const JPG = Buffer.from([0xff, 0xd8, 0xff, 0xe0, 1, 2, 3, 4]).toString("base64");
const PNG = Buffer.from("\x89PNG\r\n\x1a\n0000", "latin1").toString("base64");

test("only friends who added you back see your profile and pictures", { skip }, () => {
  const sql = db();
  friends.sync(sql, A, { friends: [B, C] }); friends.sync(sql, B, { friends: [A] }); friends.sync(sql, C, {});
  const r = fp.put(sql, A, { bio: "Hi", meta: { streak: 4 }, images: [{ slot: "avatar", ver: "a1" }, { slot: "shot1", ver: "s1", caption: "Sunset" }] });
  assert.deepEqual(r.missing.sort(), ["avatar", "shot1"]);
  assert.ok(fp.putImage(sql, A, { slot: "avatar", ver: "a1", data: JPG }).ok);
  assert.ok(fp.putImage(sql, A, { slot: "shot1", ver: "s1", caption: "Sunset", data: "data:image/png;base64," + PNG }).ok);
  const seen = fp.get(sql, B, A);
  assert.equal(seen.bio, "Hi"); assert.equal(seen.meta.streak, 4);
  assert.deepEqual(seen.images.map((i) => [i.slot, i.ver, i.caption]), [["avatar", "a1", ""], ["shot1", "s1", "Sunset"]]);
  assert.equal(fp.image(sql, B, A, "avatar").data, JPG);
  assert.match(fp.get(sql, C, A).error, /added you back/, "A added C, but C hasn't added A back");
  assert.match(fp.image(sql, C, A, "avatar").error, /added you back/);
  assert.equal(fp.get(sql, A, A).bio, "Hi", "you can see your own");
  assert.equal(fp.get(sql, B, 12).error, "bad fid");
});

test("only changed pictures are uploaded again, and dropped ones go", { skip }, () => {
  const sql = db();
  fp.put(sql, A, { images: [{ slot: "avatar", ver: "a1" }, { slot: "shot1", ver: "s1" }] });
  fp.putImage(sql, A, { slot: "avatar", ver: "a1", data: JPG }); fp.putImage(sql, A, { slot: "shot1", ver: "s1", data: JPG });
  const r = fp.put(sql, A, { images: [{ slot: "avatar", ver: "a1" }, { slot: "shot2", ver: "s2", caption: "x" }] });
  assert.deepEqual(r.missing, ["shot2"]);
  assert.deepEqual(fp.get(sql, A, A).images.map((i) => i.slot), ["avatar"], "shot1 removed; shot2 not uploaded yet");
  assert.ok(fp.put(sql, A, { clear: true }).cleared);
  assert.equal(fp.get(sql, A, A).shared, false);
  assert.equal(fp.putImage(sql, A, { slot: "avatar", ver: "a2", data: JPG }).error, "no profile");
});

test("pictures are checked", { skip }, () => {
  const sql = db();
  fp.put(sql, A, {});
  assert.equal(fp.putImage(sql, A, { slot: "avatar", ver: "a", data: Buffer.from("<svg/>").toString("base64") }).error, "bad picture");
  assert.equal(fp.putImage(sql, A, { slot: "nope", ver: "a", data: JPG }).error, "bad picture");
  assert.equal(fp.putImage(sql, A, { slot: "avatar", ver: "A!", data: JPG }).error, "bad picture");
  assert.match(fp.putImage(sql, A, { slot: "avatar", ver: "a", data: "/9j/" + "A".repeat(800 * 1024) }).error, /too big/);
  const webp = Buffer.concat([Buffer.from("RIFF"), Buffer.from([1, 2, 3, 4]), Buffer.from("WEBPVP8 ")]).toString("base64");
  assert.ok(fp.putImage(sql, A, { slot: "avatar", ver: "w", data: webp }).ok);
  assert.equal(fp.put(sql, A, { meta: { x: "y".repeat(5000) } }).error, "too large");
  fp.put(sql, A, { bio: "b".repeat(400) });
  assert.equal(fp.get(sql, A, A).bio.length, 300);
});
