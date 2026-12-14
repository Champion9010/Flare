import { test } from "node:test";
import assert from "node:assert/strict";
import * as stats from "../src/stats.js";
import * as premium from "../src/premium.js";

let DatabaseSync = null;
try { ({ DatabaseSync } = await import("node:sqlite")); } catch { /* older Node: these tests are skipped */ }

// Same shape as Cloudflare's ctx.storage.sql
function fakeSql() {
  const db = new DatabaseSync(":memory:");
  return { exec(q, ...b) {
    const st = db.prepare(q);
    const rows = /^\s*(SELECT|WITH|PRAGMA)/i.test(q) ? st.all(...b) : (st.run(...b), []);
    return { toArray: () => rows.map((r) => ({ ...r })), one: () => ({ ...rows[0] }) };
  } };
}

test("periods start where they should (UTC)", () => {
  const now = Date.UTC(2026, 10, 29, 15, 0);            // Sunday 29 Nov 2026
  assert.equal(stats.periodStart("today", now), Date.UTC(2026, 10, 29));
  assert.equal(stats.periodStart("week", now), Date.UTC(2026, 10, 23));   // Monday
  assert.equal(stats.periodStart("month", now), Date.UTC(2026, 10, 1));
  assert.equal(stats.periodStart("all", now), 0);
});

test("flight validation", () => {
  const now = Date.now();
  assert.equal(stats.cleanFlight({ uid: "a", block_min: 2, distance_nm: 0 }, now), null);         // too short
  assert.equal(stats.cleanFlight({ uid: "a", block_min: 60, distance_nm: 900 }, now), null);      // 900 kt average
  const f = stats.cleanFlight({ uid: "a", block_min: 60, distance_nm: 400, score: 140, fpm: -120, dep: "egll", arr: "x!" }, now);
  assert.equal(f.score, 100); assert.equal(f.dep, "EGLL"); assert.equal(f.arr, ""); assert.equal(f.ended, now);
  assert.equal(stats.cleanName("  Ace   Pilot "), "Ace Pilot");
  assert.equal(stats.cleanName("<script>"), "");
});

test("boards, ranks, hidden users and premium", { skip: !DatabaseSync }, () => {
  const sql = fakeSql();
  stats.migrate(sql);
  premium.migrate(sql);
  const now = Date.now();
  stats.upsertUser(sql, 11111111, { name: "Ace" }, now);
  stats.addFlights(sql, 11111111, [{ uid: "1", block_min: 120, distance_nm: 500, score: 90, fpm: -100, type: "A20N", dep: "EGLL", arr: "LFPG" },
    { uid: "1", block_min: 120, distance_nm: 500 }], now);
  stats.upsertUser(sql, 22222222, {}, now);
  stats.addFlights(sql, 22222222, [{ uid: "z", block_min: 300, distance_nm: 2000, type: "B77W", dep: "EGLL", arr: "KJFK" }], now);
  stats.upsertUser(sql, 33333333, { hidden: true }, now);
  stats.addFlights(sql, 33333333, [{ uid: "h", block_min: 900, distance_nm: 5000 }], now);
  const b = stats.board(sql, { board: "users", period: "month", sort: "time" }, now);
  assert.deepEqual(b.rows.map((r) => [r.fid, r.value]), [[22222222, 300], [11111111, 120]]);       // hidden left out, dup ignored
  assert.equal(stats.me(sql, 11111111, { period: "month", sort: "time" }, now).rank, 2);
  assert.equal(stats.me(sql, 33333333, { period: "month", sort: "time" }, now).rank, null);
  assert.equal(stats.board(sql, { board: "airports" }, now).rows[0].name, "EGLL");
  stats.setPremium(sql, 11111111, true, 0, now);
  assert.equal(stats.board(sql, { board: "users" }, now).rows[1].premium, true);
  assert.ok(stats.premiumSet(sql, now).has(11111111));
  stats.setPremium(sql, 11111111, true, now - 1, now);                                              // expired
  assert.equal(stats.premiumSet(sql, now).has(11111111), false);
});

