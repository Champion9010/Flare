import json
import random
import threading
import urllib.request
from dataclasses import replace

import pytest

from flare.detector import LandingDetector
from flare.livetrack import LiveTrack
from flare.networks import (FEEDS, VATSPY_DAT, VATSPY_GEOJSON, Networks, VatSpy, kind_from_callsign,
                            normalise_ivao, normalise_vatsim)
from flare.runways import BUNDLED_DEMO, RunwayDB
from flare.server import Engine, Hub, serve
from flare.simbrief import parse_ofp
from flare.sources.demo import Scenario, fly
from flare.storage import Logbook

DAT = """; VATSpy data
[Countries]
United Kingdom|EG|
[Airports]
EGLL|London Heathrow|51.4775|-0.4614|LHR|EGTT|0
EGKK|London Gatwick|51.1481|-0.1903|LGW|EGTT|0
KJFK|New York JFK|40.6398|-73.7789|JFK|KZNY|0
[FIRs]
EGTT|London|EGTT|EGTT
EGPX|Scottish|SCO|EGPX
EGPX|Scottish|EGPX|EGPX
[UIRs]
EURN|Eurocontrol North|EGTT,EGPX
[IDL]
"""
SQUARE = {"type": "Polygon", "coordinates": [[[-6, 50], [2, 50], [2, 55], [-6, 55], [-6, 50]]]}
GEO = {"type": "FeatureCollection", "features": [
    {"type": "Feature", "properties": {"id": "EGTT"}, "geometry": SQUARE},
    {"type": "Feature", "properties": {"id": "EGPX"}, "geometry": {"type": "Polygon", "coordinates": [[[-8, 55], [0, 55], [0, 60], [-8, 55]]]}}]}

VATSIM = {"pilots": [
    {"callsign": "BAW117", "cid": 1234567, "latitude": 51.2, "longitude": -1.1, "altitude": 36000, "heading": 270, "groundspeed": 480,
     "flight_plan": {"aircraft_short": "B77W", "departure": "EGLL", "arrival": "KJFK"}},
    {"callsign": "NOPOS", "latitude": None, "longitude": None}],
    "controllers": [
        {"callsign": "EGTT_CTR", "frequency": "127.830", "facility": 6, "name": "Jo"},
        {"callsign": "SCO_BDS_CTR", "frequency": "132.725", "facility": 6},
        {"callsign": "EGLL_TWR", "frequency": "118.500", "facility": 4},
        {"callsign": "EGLL_GND", "frequency": "121.900", "facility": 3},
        {"callsign": "LON_OBS", "frequency": "199.998", "facility": 0}],
    "atis": [{"callsign": "EGLL_ATIS", "frequency": "128.075"}]}
IVAO = {"clients": {
    "pilots": [{"callsign": "EZY12", "lastTrack": {"latitude": 51.5, "longitude": 0.1, "altitude": 12000, "heading": 90,
                                                    "groundSpeed": 300},
                "flightPlan": {"aircraft": {"icaoCode": "A320"}, "departureId": "EGKK", "arrivalId": "LFPG"}}],
    "atcs": [{"callsign": "EGKK_APP", "atcSession": {"frequency": 126.825, "position": "APP"}},
             {"callsign": "EGTT_N_CTR", "atcSession": {"frequency": 133.7, "position": "CTR"}}]}}


@pytest.fixture
def spy():
    return VatSpy(DAT, GEO)


def test_vatspy(spy):
    assert spy.airports["EGLL"][:2] == (51.4775, -0.4614)
    assert spy.fir_for("EGTT_CTR") == "EGTT"
    assert spy.fir_for("EGTT_N_CTR") == "EGTT"
    assert spy.fir_for("SCO_BDS_CTR") == "EGPX"
    assert spy.fir_for("ZZZZ_CTR") is None
    uir = spy.geometry(spy.fir_for("EURN_FSS"))
    assert uir["type"] == "MultiPolygon" and len(uir["coordinates"]) == 2
    assert kind_from_callsign("EGLL_DEP") == "APP" and kind_from_callsign("EGLL_OBS") is None


def test_normalise_vatsim(spy):
    d = normalise_vatsim(VATSIM, spy)
    assert [p["callsign"] for p in d["pilots"]] == ["BAW117"]
    assert d["pilots"][0]["type"] == "B77W" and d["pilots"][0]["arr"] == "KJFK" and d["pilots"][0]["cid"] == 1234567
    by = {a["callsign"]: a for a in d["atc"]}
    assert set(by) == {"EGTT_CTR", "SCO_BDS_CTR", "EGLL_TWR", "EGLL_GND", "EGLL_ATIS"}     # observer dropped
    assert by["EGTT_CTR"]["fir"] == "EGTT" and by["SCO_BDS_CTR"]["fir"] == "EGPX"
    assert by["EGLL_TWR"]["kind"] == "TWR" and by["EGLL_TWR"]["lat"] == 51.4775
    assert by["EGLL_ATIS"]["kind"] == "ATIS"


