import { test } from "node:test";
import assert from "node:assert/strict";
import * as stats from "../src/stats.js";
import * as premium from "../src/premium.js";
import * as friends from "../src/friends.js";
import * as teams from "../src/teams.js";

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
  stats.migrate(sql); premium.migrate(sql); friends.migrate(sql); teams.migrate(sql);
  return sql;
}
const A = 11111111, B = 22222222, C = 33333333, D = 44444444;
const fl = (uid, ended, extra = {}) => ({ uid, ended, block_min: 60, distance_nm: 300, score: 80, fpm: -150, type: "A320",
  dep: "EGLL", arr: "LFPG", ...extra });

test("start a team, others join with its code, and see each other", { skip }, () => {
  const sql = db(), now = Date.now();
  stats.upsertUser(sql, A, { name: "Alpha" }); stats.upsertUser(sql, B, { name: "Bravo", hidden: true });
  assert.match(teams.create(sql, A, { name: "x", tag: "FLR" }).error, /3 to 30/);
  assert.match(teams.create(sql, A, { name: "Flare Air", tag: "f" }).error, /tag/);
  const t = teams.create(sql, A, { name: "Flare Air", tag: "flr", color: "#FF7A00", about: "We fly" });
  assert.ok(t.ok && t.code.length === 8);
  assert.match(teams.create(sql, C, { name: "flare air", tag: "XX" }).error, /already/);
  assert.match(teams.join(sql, B, "nope").error, /invite code/);
  assert.equal(teams.join(sql, B, t.code.toLowerCase()).ok, true);
  assert.equal(teams.join(sql, B, t.code).already, true);
  stats.addFlights(sql, A, [fl("a1", now - 1000), fl("a2", now - 2000, { block_min: 90 })]);
  stats.addFlights(sql, B, [fl("b1", now - 3000, { block_min: 30, fpm: -90 })]);     // hidden from boards, not from the team
  stats.addFlights(sql, C, [fl("c1", now - 3000)]);                                    // not in the team
  const m = teams.mine(sql, B);
  assert.equal(m.teams.length, 1);
  assert.deepEqual({ ...m.teams[0], fids: m.teams[0].fids.sort() }, { id: t.id, name: "Flare Air", tag: "FLR", color: "#ff7a00",
    role: "member", public: true, members: 2, fids: [A, B] });
  const d = teams.detail(sql, B, t.id, { period: "month", live: [{ fid: A, callsign: "FLR1", dep: "EGLL", arr: "LFPG", alt: 30000 }] }, now);
  assert.equal(d.role, "member");
  assert.equal(d.team.code, t.code);
  assert.deepEqual(d.members.map((x) => [x.fid, x.name, x.role, x.flights, x.minutes]), [[A, "Alpha", "owner", 2, 150], [B, "Bravo", "member", 1, 30]]);
  assert.equal(d.members[0].live.callsign, "FLR1");
  assert.equal(d.members[1].live, null);
  assert.deepEqual([d.totals.flights, d.totals.minutes, d.totals.members, d.totals.flying, d.totals.smooth_fpm], [3, 180, 2, 1, 90]);
  assert.deepEqual(d.recent.map((r) => r.fid), [A, A, B]);
  assert.match(teams.detail(sql, C, t.id).error, /not in this team/);
});