test("an airport's Flare flights: top pilots this month, counts this week and today", { skip: !DatabaseSync }, () => {
  const sql = fakeSql();
  stats.migrate(sql);
  premium.migrate(sql);
  const now = Date.UTC(2026, 11, 13, 20, 0);                       // Sunday 13 Dec 2026
  const day = 86400000;
  stats.upsertUser(sql, 11111111, { name: "Ace" }, now);
  stats.addFlights(sql, 11111111, [
    { uid: "1", ended: now - 3600000, block_min: 600, distance_nm: 3800, dep: "EGLL", arr: "KMCO" },   // today
    { uid: "2", ended: now - 3 * day, block_min: 60, distance_nm: 300, dep: "KMCO", arr: "KJFK" },     // this week
    { uid: "3", ended: now - 10 * day, block_min: 60, distance_nm: 300, dep: "KJFK", arr: "KMCO" }],  // this month
    now);
  stats.upsertUser(sql, 22222222, { name: "Bea" }, now);
  stats.addFlights(sql, 22222222, [{ uid: "a", ended: now - 2 * day, block_min: 60, distance_nm: 300, dep: "KMCO", arr: "KTPA" },
    { uid: "b", ended: now - 40 * day, block_min: 60, distance_nm: 300, dep: "KMCO", arr: "KTPA" }], now);   // last month
  stats.upsertUser(sql, 33333333, { name: "Hid", hidden: true }, now);
  stats.addFlights(sql, 33333333, [{ uid: "h", ended: now - day, block_min: 60, distance_nm: 300, dep: "KMCO", arr: "KTPA" }], now);
  const a = stats.airport(sql, "kmco", now);
  assert.deepEqual(a.top.map((r) => [r.rank, r.name, r.flights]), [[1, "Ace", 3], [2, "Bea", 1]]);   // hidden pilot left out
  assert.deepEqual([a.month, a.week, a.today], [4, 3, 1]);
  assert.equal(stats.airport(sql, "<x>", now).error, "unknown airport");
});

test("worst landings: hardest touchdowns, most bounces and unstable approaches", { skip: !DatabaseSync }, () => {
  const sql = fakeSql();
  stats.migrate(sql);
  stats.migrate(sql);                                              // adding the columns twice is harmless
  premium.migrate(sql);
  const now = Date.UTC(2026, 11, 14, 20, 0);
  const fl = (uid, fpm, bounces, unstable, extra = {}) => ({ uid, ended: now - 3600000, block_min: 60, distance_nm: 300,
    fpm, bounces, unstable, type: "A20N", arr: "EGLL", ...extra });
  stats.upsertUser(sql, 11111111, { name: "Ace" }, now);
  stats.addFlights(sql, 11111111, [fl("1", -850, 1, true), fl("2", -120, 0, false), fl("3", -300, 3, true)], now);
  stats.upsertUser(sql, 22222222, { name: "Bea" }, now);
  stats.addFlights(sql, 22222222, [fl("a", -620, 2, false), fl("b", -900), fl("old", -1500, 5, true, { ended: now - 40 * 86400000 })], now);
  stats.upsertUser(sql, 33333333, { name: "Hid", hidden: true }, now);
  stats.addFlights(sql, 33333333, [fl("h", -2000, 6, true)], now);

  const hard = stats.board(sql, { board: "rough", sort: "hard", period: "month" }, now).rows;
  assert.deepEqual(hard.map((r) => [r.name, r.fpm]), [["Bea", -900], ["Ace", -850], ["Bea", -620], ["Ace", -300], ["Ace", -120]]);
  assert.equal(hard[1].bounces, 1); assert.equal(hard[1].unstable, true); assert.equal(hard[0].bounces, null);   // older app: unknown
  const bouncy = stats.board(sql, { board: "rough", sort: "bounces", period: "month" }, now).rows;
  assert.deepEqual(bouncy.map((r) => [r.name, r.bounces]), [["Ace", 3], ["Bea", 2], ["Ace", 1]]);
  const shaky = stats.board(sql, { board: "rough", sort: "unstable", period: "month" }, now).rows;
  assert.deepEqual(shaky.map((r) => [r.name, r.value, r.flights]), [["Ace", 2, 3]]);              // Bea: stable or unknown
  assert.equal(stats.board(sql, { board: "rough", sort: "hard", period: "all" }, now).rows[0].fpm, -1500);

});
