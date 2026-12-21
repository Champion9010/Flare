"""Real control zones for the towers on the map, from Navigraph's or X-Plane's navdata."""
import math
import sqlite3

from flare.controlzones import ControlZones, from_atc_dat, inside, outline
from flare.networks import Networks, VatSpy

COLS = ("airspace_center, airspace_type, airspace_classification, multiple_code, controlled_airspace_name, lower_limit, "
        "seqno, boundary_via, latitude, longitude, arc_origin_latitude, arc_origin_longitude, arc_distance")
AIRPORTS = {"BIKF": (63.985, -22.605, "Keflavik"), "BIRK": (64.13, -21.94, "Reykjavik"), "KAAA": (40.0, -80.0, "Alpha"),
            "KBBB": (40.0, -79.8, "Bravo"), "XXSM": (64.0, -22.5, "Inside Keflavik's")}


def square(apt, typ, cls, code, name, low, s, w, n, e):
    pts = [(s, w), (n, w), (n, e), (s, e)]
    return [(apt, typ, cls, code, name if i == 0 else None, low if i == 0 else None, 10 * (i + 1),
             "GE" if i == 3 else "G ", la, lo, None, None, None) for i, (la, lo) in enumerate(pts)]


def dfd(tmp_path):
    path = tmp_path / "navdata-active.db3"
    con = sqlite3.connect(path)
    for t in ("tbl_pe_stars", "tbl_pf_iaps"):
        con.execute(f"CREATE TABLE {t} (x)")
    con.execute(f"CREATE TABLE tbl_uc_controlled_airspace ({COLS})")
    rows = [  # a strip with a round end, like Keflavik's
        ("BIKF", "M", "D", None, "KEFLAVIK CTR", "GND", 10, "G ", 64.15, -22.3, None, None, None),
        ("BIKF", "M", "D", None, None, None, 20, "R ", 63.82, -22.6, 63.985, -22.6, 9.9),
        ("BIKF", "M", "D", None, None, None, 30, "GE", 64.15, -22.6, None, None, None),
        ("BIRK", "M", "D", None, "REYKJAVIK CTR", "GND", 10, "CE", None, None, 64.13, -21.94, 6.0)]
    rows += square("BIRK", "X", None, "Z", "FAXI TMA", "01000", 63, -24, 65, -20)              # not a control zone
    rows += square("BIRK", "M", "D", "B", "REYKJAVIK CTR 2", "01500", 63, -24, 65, -20)        # doesn't reach the ground
    rows += square("KAAA", "D", "B", "A", "ALPHA", "GND", 39.9, -80.1, 40.1, -79.9)
    rows += square("KAAA", "D", "B", "B", "ALPHA", "GND", 39.9, -79.9, 40.1, -79.7)            # over Bravo
    rows += square("KAAA", "D", "B", "Z", "ALPHA", "GND", 39, -81, 41, -79)
    con.executemany(f"INSERT INTO tbl_uc_controlled_airspace ({COLS}) VALUES ({','.join('?' * 13)})", rows)
    con.commit()
    con.close()
    return path


def nm(a, b):
    return math.hypot((a[0] - b[0]) * 60, (a[1] - b[1]) * 60 * math.cos(math.radians(a[0])))


def test_outline_arcs_and_circles():
    c = (50.0, 10.0)
    circle = outline([("CE", None, None, *c, 5.0)])
    assert circle[0] == circle[-1] and all(abs(nm(c, p) - 5) < 0.05 for p in circle)
    north, south = (50 + 5 / 60, 10.0), (50 - 5 / 60, 10.0)
    east = outline([("R ", *north, *c, 5.0), ("GE", *south, None, None, None)])
    west = outline([("L ", *north, *c, 5.0), ("GE", *south, None, None, None)])
    assert min(p[1] for p in east) == 10.0 and max(p[1] for p in east) > 10.1        # clockwise from north: the east side
    assert max(p[1] for p in west) == 10.0 and min(p[1] for p in west) < 9.9
    assert outline([("CE", None, None, None, None, None)]) == [] and outline([]) == []