test("owners and admins manage the team; members can't", { skip }, () => {
  const sql = db();
  const t = teams.create(sql, A, { name: "Squadron", tag: "SQN" });
  for (const f of [B, C, D]) teams.join(sql, f, t.code);
  assert.match(teams.update(sql, B, t.id, { name: "Mine now" }).error, /owner and admins/);
  assert.match(teams.kick(sql, B, t.id, C).error, /owner and admins/);
  assert.match(teams.role(sql, B, t.id, C, "admin").error, /owner/);
  assert.equal(teams.role(sql, A, t.id, B, "admin").ok, true);
  assert.equal(teams.update(sql, B, t.id, { name: "Squadron Two", color: "#123456", public: false, new_code: true }).ok, true);
  const d = teams.detail(sql, A, t.id);
  assert.equal(d.team.name, "Squadron Two"); assert.equal(d.team.public, false); assert.notEqual(d.team.code, t.code);
  assert.match(teams.join(sql, 55555555, t.code).error, /invite code/, "the old code stops working");
  assert.match(teams.kick(sql, B, t.id, A).error, /can't remove/);
  assert.equal(teams.kick(sql, B, t.id, C).ok, true);
  assert.deepEqual(teams.mine(sql, C).teams, []);
  assert.match(teams.remove(sql, B, t.id).error, /owner/);
  // hand it over, then the new owner deletes it
  assert.equal(teams.role(sql, A, t.id, D, "owner").ok, true);
  assert.equal(teams.detail(sql, A, t.id).role, "admin");
  assert.equal(teams.detail(sql, D, t.id).team.owner, D);
  assert.equal(teams.remove(sql, D, t.id).ok, true);
  assert.deepEqual(teams.mine(sql, A).teams, []);
});

test("an owner leaving hands the team on; the last one out closes it", { skip }, () => {
  const sql = db();
  const t = teams.create(sql, A, { name: "Pair", tag: "PR" });
  teams.join(sql, B, t.code); teams.join(sql, C, t.code);
  teams.role(sql, A, t.id, C, "admin");
  assert.equal(teams.leave(sql, A, t.id).ok, true);
  assert.equal(teams.detail(sql, C, t.id).role, "owner", "the admin takes over before an older member");
  teams.forget(sql, C);                                     // account deleted
  assert.equal(teams.detail(sql, B, t.id).role, "owner");
  assert.equal(teams.leave(sql, B, t.id).deleted, true);
  assert.match(teams.join(sql, D, t.code).error, /invite code/);
});

test("limits on how many teams you start and join", { skip }, () => {
  const sql = db();
  for (let i = 0; i < teams.MAX_OWNED; i++) assert.ok(teams.create(sql, A, { name: `Team ${i}`, tag: `T${i}` }).ok);
  assert.match(teams.create(sql, A, { name: "One more", tag: "OM" }).error, /up to/);
  const codes = [];
  for (let i = 0; i < teams.MAX_TEAMS; i++) codes.push(teams.create(sql, 10000000 + i, { name: `Other ${i}`, tag: `O${i}` }).code);
  for (const c of codes.slice(0, teams.MAX_TEAMS - teams.MAX_OWNED)) assert.ok(teams.join(sql, A, c).ok);
  assert.match(teams.join(sql, A, codes[teams.MAX_TEAMS - 1]).error, /up to/);
});

test("the team leaderboard lists public teams by their members' flying", { skip }, () => {
  const sql = db(), now = Date.now();
  const a = teams.create(sql, A, { name: "Big Team", tag: "BIG" }), b = teams.create(sql, C, { name: "Small Team", tag: "SML" });
  teams.join(sql, B, a.code);
  const hidden = teams.create(sql, D, { name: "Secret", tag: "SEC", public: false });
  stats.addFlights(sql, A, [fl("a1", now - 1000)]); stats.addFlights(sql, B, [fl("b1", now - 1000)]);
  stats.addFlights(sql, C, [fl("c1", now - 1000, { block_min: 100 })]); stats.addFlights(sql, D, [fl("d1", now - 1000, { block_min: 500 })]);
  const rows = teams.board(sql, { period: "month" }, now).rows;
  assert.deepEqual(rows.map((r) => [r.name, r.tag, r.value, r.flights, r.members]), [["Big Team", "BIG", 120, 2, 2], ["Small Team", "SML", 100, 1, 1]]);
  assert.equal(teams.board(sql, { period: "month", sort: "flights" }, now).rows[0].team, a.id);
  assert.ok(b.ok && hidden.ok);
});
