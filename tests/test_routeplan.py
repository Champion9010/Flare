"""Other pilots' filed routes turned into points for the map (routeplan.py)."""
import json
import sqlite3
import threading
import urllib.request

from flare.detector import LandingDetector
from flare.networks import FEEDS, VATSPY_DAT, VATSPY_GEOJSON, Networks
from flare.routeplan import DfdNavdata, Navdata, RoutePlans, XPlaneNavdata, _coord, resolve, words, xplane_files
from flare.server import Engine, Hub, serve
from flare.storage import Logbook

EGLL, LFPG = (51.4775, -0.4614, "EGLL"), (49.0097, 2.5478, "LFPG")


class FakeNav(Navdata):
    name = "Fake"
    FIX = {"BPK": [(51.75, -0.10)], "DVR": [(51.16, 1.36), (-30.0, 150.0)], "KONAN": [(51.13, 2.0)],
           "MID": [(51.05, -0.62)], "XAMAN": [(50.8, 2.2)]}
    AWY = {"UL9": [(("BPK", 51.75, -0.10), ("DVR", 51.16, 1.36)), (("DVR", 51.16, 1.36), ("KONAN", 51.13, 2.0)),
                   (("KONAN", 51.13, 2.0), ("XAMAN", 50.8, 2.2))]}

    def fixes(self, idents):
        return {i: self.FIX[i] for i in idents if i in self.FIX}

    def airway(self, name):
        return self.AWY.get(name, [])


def test_words_drop_speeds_levels_and_procedures_markers():
    assert words("N0450F350 BPK7G BPK/N0460F370 DCT UL9 KONAN DCT 50N020W 4530N/01020E") == \
        ["BPK7G", "BPK", "UL9", "KONAN", "50N020W", "4530N/01020E"]


def test_coordinates():
    assert _coord("50N020W") == (50, -20)
    assert _coord("5030N02015W") == (50.5, -20.25)
    la, lo = _coord("4530N/01020E")
    assert (la, round(lo, 3)) == (45.5, 10.333)
    assert _coord("5020N") == (50, -20) and _coord("50N50") == (50, -150)   # ARINC 424 short forms
    assert _coord("BPK") is None and _coord("UL9") is None


def test_resolve_follows_airways_and_skips_unknowns():
    pts = resolve("BPK7G BPK UL9 XAMAN DCT LFPG", EGLL, LFPG, FakeNav())
    assert [p[2] for p in pts] == ["EGLL", "BPK", "DVR", "KONAN", "XAMAN", "LFPG"]
    assert pts[2][:2] == [51.16, 1.36]                                      # the DVR near the route, not Australia's


def test_resolve_without_navdata_keeps_ends_and_coordinates():
    pts = resolve("BPK 50N010W 51N020W", EGLL, None, None)
    assert [p[2] for p in pts] == ["EGLL", "50N010W", "51N020W"]
    assert resolve("", EGLL, LFPG, None) == [list(EGLL), list(LFPG)]


def test_routeplans_cache_and_source():
    rp = RoutePlans(xplane_roots=lambda: [], dfd_files=lambda: [])
    rp._nav, rp._nav_at = FakeNav(), 1e18
    d = rp.get("BPK UL9 KONAN", EGLL, LFPG)
    assert d["source"] == "Fake" and d["fixes"] == 3 and rp.get("BPK UL9 KONAN", EGLL, LFPG) is d
    assert rp.get("", EGLL, LFPG)["source"] is None


def test_xplane_navdata(tmp_path):
    d = tmp_path / "X-Plane 12" / "Custom Data"
    d.mkdir(parents=True)
    (d / "earth_fix.dat").write_text("I\n1101 Version\n\n 51.750000   -0.100000 BPK  ENRT EG 2048\n"
                                     " 51.130000    2.000000 KONAN ENRT EB 2048\n 50.800000    2.200000 XAMAN ENRT LF 2048\n99\n")
    (d / "earth_nav.dat").write_text("I\n1150 Version\n3  51.16000000  1.36000000 0 11495 130 0.0 DVR ENRT EG DOVER VOR/DME\n99\n")
    (d / "earth_awy.dat").write_text("I\n1100 Version\nBPK EG 11 DVR EG 3 N 2 245 460 UL9\n"
                                     "DVR EG 3 KONAN EB 11 N 2 245 460 UL9-L9\nKONAN EB 11 XAMAN LF 11 N 2 245 460 UL9\n99\n")
    files = xplane_files([tmp_path / "X-Plane 12"])
    nav = XPlaneNavdata(files)
    assert nav.fixes({"DVR", "NOPE"}) == {"DVR": [(51.16, 1.36)]}
    assert [p[2] for p in resolve("BPK UL9 XAMAN", EGLL, LFPG, nav)] == ["EGLL", "BPK", "DVR", "KONAN", "XAMAN", "LFPG"]
    assert len(nav.airway("L9")) == 1


