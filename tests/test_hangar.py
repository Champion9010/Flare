from flare.hangar import Hangar
from flare.simbrief import parse_ofp, flight_context
from flare.storage import Logbook


def flight(fid_plan, dest="EGLL", block=75.0, nm=300.0):
    return {"id": 7, "created_at": "2026-11-30T10:00:00", "origin": "EGJJ", "destination": dest,
            "times": {"block_min": block, "air_min": 50.0}, "distance": {"flown_nm": nm}, "flight": fid_plan}


def test_add_edit_and_duplicates():
    h = Hangar(Logbook(":memory:"))
    r = h.save({"registration": "g-ezab", "type": "a320x", "home_base": "egjj", "airline": "easyJet"})
    a = r["aircraft"]
    assert a["registration"] == "G-EZAB" and a["type"] == "A320" and a["location"] == "EGJJ"
    assert h.save({"registration": "G-EZAB"})["error"]
    assert h.save({"type": "A320"})["error"]
    assert h.save({"id": a["id"], "name": "Big Bertha"})["aircraft"]["name"] == "Big Bertha"
    assert h.save({"id": a["id"], "image": "javascript:alert(1)"})["aircraft"]["image"] == ""
    assert h.delete(a["id"]) and h.list() == []


def test_credit_moves_aircraft_and_adds_hours():
    lb = Logbook(":memory:")
    h = Hangar(lb)
    a = h.save({"registration": "G-EZAB", "type": "A320", "home_base": "EGJJ"})["aircraft"]
    rep = flight({"hangar_id": a["id"], "registration": "G-EZAB"})
    out = h.credit(rep)
    assert out["location"] == "EGLL" and out["minutes"] == 75 and out["flights"] == 1 and out["flight_ids"] == [7]
    h.credit(flight({"registration": "g-ezab"}, dest="LFPG", block=60))
    a = h.get(a["id"])
    assert a["location"] == "LFPG" and a["minutes"] == 135 and a["flights"] == 2 and a["distance_nm"] == 600


def test_credit_adds_unknown_registration_and_ignores_none():
    h = Hangar(Logbook(":memory:"))
    assert h.credit(flight({})) is None and h.credit(flight(None)) is None
    a = h.credit(flight({"registration": "N123AB", "aircraft": "B738"}))
    assert a["registration"] == "N123AB" and a["type"] == "B738" and a["home_base"] == "EGJJ" and a["location"] == "EGLL"


def test_manual_flight_from_hangar(tmp_path):
    from flare.app import AppContext, Settings
    from flare.updater import Updater
    app = AppContext(tmp_path, Updater("0.0.0", tmp_path), Settings(tmp_path / "s.json"))
    app.hangar = Hangar(Logbook(":memory:"))
    a = app.hangar.save({"registration": "2-EMBR", "type": "E55P", "home_base": "EGJJ"})["aircraft"]
    r = app.set_manual_flight({"hangar_id": a["id"], "destination": "EGLL"})
    f = r["flight"]
    assert f["origin"] == "EGJJ" and f["registration"] == "2-EMBR" and f["aircraft"] == "E55P" and f["hangar_id"] == a["id"]
    assert flight_context(f, {"origin": "EGJJ", "destination": "EGLL"})["hangar_id"] == a["id"]


def fix(ident, lat, lon, ss, via):
    return {"ident": ident, "pos_lat": str(lat), "pos_long": str(lon), "is_sid_star": ss, "via_airway": via}