def test_normalise_ivao(spy):
    d = normalise_ivao(IVAO, spy)
    assert d["pilots"][0]["type"] == "A320" and d["pilots"][0]["alt"] == 12000
    by = {a["callsign"]: a for a in d["atc"]}
    assert by["EGKK_APP"]["lat"] == 51.1481 and by["EGTT_N_CTR"]["fir"] == "EGTT"


def test_networks_service_caches_and_survives_errors(tmp_path):
    calls = []
    payload = {"ok": True}

    def fetch(url):
        calls.append(url)
        if url == VATSPY_DAT:
            return DAT.encode()
        if url == VATSPY_GEOJSON:
            return json.dumps(GEO).encode()
        if url == FEEDS["vatsim"]:
            if not payload["ok"]:
                raise OSError("down")
            return json.dumps(VATSIM).encode()
        raise OSError("blocked")
    n = Networks(tmp_path, fetch=fetch)
    d = n.online("vatsim")
    assert d["error"] is None and set(d["sectors"]) == {"EGTT", "EGPX"} and len(d["pilots"]) == 1
    n.online("vatsim")
    assert calls.count(FEEDS["vatsim"]) == 1                               # cached for 30 s
    n._cache["vatsim"] = (0, n._cache["vatsim"][1])                         # expire
    payload["ok"] = False
    d = n.online("vatsim")
    assert d["error"] and len(d["pilots"]) == 1                            # last good data kept
    assert n.online("ivao")["error"]                                       # unreachable feed: clear message
    with pytest.raises(ValueError):
        n.online("nope")
    assert (tmp_path / "networks" / "VATSpy.dat").exists()                  # cached on disk


def test_livetrack_trail_breaks_and_resets():
    lt = LiveTrack()
    db = RunwayDB.load(BUNDLED_DEMO)
    ss = list(fly(db.ends[0], Scenario(), rng=random.Random(1)))
    for s in ss:
        lt.feed(s)
    pts = lt.snapshot()
    assert 20 < len(pts) < 200 and all(p[0] - q[0] >= 3.9 for p, q in zip(pts[1:], pts) if p and q)
    last = ss[-1]
    lt2 = LiveTrack()                                                     # airborne, then slewed 60 nm in the air
    for s_ in ss[:600]:
        lt2.feed(s_)
    n0 = len(lt2.snapshot())
    a_ = ss[599]
    lt2.feed(replace(a_, t=a_.t + 5, lat=a_.lat + 1))
    lt2.feed(replace(a_, t=a_.t + 10, lat=a_.lat + 1.002))
    snap = lt2.snapshot()
    assert None in snap and len(snap) == n0 + 3                            # break, then the trail carries on
    lt.feed(replace(last, t=last.t + 30, lat=last.lat - 2))                 # ground teleport: new trail
    assert len(lt.snapshot()) <= 1


def test_simbrief_route_points():
    ofp = {"fetch": {"status": "Success"}, "origin": {"icao_code": "EGBJ", "pos_lat": "51.89", "pos_long": "-2.17"},
           "destination": {"icao_code": "BIKF", "pos_lat": "63.98", "pos_long": "-22.60"},
           "navlog": {"fix": [{"ident": "OSSEP", "pos_lat": "52.5", "pos_long": "-3.0"},
                              {"ident": "BIKF", "pos_lat": "63.98", "pos_long": "-22.60"}]}}
    f = parse_ofp(ofp)
    assert f["route_points"] == [["EGBJ", 51.89, -2.17], ["OSSEP", 52.5, -3.0], ["BIKF", 63.98, -22.6]]