def test_dfd_navdata(tmp_path):
    p = tmp_path / "nd.db3"
    con = sqlite3.connect(p)
    con.execute("CREATE TABLE tbl_enroute_waypoints (waypoint_identifier, waypoint_latitude, waypoint_longitude)")
    con.execute("CREATE TABLE tbl_vhfnavaids (vor_identifier, vor_latitude, vor_longitude)")
    con.execute("CREATE TABLE tbl_enroute_airways (area_code, route_identifier, seqno, waypoint_identifier, "
                "waypoint_latitude, waypoint_longitude, waypoint_description_code)")
    con.executemany("INSERT INTO tbl_enroute_waypoints VALUES (?, ?, ?)", [("BPK", 51.75, -0.1), ("KONAN", 51.13, 2.0),
                                                                           ("XAMAN", 50.8, 2.2)])
    con.execute("INSERT INTO tbl_vhfnavaids VALUES ('DVR', 51.16, 1.36)")
    con.executemany("INSERT INTO tbl_enroute_airways VALUES ('EUR', 'UL9', ?, ?, ?, ?, ?)",
                    [(10, "BPK", 51.75, -0.1, "E  "), (20, "DVR", 51.16, 1.36, "V  "), (30, "KONAN", 51.13, 2.0, "E  "),
                     (40, "XAMAN", 50.8, 2.2, "EE ")])
    con.commit()
    con.close()
    nav = DfdNavdata(p)                                                     # no NDB table in this one: still works
    assert nav.fixes({"DVR"}) == {"DVR": [(51.16, 1.36)]}
    assert [p[2] for p in resolve("BPK UL9 XAMAN", EGLL, LFPG, nav)] == ["EGLL", "BPK", "DVR", "KONAN", "XAMAN", "LFPG"]


DAT = """[Airports]
EGLL|London Heathrow|51.4775|-0.4614|LHR|EGTT|0
LFPG|Paris Charles de Gaulle|49.0097|2.5478|CDG|LFFF|0
"""
VATSIM = {"pilots": [{"callsign": "BAW304", "latitude": 51.5, "longitude": -0.2, "altitude": 9000, "heading": 120,
                      "groundspeed": 300, "flight_plan": {"aircraft_short": "A320", "departure": "EGLL", "arrival": "LFPG",
                                                         "route": "BPK UL9 XAMAN"}}], "controllers": []}


def test_route_endpoint(tmp_path):
    def fetch(url):
        if url == VATSPY_DAT:
            return DAT.encode()
        if url == VATSPY_GEOJSON:
            return b'{"features": []}'
        if url == FEEDS["vatsim"]:
            return json.dumps(VATSIM).encode()
        raise OSError("blocked")
    lb = Logbook(tmp_path / "l.db")
    hub = Hub()
    eng = Engine(iter(()), LandingDetector(), lb, hub)
    eng.networks = Networks(tmp_path, fetch=fetch)
    assert "route" not in eng.networks.online("vatsim")["pilots"][0]       # not sent with every aircraft
    eng.routeplans = RoutePlans(xplane_roots=lambda: [], dfd_files=lambda: [])
    eng.routeplans._nav, eng.routeplans._nav_at = FakeNav(), 1e18
    srv = serve(eng, lb, hub, "127.0.0.1", 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        d = json.load(urllib.request.urlopen(base + "/api/net/vatsim/route/BAW304"))
        assert [p[2] for p in d["points"]] == ["EGLL", "BPK", "DVR", "KONAN", "XAMAN", "LFPG"] and d["source"] == "Fake"
        assert json.load(urllib.request.urlopen(base + "/api/net/vatsim/route/NOBODY"))["points"] == []
        assert json.load(urllib.request.urlopen(base + "/api/net/flare/route/abc"))["points"] == []
    finally:
        srv.shutdown()