def test_sids_and_stars():
    ofp = {"origin": {"icao_code": "EGLL", "pos_lat": "51.47", "pos_long": "-0.46"},
           "destination": {"icao_code": "LFPG", "pos_lat": "49.0", "pos_long": "2.55"},
           "navlog": {"fix": [fix("D145", 51.4, -0.4, "1", "DET2J"), fix("DET", 51.3, 0.6, "1", "DET2J"),
                              fix("LYD", 51.0, 0.9, "0", "L6"), fix("BOGNA", 49.6, 1.8, "1", "BOGN6E"),
                              fix("LFPG", 49.0, 2.55, "1", "BOGN6E")]}}
    p = parse_ofp(ofp)["procedures"]
    assert [x["kind"] for x in p] == ["sid", "star"]
    assert p[0]["name"] == "DET2J" and [x[0] for x in p[0]["points"]] == ["EGLL", "D145", "DET", "LYD"]
    assert p[1]["name"] == "BOGN6E" and [x[0] for x in p[1]["points"]] == ["LYD", "BOGNA", "LFPG"]
    assert parse_ofp({**ofp, "navlog": {"fix": [fix("LYD", 51, .9, "0", "L6")]}})["procedures"] == []


def test_seeded_from_past_flights():
    lb = Logbook(":memory:")
    for dest, mins in (("EGLL", 60.0), ("LFPG", 45.0)):
        lb.add_flight({"created_at": "2026-11-01T10:00:00", "origin": "EGJJ", "destination": dest, "aircraft": "A320",
                       "times": {"block_min": mins, "air_min": mins - 10}, "distance": {"flown_nm": 200.0},
                       "fuel": {"block_lb": 1}, "score": {"total": 80, "grade": "B"},
                       "flight": {"registration": "G-EZAB", "aircraft": "A320"}})
    h = Hangar(lb)
    [a] = h.list()
    assert a["registration"] == "G-EZAB" and a["flights"] == 2 and a["minutes"] == 105 and a["location"] == "LFPG"
    h.delete(a["id"])
    assert Hangar(lb).list() == []                   # seeded once only: deleting stays deleted


def test_planned_flight_parks_new_aircraft(tmp_path):
    from flare.app import AppContext, Settings
    from flare.updater import Updater
    app = AppContext(tmp_path, Updater("0.0.0", tmp_path), Settings(tmp_path / "s.json"))
    app.hangar = Hangar(Logbook(":memory:"))
    f = app.set_manual_flight({"origin": "EGLL", "destination": "LFPG", "aircraft": "A319", "registration": "g-eupj"})["flight"]
    [a] = app.hangar.list()
    assert a["registration"] == "G-EUPJ" and a["type"] == "A319" and a["location"] == "EGLL" and f["hangar_id"] == a["id"]
    # planning again in the same aircraft reuses it, and a flight without a registration adds nothing
    assert app.set_manual_flight({"origin": "LFPG", "destination": "EGLL", "registration": "G-EUPJ"})["flight"]["hangar_id"] == a["id"]
    assert app.set_manual_flight({"origin": "EGLL", "destination": "EGJJ"})["flight"]["hangar_id"] is None
    assert len(app.hangar.list()) == 1


def test_planned_flight_fills_airline(tmp_path):
    from flare.airlines import airline_name
    from flare.app import AppContext, Settings
    from flare.updater import Updater
    assert airline_name("BAW") == "British Airways" and airline_name("ZZZ") == "ZZZ" and airline_name("ZZZ1", True) == ""
    app = AppContext(tmp_path, Updater("0.0.0", tmp_path), Settings(tmp_path / "s.json"))
    app.hangar = Hangar(Logbook(":memory:"))
    app._park_aircraft({"registration": "G-EUPJ", "aircraft": "A319", "origin": "EGLL", "airline": "BAW"})
    assert app.hangar.find("G-EUPJ")["airline"] == "British Airways"
    # hand-planned: a known airline callsign names it; a registration-style callsign doesn't
    app.set_manual_flight({"origin": "EGLL", "destination": "EGJJ", "registration": "G-EZAB", "callsign": "EZY12AB"})
    app.set_manual_flight({"origin": "EGLL", "destination": "EGJJ", "registration": "G-ABCD", "callsign": "GABCD"})
    assert app.hangar.find("G-EZAB")["airline"] == "easyJet" and app.hangar.find("G-ABCD")["airline"] == ""
    # an existing aircraft gets a missing airline filled in, but one you typed is kept
    app.hangar.save({"id": app.hangar.find("G-EUPJ")["id"], "airline": "BA retro livery"})
    app._park_aircraft({"registration": "G-EUPJ", "airline": "BAW"})
    app._park_aircraft({"registration": "G-ABCD", "airline": "AUR"})
    assert app.hangar.find("G-EUPJ")["airline"] == "BA retro livery" and app.hangar.find("G-ABCD")["airline"] == "Aurigny"


