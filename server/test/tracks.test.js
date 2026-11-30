import { test } from "node:test";
import assert from "node:assert/strict";
import { TrackBook, positions } from "../src/tracks.js";

test("feeds become positions", () => {
  const v = positions("vatsim", { pilots: [{ callsign: "BAW1", cid: 1, latitude: 51, longitude: 0, altitude: 35000 }, { callsign: "X", latitude: null }] });
  assert.deepEqual(v, [{ key: "BAW1", id: "1", lat: 51, lon: 0, alt: 35000 }]);
  const i = positions("ivao", { clients: { pilots: [{ callsign: "EZY2", userId: 5, lastTrack: { latitude: 50, longitude: 1, altitude: 9000 } }] } });
  assert.equal(i[0].key, "EZY2");
});

test("trails grow, thin, restart and expire", () => {
  const b = new TrackBook();
  let t = 1_000_000;
  for (let i = 0; i < 10; i++) { b.add("vatsim", [{ key: "BAW1", id: "1", lat: 50 + i * 0.05, lon: 0, alt: 35000 }], t); t += 30_000; }
  b.add("vatsim", [{ key: "BAW1", id: "1", lat: 50.4501, lon: 0, alt: 35000 }], t);         // barely moved (~10 m): skipped
  assert.equal(b.track("vatsim", "BAW1").length, 10);
  assert.deepEqual(b.track("vatsim", "BAW1")[0], [50, 0, 35000]);
  assert.equal(b.recent("vatsim", 4).BAW1.length, 4);
  b.add("vatsim", [{ key: "BAW1", id: "2", lat: 10, lon: 10, alt: 0 }], t += 30_000);       // someone else now uses the callsign
  assert.equal(b.track("vatsim", "BAW1").length, 1);
  b.add("vatsim", [], t + 16 * 60_000);
  assert.equal(b.track("vatsim", "BAW1"), null);
  assert.equal(b.status().vatsim.aircraft, 0);
});

test("trails survive a restart through a gzipped checkpoint", async () => {
  const { Tracks } = await import("../src/tracks.js");
  const store = new Map();
  const state = {
    blockConcurrencyWhile: (f) => f(),
    storage: {
      get: async (k) => store.get(k), delete: async (ks) => ks.forEach((k) => store.delete(k)),
      put: async (o) => Object.entries(o).forEach(([k, v]) => store.set(k, v)),
      getAlarm: async () => 1, setAlarm: async () => {},
    },
  };
  const a = new Tracks(state, {});
  const now = Date.now();
  for (let i = 0; i < 5; i++) a.book.add("vatsim", [{ key: "BAW1", id: "1", lat: 50 + i * 0.1, lon: 0, alt: 30000 }], now - (5 - i) * 30_000);
  await a.save();
  const b = new Tracks(state, {});
  await b.restore();
  assert.equal(b.book.track("vatsim", "BAW1").length, 5);
  assert.deepEqual(b.book.track("vatsim", "BAW1")[0], [50, 0, 30000]);
});

test("long trails stay compact and capped", async () => {
  const { Path } = await import("../src/tracks.js");
  const p = new Path();
  for (let i = 0; i < 2000; i++) p.push(i / 100, -i / 100, 350, 1_800_000_000_000 + i * 15_000);
  assert.equal(p.length, 1440);
  assert.deepEqual(p.points(1), [[19.99, -19.99, 35000]]);
  assert.equal(p.points()[0][0], 5.6);
  assert.equal(p.last()[3], 1_800_000_000_000 + 1999 * 15_000);
  const q = new Path(p.flat());
  assert.equal(q.length, 1440);
});

test("taxiing aircraft keep every point, to about a metre", () => {
  const b = new TrackBook();
  let t = 1_800_000_000_000;
  for (let i = 0; i < 10; i++) b.add("vatsim", [{ key: "EZY1", id: "1", lat: 51.27 + i * 0.0006, lon: -0.77 + i * 0.0004, alt: 200 }], t += 15_000);
  const tr = b.track("vatsim", "EZY1");
  assert.equal(tr.length, 10);
  assert.deepEqual(tr[3], [51.2718, -0.7688, 200]);
});