def test_live_and_vendor_endpoints(tmp_path):
    lb = Logbook(tmp_path / "l.db")
    hub = Hub()
    eng = Engine(iter(()), LandingDetector(), lb, hub)
    db = RunwayDB.load(BUNDLED_DEMO)
    for s in list(fly(db.ends[0], Scenario(), rng=random.Random(1)))[:3000]:
        eng.last_sample = s
        eng.live.feed(s)
    eng.networks = Networks(tmp_path, fetch=lambda u: (_ for _ in ()).throw(OSError("offline")))
    srv = serve(eng, lb, hub, "127.0.0.1", 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        d = json.load(urllib.request.urlopen(base + "/api/live"))
        assert d["sample"] and len(d["trail"]) > 10
        t = d["trail"][-3][0]
        assert len(json.load(urllib.request.urlopen(base + f"/api/live?since={t}"))["trail"]) == 2
        assert json.load(urllib.request.urlopen(base + "/api/net/vatsim"))["error"]
        r = urllib.request.urlopen(base + "/vendor/leaflet/leaflet.js")
        assert r.headers["Content-Type"].startswith("text/javascript") and b"Leaflet" in r.read(400)
        with pytest.raises(urllib.error.HTTPError):
            urllib.request.urlopen(base + "/vendor/leaflet/../../server.py")
    finally:
        srv.shutdown()


def test_mapbox_token_choice(tmp_path, monkeypatch):
    from flare import _build
    from flare.app import AppContext, Settings
    from flare.updater import Updater
    app = AppContext(tmp_path, Updater("0.0.0", tmp_path), Settings(tmp_path / "s.json"))
    assert app.map_info() == {"mapbox_token": "", "own_token": False, "built_in": False}       # free map
    monkeypatch.setattr(_build, "MAPBOX_TOKEN", "pk.built.in")
    assert app.map_info()["mapbox_token"] == "pk.built.in" and app.map_info()["built_in"]
    app.settings.update({"mapbox_token": " pk.mine "})
    assert app.map_info()["mapbox_token"] == "pk.mine" and app.map_info()["own_token"]        # user's own wins
    app.settings.update({"mapbox_token": "sk.secret-token"})
    assert app.map_info()["mapbox_token"] == ""                                               # never a secret token


TRACON = {"type": "FeatureCollection", "features": [
    {"type": "Feature", "properties": {"id": "EGJJ", "prefix": ["EGJJ"], "name": "Jersey Control"}, "geometry": SQUARE},
    {"type": "Feature", "properties": {"id": "N90", "prefix": ["NY", "N90"], "name": "New York"}, "geometry": SQUARE},
    {"type": "Feature", "properties": {"id": "N90", "prefix": ["NY"], "suffix": "DEP", "name": "New York Departure"},
     "geometry": SQUARE},
    {"type": "Feature", "geometry": SQUARE}]}


def test_tracon_sectors():
    from flare.networks import _place
    spy = VatSpy(DAT, GEO, TRACON)
    a = _place("EGJJ_C_CTR", "CTR", "125.2", None, spy)          # a CTR with no FIR outline: Jersey Control area
    assert a["fir"] == "T:EGJJ" and a["name"] == "Jersey Control" and spy.geometry(a["fir"])
    assert _place("EGTT_CTR", "CTR", "1", None, spy)["fir"] == "EGTT"     # real FIRs still win
    assert spy.tracon_for("NY_CAM_APP") == "T:N90" and spy.tracon_for("NY_DEP") == "T:N90:DEP"
    app = _place("EGLL_APP", "APP", "1", None, spy)
    assert app["fir"] is None and app["lat"] == 51.4775                   # no area known: airport badge only
    assert app["name"] == "London Heathrow" and app["facility"] is None
    assert a["facility"] == "Control"
    ny = _place("NY_DEP", "APP", "1", None, spy)                           # named after its area, as on the frequency
    assert ny["name"] == "New York Departure" and ny["facility"] == "Departure"
    assert _place("NY_CAM_APP", "APP", "1", None, spy)["facility"] is None  # "New York": no radio word to show


def test_approach_named_like_vatsim_radar():
    from flare.networks import _place
    tracon = {"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": {"id": "EGPH", "prefix": ["EGPH"], "name": "Edinburgh Radar"}, "geometry": SQUARE}]}
    spy = VatSpy(DAT + "[Airports]\nEGPH|Edinburgh|55.95|-3.3725|EDI|EGPX|0\n", GEO, tracon)
    a = _place("EGPH_APP", "APP", "121.205", "Daniel", spy)
    assert a["name"] == "Edinburgh Radar" and a["facility"] == "Radar" and a["lat"] == 55.95


