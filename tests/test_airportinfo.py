"""The map's airport panel: time zones, your rank at an airport, its ATC and traffic, and the whole answer."""
import json
from types import SimpleNamespace

from flare.airportinfo import atc_at, brief, details, rank, traffic_at, your_flights
from flare.efb import Metars
from flare.networks import VatSpy
from flare.runways import RunwayDB
from flare.storage import Logbook
from flare.timezones import zone_for

DAT = """[Airports]
KMCO|Orlando International Airport|28.42889|-81.31600|MCO|KZJX|0
KJFK|John F Kennedy International Airport|40.63975|-73.77893|JFK|KZNY|0
EGLL|London Heathrow Airport|51.4775|-0.46139|LHR|EGTT|0
"""
# a square sector around Florida, and one far away
SECTORS = {"KZJX": {"type": "Polygon", "coordinates": [[[-84, 26], [-78, 26], [-78, 32], [-84, 32], [-84, 26]]]},
           "KZNY": {"type": "Polygon", "coordinates": [[[-76, 39], [-72, 39], [-72, 42], [-76, 42], [-76, 39]]]}}


def test_time_zones_from_the_icao_code_and_position():
    assert zone_for("KMCO", 28.43, -81.32) == "America/New_York"       # Orlando: Eastern, not Kentucky or Indiana
    assert zone_for("KPNS", 30.47, -87.19) == "America/Chicago"         # Pensacola: Central
    assert zone_for("KPHX", 33.43, -112.01) == "America/Phoenix"
    assert zone_for("KLAX", 33.94, -118.41) == "America/Los_Angeles"
    assert zone_for("KDEN", 39.86, -104.67) == "America/Denver"
    assert zone_for("EGLL", 51.47, -0.46) == "Europe/London"
    assert zone_for("EGLL") == "Europe/London"                          # one zone: no position needed
    assert zone_for("YSSY", -33.95, 151.18) == "Australia/Sydney"
    assert zone_for("YPPH", -31.94, 115.97) == "Australia/Perth"
    assert zone_for("GCLP", 27.93, -15.39) == "Atlantic/Canary"         # Spain, but the Canaries
    assert zone_for("XXXX", 0, 0) is None


def test_rank_by_flights():
    assert rank(0) == {"name": None, "at": 0, "next": {"name": "Visitor", "at": 1}, "progress": 0.0}
    r = rank(10)
    assert r["name"] == "Familiar" and r["next"] == {"name": "Regular", "at": 25} and r["progress"] == 0.25
    assert rank(500)["next"] is None and rank(500)["progress"] == 1.0


def test_your_flights_count_both_ends(tmp_path):
    lb = Logbook(tmp_path / "logbook.db")
    for o, d, at in (("EGLL", "KMCO", "2026-12-01T10:00:00"), ("KMCO", "KJFK", "2026-12-05T10:00:00"), ("EGLL", "LFPG", "2026-12-06T10:00:00")):
        lb.query_all("INSERT INTO flights (created_at, origin, destination, report) VALUES (?, ?, ?, '{}')", (at, o, d))
    y = your_flights(lb, "KMCO")
    assert (y["flights"], y["departures"], y["arrivals"], y["last"]) == (2, 1, 1, "2026-12-05T10:00:00")
    assert y["rank"]["name"] == "Visitor"
    assert your_flights(lb, "KSFO")["flights"] == 0


def test_atc_covering_the_airport_by_group():
    online = {"sectors": SECTORS, "atc": [
        {"callsign": "JAX_30_CTR", "kind": "CTR", "freq": "135.925", "fir": "KZJX"},
        {"callsign": "NY_CTR", "kind": "CTR", "freq": "125.325", "fir": "KZNY"},           # doesn't cover Orlando
        {"callsign": "F11_APP", "kind": "APP", "freq": "119.400", "fir": "KZJX"},
        {"callsign": "MCO_GND", "kind": "GND", "freq": "121.800"},                         # US style: the FAA code
        {"callsign": "KMCO_TWR", "kind": "TWR", "freq": "118.450"},
        {"callsign": "KMCO_ATIS", "kind": "ATIS", "freq": "121.250", "code": "K", "info": ["ORLANDO INFO K"]},
        {"callsign": "KJFK_TWR", "kind": "TWR", "freq": "119.100"}]}
    g = atc_at(online, "KMCO", {"KMCO", "MCO"}, 28.43, -81.32)
    assert [a["callsign"] for a in g["enroute"]] == ["JAX_30_CTR"]
    assert [a["callsign"] for a in g["approach"]] == ["F11_APP"]
    assert [a["callsign"] for a in g["tower"]] == ["KMCO_TWR", "MCO_GND"]               # tower before ground
    assert g["atis"][0]["code"] == "K" and g["atis"][0]["info"] == ["ORLANDO INFO K"]