def test_zones_from_navigraph(tmp_path):
    path = dfd(tmp_path)
    cz = ControlZones(lambda: [path], lambda: [])
    get = lambda i: cz.get(i, AIRPORTS[i])           # noqa: E731
    kef, rek = get("BIKF"), get("BIRK")
    assert kef.name == "KEFLAVIK CTR" and inside(*AIRPORTS["BIKF"][:2], kef.polys[0])
    assert min(p[1] for p in kef.polys[0]) < -22.9                                    # bulges out west round the arc
    assert rek.name == "REYKJAVIK CTR" and len(rek.polys) == 1                        # no TMA, nothing above the ground
    assert get("XXSM").airport == "BIKF"                                              # inside a neighbour's zone
    # class B: each airport gets the surface area it's in, never the outline of every shelf
    assert max(p[1] for p in get("KAAA").polys[0]) == -79.9 and min(p[1] for p in get("KBBB").polys[0]) == -79.9
    assert cz.get("ZZZZ") is None and cz.get("ZZZZ", (0, 0)) is None
    assert ControlZones(lambda: [], lambda: []).get("BIKF", AIRPORTS["BIKF"]) is None


ATC = """A
1000
ATCFILE

CONTROLLER
NAME KEFLAVIK
FACILITY_ID BIKF
ROLE twr
ICAO BIKF
FREQ 11830
AIRSPACE_POLYGON_BEGIN 0 3000
POINT 63.8 -22.9
POINT 64.2 -22.9
POINT 64.2 -22.3
AIRSPACE_POLYGON_END
CONTROLLER_END
CONTROLLER
NAME FAXI
FACILITY_ID BIRK
ROLE tracon
AIRSPACE_POLYGON_BEGIN 0 24500
POINT 63 -24
POINT 65 -24
POINT 65 -20
AIRSPACE_POLYGON_END
CONTROLLER_END
"""


def test_zones_from_xplane(tmp_path):
    f = tmp_path / "xp" / "Resources" / "default scenery" / "1200 atc data" / "Earth nav data" / "atc.dat"
    f.parent.mkdir(parents=True)
    f.write_text(ATC)
    ps = from_atc_dat(f)
    assert [(p.airport, len(p.points)) for p in ps] == [("BIKF", 4)]                  # towers only
    cz = ControlZones(lambda: [], lambda: [tmp_path / "xp"])
    assert cz.get("BIKF").name == "KEFLAVIK" and cz.get("BIRK") is None


def test_online_towers(tmp_path):
    """The real zone first, then VATSIM's own tower outline, then one drawn from the runways."""
    from flare.runways import BUNDLED_DEMO, RunwayDB
    spy = VatSpy("", None, {"features": [
        {"properties": {"id": "YBAS", "prefix": ["AS"], "suffix": "TWR", "name": "Alice Tower"},
         "geometry": {"type": "MultiPolygon", "coordinates": [[[[133, -24], [134, -24], [134, -23], [133, -24]]]]}},
        {"properties": {"id": "EGLL", "prefix": ["EGLL"], "name": "Heathrow Director"},
         "geometry": {"type": "Polygon", "coordinates": [[[0, 51], [1, 51], [1, 52], [0, 51]]]}}]})
    spy.airports = dict(AIRPORTS)
    path = dfd(tmp_path)
    n = Networks(tmp_path, runways=lambda: RunwayDB.load(BUNDLED_DEMO), control_zones=ControlZones(lambda: [path], lambda: []),
                 airspace=ControlZones(lambda: [], lambda: []))
    atc = [{"callsign": c, "kind": c.rsplit("_", 1)[1]} for c in
           ("BIKF_TWR", "XXSM_TWR", "BIRK_TWR", "BIRK_E_TWR", "BIRK_GND", "AS_TWR", "EGLL_S_TWR", "AAA_TWR", "ZZZZ_TWR")]
    z = n.tower_zones(atc, spy)
    assert set(z) == {"BIKF", "BIRK", "AS", "EGLL", "AAA"}
    assert z["BIKF"]["airports"] == ["BIKF", "XXSM"] and z["BIKF"]["name"] == "KEFLAVIK CTR"   # one zone, both towers
    assert z["BIRK"]["real"] and z["BIRK"]["airports"] == ["BIRK"] and z["AAA"]["name"] == "ALPHA"
    assert z["AS"]["name"] == "Alice Tower" and z["AS"]["polys"][0][0] == [-24, 133]           # lat, lon
    assert not z["EGLL"]["real"] and len(z["EGLL"]["polys"][0]) == 73                          # an approach area isn't its tower's