def test_ground_layout(tmp_path):
    from flare.ground import Ground, simplify, tile_bounds
    osm = {"elements": [
        {"type": "way", "tags": {"aeroway": "taxiway", "ref": "A"}, "geometry": [{"lat": 49.2, "lon": -2.2}, {"lat": 49.21, "lon": -2.19}]},
        {"type": "way", "tags": {"aeroway": "apron"}, "geometry": [{"lat": 49.2, "lon": -2.2}, {"lat": 49.21, "lon": -2.2}, {"lat": 49.2, "lon": -2.19}]},
        {"type": "way", "tags": {"aeroway": "parking_position", "ref": "12"}, "geometry": [{"lat": 49.2, "lon": -2.2}, {"lat": 49.201, "lon": -2.201}]},
        {"type": "node", "tags": {"aeroway": "gate", "ref": "3"}, "lat": 49.205, "lon": -2.195},
        {"type": "node", "tags": {"aeroway": "parking_position", "ref": "7"}, "lat": 49.206, "lon": -2.196},
        {"type": "way", "tags": {"aeroway": "runway", "ref": "08/26", "width": "46"}, "geometry": [{"lat": 49.2, "lon": -2.2}, {"lat": 49.2, "lon": -2.18}]}]}
    d = simplify(osm)
    assert d["taxiways"][0][0] == "A" and len(d["aprons"]) == 1 and d["gates"] == [["3", 49.205, -2.195]]
    assert ["12", 49.201, -2.201] in d["stands"] and ["7", 49.206, -2.196] in d["stands"] and d["runways"][0][2] == 46.0
    db = RunwayDB.load(BUNDLED_DEMO)
    e = db.ends[0]
    import math
    x = int((e.lon + 180) / 360 * 4096)
    y = int((1 - math.log(math.tan(math.radians(e.lat)) + 1 / math.cos(math.radians(e.lat))) / math.pi) / 2 * 4096)
    s_, w_, n_, e_ = tile_bounds(x, y)
    assert s_ <= e.lat <= n_ and w_ <= e.lon <= e_
    calls = []
    g = Ground(tmp_path, runways=lambda: db, fetch=lambda q: calls.append(q) or json.dumps(osm).encode())
    assert g.tile(x, y)["taxiways"] and g.tile(x, y)["stands"] and len(calls) == 1       # cached
    assert g.tile(0, 0) == {"empty": True} and len(calls) == 1                            # no airport: never asked
    assert (tmp_path / "ground" / f"12_{x}_{y}.json").exists()
    g2 = Ground(tmp_path / "x", runways=lambda: db, fetch=lambda q: (_ for _ in ()).throw(OSError("down")))
    assert g2.tile(x, y)["error"]
    with pytest.raises(ValueError):
        g.tile(5000, 1)


def test_simbrief_empty_sections_are_lists():
    """SimBrief sends [] for empty sections; that mustn't break the import."""
    base = {"fetch": {"status": "Success"}, "origin": {"icao_code": "EGJJ", "pos_lat": "49.2", "pos_long": "-2.2"},
            "destination": {"icao_code": "EGLL", "pos_lat": "51.47", "pos_long": "-0.46"}}
    assert len(parse_ofp({**base, "navlog": []})["route_points"]) == 2
    assert len(parse_ofp({**base, "navlog": {"fix": []}})["route_points"]) == 2
    assert parse_ofp({**base, "navlog": {"fix": {"ident": "X", "pos_lat": "50", "pos_long": "-1"}}})["route_points"][1][0] == "X"
    assert parse_ofp({**base, "general": [], "times": [], "weights": [], "aircraft": []})["origin"] == "EGJJ"
    with pytest.raises(ValueError):
        parse_ofp([])


def test_ground_keeps_holding_points_and_refreshes_old_tiles(tmp_path):
    from flare.ground import Ground, simplify
    osm = {"elements": [{"type": "node", "tags": {"aeroway": "holding_position", "ref": "A10"}, "lat": 51.4651, "lon": -0.4823},
                        {"type": "way", "tags": {"aeroway": "taxiway", "ref": "A"}, "geometry": [{"lat": 51.465, "lon": -0.48}, {"lat": 51.466, "lon": -0.47}]}]}
    assert simplify(osm)["holds"] == [["A10", 51.4651, -0.4823]]
    db = RunwayDB.load(BUNDLED_DEMO)
    e = [x for x in db.ends if x.airport == "EGLL"][0]
    x, y = Ground.tile_xy(e.lat, e.lon)
    (tmp_path / "ground").mkdir()
    old = tmp_path / "ground" / f"12_{x}_{y}.json"
    old.write_text(json.dumps({"taxiways": [], "stands": []}), encoding="utf-8")      # cached before holding points
    calls = []
    g = Ground(tmp_path, runways=lambda: db, fetch=lambda q: calls.append(q) or json.dumps(osm).encode())
    assert g.tile(x, y)["holds"] and len(calls) == 1 and "holding_position" in calls[0]
    assert g.tile(x, y)["holds"] and len(calls) == 1                                  # and now it's cached
    old.write_text(json.dumps({"taxiways": [], "stands": []}), encoding="utf-8")
    down = Ground(tmp_path, runways=lambda: db, fetch=lambda q: (_ for _ in ()).throw(OSError("down")))
    assert down.tile(x, y) == {"taxiways": [], "stands": []}                          # offline: the old tile still shows


