"""Online ATC along the route: a Nice -> Heathrow flight through three made-up square sectors."""
from flare.routeatc import densify, plan_atc, where_now


def square(s, n, w, e):
    return {"type": "Polygon", "coordinates": [[[w, s], [e, s], [e, n], [w, n], [w, s]]]}


ROUTE = [["LFMN", 43.66, 7.21], ["MID", 47.5, 3.0], ["EGLL", 51.47, -0.45]]
ONLINE = {
    "sectors": {"LFMM": square(42, 46, 2, 9), "LFFF": square(46, 50, -1, 6), "EGTT": square(50, 52.5, -3, 2),
                "EDGG": square(48, 52, 7, 12)},
    "atc": [
        {"callsign": "EGTT_CTR", "kind": "CTR", "fir": "EGTT", "freq": "127.830"},
        {"callsign": "LFMN_TWR", "kind": "TWR", "freq": "118.700"},
        {"callsign": "LFMN_GND", "kind": "GND", "freq": "121.700"},
        {"callsign": "EGLL_APP", "kind": "APP", "fir": None, "freq": "119.720"},
        {"callsign": "LFMM_CTR", "kind": "CTR", "fir": "LFMM", "freq": "133.200"},
        {"callsign": "EDGG_CTR", "kind": "CTR", "fir": "EDGG", "freq": "136.955"},     # not on the route
        {"callsign": "LFFF_CTR", "kind": "CTR", "fir": "LFFF", "freq": "128.100"},
        {"callsign": "KJFK_TWR", "kind": "TWR", "freq": "119.100"},                    # another airport
        {"callsign": "LFMN_ATIS", "kind": "ATIS", "freq": "136.575"},
    ],
}


def names(r):
    return [x["callsign"] for x in r["items"]]


def states(r):
    return {x["callsign"]: x["state"] for x in r["items"]}


def test_densify_follows_the_route():
    d = densify(ROUTE)
    assert d[0][0] == [43.66, 7.21] and d[-1][0][0] == __import__("pytest").approx(51.47)
    assert all(b[1] - a[1] <= 10.01 for a, b in zip(d, d[1:]))


def test_simbrief_points_with_fix_details():
    # SimBrief navlog points carry a 4th item: {t: fix type, f: freq, a: altitude, ...}
    route = [["LFMN", 43.66, 7.21], ["MID", 47.5, 3.0, {"t": "wpt", "a": 36000}], ["EGLL", 51.47, -0.45]]
    assert densify(route) == densify(ROUTE)
    plan = plan_atc(ONLINE, route, "LFMN", "EGLL")
    assert names(where_now(plan, None)) == names(where_now(plan_atc(ONLINE, ROUTE, "LFMN", "EGLL"), None))


def test_atc_in_the_order_you_meet_them():
    plan = plan_atc(ONLINE, ROUTE, "LFMN", "EGLL")
    assert names(where_now(plan, None)) == ["LFMN_ATIS", "LFMN_GND", "LFMN_TWR", "LFMM_CTR", "LFFF_CTR", "EGTT_CTR", "EGLL_APP"]
    assert [x["phase"] for x in plan["items"]] == ["dep"] * 3 + ["enroute"] * 3 + ["arr"]


def test_updates_as_you_fly():
    plan = plan_atc(ONLINE, ROUTE, "LFMN", "EGLL")
    at_gate = states(where_now(plan, [43.66, 7.21], on_ground=True))
    assert at_gate["LFMN_GND"] == "now" and at_gate["LFMN_TWR"] == "now" and at_gate["LFFF_CTR"] == "next"
    cruise = where_now(plan, [47.5, 3.0])
    st = states(cruise)
    assert "LFMN_TWR" not in st and "LFMN_ATIS" not in st      # the departure's controllers go once you've left
    assert st["LFMM_CTR"] == "passed" and st["LFFF_CTR"] == "now" and st["EGTT_CTR"] == "next"
    nxt = next(x for x in cruise["items"] if x["callsign"] == "EGTT_CTR")
    assert 100 < nxt["dist_nm"] < 250
    final = states(where_now(plan, [51.4, -0.3]))
    assert final["EGLL_APP"] == "now" and final["LFFF_CTR"] == "passed"


