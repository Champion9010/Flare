"""STARs, transitions and VIAs from the AIRAC: X-Plane CIFP + fix files, MSFS facility data, and what the map draws."""
import ctypes
import json
import struct

from flare import procedures
from flare.app import AppContext as App
from flare.sources import simconnect
from flare.sources.control import Command

KMIA = """RWY:RW12,     ,     ,00008,     ,IMIA,1,   ;N25475472,W080165790,0000;
RWY:RW30,     ,     ,00009,     ,     , ,   ;N25470000,W080150000,0000;
STAR:010,1,BNFSH3,ALESO,ALESO,K7,E,A,E   , ,   ,IF, , , , , ,      ,    ,    ,    ,    , ,     ,     ,     , ,   ,    ,   , , , , , , , , ;
STAR:020,1,BNFSH3,ALESO,BNFSH,K7,E,A,E   , ,   ,TF, , , , , ,      ,    ,    ,    ,    , ,     ,     ,     , ,   ,    ,   , , , , , , , , ;
STAR:010,2,BNFSH3,ALL,BNFSH,K7,E,A,E   , ,   ,IF, , , , , ,      ,    ,    ,    ,    , ,     ,     ,     , ,   ,    ,   , , , , , , , , ;
STAR:020,2,BNFSH3,ALL,FISHN,K7,P,C,E   , ,   ,TF, , , , , ,      ,    ,    ,    ,    , ,     ,     ,     , ,   ,    ,   , , , , , , , , ;
STAR:010,3,BNFSH3,RW12,FISHN,K7,P,C,E   , ,   ,IF, , , , , ,      ,    ,    ,    ,    , ,     ,     ,     , ,   ,    ,   , , , , , , , , ;
STAR:020,3,BNFSH3,RW12,DORAL,K7,P,C,E   , ,   ,TF, , , , , ,      ,    ,    ,    ,    , ,     ,     ,     , ,   ,    ,   , , , , , , , , ;
STAR:030,3,BNFSH3,RW12,,  , , ,    , ,   ,VM, , , , , ,      ,    ,    ,    ,    , ,     ,     ,     , ,   ,    ,   , , , , , , , , ;
STAR:010,3,BNFSH3,RW30,FISHN,K7,P,C,E   , ,   ,IF, , , , , ,      ,    ,    ,    ,    , ,     ,     ,     , ,   ,    ,   , , , , , , , , ;
STAR:020,3,BNFSH3,RW30,OCEAN,K7,P,C,E   , ,   ,TF, , , , , ,      ,    ,    ,    ,    , ,     ,     ,     , ,   ,    ,   , , , , , , , , ;
APPCH:010,A,I12,BIG,BIG,K7,D, ,V  A, ,   ,IF, , , , , ,      ,    ,    ,    ,    , ,     ,     ,     , ,   ,    ,   , , , , , ,0,D,S;
APPCH:020,A,I12,BIG,DORAL,K7,P,C,E  A, ,   ,TF, , , , , ,      ,    ,    ,    ,    , ,     ,     ,     , ,   ,    ,   , , , , , ,0,D,S;
APPCH:010,I,I12, ,DORAL,K7,P,C,E  I, ,   ,IF, , , , , ,      ,    ,    ,    ,    , ,     ,     ,     , ,   ,    ,   , , , , , ,0,D,S;
APPCH:020,I,I12, ,RW12,K7,P,G,G  M, ,   ,CF, , , , , ,      ,    ,    ,    ,    , ,     ,     ,     , ,   ,    ,   , , , , , ,0,D,S;
APPCH:030,I,I12, ,MISSD,K7,P,C,E  H, ,   ,TF, , , , , ,      ,    ,    ,    ,    , ,     ,     ,     , ,   ,    ,   , , , , , ,0,D,S;
APPCH:010,R,R12, ,DORAL,K7,P,C,E  I, ,   ,IF, , , , , ,      ,    ,    ,    ,    , ,     ,     ,     , ,   ,    ,   , , , , , ,0,D,S;
APPCH:020,R,R12, ,RW12,K7,P,G,G  M, ,   ,TF, , , , , ,      ,    ,    ,    ,    , ,     ,     ,     , ,   ,    ,   , , , , , ,0,D,S;
"""
FIX = """I
1200 Version - data cycle 2512
 27.000000000  -79.000000000 ALESO ENRT K7 2105430
 26.500000000  -79.800000000 BNFSH ENRT K7 2105430
 26.100000000  -80.100000000 FISHN KMIA K7 2105430
 25.900000000  -80.400000000 DORAL KMIA K7 2105430
 25.900000000  -80.400000000 DORAL LFPG LF 2105430
 25.600000000  -79.900000000 OCEAN KMIA K7 2105430
 25.700000000  -80.400000000 MISSD KMIA K7 2105430
99
"""
NAV = """I
1200 Version - data cycle 2512
3  25.983000000  -80.200000000      8 11570 130    -5.0 BIG ENRT K7 BIGGS VOR/DME
2  48.000000000    2.000000000    300   350  50     0.0 BIG ENRT LF SOMEWHERE NDB
99
"""