def test_simbrief_flight_has_airline_code():
    ofp = {"general": {"icao_airline": "BAW", "flight_number": "12"},
           "origin": {"icao_code": "EGLL", "pos_lat": "51.47", "pos_long": "-0.46"},
           "destination": {"icao_code": "LFPG", "pos_lat": "49.0", "pos_long": "2.55"}, "navlog": {"fix": []}}
    f = parse_ofp(ofp)
    assert f["airline"] == "BAW" and f["flight"] == "BAW12"


PS = {"photos": [{"id": "1", "thumbnail": {"src": "https://t.plnspttrs.net/1_t.jpg"},
                  "thumbnail_large": {"src": "https://t.plnspttrs.net/1_280.jpg"},
                  "link": "https://www.planespotters.net/photo/1/g-euyy", "photographer": "A. Spotter"}]}


def test_automatic_photo_and_your_own_wins():
    from flare.hangar import fetch_photo
    asked = []
    get = lambda url: asked.append(url) or PS
    assert fetch_photo("g-euyy", get)["photo_auto"] == "https://t.plnspttrs.net/1_280.jpg"
    assert asked == ["https://api.planespotters.net/pub/photos/reg/G-EUYY"]
    assert fetch_photo("G-EUYY", lambda u: {"photos": []}) is None
    odd = fetch_photo("G-EUYY", lambda u: {"photos": [{**PS["photos"][0], "link": "https://evil.example/x"}]})
    assert odd["photo_link"] == "https://www.planespotters.net/photos/reg/G-EUYY"          # credit still leads to Planespotters

    h = Hangar(Logbook(":memory:"))
    a = h.save({"registration": "G-EUYY", "type": "A320"})["aircraft"]
    assert a["photo"] == "" and a["photo_by"] is None
    a = h.fill_photo(a["id"], get, now=1000.0)
    assert a["photo"] == "https://t.plnspttrs.net/1_280.jpg"
    assert a["photo_by"] == {"name": "A. Spotter", "link": "https://www.planespotters.net/photo/1/g-euyy"}
    a = h.save({"id": a["id"], "image": "https://example.com/mine.jpg"})["aircraft"]
    assert a["photo"] == "https://example.com/mine.jpg" and a["photo_by"] is None          # yours overrides
    a = h.save({"id": a["id"], "image": ""})["aircraft"]
    assert a["photo"] == "https://t.plnspttrs.net/1_280.jpg"                                 # back to the automatic one
    a = h.save({"id": a["id"], "registration": "G-EUYZ"})["aircraft"]
    assert a["photo"] == "" and a["photo_checked"] == 0                                    # another airframe: look again


def test_photo_lookup_not_repeated_too_often():
    h = Hangar(Logbook(":memory:"))
    a = h.save({"registration": "G-ABCD"})["aircraft"]
    calls = []
    none = lambda u: calls.append(u) or {"photos": []}
    h.fill_photo(a["id"], none, now=1000.0)
    h.fill_photo(a["id"], none, now=2000.0)                    # nothing found an hour ago: don't ask again yet
    h.fill_photo(a["id"], none, now=1000.0 + 86400 + 1)        # a day later: try again
    assert len(calls) == 2

    def offline(u):
        raise OSError("offline")
    b = h.save({"registration": "G-WXYZ"})["aircraft"]
    assert h.fill_photo(b["id"], offline)["photo_checked"] == 0   # failed: retried next time


