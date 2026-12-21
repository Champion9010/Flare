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

test("clean keeps the flight card's extras, and drops bad ones", () => {
  const [p] = clean({ key: KEY, lat: 1, lon: 1, reg: "g-xlel", flight: "ba9918", off: 1781000000, sched_out: "1781000100",
    sched_in: 1781030000 });
  assert.equal(p.reg, "G-XLEL"); assert.equal(p.flight, "BA9918");
  assert.equal(p.off, 1781000000); assert.equal(p.sched_out, 1781000100); assert.equal(p.sched_in, 1781030000);
  const [q] = clean({ key: KEY, lat: 1, lon: 1, reg: "<b>", flight: "x y", off: 12, sched_out: "soon", sched_in: 1e12 });
  assert.equal(clean({ key: KEY, lat: 1, lon: 1, photo: "https://t.plnspttrs.net/1/2_280.jpg", photo_by: "Yihao <Qin>" })[0].photo,
    "https://t.plnspttrs.net/1/2_280.jpg");
  assert.equal(clean({ key: KEY, lat: 1, lon: 1, photo_by: "Yihao <Qin>" })[0].photo_by, "Yihao Qin");
  for (const bad of ["http://x.example/a.jpg", "javascript:alert(1)", "https://x.example/a.jpg') ;", "https://a b"])
    assert.equal(clean({ key: KEY, lat: 1, lon: 1, photo: bad })[0].photo, "");
  assert.equal(q.reg, ""); assert.equal(q.flight, ""); assert.equal(q.off, 0); assert.equal(q.sched_out, 0); assert.equal(q.sched_in, 0);
});

test("clean keeps the filed route, tidied", () => {
  assert.equal(clean({ key: KEY, lat: 1, lon: 1, route: "bpk7g  bpk ul9 <script> konan" })[0].route, "BPK7G BPK UL9 SCRIPT KONAN");
  assert.equal(clean({ key: KEY, lat: 1, lon: 1, route: "X ".repeat(500) })[0].route.length, 600);
  assert.equal(clean({ key: KEY, lat: 1, lon: 1 })[0].route, "");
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

test("board keeps each pilot's path for the whole flight", () => {
  let now = 1_000_000;
  const b = new Board(() => now);
  const at = (lat, lon, extra = {}) => clean({ key: KEY, lat, lon, alt: 5000, dep: "EGJB", arr: "EGLL", ...extra })[0];
  for (let i = 0; i < 300; i++) { b.report("x", at(49.4 + i * 0.01, -2.6 + i * 0.01)); now += 15_000; }
  assert.equal(b.track("x").length, 300);
  assert.deepEqual(b.track("x")[0], [49.4, -2.6, 5000]);
  b.report("x", at(52.4, 0.4)); now += 15_000;                   // parked: no new points for a minute
  b.report("x", at(52.4, 0.4)); now += 15_000;
  assert.equal(b.track("x").length, 301);
  b.report("x", at(52.4, 0.41, { dep: "EGLL", arr: "EGJB" }));   // a new flight plan: a new path
  assert.equal(b.track("x").length, 1);
  assert.equal(b.track("nobody"), null);
  b.leave("x");
  assert.equal(b.track("x"), null);                                // private mode takes the path away too
});

test("the map survives a restart of the service", () => {
  let now = 1_000_000;
  const rows = new Map(), tracks = new Map();
  const store = { save: (id, pilot, seen) => rows.set(id, { id, pilot, seen }), saveTrack: (id, tr) => tracks.set(id, { id, track: structuredClone(tr) }),
    drop: (id) => { rows.delete(id); tracks.delete(id); }, dropOlder() {} };
  const b = new Board(() => now, store);
  const at = (lat, lon) => clean({ key: KEY, lat, lon, alt: 3000, dep: "ELLX", arr: "EGJB" })[0];
  for (let i = 0; i < 10; i++) { b.report("v", at(49.6 + i * 0.01, 6.2)); now += 15_000; }
  b.report("n", at(28.2, -14.4));
  // the service restarts: a new board, filled from the store
  const b2 = new Board(() => now, store);
  b2.restore([...rows.values()], [...tracks.values()]);
  assert.deepEqual(b2.snapshot().map((p) => p.id).sort(), ["n", "v"]);
  assert.ok(b2.track("v").length >= 5);                 // the path as of its last save (once a minute)
  b2.leave("v");
  assert.ok(!rows.has("v") && !tracks.has("v"));        // going private removes the stored copy too
  now += 120_000;
  const b3 = new Board(() => now, store);
  b3.restore([...rows.values()], [...tracks.values()]);
  assert.deepEqual(b3.snapshot(), []);                   // nobody is brought back after they've timed out
});