def test_airport_traffic_lists_like_vatsim_radar():
    from flare.networks import VatSpy, airport_traffic
    spy = VatSpy("[Airports]\nEGLL|Heathrow|51.4775|-0.4614|LON|EGTT|0\nLFMN|Nice|43.6584|7.2159|NCE|LFMM|0\n"
                 "EGKK|Gatwick|51.1481|-0.1903|LGW|EGTT|0\n")
    P = lambda cs, lat, lon, gs, dep, arr: {"callsign": cs, "lat": lat, "lon": lon, "gs": gs, "dep": dep, "arr": arr,
                                           "ac": "A20N/L", "name": "Pilot", "cid": 1}
    pilots = [P("DEP1", 51.47, -0.45, 0, "EGLL", "LFMN"),         # at the gate at Heathrow
              P("ARR1", 48.0, 2.0, 450, "LFMN", "EGLL"),          # on the way in
              P("LAND1", 51.47, -0.47, 12, "LFMN", "EGLL"),       # just landed
              P("LOC1", 51.5, -0.3, 200, "EGLL", "EGLL"),         # local flight
              P("NOFP", 51.149, -0.19, 0, None, None),            # at Gatwick without a plan
              P("GONE", 47.0, 3.0, 450, "EGLL", "LFMN")]          # airborne out of Heathrow: an arrival at Nice
    pre = [{"callsign": "PRE1", "dep": "EGLL", "arr": "KJFK", "ac": "H/B77W/L", "cid": 2}]
    a = airport_traffic(pilots, pre, spy)
    names = lambda icao, k: [r["cs"] for r in a[icao][k]]
    assert names("EGLL", "dep") == ["DEP1"] and names("EGLL", "arr") == ["ARR1"] and names("EGLL", "landed") == ["LAND1"]
    assert names("EGLL", "local") == ["LOC1"] and names("EGLL", "prefile") == ["PRE1"]
    assert names("EGKK", "dep") == ["NOFP"] and names("LFMN", "arr") == ["GONE"]
    assert 150 < a["EGLL"]["arr"][0]["nm"] < 300


def test_ground_layout_for_airport_without_runway_coordinates(tmp_path):
    """Biggin Hill's runways have no coordinates in OurAirports: the VATSpy airport list still gets its layout loaded."""
    from flare.ground import Ground
    from flare.runways import RunwayDB, RunwayEnd
    db = RunwayDB([RunwayEnd(airport="EGLL", ident="27L", lat=51.4648, lon=-0.4341, heading=270, length_ft=12000, width_ft=150,
                                displaced_ft=0, elevation_ft=83)])
    x, y = Ground.tile_xy(51.3308, 0.0325)
    calls = []
    fetch = lambda q: calls.append(q) or json.dumps({"elements": []}).encode()
    assert Ground(tmp_path / "a", runways=lambda: db, fetch=fetch).tile(x, y) == {"empty": True} and not calls
    g = Ground(tmp_path / "b", runways=lambda: db, fetch=fetch, airports=lambda: {"EGKB": (51.3308, 0.0325, "Biggin Hill")})
    assert "empty" not in g.tile(x, y) and len(calls) == 1
    broken = Ground(tmp_path / "c", runways=lambda: db, fetch=fetch, airports=lambda: 1 / 0)
    assert broken.tile(x, y) == {"empty": True}


def test_ground_layout_overpass_error_is_not_cached(tmp_path):
    """Overpass answering 200 with an error remark (busy, timed out) mustn't be saved as an empty airport for a month."""
    import os
    import time
    from flare.ground import Ground
    x, y = Ground.tile_xy(51.3308, 0.0325)
    busy = {"elements": [], "remark": "runtime error: Query timed out in \"query\" at line 2 after 41 seconds."}
    g = Ground(tmp_path, runways=lambda: None, fetch=lambda q: json.dumps(busy).encode())
    assert g.tile(x, y)["error"] and not (tmp_path / "ground" / f"12_{x}_{y}.json").exists()
    calls = []
    g2 = Ground(tmp_path / "b", runways=lambda: None, fetch=lambda q: calls.append(q) or json.dumps({"elements": []}).encode())
    g2.tile(x, y)
    g2.tile(x, y)
    assert len(calls) == 1                                                 # an empty answer is kept for a while...
    p = tmp_path / "b" / "ground" / f"12_{x}_{y}.json"
    old = time.time() - 2 * 24 * 3600
    os.utime(p, (old, old))
    g2.tile(x, y)
    assert len(calls) == 2                                                 # ...but asked again after a day