def test_set_departure_runway_and_sid(tmp_path):
    from flare.app import AppContext, Settings
    from flare.runways import BUNDLED_DEMO, RunwayDB
    from flare.updater import Updater
    app = AppContext(tmp_path, Updater("0.0.0", tmp_path), Settings(tmp_path / "s.json"))
    db = RunwayDB.load(BUNDLED_DEMO)
    assert app.set_departure({"origin_rwy": "27L"}, db)["error"] == "Plan a flight first"
    app.set_manual_flight({"origin": "EGLL", "destination": "LFMN", "route": "MAXI1F MAXIT DCT"})
    r = app.set_departure({"origin_rwy": "27l", "sid": "maxi1f"}, db)
    f = r["flight"]
    assert f["origin_rwy"] == "27L" and f["procedures"] == [{"kind": "sid", "name": "MAXI1F", "points": [], "manual": True}]
    assert "isn't at EGLL" in app.set_departure({"origin_rwy": "04"}, db)["error"]
    assert app.set_departure({"sid": "HELLO"}, db)["error"].startswith("That doesn't look like a SID")
    # a SimBrief SID with its drawn legs is kept when you pick the same one; STARs are left alone
    app.flight["procedures"] = [{"kind": "sid", "name": "DET2J", "points": [["EGLL", 51.4, -0.4], ["DET", 51.3, 0.6]]},
                                {"kind": "star", "name": "BOGN6E", "points": []}]
    f = app.set_departure({"origin_rwy": "09R", "sid": "DET2J"}, db)["flight"]
    assert len(f["procedures"][0]["points"]) == 2 and f["procedures"][1]["kind"] == "star"
    f = app.set_departure({"origin_rwy": "", "sid": ""}, db)["flight"]
    assert f["origin_rwy"] == "" and [p["kind"] for p in f["procedures"]] == ["star"]


def test_set_arrival_runway_and_star(tmp_path):
    from flare.app import AppContext, Settings
    from flare.runways import BUNDLED_DEMO, RunwayDB
    from flare.updater import Updater
    app = AppContext(tmp_path, Updater("0.0.0", tmp_path), Settings(tmp_path / "s.json"))
    db = RunwayDB.load(BUNDLED_DEMO)
    app.set_manual_flight({"origin": "EGLL", "destination": "EGLL"})
    f = app.set_procedures({"origin_rwy": "27L", "sid": "MAXI1F", "destination_rwy": "09r", "star": "bnn1b"}, db)["flight"]
    assert f["origin_rwy"] == "27L" and f["destination_rwy"] == "09R"
    assert [(p["kind"], p["name"]) for p in f["procedures"]] == [("sid", "MAXI1F"), ("star", "BNN1B")]
    f = app.set_procedures({"destination_rwy": "27R"}, db)["flight"]            # only what's sent changes
    assert f["origin_rwy"] == "27L" and f["destination_rwy"] == "27R" and len(f["procedures"]) == 2
    assert "STAR" in app.set_procedures({"star": "X1"}, db)["error"]


def test_set_arrival_via(tmp_path):
    from flare.app import AppContext, Settings
    from flare.updater import Updater
    app = AppContext(tmp_path, Updater("0.0.0", tmp_path), Settings(tmp_path / "s.json"))
    app.set_manual_flight({"origin": "EGLL", "destination": "EGKK"})
    f = app.set_procedures({"star": "tany1g", "via": "ils26l"})["flight"]
    assert f["destination_via"] == "ILS26L" and "destination_trans" not in f
    f = app.set_procedures({"destination_rwy": "26L"})["flight"]               # untouched when not sent
    assert f["destination_via"] == "ILS26L"
    assert app.set_procedures({"via": ""})["flight"]["destination_via"] == ""
    assert "VIA" in app.set_procedures({"via": "X"})["error"]
    f = app.set_procedures({"destination_rwy": "27R", "star": "ales1h", "via": "big", "trans": "aleso"})["flight"]
    assert (f["destination_rwy"], f["destination_via"], f["destination_trans"]) == ("27R", "BIG", "ALESO")
    assert "TRANS" in app.set_procedures({"trans": "X"})["error"]


