"""You on VATSIM (connection, prefile, plan checks, squawk) and reading ATIS texts."""
import time
from types import SimpleNamespace

from flare.vatsim import OnlineWatch, airport_atis, find_me, parse_atis, plan_checks, route_words, squawk_check

ME = {"cid": 1234567, "name": "Test Pilot", "callsign": "BAW123", "server": "UK", "latitude": 51.2, "longitude": -0.5,
      "altitude": 12000, "transponder": "4521", "logon_time": "2026-12-01T10:00:00Z",
      "flight_plan": {"flight_rules": "I", "aircraft_short": "A20N", "departure": "LFMN", "arrival": "EGLL",
                      "altitude": "FL360", "route": "N0450F360 MERLU1A MERLU UM730 RAPID DCT ABB ALESO1H",
                      "assigned_transponder": "4521", "revision_id": 3}}
OTHER = {**ME, "cid": 999, "callsign": "DLH4", "latitude": 50.0, "longitude": 8.0, "altitude": 30000}
FEED = {"pilots": [OTHER, ME], "prefiles": [{"cid": 555, "callsign": "EZY9", "flight_plan": {"departure": "EGKK", "arrival": "LFMN"}}]}
PLAN = {"origin": "LFMN", "destination": "EGLL", "aircraft": "A20N", "cruise_alt": 36000,
        "route": "MERLU1A MERLU UM730 RAPID ABB ALESO1H"}


def test_found_by_cid_callsign_or_position():
    assert find_me(FEED, cid="1234567")["matched_by"] == "cid"
    assert find_me(FEED, callsign="baw123", pos=(51.3, -0.4, 12000))["matched_by"] == "callsign"
    assert find_me(FEED, callsign="BAW123", pos=(40.0, 10.0, 12000)) is None      # same callsign, far away: not you
    me = find_me(FEED, pos=(51.21, -0.49, 11800))
    assert me["matched_by"] == "position" and me["callsign"] == "BAW123"
    assert find_me(FEED, pos=(51.21, -0.49, 30000)) is None                        # wrong height
    assert find_me(FEED) is None


def test_not_mistaken_for_a_neighbour():
    """You're not online, but another aircraft sits right next to you (the METAL at Biggin Hill)."""
    metal = {**OTHER, "cid": 42, "callsign": "METAL", "latitude": 51.33, "longitude": 0.03, "altitude": 600, "heading": 30,
             "groundspeed": 0, "flight_plan": {"departure": "EGKB", "arrival": "BGGH"}}
    feed = {"pilots": [metal], "prefiles": []}
    plan = {"origin": "EGKB", "destination": "LFBH"}
    assert find_me(feed, cid="1234567", pos=(51.33, 0.03, 600)) is None             # your CID isn't online: not you
    assert find_me(feed, pos=(51.33, 0.03, 600, 30, 0, True), plan=plan) is None   # on the ground next to it
    flying = {**metal, "groundspeed": 250, "altitude": 8000}
    feed = {"pilots": [flying], "prefiles": []}
    assert find_me(feed, pos=(51.33, 0.03, 8000, 30, 250, False), plan=plan) is None              # filed elsewhere
    assert find_me(feed, pos=(51.33, 0.03, 8000, 210, 250, False)) is None                        # opposite heading
    assert find_me(feed, pos=(51.33, 0.03, 8000, 35, 260, False), plan={**plan, "destination": "BGGH"})["callsign"] == "METAL"


def test_prefile_is_found_by_cid():
    me = find_me(FEED, cid="555")
    assert me["state"] == "prefiled" and me["plan"]["arr"] == "LFMN"


def test_route_words_ignore_dct_levels_airports_and_procedures():
    assert route_words("LFMN N0450F360 MERLU1A MERLU DCT UM730/N0450F380 RAPID ALESO1H EGLL", "LFMN", "EGLL") == \
        ["MERLU", "UM730", "RAPID"]


def test_plan_checks():
    me = find_me(FEED, cid="1234567")
    assert plan_checks(me["plan"], PLAN) == []
    diff = plan_checks(me["plan"], {**PLAN, "cruise_alt": 38000, "aircraft": "A320", "route": "MERLU UM730 RAPID BIG"})
    what = {d["what"]: d for d in diff}
    assert set(what) == {"Aircraft", "Cruise level", "Route"}
    assert what["Cruise level"]["filed"] == "FL360"
    assert plan_checks(me["plan"], {**PLAN, "cruise_alt": "FL360"}) == []          # a plan made in Flare keeps "FL360" and what["Route"]["missing"] == ["BIG"] and what["Route"]["extra"] == ["ABB"]


def test_squawk():
    me = find_me(FEED, cid="1234567")
    assert squawk_check(me) == {"assigned": "4521", "set": "4521", "ok": True}
    me["transponder"] = "2000"
    assert squawk_check(me)["ok"] is False
    me["plan"]["assigned_squawk"] = "0000"
    assert squawk_check(me)["ok"] is None


