"""Taxi routes from an ATC clearance, on a small made-up airport.

    runway 09/27 along lat 0 (lon 0 .. 0.03), 45 m wide
    A: parallel taxiway at lat 0.002        B: parallel taxiway at lat 0.004
    W3: A -> runway at lon 0               W4: A -> runway at lon 0.03
    C1: B -> A -> runway at lon 0.01        D: B -> A at lon 0.02
    an unnamed taxilane from a stand at (0.006, 0.02) down to B
"""
import pytest

from flare.taxi import find_route, parse_clearance

LONS = [0.0, 0.01, 0.02, 0.03]
LAYOUT = {
    "taxiways": [
        ["A", [[0.002, x] for x in LONS]],
        ["B", [[0.004, x] for x in LONS]],
        ["W3", [[0.002, 0.0], [0.0, 0.0]]],
        ["W4", [[0.002, 0.03], [0.0, 0.03]]],
        ["C1", [[0.004, 0.01], [0.002, 0.01], [0.0, 0.01]]],
        ["D", [[0.004, 0.02], [0.002, 0.02]]],
        ["", [[0.006, 0.02], [0.004, 0.02]]],
    ],
    "runways": [["09/27", [[0.0, 0.0], [0.0, 0.03]], 45.0]],
}
STAND = [0.0062, 0.02]
HOLD_LAT = (22.5 + 45) / 111_320          # holding point: 45 m back from the runway edge


def test_parse_clearance():
    assert parse_clearance("S, D, T, A, V hold W3") == (["S", "D", "T", "A", "V"], "W3")
    assert parse_clearance("taxi via s d t a v holding point w3") == (["S", "D", "T", "A", "V"], "W3")
    assert parse_clearance("A B1 hold short 04L") == (["A", "B1"], "04L")
    assert parse_clearance("B > C1 > A") == (["B", "C1", "A"], None)


def test_route_from_the_stand_follows_the_clearance_and_holds_short():
    r = find_route([LAYOUT], "B C1 A hold W3", start=STAND)
    assert r["route"] == ["B", "C1", "A", "W3"] and r["hold"] == "W3"
    path = r["path"]
    assert path[0] == STAND and [0.004, 0.02] in path          # down the taxilane onto B
    assert [0.004, 0.01] in path and [0.002, 0.01] in path     # B west to C1, C1 down to A
    assert [0.002, 0.0] in path                                # A west to W3
    end = path[-1]
    assert end[1] == 0.0 and end[0] == pytest.approx(HOLD_LAT, abs=2e-6)   # stops at W3's holding point


def test_turns_the_right_way_onto_each_taxiway():
    path = find_route([LAYOUT], "B D A W4", start=STAND)["path"]
    assert [0.004, 0.0] not in path and [0.002, 0.03] in path  # D then east on A to W4
    assert path[-1][1] == 0.03 and path[-1][0] == pytest.approx(HOLD_LAT, abs=2e-6)


def test_last_taxiway_to_a_runway_holds_short_without_being_told():
    path = find_route([LAYOUT], "B C1", start=STAND)["path"]
    assert path[-1][1] == 0.01 and path[-1][0] == pytest.approx(HOLD_LAT, abs=2e-6)


def test_hold_short_of_a_runway_by_name():
    r = find_route([LAYOUT], "B C1 A W3 hold short 09", start=STAND)
    assert r["path"][-1][0] == pytest.approx(HOLD_LAT, abs=2e-6) and r["route"] == ["B", "C1", "A", "W3"]


def test_ends_at_the_far_end_of_a_taxiway_that_doesnt_reach_a_runway():
    path = find_route([LAYOUT], "B", start=[0.0041, 0.011])["path"]
    assert path[-1] in ([0.004, 0.0], [0.004, 0.03])


def test_without_an_aircraft_it_starts_on_the_first_taxiway():
    path = find_route([LAYOUT], "D A W4")["path"]
    assert path[0][1] == 0.02 and path[-1][1] == 0.03                   # from D, east on A, down W4


def test_tiles_overlap_and_errors():
    assert find_route([LAYOUT, LAYOUT], "B C1 A hold W3", start=STAND)["path"][-1][1] == 0.0   # duplicates ignored
    assert "Z9" in find_route([LAYOUT], "B Z9", start=STAND)["error"]
    assert "error" in find_route([LAYOUT], "W3 W4", start=STAND)          # they don't meet
    assert "error" in find_route([{}], "A")
    far = find_route([LAYOUT], "D A W4", start=[1.0, 1.0])                 # not near a taxiway: from the first one
    assert far["path"][0][1] == 0.02 and far["path"][-1][1] == 0.03


def test_ground_uses_the_cached_airport_layout(tmp_path):
    import json

    from flare.ground import Ground
    g = Ground(tmp_path, runways=lambda: None, fetch=lambda q: (_ for _ in ()).throw(OSError("offline")))
    x, y = Ground.tile_xy(0.002, 0.015)
    (tmp_path / "ground").mkdir()
    (tmp_path / "ground" / f"12_{x}_{y}.json").write_text(json.dumps(LAYOUT), encoding="utf-8")
    r = g.taxi_route("B C1 A hold W3", 0.002, 0.015, start=STAND)
    assert r["path"][0] == STAND and r["path"][-1][1] == 0.0      # neighbouring tiles offline: still routes


# holding points: H1 on W3 (part of the taxiway, 100 m north of the runway), and N9 on A
HOLDS = {**LAYOUT, "taxiways": [t if t[0] != "W3" else ["W3", [[0.002, 0.0], [0.0009, 0.0], [0.0, 0.0]]] for t in LAYOUT["taxiways"]],
         "holds": [["H1", 0.0009, 0.0], ["N9", 0.002, 0.005]]}


def test_stops_at_the_real_holding_point_before_the_runway():
    r = find_route([HOLDS], "B C1 A W3", start=STAND)
    assert r["path"][-1] == [0.0009, 0.0] and r["hold"] == "H1"
    r = find_route([HOLDS], "B C1 A W3 hold short 09", start=STAND)
    assert r["path"][-1] == [0.0009, 0.0] and r["hold"] == "H1 · 09"


def test_hold_at_a_named_holding_point():
    r = find_route([HOLDS], "B C1 A hold N9", start=STAND)
    assert r["route"] == ["B", "C1", "A"] and r["hold"] == "N9" and r["path"][-1] == [0.002, 0.005]
    assert "error" in find_route([HOLDS], "B hold N9", start=STAND)        # N9 isn't on B