def test_flight_without_takeoff_or_block_times_still_counts_hours(tmp_path):
    from flare.flights import _mins, _track_min
    assert _track_min([[100.0, 51, 0], [1900.0, 52, 1]]) == 30 and _track_min([]) is None
    assert _mins({"t": 500}, {"t": 100}) is None                  # the sim's clock was reset: no negative time
    lb = Logbook(tmp_path / "l.db")
    h = Hangar(lb)
    rep = {"created_at": "2026-12-04T10:00:00", "origin": "EGJB", "destination": "LKPR", "aircraft": "GLEX",
           "times": {"block_min": None, "air_min": None}, "distance": {"flown_nm": 600.0}, "fuel": {"block_lb": 1},
           "score": {"total": 80, "grade": "B"}, "flight": {"registration": "CS-GLJ", "aircraft": "GLEX"},
           "track": [[0.0, 49.4, -2.6, 0, 0, 0], [5400.0, 50.1, 14.3, 0, 0, 0]]}
    rep["id"] = lb.add_flight(rep)
    assert h.credit(rep)["minutes"] == 90


def test_hours_missing_from_earlier_flights_are_counted_on_start(tmp_path):
    lb = Logbook(tmp_path / "l.db")
    h = Hangar(lb)
    rep = {"created_at": "2026-12-04T10:00:00", "origin": "EGJB", "destination": "LKPR", "aircraft": "GLEX",
           "times": {"block_min": None, "air_min": None}, "distance": {"flown_nm": 600.0}, "fuel": {"block_lb": 1},
           "score": {"total": 80, "grade": "B"}, "flight": {"registration": "CS-GLJ"},
           "track": [[0.0, 49.4, -2.6, 0, 0, 0], [3600.0, 50.1, 14.3, 0, 0, 0]]}
    fid = lb.add_flight(rep)
    a = h.save({"registration": "CS-GLJ"})["aircraft"]
    with lb._lock:                                            # as an older Flare credited it: one flight, no time
        lb._db.execute("UPDATE hangar SET flights=1, minutes=0, flight_ids=? WHERE id=?", (f"[{fid}]", a["id"]))
        lb._db.commit()
    assert Hangar(lb).get(a["id"])["minutes"] == 60


def test_times_entered_by_hand_for_a_flight_flare_joined_late(tmp_path):
    from flare.flights import clock_times, edit_times
    lb = Logbook(tmp_path / "l.db")
    h = Hangar(lb)
    rep = {"created_at": "2026-12-04T19:40:00", "origin": None, "destination": "LKPR", "aircraft": "GLEX", "air_start": True,
           "times": {"taxi_out_min": None, "air_min": None, "taxi_in_min": 6.0, "block_min": 6.0},
           "distance": {"flown_nm": 3.0}, "fuel": {"block_lb": 40, "remaining_lb": 1500},
           "score": {"total": 80, "grade": "B"}, "flight": {"registration": "CS-GLJ"}, "track": []}
    rep["id"] = fid = lb.add_flight(rep)
    assert h.credit(rep)["minutes"] == 6
    form = clock_times(rep, "2026-12-04T19:40:00")
    assert form == {"off_blocks": "", "airborne": "", "touchdown": "19:40", "on_blocks": "19:46"}
    assert edit_times(dict(rep), {"off_blocks": "25:00", "on_blocks": "19:46"})["error"]
    assert edit_times(dict(rep), {"touchdown": "19:40"})["error"]
    old = h._flight_minutes(fid)
    rep = lb.get_flight(fid)
    assert edit_times(rep, {**form, "off_blocks": "17:59", "airborne": "1804", "fuel_used_lb": 3500, "origin": "egjb"})["ok"]
    assert rep["times"] == {"taxi_out_min": 5.0, "air_min": 96.0, "taxi_in_min": 6.0, "block_min": 107.0}
    assert rep["fuel"]["block_lb"] == 3500 and rep["clock"]["airborne"] == "18:04" and rep["times_edited"]
    assert lb.update_flight(fid, rep)
    assert lb.list_flights()[0]["block_min"] == 107 and lb.list_flights()[0]["origin"] == "EGJB"
    assert h.retime(fid, old)["minutes"] == 107                 # the hangar's hours follow
    assert clock_times(lb.get_flight(fid))["off_blocks"] == "17:59"
    # past midnight
    r2 = {"times": {}}
    assert edit_times(r2, {"off_blocks": "23:50", "on_blocks": "01:10"})["ok"] and r2["times"]["block_min"] == 80


