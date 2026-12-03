import json
import random
import time
from dataclasses import replace

from flare.app import Settings
from flare.copilot import Copilot, destination
from flare.efb import Metars, airport_position, hangar, last_location, nearest_airport
from flare.runways import BUNDLED_DEMO, RunwayDB
from flare.simbrief import on_time, parse_ofp
from flare.sources.demo import Scenario, fly
from flare.storage import Logbook
from tests.test_leaderboard import rep


def test_metars_cached_and_offline():
    calls = []

    def fetch(url):
        calls.append(url)
        return json.dumps([{"icaoId": "EGLL", "rawOb": "EGLL 291150Z 24012KT CAVOK 12/05 Q1021", "fltCat": "VFR"}]).encode()
    m = Metars(fetch)
    d = m.get(["egll", "EGJJ", "bad!"])
    assert d["metars"]["EGLL"]["category"] == "VFR" and d["metars"]["EGJJ"]["raw"] == "" and "BAD!" not in d["metars"]
    m.get(["EGLL"])
    assert len(calls) == 1                                        # cached for 5 minutes
    down = Metars(lambda u: (_ for _ in ()).throw(OSError("offline")))
    assert down.get(["EGLL"])["error"]


def test_hangar_and_location(tmp_path):
    lb = Logbook(tmp_path / "l.db")
    lb.add_flight(rep(flight={"registration": "G-FLRE", "aircraft": "A20N", "route_matches": True}, destination="EGJJ"))
    lb.add_flight(rep(flight={"registration": "G-FLRE", "aircraft": "A20N", "route_matches": True}, destination="EGLL", stand_in="23"))
    lb.add_flight(rep(flight={}, aircraft="Cessna 172", destination="EGKA"))
    h = hangar(lb)
    assert [a["key"] for a in h] == ["Cessna 172", "G-FLRE"]
    g = h[1]
    assert g["flights"] == 2 and g["minutes"] == 150 and g["last_airport"] == "EGLL" and g["last_stand"] == "23" and g["type"] == "A20N"
    assert last_location(lb, "G-FLRE")["last_airport"] == "EGLL" and last_location(lb, "N123") is None


def test_location_notice_and_diversion(tmp_path):
    db = RunwayDB.load(BUNDLED_DEMO)
    e = db.ends[0]
    assert nearest_airport(db, e.lat, e.lon) == e.airport and nearest_airport(db, 0, 0) is None
    assert airport_position(db, e.airport) and airport_position(db, "ZZZZ") is None
    lb = Logbook(tmp_path / "l.db")
    lb.add_flight(rep(flight={"registration": "G-FLRE", "route_matches": True}, destination="KJFK", stand_in="B4"))
    notices = []
    eng = type("E", (), {"detector": type("D", (), {"runways": db})(), "sim_command": lambda *a, **k: {"ok": True}})()
    cp = Copilot(Settings(tmp_path / "s.json"), eng, flight=lambda: {"registration": "g-flre"}, publish=lambda ev, d: notices.append(d))
    cp.logbook = lb
    s = replace(list(fly(e, Scenario(), rng=random.Random(1)))[0], lat=e.lat, lon=e.lon, on_ground=True, gs_kt=0)
    msg = cp.check_location(s)
    assert msg and msg["last"] == "KJFK" and "stand B4" in msg["text"] and notices
    assert cp.check_location(s) is None                            # once per aircraft per session
    assert destination({"diversion": {"icao": "EGKK", "lat": 51.1, "lon": -0.19}, "route_points": [["EGLL", 51.4, -0.4]]})[0] == "EGKK"


def test_on_time_and_efb_fields():
    start = time.mktime(time.strptime("2026-11-29T10:00:00", "%Y-%m-%dT%H:%M:%S"))
    r = {"created_at": "2026-11-29T10:00:00", "departure_id": 1, "landing_id": 2, "times": {"block_min": 70}}
    assert on_time({"sched_out": start - 300, "sched_in": start + 60 * 60}, r) == {"off_block_delay_min": 5, "arrival_delay_min": 10, "on_time": True}
    assert on_time({"sched_in": start + 30 * 60}, r)["on_time"] is False
    assert on_time({"sched_in": start - 5 * 86400}, r) == {}       # a plan from days ago says nothing
    ofp = {"fetch": {"status": "Success"}, "origin": {"icao_code": "EGJJ", "metar": "EGJJ 291150Z 27010KT"},
           "destination": {"icao_code": "EGLL"}, "general": {"costindex": "25", "stepclimb_string": "EGJJ/0360"},
           "times": {"sched_out": "1795000000", "sched_in": "1795003600"}, "fuel": {"taxi": "200", "enroute_burn": "2100"},
           "prefile": {"vatsim": {"link": "https://my.vatsim.net/pilots/flightplan?x=1"}, "ivao": {"link": "javascript:alert(1)"}}}
    f = parse_ofp(ofp)
    assert f["cost_index"] == "25" and f["sched_out"] == 1795000000 and f["fuel_plan"]["enroute_burn"] == 2100
    assert f["metar"]["origin"].startswith("EGJJ") and f["prefile"] == {"vatsim": "https://my.vatsim.net/pilots/flightplan?x=1"}


