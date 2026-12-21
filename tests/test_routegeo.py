"""The map's route geometry (flare/web/js/routegeo.js): fly-by and fly-over turns, runway-anchored procedures."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parent.parent / "flare" / "web" / "js" / "routegeo.js"
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="node not installed")


def run(tmp_path, expr: str):
    f = tmp_path / "rg.js"
    f.write_text(f"const G = require({json.dumps(str(JS))});\nconsole.log(JSON.stringify({expr}));", encoding="utf-8")
    out = subprocess.run(["node", str(f)], capture_output=True, text=True, encoding="utf-8", check=True).stdout
    return json.loads(out)


def test_turn_radius_is_realistic(tmp_path):
    r = run(tmp_path, "[G.rgTurnRadius(210), G.rgTurnRadius(250), G.rgTurnRadius(90)]")
    assert 1.2 < r[0] < 1.6 and 1.7 < r[1] < 2.2 and r[2] < 0.3


def test_fly_by_cuts_the_corner(tmp_path):
    # a 90° right turn at (0, 0.2): east, then south
    res = run(tmp_path, """(() => {
      const pts = [{lat: 0, lon: 0}, {lat: 0, lon: 0.2}, {lat: -0.2, lon: 0.2}];
      const p = G.smoothPath(pts, {radius: 2});
      const corner = [0, 0.2];
      return {n: p.length, start: p[0], end: p[p.length - 1], closest: Math.min(...p.map((q) => G.rgDist(q, corner))),
              maxLat: Math.max(...p.map((q) => q[0])), maxLon: Math.max(...p.map((q) => q[1]))};
    })()""")
    assert res["n"] > 6 and res["start"] == [0, 0] and res["end"] == [-0.2, 0.2]
    # with a 2 nm radius the path passes 2·(√2−1) ≈ 0.83 nm inside the corner, and never beyond it
    assert 0.7 < res["closest"] < 0.95
    assert res["maxLat"] <= 1e-6 and res["maxLon"] <= 0.2 + 1e-6


def test_fly_over_passes_the_fix_then_turns(tmp_path):
    res = run(tmp_path, """(() => {
      const pts = [{lat: 0, lon: 0}, {lat: 0, lon: 0.2, flyover: true}, {lat: -0.2, lon: 0.2}];
      const p = G.smoothPath(pts, {radius: 2});
      const corner = [0, 0.2];
      return {overFix: Math.min(...p.map((q) => G.rgDist(q, corner))), maxLon: Math.max(...p.map((q) => q[1])),
              end: p[p.length - 1]};
    })()""")
    assert res["overFix"] < 0.01                # it flies over the fix
    assert res["maxLon"] > 0.2 + 0.02           # and swings wide past it before coming back
    assert res["end"] == [-0.2, 0.2]


def test_straight_legs_stay_straight(tmp_path):
    res = run(tmp_path, "G.smoothPath([{lat: 0, lon: 0}, {lat: 0, lon: 1}, {lat: 0, lon: 2}], {radius: 2})")
    assert res == [[0, 0], [0, 1], [0, 2]]


def test_short_legs_tighten_the_turn(tmp_path):
    # legs of ~0.6 nm with a 2 nm radius: the turn still starts on the leg, never before the previous fix
    res = run(tmp_path, """(() => {
      const pts = [{lat: 0, lon: 0}, {lat: 0, lon: 0.01}, {lat: -0.01, lon: 0.01}];
      const p = G.smoothPath(pts, {radius: 2});
      return p.every((q) => q[1] >= -1e-9 && q[1] <= 0.01 + 1e-9 && q[0] <= 1e-9 && q[0] >= -0.01 - 1e-9);
    })()""")
    assert res is True


def test_sid_starts_down_the_runway_and_turns_towards_the_first_fix(tmp_path):
    # runway 27 (heading 270) at (51.47, -0.43), 12000 ft; the SID's first fix is to the north-west
    res = run(tmp_path, """(() => {
      const proc = {kind: "sid", points: [["EGLL", 51.47, -0.46], ["FIX1", 51.60, -0.70], ["FIX2", 51.75, -0.70]]};
      const rwy = {lat: 51.47, lon: -0.43, heading: 270, length_ft: 12000};
      const {fixes, course} = G.procedureFixes(proc, rwy, "EGLL");
      const p = G.smoothPath(fixes, {radius: 1.6, course});
      return {course, first: p[0], idents: fixes.map((f) => f.ident), p2: p[1], end: p[p.length - 1],
              hdg01: G.rgBearing(p[0], p[1])};
    })()""")
    assert res["course"] == 270 and res["first"] == [51.47, -0.43]
    assert res["idents"] == ["", "", "FIX1", "FIX2"]        # the airport point is replaced by the runway
    assert abs(res["hdg01"] - 270) < 0.5                     # first down the runway
    assert res["end"] == [51.75, -0.7]


def test_star_ends_on_a_final_approach(tmp_path):
    res = run(tmp_path, """(() => {
      const proc = {kind: "star", points: [["ENTRY", 51.9, -0.1], ["LAST", 51.6, -0.2], ["EGLL", 51.47, -0.46]]};
      const rwy = {lat: 51.477, lon: -0.485, heading: 90, length_ft: 12000};
      const {fixes} = G.procedureFixes(proc, rwy, "EGLL");
      const p = G.smoothPath(fixes, {radius: 1.6});
      const n = p.length;
      return {idents: fixes.map((f) => f.ident), end: p[n - 1], lastHdg: G.rgBearing(p[n - 2], p[n - 1])};
    })()""")
    assert res["idents"] == ["ENTRY", "LAST", "", "", ""]   # base leg, final approach fix, then the threshold
    assert res["end"] == [51.477, -0.485]
    assert abs(res["lastHdg"] - 90) < 1                    # lined up with the runway


def test_without_a_runway_the_procedure_is_kept(tmp_path):
    res = run(tmp_path, """G.procedureFixes({kind: "sid", points: [["EGLL", 51.47, -0.46], ["A", 51.5, -0.5, {"fo": 1}]]}, null, "EGLL")""")
    assert [f["ident"] for f in res["fixes"]] == ["EGLL", "A"] and res["fixes"][1]["flyover"] is True and res["course"] is None


def test_ils_feather(tmp_path):
    res = run(tmp_path, """(() => { const f = G.ilsFeather({lat: 0, lon: 0, heading: 90}, 10, 2.5);
      return {n: f.length, far: G.rgDist(f[0], f[1]), notch: G.rgDist(f[0], f[2]), side: G.rgBearing(f[0], f[2])}; })()""")
    assert res["n"] == 5 and abs(res["far"] - 10) < 0.01 and abs(res["notch"] - 8.8) < 0.01 and abs(res["side"] - 270) < 0.1


def test_star_from_straight_ahead_needs_no_base_leg(tmp_path):
    res = run(tmp_path, """G.procedureFixes({kind: "star", points: [["LAST", 51.477, -0.9]]},
        {lat: 51.477, lon: -0.485, heading: 90, length_ft: 12000}, "EGLL").fixes.length""")
    assert res == 3


# ---- time to the destination (the flight card's estimated on-blocks time) ----
# A long oceanic leg with a dog-leg: KJFK -> 40N060W -> 32N030W -> GCTS, ~3,000 nm along the route.
LEG = "[[40.64, -73.78], [40, -60], [32, -30], [28.04, -16.57]]"


def test_time_to_go_follows_the_route_not_the_great_circle(tmp_path):
    r = run(tmp_path, f"""(() => {{ const route = {LEG}, here = [40.3, -66];
      const direct = G.rgDist(here, route[3]), along = G.rgRouteLeft(route, here);
      const t = G.rgTimeToGo({{here, dest: route[3], gs: 480, alt: 37000, route}});
      return {{direct, along, nm: t.nm, mins: t.secs / 60, src: t.src}}; }})()""")
    assert r["src"] == "route"
    assert r["along"] > r["direct"] + 10                  # the route is longer than straight there
    assert abs(r["nm"] - r["along"]) < 0.01
    # the descent is flown slower than cruise, so it's more than distance / ground speed
    assert r["mins"] > r["along"] / 480 * 60 + 5


def test_time_to_go_uses_the_simbrief_planned_times(tmp_path):
    """With a SimBrief nav log the estimate is the planned time left from here (forecast winds, the slow descent),
    like the aircraft's FMS, not the current ground speed with a cruise tailwind carried all the way down."""
    r = run(tmp_path, f"""(() => {{ const route = {LEG};
      const navlog = [{{lat: 40, lon: -60, time_total: 3600}}, {{lat: 32, lon: -30, time_total: 3600 + 4 * 3600}},
                      {{lat: 28.04, lon: -16.57, time_total: 3600 + 6 * 3600}}];
      const half = [36, -45];                              // halfway along the middle leg
      const t = G.rgTimeToGo({{here: half, dest: route[3], gs: 600, alt: 37000, route, navlog}});
      const off = G.rgTimeToGo({{here: [10, -45], dest: route[3], gs: 600, alt: 37000, route, navlog}});
      const elsewhere = G.rgTimeToGo({{here: half, dest: [38.78, -9.13], gs: 600, alt: 37000, route, navlog}});
      return {{hrs: t.secs / 3600, src: t.src, off: off.src, elsewhere: elsewhere.src}}; }})()""")
    assert r["src"] == "plan" and abs(r["hrs"] - 4.0) < 0.15     # 2 h left on this leg + 2 h on the last one
    assert r["off"] == "direct"                                # 600+ nm off the plan: straight there
    assert r["elsewhere"] == "direct"                          # diverting: the plan doesn't count


def test_time_to_go_needs_a_ground_speed_without_a_plan(tmp_path):
    r = run(tmp_path, f"G.rgTimeToGo({{here: [40.3, -66], dest: [28.04, -16.57], gs: 0, route: {LEG}}})")
    assert r is None