def test_no_route_no_atc():
    no_route = plan_atc(ONLINE, [], "LFMN", "EGLL")                      # only the airports' own controllers
    assert {x["phase"] for x in no_route["items"]} == {"dep", "arr"}
    assert where_now(plan_atc({"atc": []}, ROUTE, "LFMN", "EGLL"), [45, 5])["items"] == []


def test_approach_area_only_when_you_are_low_enough():
    # an approach area halfway along: at cruise you're over it, so it isn't on your route
    online = {"sectors": {"T:MID": square(47, 48, 2.5, 3.5)},
              "atc": [{"callsign": "MID_APP", "kind": "APP", "fir": "T:MID", "freq": "120.000"}]}
    assert names(where_now(plan_atc(online, ROUTE, "LFMN", "EGLL", 35000), None)) == []
    low = [ROUTE[0], ["MID", 47.5, 3.0, {"a": 9000}], ROUTE[2]]
    plan = plan_atc(online, low, "LFMN", "EGLL")
    assert names(where_now(plan, None)) == ["MID_APP"]
    assert states(where_now(plan, [47.5, 3.0], alt_ft=9000))["MID_APP"] == "now"
    assert states(where_now(plan, [47.5, 3.0], alt_ft=30000))["MID_APP"] != "now"


def test_booked_positions_are_listed_but_never_now_or_next():
    online = {**ONLINE, "booked": [{"callsign": "LFMN_APP", "kind": "APP", "booked": True,
                                    "start": "2026-12-11T17:45:00Z", "end": "2026-12-11T20:00:00Z"}]}
    plan = plan_atc(online, ROUTE, "LFMN", "EGLL")
    at_gate = where_now(plan, [43.66, 7.21], on_ground=True)
    b = next(x for x in at_gate["items"] if x["callsign"] == "LFMN_APP")
    assert b["booked"] and b["state"] not in ("now", "next") and b["start"] == "2026-12-11T17:45:00Z"
    assert states(at_gate)["LFFF_CTR"] == "next"


def test_area_levels_from_the_name():
    from flare.networks import levels_from_name
    assert levels_from_name("London TMA (Up to FL195) - London") == (None, 19500)
    assert levels_from_name("Adria Radar (Upper FL335+)") == (33500, None)
    assert levels_from_name("Stavanger Offshore ACC (Below FL85) - Polaris") == (None, 8500)
    assert levels_from_name("Lowveld Military Airspace Sector (SFC-FL195)") == (None, 19500)
    assert levels_from_name("Madrid (Covers Above FL245 Zamora Sector)") == (24500, None)
    assert levels_from_name("Barcelona (FL305-) - Barcelona") == (None, None)      # ambiguous: left alone
    assert levels_from_name("Langen Radar (Giessen) - Langen") == (None, None)


def test_centres_by_their_levels():
    # a TMA up to FL195 and an upper sector from FL335, both halfway along a route flown at FL350
    online = {"sectors": {"TMA": square(47, 48, 2.5, 3.5), "UPPER": square(47, 48, 2.5, 3.5)},
              "atc": [{"callsign": "TMA_CTR", "kind": "CTR", "fir": "TMA", "ceil_ft": 19500},
                      {"callsign": "UPP_CTR", "kind": "CTR", "fir": "UPPER", "floor_ft": 33500}]}
    route = [ROUTE[0], ["MID", 47.5, 3.0, {"a": 35000}], ROUTE[2]]
    plan = plan_atc(online, route, "LFMN", "EGLL")
    assert names(where_now(plan, None)) == ["UPP_CTR"]
    low = plan_atc(online, [ROUTE[0], ["MID", 47.5, 3.0, {"a": 15000}], ROUTE[2]], "LFMN", "EGLL")
    assert names(where_now(low, None)) == ["TMA_CTR"]
    assert states(where_now(plan, [47.5, 3.0], alt_ft=35000))["UPP_CTR"] == "now"
    assert states(where_now(plan, [47.5, 3.0], alt_ft=20000))["UPP_CTR"] != "now"
