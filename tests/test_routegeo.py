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
