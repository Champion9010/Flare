import { test } from "node:test";
import assert from "node:assert/strict";
import { Board, clean, flareId, publicId, TTL_MS, IP_LIMIT_PER_MIN } from "../src/presence.js";

const KEY = "a".repeat(32);

test("clean validates and normalises", () => {
  const [p, err] = clean({ key: KEY, lat: 51.123456789, lon: -0.5, alt: 35000.4, hdg: 360, gs: 450,
    callsign: "baw12a", type: "a320", dep: "egll", arr: "<script>", sim: "msfs2024" });
  assert.equal(err, null);
  assert.equal(p.callsign, "BAW12A"); assert.equal(p.type, "A320"); assert.equal(p.dep, "EGLL");
  assert.equal(p.arr, ""); assert.equal(p.hdg, 0); assert.equal(p.lat, 51.12346); assert.equal(p.sim, "msfs2024");
  assert.equal(clean({ key: "short", lat: 1, lon: 1 })[1], "bad key");
  assert.equal(clean({ key: KEY, lat: 91, lon: 1 })[1], "bad position");
  assert.equal(clean({ key: KEY, lat: 1, lon: 1, callsign: "x y" })[0].callsign, "FLARE");
});

test("public id hides the key", async () => {
  const id = await publicId(KEY);
  assert.match(id, /^[0-9a-f]{16}$/);
  assert.ok(!KEY.includes(id));
  const fid = await flareId(KEY);
  assert.ok(fid >= 10000000 && fid <= 99999999);
  assert.equal(fid, 52131986);   // must match flare.presence.flare_id
});

test("board expires, throttles and rate-limits", () => {
  let now = 1_000_000;
  const b = new Board(() => now);
  const [p] = clean({ key: KEY, lat: 1, lon: 2 });
  assert.equal(b.report("x", p), null);
  assert.equal(b.report("x", p), "too fast");
  assert.equal(b.snapshot().length, 1);
  now += 5_000;
  assert.equal(b.report("y", p), null);
  now += 2_500;
  assert.equal(b.snapshot().length, 2);
  now += TTL_MS - 4_000;
  assert.deepEqual(b.snapshot().map((x) => x.id), ["y"]);
  b.leave("y"); now += 3_000;
  assert.equal(b.snapshot().length, 0);
  for (let i = 0; i < IP_LIMIT_PER_MIN; i++) assert.equal(b.rateLimited("1.2.3.4"), false);
  assert.equal(b.rateLimited("1.2.3.4"), true);
  now += 60_000;
  assert.equal(b.rateLimited("1.2.3.4"), false);
});
