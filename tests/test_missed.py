"""Published missed-approach altitudes: X-Plane CIFP files, MSFS facility data, and picking the approach you'll fly."""
import ctypes
import struct

from flare import missed
from flare.sources import simconnect
from flare.sources.control import Command

EGLL = """SID:010,2,BPK5K,RW09L,D110B,EG,P,C,EY  , ,   ,CF, ,LON,EG,D, ,      ,1104,0015,0890,0020,+,00590,     ,06000, ,   ,    ,   , , , , , , , , ;
APPCH:010,A,I27L,BIG,BIG,EG,D, ,V  A, ,   ,IF, , , , , ,      ,    ,    ,    ,    ,+,07000,     ,06000, ,   ,    ,   , , , , , ,0,D,S;
APPCH:010,I,I27L, ,CF27L,EG,P,C,E  I, ,   ,IF, ,ILL,EG,P,I,      ,0897,0121,    ,    ,I,03000,02500,     , ,   ,    ,   , , , , , ,0,D,S;
APPCH:020,I,I27L, ,FF27L,EG,P,C,E  F, ,   ,CF, ,ILL,EG,P,I,      ,0897,0096,2690,0025,G,02500,02500,     , ,   ,-300,   ,LON,EG,D, , ,0,D,S;
APPCH:030,I,I27L, ,RW27L,EG,P,G,G  M, ,   ,CF, ,ILL,EG,P,I,      ,0897,0021,2690,0075, ,00133,     ,     , ,   ,-300,   , , , , , ,0,D,S;
APPCH:040,I,I27L, , , , , ,  M , ,   ,CA, , , , , ,      ,    ,    ,2690,    ,+,01080,     ,     , ,   ,    ,   , , , , , ,0,D,S;
APPCH:050,I,I27L, , , , , ,    ,L,   ,CD, ,LON,EG,D, ,      ,    ,    ,1470,0060, ,02000,     ,     , ,   ,    ,   , , , , , ,0,D,S;
APPCH:060,I,I27L, , , , , , E  , ,   ,CA, , , , , ,      ,    ,    ,1470,    ,+,03000,     ,     , ,   ,    ,   , , , , , ,0,D,S;
APPCH:010,R,R27LY, ,CF27L,EG,P,C,E  I, ,   ,IF, , , , , ,      ,    ,    ,    ,    ,+,03000,     ,     , ,   ,    ,   , , , , , ,0,D,S;
APPCH:020,R,R27LY, ,RW27L,EG,P,G,G  M, ,   ,TF, , , , , ,      ,    ,    ,    ,    , ,00133,     ,     , ,   ,    ,   , , , , , ,0,D,S;
APPCH:030,R,R27LY, ,MAHLD,EG,P,C,E  H, ,   ,TF, , , , , ,      ,    ,    ,    ,    ,+,FL060,     ,     , ,   ,    ,   , , , , , ,0,D,S;
APPCH:010,I,I09R, ,RW09R,EG,P,G,G  M, ,   ,CF, , , , , ,      ,    ,    ,    ,    , ,00100,     ,     , ,   ,    ,   , , , , , ,0,D,S;
APPCH:020,I,I09R, , , , , ,  M , ,   ,CA, , , , , ,      ,    ,    ,0900,    ,+,04000,     ,     , ,   ,    ,   , , , , , ,0,D,S;
"""


def test_parse_cifp():
    got = {a["name"]: a for a in missed.parse_cifp(EGLL)}
    assert set(got) == {"ILS 27L", "RNAV Y 27L", "ILS 09R"}            # transitions ("A") aren't approaches
    assert got["ILS 27L"]["alt_ft"] == 3000 and got["ILS 27L"]["runway"] == "27L"   # not 7000 (a transition)
    assert got["RNAV Y 27L"]["alt_ft"] == 6000 and got["ILS 09R"]["alt_ft"] == 4000


def test_pick_prefers_your_runway_and_the_ils():
    aps = missed.parse_cifp(EGLL)
    assert missed.pick(aps, "27L")["name"] == "ILS 27L"
    assert missed.pick(aps, "RW09R")["alt_ft"] == 4000
    assert missed.pick(aps, None)["kind"] == "ILS"
    assert missed.pick([], "27L") is None


def test_from_sim():
    rows = [{"type": 4, "suffix": 0, "runway": 27, "designator": 1, "alts_m": [329.2, 0.0, 914.4, 0.0]},
            {"type": 10, "suffix": ord("Y"), "runway": 9, "designator": 2, "alts_m": []}]
    a, b = missed.from_sim(rows)
    assert a == {"name": "ILS 27L", "kind": "ILS", "runway": "27L", "alt_ft": 3000}
    assert b["name"] == "RNAV Y 09R" and b["alt_ft"] is None


def test_service_uses_msfs_then_xplane(tmp_path):
    root = tmp_path / "X-Plane 12"
    (root / "Resources" / "default data" / "CIFP").mkdir(parents=True)
    (root / "Resources" / "default data" / "CIFP" / "EGLL.dat").write_text(EGLL)
    asked = []

    def cmd(kind, timeout, **args):
        asked.append((kind, args["icao"]))
        return {"ok": True, "approaches": [{"type": 4, "suffix": 0, "runway": 27, "designator": 1, "alts_m": [609.6]}]} \
            if args["icao"] == "EGLL" else {"error": "No simulator is connected"}
    sim = {"name": "msfs"}
    svc = missed.MissedApproach(cmd, lambda: sim["name"], xplane_roots=lambda: [root])
    r = svc.get("egll")
    assert r["source"] == "MSFS" and r["approaches"][0]["alt_ft"] == 2000
    sim["name"] = "xplane"
    svc2 = missed.MissedApproach(cmd, lambda: sim["name"], xplane_roots=lambda: [root])
    r2 = svc2.get("EGLL")
    assert r2["source"] == "X-Plane CIFP" and len(asked) == 1
    assert svc2.get("ZZZZ")["approaches"] == [] and svc2.get("../x")["approaches"] == []


def test_simconnect_facility_messages():
    src = object.__new__(simconnect.SimConnectSource)
    src._fac = {}
    c = Command("missed_approach", icao="EGLL")
    src._fac[1001] = {"cmd": c, "airport": None, "approaches": {}, "legs": [], "at": 0}

    def msg(rid, user, unique, parent, payload):
        b = struct.pack("<3I", 0, 0, rid) + struct.pack("<7I", user, unique, parent, 0, 0, 0, 0) + payload
        buf = ctypes.create_string_buffer(b, len(b))
        src._facility(rid, ctypes.addressof(buf))

    msg(28, 1001, 1, 0, struct.pack("<d", 51.47))                           # the airport
    msg(28, 1001, 2, 1, struct.pack("<4i", 4, 0, 27, 1))                    # ILS 27L
    msg(28, 1001, 3, 2, struct.pack("<2f", 329.2, 0))                       # its missed-approach legs
    msg(28, 1001, 4, 2, struct.pack("<2f", 914.4, 0))
    end = ctypes.create_string_buffer(struct.pack("<4I", 16, 0, 29, 1001))
    src._facility(29, ctypes.addressof(end))
    assert c.done.is_set() and c.result["ok"]
    assert missed.from_sim(c.result["approaches"])[0] == {"name": "ILS 27L", "kind": "ILS", "runway": "27L", "alt_ft": 3000}