def test_livetrack_since_sends_only_new_breaks():
    """Polling with since= mustn't send every old break again: that cut each new point off from the next on the map."""
    lt = LiveTrack()
    lt.points = [[1.0, 50, 0, 30000, 450, 0], None, [2.0, 51, 0, 30000, 450, 0], [3.0, 51.01, 0, 30000, 450, 0]]
    assert lt.snapshot(2.0) == [[3.0, 51.01, 0, 30000, 450, 0]]
    assert lt.snapshot(1.0) == [None, [2.0, 51, 0, 30000, 450, 0], [3.0, 51.01, 0, 30000, 450, 0]]
    lt.points.append(None)
    lt.points.append([4.0, 53, 0, 30000, 450, 0])
    assert lt.snapshot(3.0) == [None, [4.0, 53, 0, 30000, 450, 0]]


@pytest.mark.skipif(not __import__("shutil").which("node"), reason="node not installed")
def test_flare_pilot_flying_on_vatsim_is_linked(tmp_path):
    """A Flare pilot also connected to VATSIM is the same aircraft: same callsign, a few miles apart at most."""
    import re
    import subprocess
    from pathlib import Path
    src = (Path(__file__).resolve().parent.parent / "flare/web/js/networks.js").read_text(encoding="utf-8")
    fn = re.search(r"const TWIN_DEG.*?\n}\n", src, re.S).group(0)
    script = fn + """
const flare = [{callsign: "EZY17JR", fid: 49053042, lat: 51.10, lon: -0.20}, {callsign: "FLARE", fid: 1, lat: 40, lon: -70},
               {callsign: "BAW1", fid: 2, lat: 10, lon: 10}];
const vat = [["vatsim", {callsign: "EZY17JR", cid: 1234567, lat: 51.15, lon: -0.12}],
             ["vatsim", {callsign: "BAW1", cid: 7, lat: 20, lon: 10}],      // same callsign, somewhere else
             ["ivao", {callsign: "FLARE", cid: 9, lat: 40, lon: -70}]];   // the default callsign never links
const tw = linkTwins(flare, vat);
console.log(JSON.stringify([tw.get(vat[0][1]), tw.get(flare[0]), tw.has(vat[1][1]), tw.has(vat[2][1]), tw.has(flare[1])]
  .map((x) => x && x.p ? {net: x.net, id: x.id} : x)));"""
    f = tmp_path / "twins.js"
    f.write_text(script, encoding="utf-8")
    out = subprocess.run(["node", str(f)], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == [{"net": "flare", "id": "49053042"}, {"net": "vatsim", "id": "1234567"}, False, False, False]


@pytest.mark.skipif(not __import__("shutil").which("node"), reason="node not installed")
def test_flare_pilot_without_a_callsign_is_linked_by_position(tmp_path):
    """No callsign set in Flare (shown as FLARE): the one network aircraft right beside it, same height and speed."""
    import re
    import subprocess
    from pathlib import Path
    src = (Path(__file__).resolve().parent.parent / "flare/web/js/networks.js").read_text(encoding="utf-8")
    fn = re.search(r"const TWIN_DEG.*?\n}\n", src, re.S).group(0)
    script = fn + """
const dave = {callsign: "FLARE", fid: 12345678, lat: -38.5, lon: 175.2, alt: 12701, gs: 332};
const anz = {callsign: "ANZ1DC", cid: 1500001, lat: -38.52, lon: 175.23, alt: 12776, gs: 340};
const below = {callsign: "QFA1", cid: 2, lat: -38.5, lon: 175.2, alt: 5000, gs: 250};         // same spot, other height
const parked = [{callsign: "FLARE", fid: 3, lat: 51.47, lon: -0.45, alt: 80, gs: 0, on_ground: true},
                {callsign: "BAW2", cid: 4, lat: 51.47, lon: -0.45, alt: 80, gs: 0, on_ground: true}];
const tw = linkTwins([dave, parked[0]], [["vatsim", anz], ["vatsim", below], ["vatsim", parked[1]]]);
const two = linkTwins([dave], [["vatsim", anz], ["ivao", {...anz, cid: 5}]]);              // two candidates: no guess
console.log(JSON.stringify([tw.get(dave) && tw.get(dave).id, tw.get(anz) && tw.get(anz).id, tw.has(below),
  tw.has(parked[0]), two.has(dave)]));"""
    f = tmp_path / "twins2.js"
    f.write_text(script, encoding="utf-8")
    out = subprocess.run(["node", str(f)], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == ["1500001", "12345678", False, False, False]


@pytest.mark.skipif(not __import__("shutil").which("node"), reason="node not installed")
def test_group_flight_sharing_a_callsign_links_each_pilot(tmp_path):
    """Two Flare pilots on one group flight both show BAW43C; one flies on VATSIM as BAW43C, the other as BAW1DC,
    and the heights disagree by 600-1,100 ft at cruise. Each is linked to their own VATSIM aircraft."""
    import re
    import subprocess
    from pathlib import Path
    src = (Path(__file__).resolve().parent.parent / "flare/web/js/networks.js").read_text(encoding="utf-8")
    fn = re.search(r"const TWIN_DEG.*?\n}\n", src, re.S).group(0)
    script = fn + """
const alex = {callsign: "BAW43C", fid: 11111111, lat: 52.00, lon: -20.00, alt: 28233, gs: 409};
const dave = {callsign: "BAW43C", fid: 22222222, lat: 52.60, lon: -24.00, alt: 37449, gs: 446};
const vAlex = {callsign: "BAW43C", cid: 1000001, lat: 52.02, lon: -19.96, alt: 27602, gs: 408};
const vDave = {callsign: "BAW1DC", cid: 1000002, lat: 52.61, lon: -23.95, alt: 36361, gs: 446};
const tw = linkTwins([alex, dave], [["vatsim", vAlex], ["vatsim", vDave]]);
console.log(JSON.stringify([tw.get(vAlex) && tw.get(vAlex).id, tw.get(vDave) && tw.get(vDave).id,
  tw.get(alex) && tw.get(alex).id, tw.get(dave) && tw.get(dave).id]));"""
    f = tmp_path / "group.js"
    f.write_text(script, encoding="utf-8")
    out = subprocess.run(["node", str(f)], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == ["11111111", "22222222", "1000001", "1000002"]


@pytest.mark.skipif(not __import__("shutil").which("node"), reason="node not installed")
def test_your_own_vatsim_aircraft_is_not_drawn_twice(tmp_path):
    """Flare draws you already: your VATSIM copy is found by your CID, or your callsign close to you."""
    import re
    import subprocess
    from pathlib import Path
    src = (Path(__file__).resolve().parent.parent / "flare/web/js/networks.js").read_text(encoding="utf-8")
    fns = re.search(r"const TWIN_DEG = [^\n]*\n", src).group(0) + re.search(r"function isMe\(.*?\n}\n", src, re.S).group(0)
    script = fns + """
const me = {lat: 49.5, lng: 0.1}, my = {cid: "1234567", callsigns: ["EZY17JR"]};
console.log(JSON.stringify([
  isMe("vatsim", {callsign: "XYZ", cid: 1234567, lat: 10, lon: 10}, me, my),   // your CID, wherever it is
  isMe("vatsim", {callsign: "EZY17JR", cid: 9, lat: 49.55, lon: 0.05}, me, my), // your callsign, next to you
  isMe("ivao", {callsign: "EZY17JR", cid: 9, lat: 49.55, lon: 0.05}, me, my),
  isMe("vatsim", {callsign: "EZY17JR", cid: 9, lat: 52, lon: 0.1}, me, my),     // same callsign, far away
  isMe("vatsim", {callsign: "BAW1", cid: 9, lat: 49.5, lon: 0.1}, me, my),      // someone else next to you
  isMe("vatsim", {callsign: "EZY17JR", cid: 1234567, lat: 49.5, lon: 0.1}, null, my)]));  // no aircraft of yours drawn"""
    f = tmp_path / "me.js"
    f.write_text(script, encoding="utf-8")
    out = subprocess.run(["node", str(f)], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == [True, True, True, False, False, False]


@pytest.mark.skipif(not __import__("shutil").which("node"), reason="node not installed")
def test_friends_online_lists_every_network_they_are_on(tmp_path):
    import re
    import subprocess
    from pathlib import Path
    src = (Path(__file__).resolve().parent.parent / "flare/web/js/networks.js").read_text(encoding="utf-8")
    fns = "".join(re.search(pat, src, re.S).group(0) for pat in (
        r"function pilotId\(p\)[^\n]*\n", r"const TWIN_DEG.*?\n}\n", r"function friendsOnline\(.*?\n}\n"))
    script = fns + """
const fl = {callsign: "EZY17JR", fid: 49053042, lat: 51.1, lon: -0.2};
const vat = {callsign: "EZY17JR", cid: 1234567, lat: 51.12, lon: -0.18}, other = {callsign: "BAW1", cid: 555, lat: 1, lon: 1};
const feeds = [["flare", {pilots: [fl]}], ["vatsim", {pilots: [vat, other]}], ["ivao", {error: "offline"}]];
const twins = linkTwins([fl], [["vatsim", vat], ["vatsim", other]]);
const on = friendsOnline(feeds, twins, new Set(["49053042", "555", "999"]));
console.log(JSON.stringify(Object.fromEntries(on)));"""
    f = tmp_path / "fo.js"
    f.write_text(script, encoding="utf-8")
    out = subprocess.run(["node", str(f)], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == {"49053042": [{"net": "flare", "callsign": "EZY17JR"}, {"net": "vatsim", "callsign": "EZY17JR"}],
                               "555": [{"net": "vatsim", "callsign": "BAW1"}]}


def test_ground_stands_mapped_twice_show_once():
    """Guernsey maps each stand as a point ("Stand 1") and as a lead-in line ("1") from the taxiway: one stand, at the point."""
    from flare.ground import simplify
    twy = [{"lat": 49.4330, "lon": -2.6050}, {"lat": 49.4330, "lon": -2.5950}]
    osm = {"elements": [
        {"type": "way", "tags": {"aeroway": "taxiway", "ref": "A"}, "geometry": twy},
        # lead-in drawn from the stand to the taxiway: its end is on the taxiway, the stand is its start
        {"type": "way", "tags": {"aeroway": "parking_position", "ref": "1"},
         "geometry": [{"lat": 49.4322, "lon": -2.6000}, {"lat": 49.4330, "lon": -2.6000}]},
        {"type": "node", "tags": {"aeroway": "parking_position", "name": "Stand 1"}, "lat": 49.43215, "lon": -2.60002},
        # a stand with only a lead-in, drawn taxiway -> stand
        {"type": "way", "tags": {"aeroway": "parking_position", "ref": "2"},
         "geometry": [{"lat": 49.4330, "lon": -2.5980}, {"lat": 49.4322, "lon": -2.5980}]},
        # a lead-in drawn stand -> taxiway, not joined to a taxiway vertex
        {"type": "way", "tags": {"aeroway": "parking_position", "ref": "3"},
         "geometry": [{"lat": 49.4321, "lon": -2.5960}, {"lat": 49.43295, "lon": -2.59601}]}]}
    d = simplify(osm)
    assert d["stands"] == [["Stand 1", 49.43215, -2.60002], ["2", 49.4322, -2.598], ["3", 49.4321, -2.596]]
    assert d["v"] >= 2


def test_ground_refetches_tiles_from_before_stand_fix_and_preloads_airports(tmp_path):
    from flare.ground import Ground
    db = RunwayDB.load(BUNDLED_DEMO)
    e = [x for x in db.ends if x.airport == "EGLL"][0]
    x, y = Ground.tile_xy(e.lat, e.lon)
    (tmp_path / "ground").mkdir()
    (tmp_path / "ground" / f"12_{x}_{y}.json").write_text(json.dumps({"taxiways": [], "stands": [], "holds": []}), encoding="utf-8")
    calls = []
    osm = {"elements": [{"type": "way", "tags": {"aeroway": "taxiway", "ref": "A"},
                         "geometry": [{"lat": e.lat, "lon": e.lon}, {"lat": e.lat + .001, "lon": e.lon}]}]}
    g = Ground(tmp_path, runways=lambda: db, fetch=lambda q: calls.append(q) or json.dumps(osm).encode())
    assert (x, y) in g.airport_tiles("egll") and not g.is_cached(x, y)
    g.prefetch(["EGLL", None, ""], wait=True)
    assert calls and g.is_cached(x, y)
    n = len(calls)
    g.prefetch(["EGLL"], wait=True)                                       # asked once
    assert len(calls) == n and g.tile(x, y)["taxiways"]


def test_ground_old_cached_tile_shows_each_stand_once(tmp_path):
    """A tile saved before the stand fix is tidied when read, so stands don't show twice while the fresh download is slow or fails."""
    from flare.ground import Ground
    x, y = Ground.tile_xy(49.4348, -2.6020)
    (tmp_path / "ground").mkdir()
    old = {"taxiways": [], "holds": [], "stands": [["1", 49.4330, -2.6000], ["Stand 1", 49.43215, -2.60002], ["2", 49.4330, -2.5990],
                                                   ["Stand 2", 49.4321, -2.5990], ["Stand 21", 49.4300, -2.6100]]}
    (tmp_path / "ground" / f"12_{x}_{y}.json").write_text(json.dumps(old), encoding="utf-8")
    down = Ground(tmp_path, runways=lambda: None, fetch=lambda q: (_ for _ in ()).throw(OSError("down")))
    assert [s[0] for s in down.tile(x, y)["stands"]] == ["Stand 1", "Stand 2", "Stand 21"]
    assert down.nearest_stand(49.43216, -2.60001) == "Stand 1"