def test_manual_flight_and_busy_airports(tmp_path):
    from flare.app import AppContext
    from flare.networks import VatSpy, busy_airports
    from flare.updater import Updater
    db = RunwayDB.load(BUNDLED_DEMO)
    e = db.ends[0]
    app = AppContext(tmp_path, Updater("0.0.0", tmp_path), Settings(tmp_path / "s.json"))
    assert app.set_manual_flight({"origin": "x"}, db)["error"]
    r = app.set_manual_flight({"callsign": "flr 12!", "origin": e.airport.lower(), "destination": "KJFK", "aircraft": "a20n<script>",
                               "registration": "g-flre", "cruise_alt": "FL360", "route": "DCT ABC <b>"}, db)
    f = r["flight"]
    assert f["callsign"] == "FLR12" and f["aircraft"] == "A20N" and f["registration"] == "G-FLRE" and f["cruise_alt"] == "36000"
    assert f["route"] == "DCT ABC B" and f["route_points"] == []                    # KJFK not in the demo runway file
    assert (tmp_path / "simbrief.json").exists()
    spy = VatSpy("[Airports]\nKJFK|JFK|40.64|-73.78|JFK|KZNY|0\n" + f"{e.airport}|X|{e.lat}|{e.lon}||X|0\n")
    f2 = app.set_manual_flight({"origin": e.airport, "destination": "KJFK", "cruise_alt": "3500"}, db, spy)["flight"]
    assert len(f2["route_points"]) == 2 and f2["cruise_alt"] == "3500"
    assert app.plan()["origin"] == e.airport and app.plan()["diversion"] is None
    pilots = [{"dep": "KJFK", "arr": "LFPG"}] * 3 + [{"dep": "LFPG", "arr": "KJFK"}] + [{"dep": "ZZZZ", "arr": "KJFK"}]
    busy = busy_airports(pilots, spy)
    assert busy[0]["icao"] == "KJFK" and busy[0]["dep"] == 3 and busy[0]["arr"] == 2 and all(b["icao"] != "LFPG" for b in busy)


def test_routes_endpoint(tmp_path):
    import threading
    import urllib.request
    from flare.detector import LandingDetector
    from flare.server import Engine, Hub, serve
    db = RunwayDB.load(BUNDLED_DEMO)
    a, b = sorted({e.airport for e in db.ends})[:2]
    lb = Logbook(tmp_path / "l.db")
    for _ in range(3):
        lb.add_flight(rep(origin=a, destination=b))
    lb.add_flight(rep(origin=b, destination="ZZZZ"))
    eng = Engine(iter(()), LandingDetector(runways=db), lb, Hub())
    srv = serve(eng, lb, Hub(), "127.0.0.1", 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        d = json.load(urllib.request.urlopen(f"http://127.0.0.1:{srv.server_address[1]}/api/routes"))
        assert [(r["from"], r["to"], r["n"]) for r in d["routes"]] == [(a, b, 3)]     # unknown airports left out
    finally:
        srv.shutdown()


def test_simbrief_times_in_either_format():
    from flare.simbrief import _schedule
    unix = _schedule({"times": {"sched_out": "1795000000", "sched_in": "1795003600", "taxi_in": "300"}})
    iso = _schedule({"times": {"sched_out": "2026-11-18T11:06:40Z", "sched_in": "2026-11-18T12:06:40+00:00", "taxi_in": "00:05:00"}})
    assert unix == {"sched_out": 1795000000, "sched_in": 1795003600, "taxi_in_min": 5}
    assert iso == {"sched_out": 1795000000, "sched_in": 1795003600, "taxi_in_min": 5}
    est = _schedule({"times": {"sched_out": "", "est_out": "1795000000", "est_in": "1795003600"}})
    assert est["sched_out"] == 1795000000 and est["sched_in"] == 1795003600
    assert _schedule({}) == {"sched_out": None, "sched_in": None, "taxi_in_min": None}


def test_scheduled_times_typed_by_hand(tmp_path):
    from datetime import datetime, timezone
    from flare.app import schedule_times
    now = datetime(2026, 12, 2, 15, 0, tzinfo=timezone.utc).timestamp()
    hm = lambda ts: datetime.fromtimestamp(ts, timezone.utc).strftime("%d %H:%M")
    assert [hm(x) for x in schedule_times("16:35", "19:30", now)] == ["02 16:35", "02 19:30"]
    assert [hm(x) for x in schedule_times("2310", "01:40", now)] == ["02 23:10", "03 01:40"]       # over midnight
    assert hm(schedule_times("03:00", "", now)[0]) == "03 03:00"                                  # tomorrow morning
    assert schedule_times("25:00", "x", now) == (None, None)


def test_mini_metar_for_the_perf_page():
    from flare.efb import decode_metar
    d = decode_metar("LFBH 031200Z 27014G24KT 9999 FEW030 12/08 Q1013 NOSIG")
    assert d["wind"] == {"dir": 270, "spd": 14, "gust": 24, "unit": "kt"} and d["qnh_hpa"] == 1013 and d["qnh_inhg"] == 29.91
    assert (d["temp"], d["dew"], d["qnh_unit"]) == (12, 8, "hPa")
    us = decode_metar("KJFK 031151Z VRB03KT 10SM CLR M02/M10 A3012 RMK AO2 SLP201 T10221100")
    assert us["wind"]["dir"] is None and (us["temp"], us["dew"]) == (-2, -10)
    assert us["qnh_unit"] == "inHg" and us["qnh_inhg"] == 30.12 and us["qnh_hpa"] == 1020
    ru = decode_metar("UUEE 031200Z 18005MPS CAVOK 01/M03 Q0998")
    assert ru["wind"]["spd"] == 10 and ru["qnh_hpa"] == 998
    assert decode_metar("EGLL 031150Z 00000KT CAVOK 05/04 Q1030")["wind"]["spd"] == 0
    assert decode_metar("")["wind"] is None


def test_metars_include_the_decoded_values():
    m = Metars(lambda u: json.dumps([{"icaoId": "EGPH", "rawOb": "EGPH 031150Z 24012KT CAVOK 07/02 Q1009"}]).encode())
    e = m.get(["EGPH"])["metars"]["EGPH"]
    assert e["wind"]["dir"] == 240 and e["qnh_hpa"] == 1009 and e["temp"] == 7
