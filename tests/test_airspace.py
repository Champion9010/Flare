"""Flare's own control zones: how tools/build_airspace.py makes them, and what ships."""
import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import build_airspace as b  # noqa: E402

from flare.controlzones import ControlZones, OwnZones, inside
from flare.networks import Networks, VatSpy


def box(s, w, n, e):
    return [[w, s], [w, n], [e, n], [e, s], [w, s]]


def space(name, typ, ring, low=0):
    return {"properties": {"name": name, "type": typ, "lowerLimit": {"value": low, "unit": 1, "referenceDatum": 0}},
            "geometry": {"type": "Polygon", "coordinates": [ring]}}


def airport(icao, name, lat, lon, typ=3, tower=True, country="XX"):
    return {"properties": {"icaoCode": icao, "name": name, "type": typ, "country": country,
                           "frequencies": [{"type": b.TOWER}] if tower else []},
            "geometry": {"type": "Point", "coordinates": [lon, lat]}}


APTS = b.airports([airport("XXAA", "ALPHA", 50.05, 10.05), airport("XXAH", "ALPHA HOSPITAL", 50.05, 10.1, typ=7),
                   airport("XXBB", "BRAVO", 51.05, 10.05), airport("", "NO CODE", 50, 10)])


def zones(*spaces):
    return b.pick(b.from_openaip("xx", spaces, APTS))


def test_parts_of_a_zone_are_joined_and_given_to_its_airport():
    z, = zones(space("CTR ALPHA 1", 4, box(50, 10, 50.1, 10.2)), space("CTR ALPHA 2", 4, box(50.1, 10, 50.2, 10.2)),
               space("CTR ALPHA 3", 4, box(49, 9, 51, 11), low=1500))                       # doesn't reach the ground
    assert z["apt"] == "XXAA" and len(z["polys"]) == 2 and z["name"] == "CTR ALPHA"          # not the hospital's


def test_named_sectors_join_their_zone():
    z, = zones(space("NZA1_A, ALPHA INSTRUMENT SECTOR, CTR-P C", 4, box(50, 10, 50.1, 10.2)),
               space("NZA1_B, ALPHA RIVER SECTOR", 4, box(50.1, 10, 50.2, 10.2)))
    assert z["apt"] == "XXAA" and len(z["polys"]) == 2 and z["name"] == "ALPHA CTR"


def test_control_zone_before_traffic_zone_and_no_strays():
    z = zones(space("BRAVO ATZ", 13, box(51, 10, 51.1, 10.1)), space("BRAVO CTR [H24]", 4, box(51, 10, 51.2, 10.2)),
              space("ALPHA CZ", 0, box(50, 10, 50.1, 10.2)), space("ALPHA TCA", 0, box(49, 9, 51, 11)),
              space("ZBAAAP01S", 4, box(50, 10, 50.1, 10.2)), space("HUGE CTR", 4, box(45, 5, 55, 15)))
    assert sorted((x["apt"], x["name"]) for x in z) == [("XXAA", "ALPHA CZ"), ("XXBB", "BRAVO CTR")]


def test_own_country_before_the_neighbours():
    ours = b.from_openaip("xx", [space("ALPHA CTR", 4, box(50, 10, 50.1, 10.2))], APTS)
    theirs = b.from_openaip("yy", [space("CTR ALPHA", 4, box(50, 10, 50.1, 10.1))], APTS)
    assert b.pick(theirs + ours) == ours


def test_simplify_keeps_the_shape():
    line = [[50 + i / 100, 10.0] for i in range(11)] + [[50.1, 10.2], [50.0, 10.2]]
    assert b.simplify(line) == [[50.0, 10.0], [50.1, 10.0], [50.1, 10.2], [50.0, 10.2], [50.0, 10.0]]
    assert b.simplify([[50, 10], [50.00001, 10], [50, 10.00001]]) == []


def test_faa_cycle_and_fixes():
    assert b.faa_cycle(dt.date(2026, 12, 23)) == dt.date(2026, 11, 26)
    assert b.faa_cycle(dt.date(2026, 12, 24)) == dt.date(2026, 12, 24)
    got = b.apply_fixes([{"apt": "XXAA"}, {"apt": "XXBB"}],
                        {"XXAA": None, "XXCC": {"name": "C", "polys": [[[1, 1], [2, 1], [2, 2]]], "source": "AIP"}})
    assert [z["apt"] for z in got] == ["XXBB", "XXCC"] and len(got[1]["polys"][0]) == 4


def test_what_ships():
    own = OwnZones()
    for icao, pos, whose, by in (("BIKF", (63.985, -22.605), "BIKF", "openAIP"), ("BIRK", (64.13, -21.94), "BIRK", "openAIP"),
                                 ("EGLL", (51.47, -0.46), "EGLL", "openAIP"), ("CYYZ", (43.68, -79.63), "CYYZ", "openAIP"),
                                 ("KJFK", (40.64, -73.78), "KJFK", "FAA"), ("PANC", (61.17, -150.0), "KANC", "FAA")):
        z = own.get(icao, pos)
        assert z and z.airport == whose and z.by == by and any(inside(*pos, p) for p in z.polys), icao
    assert own.get("LFPG", (49.01, 2.55)).name == "CTR PARIS"                               # shared with Orly
    assert own.get("ZZZZ", (0.0, -30.0)) is None and len(own._by_apt) > 2500


def test_towers_on_the_map(tmp_path):
    (tmp_path / "networks").mkdir()
    old = tmp_path / "networks" / "vatglasses-towers.json"
    old.write_text("{}")
    spy = VatSpy()
    spy.airports = {"LFPG": (49.01, 2.55, "Paris CDG"), "LFPO": (48.72, 2.38, "Paris Orly"), "ZZZZ": (0.0, -30.0, "Sea")}
    n = Networks(tmp_path, control_zones=ControlZones(lambda: [], lambda: []))
    z = n.tower_zones([{"callsign": c + "_TWR", "kind": "TWR"} for c in ("LFPG", "LFPO", "ZZZZ")], spy)
    assert set(z) == {"LFPG"} and z["LFPG"]["airports"] == ["LFPG", "LFPO"] and z["LFPG"]["by"] == "openAIP" and z["LFPG"]["real"]
    assert not old.exists()