def test_traffic_lists_every_network_once():
    spy = VatSpy(DAT)
    feeds = {
        "vatsim": {"airports": {"KMCO": {"arr": [{"cs": "AAL712", "name": "Damon", "dep": "EIDW", "nm": 120},
                                                 {"cs": "JBU499", "name": "Tony", "dep": "KLGA", "nm": 40}],
                                         "landed": [{"cs": "FDX3258", "name": "Gene", "dep": "KRIC"}],
                                         "dep": [{"cs": "VIR92", "name": "Ann", "arr": "EGLL"}]}}},
        # Flare pilots: one is also on VATSIM as AAL712; the other is only on Flare, at the gate
        "flare": {"pilots": [{"callsign": "AAL712", "lat": 30.0, "lon": -80.0, "gs": 400, "dep": "EIDW", "arr": "KMCO"},
                             {"callsign": "BAW2037", "lat": 28.43, "lon": -81.31, "gs": 0, "dep": "KMCO", "arr": "EGLL"}]},
    }
    tr = traffic_at(feeds, spy, "KMCO")
    assert [(r["cs"], r["net"], r["status"]) for r in tr["arrivals"]] == [
        ("FDX3258", "vatsim", "landed"), ("JBU499", "vatsim", "arr"), ("AAL712", "vatsim", "arr")]
    assert next(r for r in tr["arrivals"] if r["cs"] == "AAL712")["flare"] is True
    assert [(r["cs"], r["net"], r["other"]) for r in tr["departures"]] == [("BAW2037", "flare", "EGLL"), ("VIR92", "vatsim", "EGLL")]


class FakeNetworks:
    def __init__(self):
        self.spy = VatSpy(DAT)

    def vatspy(self):
        return self.spy

    def online(self, net):
        if net == "ivao":
            return {"pilots": [], "atc": [], "error": "Couldn't load IVAO data"}
        return {"pilots": [], "atc": [{"callsign": "KMCO_TWR", "kind": "TWR", "freq": "118.450"}], "sectors": {},
                "airports": {"KMCO": {"arr": [{"cs": "AAL712", "name": "Damon", "dep": "EIDW", "nm": 120}]}}}


def test_details_puts_it_all_together(tmp_path):
    lb = Logbook(tmp_path / "logbook.db")
    lb.query_all("INSERT INTO flights (created_at, origin, destination, report) VALUES ('2026-12-01T10:00:00', 'EGLL', 'KMCO', '{}')")
    metar = [{"icaoId": "KMCO", "rawOb": "KMCO 132253Z 11011KT 10SM FEW040 23/17 A3003", "fltCat": "VFR", "name": "Orlando Intl, FL, US"}]
    board = SimpleNamespace(airport=lambda icao: {"icao": icao, "month": 3, "week": 2, "today": 1,
                                                  "top": [{"rank": 1, "fid": 12345678, "name": "Ace", "flights": 3}]})
    eng = SimpleNamespace(networks=FakeNetworks(), detector=SimpleNamespace(runways=RunwayDB()),
                          metars=Metars(fetch=lambda url: json.dumps(metar).encode()), logbook=lb, leaderboard=board, presence=None)
    d = details(eng, "kmco")
    assert (d["icao"], d["iata"], d["name"], d["country"], d["tz"]) == ("KMCO", "MCO", "Orlando International Airport", "US", "America/New_York")
    assert d["metar"]["category"] == "VFR" and d["metar"]["qnh_inhg"] == 30.03 and d["metar"]["wind"]["spd"] == 11
    assert d["you"]["flights"] == 1 and d["flare"]["top"][0]["name"] == "Ace"
    assert [a["callsign"] for a in d["atc"]["vatsim"]["tower"]] == ["KMCO_TWR"]
    assert d["errors"] == {"ivao": "Couldn't load IVAO data"}
    assert [r["cs"] for r in d["traffic"]["arrivals"]] == ["AAL712"]
    assert details(eng, "!!")["error"] == "unknown airport"


def test_details_without_networks_or_leaderboard(tmp_path):
    eng = SimpleNamespace(networks=None, detector=SimpleNamespace(runways=RunwayDB()), logbook=Logbook(tmp_path / "l.db"),
                          metars=Metars(fetch=lambda url: b"[]"), leaderboard=None, presence=None)
    d = details(eng, "EGLL")
    assert d["name"] == "" and d["tz"] == "Europe/London" and d["atc"] == {} and d["traffic"] == {"arrivals": [], "departures": []}
    assert d["flare"]["error"] and d["metar"]["raw"] == ""


def test_brief_is_just_the_header():
    """Another pilot's flight plan on the map only needs each airport's name, codes, position and weather."""
    metar = [{"icaoId": "KMCO", "rawOb": "KMCO 132253Z 11011KT 10SM FEW040 23/17 A3003", "fltCat": "VFR"}]
    eng = SimpleNamespace(networks=FakeNetworks(), detector=SimpleNamespace(runways=RunwayDB()),
                          metars=Metars(fetch=lambda url: json.dumps(metar).encode()))
    d = brief(eng, "kmco")
    assert (d["icao"], d["iata"], d["name"]) == ("KMCO", "MCO", "Orlando International Airport")
    assert d["metar"]["category"] == "VFR" and isinstance(d["lat"], float) and "traffic" not in d
    assert brief(eng, "!!")["error"] == "unknown airport"