def test_atis_heathrow_style():
    p = parse_atis(["THIS IS HEATHROW INFORMATION KILO TIME 1020Z. LANDING RUNWAY 27R. DEPARTURE RUNWAY 27L.",
                    "EXPECT ILS APPROACH. TRANSITION LEVEL 70. TAXIWAY B CLOSED. QNH 1013."], None)
    assert p == {"letter": "K", "arr": ["27R"], "dep": ["27L"], "approach": "ILS", "qnh": "1013"}


def test_atis_us_style_and_code_field():
    p = parse_atis(["KJFK ATIS INFO X 1051Z. 31012KT 10SM FEW250 A2992 (TWO NINER NINER TWO).",
                    "ILS RWY 22L APCH IN USE, DEPARTING RWY 22R. SIMUL APCHS IN USE RWYS 22L AND 22R.",
                    "HOLD SHORT RWY 31L. NOTAMS... ADVS YOU HAVE INFO X."], "X")
    assert p["letter"] == "X" and p["arr"] == ["22L", "22R"] and p["dep"] == ["22R"]
    assert p["approach"] == "ILS" and p["qnh"] == "2992"


def test_atis_in_use_counts_for_both_and_closed_is_ignored():
    p = parse_atis(["EDDF INFORMATION BRAVO. RUNWAY IN USE 25 LEFT AND 25 CENTER. RWY 18 FOR TAKEOFF ONLY. RWY 07R CLOSED."])
    assert p["letter"] == "B" and p["arr"] == ["25L", "25C"] and p["dep"] == ["25L", "25C", "18"]


def test_airport_atis_separate_arrival_and_departure():
    atc = [{"callsign": "KJFK_D_ATIS", "kind": "ATIS", "code": "D", "freq": "135.900", "info": ["DEP RWY 31L"]},
           {"callsign": "KJFK_A_ATIS", "kind": "ATIS", "code": "A", "freq": "128.725", "info": ["EXPECT ILS RWY 31R APCH. LDG RWY 31R"]},
           {"callsign": "EGLL_ATIS", "kind": "ATIS", "code": "K", "info": ["LANDING RUNWAY 27R. DEPARTURE RUNWAY 27L."]}]
    a = airport_atis(atc, "KJFK")
    assert a["arr"]["letter"] == "A" and a["arr"]["runways"] == ["31R"] and a["arr"]["approach"] == "ILS"
    assert a["dep"]["letter"] == "D" and a["dep"]["runways"] == ["31L"]
    eg = airport_atis(atc, "EGLL")
    assert eg["arr"]["runways"] == ["27R"] and eg["dep"]["runways"] == ["27L"] and eg["arr"]["letter"] == "K"
    assert airport_atis(atc, "LFMN") is None


class FakeNetworks:
    def __init__(self):
        self.atc = [{"callsign": "EGLL_ATIS", "kind": "ATIS", "code": "K", "info": ["LANDING RUNWAY 27R."]}]

    def vatsim_feed(self):
        return {**FEED, "error": None}

    def online(self, net):
        return {"atc": self.atc}


def make_watch(sample):
    settings = SimpleNamespace(get=lambda k: {"network": "vatsim", "vatsim_cid": "1234567", "callsign": ""}.get(k))
    engine = SimpleNamespace(networks=FakeNetworks(), last_sample=sample, last_sample_wall=time.time())
    notices = []
    w = OnlineWatch(settings, engine, flight=lambda: PLAN, publish=lambda e, d: notices.append(d))
    return w, engine, notices


def test_watch_status_tags_flights_and_announces_atis_changes():
    s = SimpleNamespace(lat=51.2, lon=-0.5, alt_ft=12000, on_ground=False)
    w, engine, notices = make_watch(s)
    st = w.status()
    assert st["me"]["callsign"] == "BAW123" and st["checks"] == [] and st["squawk"]["ok"] is True
    assert st["atis"]["arr"]["arr"]["runways"] == ["27R"]
    rep = {}
    w.tag(rep)
    assert rep["online"] == {"network": "vatsim", "callsign": "BAW123", "cid": 1234567}
    w.tick()
    assert notices == []                                     # first letter seen: nothing to announce
    engine.networks.atc = [{"callsign": "EGLL_ATIS", "kind": "ATIS", "code": "L", "info": ["LANDING RUNWAY 27L. ILS APPROACH."]}]
    w.tick()
    assert len(notices) == 1 and notices[0]["letter"] == "L" and "27L" in notices[0]["text"] and "(was K)" in notices[0]["text"]


def test_not_tagged_when_never_seen_online():
    w, _, _ = make_watch(None)
    rep = {}
    w.tag(rep)
    assert "online" not in rep
