import json

from flare.app import AppContext, Settings
from flare.simbrief import ofp_view, parse_ofp
from flare.updater import Updater


def raw_ofp(request_id="123456"):
    fix = lambda ident, lat, lon, **kw: {"ident": ident, "name": ident, "type": "wpt", "via_airway": "DCT", "pos_lat": str(lat),
                                          "pos_long": str(lon), "altitude_feet": "36000", "distance": "50", "time_total": "1800",
                                          "fuel_plan_onboard": "6000", "wind_dir": "250", "wind_spd": "45", "oat": "-55",
                                          "oat_isa_dev": "2", "groundspeed": "460", **kw}
    return {
        "params": {"request_id": request_id, "units": "kgs", "time_generated": "1800000000"},
        "general": {"icao_airline": "BAW", "flight_number": "613", "route": "AMIMO DCT DANKO P7 BARMI", "initial_altitude": "36000",
                    "costindex": "15", "route_distance": "1290"},
        "origin": {"icao_code": "ENTC", "name": "Tromso", "plan_rwy": "36",
                   "notam": [{"notam_id": "A1/26", "notam_text": "RWY 36 ILS U/S"}, {"notam_id": "A2/26", "notam_text": "TWY B CLSD"}]},
        "destination": {"icao_code": "EGLL", "name": "Heathrow", "plan_rwy": "27L", "notam": {"notam_id": "B9/26", "notam_text": "RWY 27L DISPLACED THR"}},
        "alternate": {"icao_code": "EGCC", "name": "Manchester", "notam": []},
        "aircraft": {"icaocode": "A320", "reg": "G-EUYY", "name": "A320"},
        "atc": {"callsign": "BAW613", "flightplan_text": "(FPL-BAW613-IS\n-A320/M-SDE2E3FGHIJ1RWY/LB1\n-ENTC1050\n-N0450F360 AMIMO DCT DANKO\n-EGLL0302 EGCC)"},
        "times": {"sched_out": "1800000000", "est_out": "1800000600", "sched_in": "1800011000", "est_in": "1800011300",
                  "est_block": "11040", "est_time_enroute": "10920", "taxi_out": "600"},
        "weights": {"est_zfw": "58780", "max_zfw": "62500", "est_tow": "69519", "max_tow": "78000", "est_ldw": "62000",
                    "max_ldw": "66000", "payload": "15000", "pax_count": "150"},
        "fuel": {"plan_ramp": "10854", "enroute_burn": "7502", "taxi": "115"},
        "navlog": {"fix": [fix("AMIMO", 69.0, 18.0), fix("DANKO", 65.0, 12.0, wind_data={"level": [
            {"altitude": "34000", "wind_dir": "240", "wind_spd": "40", "oat": "-50"},
            {"altitude": "38000", "wind_dir": "260", "wind_spd": "55", "oat": "-57"}]})]},
        "weather": {"orig_metar": "ENTC 101020Z 36010KT 9999 FEW020 M05/M09 Q1002", "dest_taf": "TAF EGLL 101100Z 1012/1118 24012KT 9999 SCT030"},
        "files": {"directory": "https://www.simbrief.com/ofp/flightplans/", "pdf": {"link": "ENTCEGLL_PDF_1.pdf"}},
        "text": {"plan_html": "<div><pre><b>[ OFP ]</b>\n<!--BKMK///OFP///0-->P 1 OF 8 BA613/10 TOS-LHR &amp; more<br>MIN CONT.... 616</pre></div>"},
    }


def test_ofp_view_sections():
    v = ofp_view(raw_ofp())
    assert v["id"] == "123456" and v["flight"] == "BAW613" and v["units"] == "kg"
    assert v["route"] == "ENTC/36 AMIMO DCT DANKO P7 BARMI EGLL/27L"
    s = v["summary"]
    assert (s["zfw"], s["payload"], s["fuel"], s["tow"], s["ete"], s["cruise_alt"], s["cost_index"], s["distance"]) == \
        (58780, 15000, 10854, 69519, 10920, 36000, "15", 1290)
    # the OFP text loses its tags and comments, keeps its line breaks and decodes entities
    assert v["text"] == "[ OFP ]\nP 1 OF 8 BA613/10 TOS-LHR & more\nMIN CONT.... 616"
    assert "<" not in v["text"]
    assert v["times"]["est_out"] == 1800000600 and v["times"]["est_block"] == 11040
    assert v["weights"]["max_tow"] == 78000 and v["fuel"]["enroute_burn"] == 7502
    assert [r["ident"] for r in v["navlog"]] == ["AMIMO", "DANKO"] and v["navlog"][0]["lat"] == 69.0
    assert [lv["alt"] for lv in v["winds"][1]["levels"]] == [34000, 38000]
    assert v["icao_fpl"].startswith("(FPL-BAW613")
    wx = {w["role"]: w for w in v["weather"]}
    assert wx["origin"]["metar"].startswith("ENTC") and wx["destination"]["taf"].startswith("TAF EGLL") and wx["alternate"]["icao"] == "EGCC"
    # NOTAMs come as a list or a single item
    assert [(n["icao"], n["id"]) for n in v["notams"]] == [("ENTC", "A1/26"), ("ENTC", "A2/26"), ("EGLL", "B9/26")]
    assert v["pdf"] == "https://www.simbrief.com/ofp/flightplans/ENTCEGLL_PDF_1.pdf"


def test_ofp_view_copes_with_a_sparse_plan():
    assert ofp_view({}) is None and ofp_view([]) is None
    v = ofp_view({"general": {"route": "DCT"}, "navlog": [], "origin": [], "weather": []})
    assert v["navlog"] == [] and v["notams"] == [] and v["weather"] == [] and v["text"] == "" and v["pdf"] == ""


def test_app_serves_the_ofp_of_the_current_simbrief_plan(tmp_path):
    app = AppContext(tmp_path, Updater("0.0.0", tmp_path), Settings(tmp_path / "s.json"))
    assert app.ofp() is None
    (tmp_path / "simbrief_raw.json").write_text(json.dumps(raw_ofp()), encoding="utf-8")
    assert app.ofp() is None                             # no plan loaded yet
    app.flight = parse_ofp(raw_ofp())
    assert app.ofp()["flight"] == "BAW613"
    app.flight = parse_ofp(raw_ofp("999"))               # an older raw file doesn't belong to this plan
    assert app.ofp() is None
    app.flight = {"source": "manual", "id": "manual-1"}  # a plan typed in by hand has no OFP
    assert app.ofp() is None