def xplane(tmp_path):
    root = tmp_path / "X-Plane 12"
    d = root / "Custom Data"
    (d / "CIFP").mkdir(parents=True)
    (d / "CIFP" / "KMIA.dat").write_text(KMIA)
    (d / "earth_fix.dat").write_text(FIX)
    (d / "earth_nav.dat").write_text(NAV)
    return root


def test_cifp_procedures_with_fix_positions(tmp_path):
    data = procedures.from_cifp(xplane(tmp_path) / "Custom Data" / "CIFP" / "KMIA.dat", "KMIA")
    star = data["stars"][0]
    assert star["name"] == "BNFSH3" and set(star["runways"]) == {"12", "30"} and list(star["trans"]) == ["ALESO"]
    assert [p[0] for p in star["runways"]["12"]] == ["FISHN", "DORAL"]          # the VM leg has no fix
    assert star["runways"]["12"][1] == ["DORAL", 25.9, -80.4]
    ils = next(a for a in data["approaches"] if a["name"] == "ILS 12")
    assert [p[0] for p in ils["final"]] == ["DORAL", "RW12"]                    # not the missed approach
    assert abs(ils["final"][1][1] - 25.798533) < 1e-5 and ils["final"][1][2] < -80.28
    assert ils["vias"]["BIG"][0] == ["BIG", 25.983, -80.2]                      # the K7 VOR, not the French NDB

    s = procedures.summary(data, "30")
    assert s["stars"][0] == {"name": "BNFSH3", "runways": ["12", "30"], "trans": ["ALESO"], "for_runway": True}
    assert [a["name"] for a in s["approaches"]] == ["ILS 12", "RNAV 12"] and s["approaches"][0]["vias"] == ["BIG"]


def test_build_star_trans_and_via(tmp_path):
    data = procedures.from_cifp(xplane(tmp_path) / "Custom Data" / "CIFP" / "KMIA.dat", "KMIA")
    star, app = procedures.build(data, "BNFSH3", "ALESO", "12", "BIG")
    assert star["kind"] == "star" and star["trans"] == "ALESO"
    assert [p[0] for p in star["points"]] == ["ALESO", "BNFSH", "FISHN", "DORAL"]   # no repeated joins
    assert app["name"] == "ILS 12 via BIG" and [p[0] for p in app["points"]] == ["BIG", "DORAL", "RW12"]
    # no TRANS, another runway, no VIA: the STAR's common part and that runway's legs, the ILS without a VIA
    only = procedures.build(data, "BNFSH3", "", "30", "")
    assert [p[0] for p in only[0]["points"]] == ["BNFSH", "FISHN", "OCEAN"] and len(only) == 1   # no approach to 30
    assert procedures.build(data, "NOPE1", "", "12", "")[0]["name"] == "ILS 12"


def test_service_msfs_then_xplane(tmp_path):
    root = xplane(tmp_path)
    leg = lambda i, la, lo, t=15, m=False: {"ident": i, "lat": la, "lon": lo, "type": t, "map": m}
    msfs = {"ok": True, "arrivals": [{"name": "BNFSH3", "legs": [leg("BNFSH", 26.5, -79.8), leg("FISHN", 26.1, -80.1, 18)],
                                      "runways": [{"number": 12, "designator": 0, "legs": [leg("FISHN", 26.1, -80.1), leg("", 0, 0, 22)]}],
                                      "trans": [{"name": "ALESO", "legs": [leg("ALESO", 27, -79)]}]}],
            "approaches": [{"type": 4, "suffix": 0, "runway": 12, "designator": 0,
                            "final": [leg("DORAL", 25.9, -80.4), leg("RW12", 25.79, -80.28, 4, True), leg("MISSD", 25.7, -80.4, 18)],
                            "transitions": [{"name": "BIG", "legs": [leg("BIG", 25.98, -80.2), leg("DORAL", 25.9, -80.4, 18)]}]}]}
    sim = {"name": "msfs"}
    svc = procedures.Procedures(lambda kind, timeout, **a: msfs if kind == "procedures" else {}, lambda: sim["name"],
                                xplane_roots=lambda: [root])
    r = svc.get("kmia")
    assert r["source"] == "MSFS" and r["stars"][0]["runways"]["12"] == [["FISHN", 26.1, -80.1]]
    assert [p[0] for p in r["approaches"][0]["final"]] == ["DORAL", "RW12"] and r["approaches"][0]["name"] == "ILS 12"
    sim["name"] = "xplane"
    r2 = procedures.Procedures(lambda *a, **k: {}, lambda: sim["name"], xplane_roots=lambda: [root]).get("KMIA")
    assert r2["source"] == "X-Plane CIFP" and r2["stars"][0]["name"] == "BNFSH3"
    assert svc.get("../x")["stars"] == [] and procedures.Procedures(lambda *a, **k: {}, lambda: "", lambda: []).get("ZZZZ")["source"] is None