def test_route_points_carry_fix_details():
    def fx(ident, lat, lon, t="", freq="", alt="", ss="0", via="DCT"):
        return {"ident": ident, "pos_lat": str(lat), "pos_long": str(lon), "type": t, "frequency": freq, "altitude_feet": alt,
                "is_sid_star": ss, "via_airway": via}
    ofp = {"origin": {"icao_code": "EGKK", "pos_lat": "51.15", "pos_long": "-0.19"},
           "destination": {"icao_code": "EGLL", "pos_lat": "51.47", "pos_long": "-0.46"},
           "navlog": {"fix": [fx("KKW01", 51.1, -0.3, "wpt", "", "3000", "1", "LAM6M"), fx("MAY", 51.0, 0.1, "vor", "117.9", "6000"),
                              fx("EPM", 51.3, -0.4, "ndb", "316", "5000"), fx("5130N", 51.5, -1, "ltlg"), fx("ODD", 51.6, -1.1)]}}
    pts = parse_ofp(ofp)["route_points"]
    assert pts[0] == ["EGKK", 51.15, -0.19] and pts[-1] == ["EGLL", 51.47, -0.46]
    assert pts[1] == ["KKW01", 51.1, -0.3, {"t": "wpt", "a": 3000}]
    assert pts[2][3] == {"t": "vor", "f": "117.90", "a": 6000} and pts[3][3] == {"t": "ndb", "f": "316", "a": 5000}
    assert pts[4][3] == {"t": "ll"} and pts[5] == ["ODD", 51.6, -1.1]           # nothing known: no details
    sid = parse_ofp(ofp)["procedures"][0]
    assert sid["kind"] == "sid" and sid["points"][1] == ["KKW01", 51.1, -0.3, {"t": "wpt", "a": 3000}]



def test_photo_lookup_says_what_happened():
    h = Hangar(Logbook(":memory:"))
    a = h.save({"registration": "OY-KBH", "type": "A321"})["aircraft"]

    def offline(u):
        raise OSError("timed out")
    assert h.fill_photo(a["id"], offline)["photo_note"] == "Couldn't reach Planespotters.net (timed out)"
    assert h.fill_photo(a["id"], lambda u: {"photos": []})["photo_note"] == "Planespotters.net has no photo of OY-KBH"
    # "Look again" asks even though it looked a moment ago; a thumbnail-only reply is enough
    a = h.fill_photo(a["id"], lambda u: {"photos": [{"thumbnail": {"src": "https://t.plnspttrs.net/9.jpg"}, "photographer": "B"}]},
                     force=True)
    assert a["photo"] == "https://t.plnspttrs.net/9.jpg" and a["photo_note"] == "found"
    assert a["photo_by"]["link"] == "https://www.planespotters.net/photos/reg/OY-KBH"


def test_photo_from_the_window_when_planespotters_turns_flare_away():
    h = Hangar(Logbook(":memory:"))
    a = h.save({"registration": "OY-KBH", "type": "A321"})["aircraft"]

    def forbidden(u):
        raise OSError("HTTP Error 403: Forbidden")
    assert h.fill_photo(a["id"], forbidden)["photo_note"].startswith("Couldn't reach Planespotters.net")
    # the window's copy of Planespotters' reply: only pictures on Planespotters' own servers are taken
    bad = {"photos": [{"thumbnail_large": {"src": "https://evil.example/x.jpg"}, "link": "https://www.planespotters.net/photo/1"}]}
    assert h.photo_from_reply(a["id"], bad)["photo"] == ""
    good = {"photos": [{"thumbnail_large": {"src": "https://t.plnspttrs.net/123_280.jpg"}, "photographer": "C. Spotter",
                        "link": "https://www.planespotters.net/photo/123/oy-kbh"}]}
    a = h.photo_from_reply(a["id"], good)
    assert a["photo"] == "https://t.plnspttrs.net/123_280.jpg" and a["photo_by"]["name"] == "C. Spotter"
    b = h.save({"registration": "G-ABCD"})["aircraft"]
    assert h.photo_failed(b["id"], "TypeError: Failed to fetch")["photo_note"] == "Couldn't reach Planespotters.net (TypeError: Failed to fetch)"


def test_map_flight_card_fetches_a_blocked_photo_itself():
    """An aircraft added when a flight starts shows its photo on the map straight away: the flight card looks again
    soon while the photo is pending, and asks Planespotters from the window itself, not only on the hangar page."""
    import pathlib
    js = (pathlib.Path(__file__).resolve().parents[1] / "flare" / "web" / "js" / "map.js").read_text(encoding="utf-8")
    card = js[js.index("function renderFlightCard"):js.index("// ---- aircraft picker")]
    assert "photoFromWindow(" in card and "psBlocked(" in card
    assert "acPending ? 3000 : 15000" in card


def test_change_aircraft_mid_flight(tmp_path, monkeypatch):
    from flare import simbrief
    from flare.app import AppContext, Settings
    from flare.updater import Updater
    app = AppContext(tmp_path, Updater("0.0.0", tmp_path), Settings(tmp_path / "s.json"))
    app.hangar = hg = Hangar(Logbook(tmp_path / "l.db"))
    assert app.set_aircraft({"registration": "CS-GLB"}) == {"error": "Plan a flight first"}
    plan = {"id": "77", "flight": "NJE462", "origin": "LIMF", "destination": "EGGD", "aircraft": "GLEX",
            "aircraft_name": "Global Express", "registration": "N400SB", "route": "DCT", "fuel_plan": {"reserve": 900}}
    monkeypatch.setattr(simbrief, "fetch_latest", lambda *a, **k: dict(plan))
    app.fetch_simbrief(wait=True)
    old = app.flight["hangar_id"]
    assert app.set_aircraft({"registration": " "}) == {"error": "Enter a registration"}
    assert app.set_aircraft({"registration": "cs-glb"}) == {"ok": True}
    f = app.flight
    assert (f["registration"], f["aircraft"], f["aircraft_name"]) == ("CS-GLB", "GLEX", "Global Express")
    assert (f["id"], f["route"], f["fuel_plan"]) == ("77", "DCT", {"reserve": 900})        # the plan itself stays
    assert f["hangar_id"] == hg.find("CS-GLB")["id"] != old
    app.fetch_simbrief(wait=True)                                   # the same plan again: the change is kept
    assert app.flight["registration"] == "CS-GLB"
    hg.save({"registration": "G-LEAR", "type": "GL5T"})
    app.set_aircraft({"registration": "G-LEAR"})                    # from the hangar: its type comes along
    assert (app.flight["aircraft"], app.flight["aircraft_name"]) == ("GL5T", "")
    plan["id"] = "78"                                               # another plan: its own aircraft
    app.fetch_simbrief(wait=True)
    assert app.flight["registration"] == "N400SB" and app.flight["hangar_id"] == old


def test_typed_registration_beats_the_picked_aircraft(tmp_path):
    from flare.app import AppContext, Settings
    from flare.updater import Updater
    app = AppContext(tmp_path, Updater("0.0.0", tmp_path), Settings(tmp_path / "s.json"))
    app.hangar = hg = Hangar(Logbook(tmp_path / "l.db"))
    a = hg.save({"registration": "G-EZAB", "type": "A20N"})["aircraft"]
    go = lambda reg: app.set_manual_flight({"origin": "EGLL", "destination": "EHAM", "hangar_id": a["id"], "registration": reg})["flight"]
    assert go("G-EZTK")["registration"] == "G-EZTK" and app.flight["hangar_id"] != a["id"]
    assert go("GEZAB")["registration"] == "G-EZAB" and app.flight["hangar_id"] == a["id"]