def test_simconnect_procedure_messages():
    src = object.__new__(simconnect.SimConnectSource)
    src._fac = {}
    c = Command("procedures", icao="KMIA")
    src._fac[1002] = {"cmd": c, "airport": None, "approaches": {}, "legs": [], "at": 0, "nodes": {}}

    def msg(unique, parent, kind, index, payload):
        b = struct.pack("<3I", 0, 0, 28) + struct.pack("<7I", 1002, unique, parent, kind, 1, index, 0) + payload
        buf = ctypes.create_string_buffer(b, len(b))
        src._facility(28, ctypes.addressof(buf))

    name = lambda s: s.encode().ljust(8, b"\0")
    leg = lambda ident, la, lo, t=18, m=0: struct.pack("<2d", la, lo) + name(ident) + struct.pack("<2i", t, m)
    msg(1, 0, 0, 0, struct.pack("<d", 25.79))                       # the airport
    msg(2, 1, 11, 0, name("BNFSH3"))                                # a STAR
    msg(4, 2, 7, 1, leg("FISHN", 26.1, -80.1))                      # its common legs (out of order)
    msg(3, 2, 7, 0, leg("BNFSH", 26.5, -79.8, 15))
    msg(5, 2, 12, 0, struct.pack("<2i", 12, 0))                     # runway 12's transition
    msg(6, 5, 7, 0, leg("DORAL", 25.9, -80.4))
    msg(7, 2, 13, 0, name("ALESO"))                                 # an en-route transition
    msg(8, 7, 7, 0, leg("ALESO", 27.0, -79.0, 15))
    msg(9, 1, 5, 0, struct.pack("<4i", 4, 0, 12, 0))                # ILS 12
    msg(10, 9, 6, 0, name("BIG"))
    msg(11, 10, 7, 0, leg("BIG", 25.98, -80.2, 15))
    msg(12, 9, 8, 0, leg("DORAL", 25.9, -80.4, 15))
    msg(13, 9, 8, 1, leg("RW12", 25.79, -80.28, 18, 1))
    end = ctypes.create_string_buffer(struct.pack("<4I", 16, 0, 29, 1002))
    src._facility(29, ctypes.addressof(end))
    assert c.done.is_set() and c.result["ok"]
    d = procedures.from_sim(c.result)
    star = d["stars"][0]
    assert star["name"] == "BNFSH3" and [p[0] for p in star["common"]] == ["BNFSH", "FISHN"]
    assert star["runways"] == {"12": [["DORAL", 25.9, -80.4]]} and star["trans"]["ALESO"] == [["ALESO", 27.0, -79.0]]
    app = d["approaches"][0]
    assert app["name"] == "ILS 12" and [p[0] for p in app["final"]] == ["DORAL", "RW12"] and app["vias"]["BIG"][0][0] == "BIG"
    assert "OPEN ARRIVAL" in simconnect.PROC_FIELDS


def test_setting_the_arrival_draws_it(tmp_path):
    root = xplane(tmp_path)
    svc = procedures.Procedures(lambda *a, **k: {}, lambda: "xplane", xplane_roots=lambda: [root])
    app = object.__new__(App)
    app.home = tmp_path
    app.publish = lambda *a: None
    app.info = lambda: {}
    app.flight = {"origin": "KJFK", "destination": "KMIA", "procedures": []}
    r = app.set_procedures({"destination_rwy": "12", "star": "BNFSH3", "via": "BIG", "trans": "ALESO"}, airac=svc)
    procs = r["flight"]["procedures"]
    assert [p["kind"] for p in procs] == ["star", "app"] and procs[0]["points"][0][0] == "ALESO"
    assert json.loads((tmp_path / "simbrief.json").read_text())["procedures"][1]["name"] == "ILS 12 via BIG"
    # a STAR the navdata hasn't got: kept as typed, and the approach still drawn
    procs = app.set_procedures({"star": "ZZZZ1", "via": "", "trans": ""}, airac=svc)["flight"]["procedures"]
    assert procs[0] == {"kind": "star", "name": "ZZZZ1", "points": [], "manual": True} and procs[1]["name"] == "ILS 12"
