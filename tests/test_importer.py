"""Importing flights from CSV files, and punctuality against a schedule."""
import time
from datetime import datetime

from flare import importer
from flare.flights import edit_times
from flare.hangar import Hangar
from flare.simbrief import on_time
from flare.storage import Logbook

POS = {"EGLL": (51.47, -0.46), "KJFK": (40.64, -73.78), "EGJJ": (49.21, -2.2), "LFPG": (49.01, 2.55)}


def test_columns_are_recognised_by_their_headings():
    cols = importer.match_columns(["Date", "Dep ICAO", "Arrival Airport", "Aircraft Type", "Reg", "Callsign",
                                   "Block Time (hh:mm)", "Distance (nm)", "Fuel Used (kg)", "Landing Rate (fpm)", "Remarks"])
    assert cols == {"date": 0, "origin": 1, "destination": 2, "aircraft": 3, "registration": 4, "flight_no": 5,
                    "block": 6, "distance": 7, "fuel": 8, "landing_rate": 9, "notes": 10}
    assert importer.match_columns(["From", "To", "Departure time (UTC)"]) == {"origin": 0, "destination": 1, "off_blocks": 2}


def test_durations_and_dates():
    d = importer.duration_min
    assert d("1:35", None) == 95 and d("01:35:30", None) == 95.5 and d("1h 35m", None) == 95 and d("2h", None) == 120
    assert d("95", "min") == 95 and d("1.5", "h") == 90 and d("", None) is None
    w = importer.parse_when
    assert w("2026-11-01")[0] == datetime(2026, 11, 1) and w("2026-11-01")[1] is False
    assert w("2026-11-01 14:05")[0] == datetime(2026, 11, 1, 14, 5)
    assert w("03/04/2026", dayfirst=True)[0] == datetime(2026, 4, 3)
    assert w("03/04/2026", dayfirst=False)[0] == datetime(2026, 3, 4)
    assert w("1 Nov 2026")[0] == datetime(2026, 11, 1)
    from datetime import timezone
    assert w("2026-11-01T14:05:00Z")[0] == datetime.fromtimestamp(datetime(2026, 11, 1, 14, 5, tzinfo=timezone.utc).timestamp())
    assert w("2026-11-01T16:05:00+02:00")[0] == datetime.fromtimestamp(datetime(2026, 11, 1, 14, 5, tzinfo=timezone.utc).timestamp())
    assert importer._dayfirst(["25/12/2026", "01/02/2026"]) is True and importer._dayfirst(["12/25/2026"]) is False
    assert importer._dayfirst(["01/02/2026"]) is None


CSV = """Date;From;To;Aircraft;Registration;Flight;Block time;Distance (km);Fuel (kg);Landing rate;Tags
25/11/2026;EGJJ;EGLL;A320;G-EZAB;EZY123;1:05;370,4;2500;-145;cargo, night
26/11/2026;egll;kjfk;B77W;G-STBA;BAW117;7:55;;45000;210;
27/11/2026;;LFPG;A320;;;1:00;;;;
notadate;EGLL;LFPG;A320;;;1:00;;;;
26/11/2026;EGLL;KJFK;B77W;G-STBA;BAW117;7:55;;;;
"""


def test_parse_a_semicolon_file_with_units():
    r = importer.parse(CSV, position=POS.get)
    assert r["dayfirst"] is True and r["fuel_unit"] == "kg" and r["total"] == 5
    assert [s["line"] for s in r["skipped"]] == [4, 5]
    a, b = r["flights"][0], r["flights"][1]
    assert a["created_at"] == "2026-11-25T00:00:00" and a["origin"] == "EGJJ" and a["destination"] == "EGLL"
    assert a["times"]["block_min"] == 65 and a["distance"]["flown_nm"] == 200.0 and a["fuel"]["block_lb"] == 5512
    assert a["landing_vs_fpm"] == -145 and a["tags"] == ["cargo", "night"] and a["imported"] is True
    assert a["flight"] == {"flight": "EZY123", "registration": "G-EZAB", "aircraft": "A320", "origin": "EGJJ", "destination": "EGLL"}
    assert a["score"] == {"total": None, "grade": None}
    assert b["origin"] == "EGLL" and b["landing_vs_fpm"] == -210
    assert 2900 < b["distance"]["flown_nm"] < 3000 and b["distance"]["great_circle_nm"] == b["distance"]["flown_nm"]


def test_off_and_on_blocks_give_the_block_time_across_midnight():
    csv = "date,origin,destination,off blocks,on blocks\n2026-11-01,EGLL,KJFK,23:10,07:40\n"
    f = importer.parse(csv)["flights"][0]
    assert f["times"]["block_min"] == 510 and f["created_at"] == "2026-11-01T23:10:00"
    assert f["block_on_at"] - f["block_off_at"] == 510 * 60


def test_bare_hours_are_recognised():
    csv = "date,origin,destination,flight time\n2026-11-01,EGLL,LFPG,1.2\n2026-11-02,LFPG,EGLL,0.9\n"
    assert [f["times"]["block_min"] for f in importer.parse(csv)["flights"]] == [72, 54]


def test_missing_columns_explained():
    r = importer.parse("when,where\n1,2\n")
    assert "departure airport" in r["error"] and "arrival airport" in r["error"]


def test_import_previews_then_imports_without_duplicates():
    lb = Logbook(":memory:")
    h = Hangar(lb)
    pre = importer.run(lb, CSV, position=POS.get)
    assert pre["ready"] == 2 and pre["duplicates"] == 1 and pre["skipped_n"] == 2 and not lb.list_flights()
    assert pre["sample"][0]["origin"] == "EGJJ" and pre["sample"][0]["block_min"] == 65
    res = importer.run(lb, CSV, commit=True, hangar=h, position=POS.get)
    assert res["imported"] == 2 and len(lb.list_flights()) == 2
    again = importer.run(lb, CSV, commit=True, hangar=h, position=POS.get)
    assert again["imported"] == 0 and again["duplicates"] == 3
    e = {x["origin"]: x for x in lb.logbook_entries()}
    assert e["EGJJ"]["imported"] == 1 and e["EGJJ"]["registration"] == "G-EZAB" and e["EGJJ"]["tags"] == ["cargo", "night"]
    ac = h.find("G-STBA")
    assert ac["flights"] == 1 and ac["minutes"] == 475 and ac["location"] == "KJFK"
    assert lb.flight_stats()["n"] == 2


def test_an_old_imported_flight_does_not_move_the_aircraft():
    lb = Logbook(":memory:")
    h = Hangar(lb)
    h.save({"registration": "G-EZAB", "type": "A320", "location": "LFPG"})
    rep = {"created_at": "2026-12-01T10:00:00", "origin": "EGLL", "destination": "LFPG", "aircraft": "A320",
           "times": {"block_min": 60, "air_min": 50}, "distance": {"flown_nm": 200}, "fuel": {"block_lb": 3000},
           "score": {"total": 80, "grade": "B"}, "flight": {"registration": "G-EZAB"}}
    rep["id"] = lb.add_flight(rep)
    h.credit(rep)
    importer.run(lb, CSV, commit=True, hangar=h)
    ac = h.find("G-EZAB")
    assert ac["location"] == "LFPG" and ac["flights"] == 2 and ac["last_flown"] == "2026-12-01T10:00:00"
    # the newest flight is listed first, whatever order they were added in
    assert lb.list_flights()[0]["created_at"] == "2026-12-01T10:00:00"
    assert [r["created_at"][:10] for r in h.detail(ac["id"])["recent"]] == ["2026-12-01", "2026-11-25"]


# ------------------------------------------------------------------ punctuality
def _ts(s):
    return time.mktime(time.strptime(s, "%Y-%m-%dT%H:%M:%S"))


def test_on_time_uses_the_real_block_times():
    # logged at take-off (10:15) after a 15-minute taxi; off blocks 10:00, on blocks 11:20
    r = {"created_at": "2026-11-29T10:15:00", "departure_id": 1, "landing_id": 2,
         "times": {"block_min": 80, "taxi_out_min": 15}, "block_off_at": _ts("2026-11-29T10:00:00"),
         "block_on_at": _ts("2026-11-29T11:20:00")}
    sched = {"sched_out": _ts("2026-11-29T10:00:00"), "sched_in": _ts("2026-11-29T11:10:00")}
    assert on_time(sched, r) == {"off_block_delay_min": 0, "arrival_delay_min": 10, "on_time": True}
    # without them, the taxi-out is taken off the logged time
    r2 = {k: v for k, v in r.items() if k not in ("block_off_at", "block_on_at")}
    assert on_time(sched, r2) == {"off_block_delay_min": 0, "arrival_delay_min": 10, "on_time": True}
    # a flight that started in the air: logged at touchdown
    r3 = {"created_at": "2026-11-29T11:40:00", "departure_id": None, "landing_id": 2, "times": {"taxi_in_min": 5}}
    assert on_time(sched, r3) == {"arrival_delay_min": 35, "on_time": False}


def test_editing_times_works_out_punctuality_again():
    rep = {"created_at": "2026-11-29T10:15:00", "departure_id": 1, "landing_id": 2, "times": {"block_min": 80},
           "flight": {"sched_out": _ts("2026-11-29T10:00:00"), "sched_in": _ts("2026-11-29T11:10:00"),
                      "arrival_delay_min": 99, "on_time": False}}
    assert edit_times(rep, {"off_blocks": "10:05", "airborne": "10:15", "touchdown": "11:00", "on_blocks": "11:08"})["ok"]
    assert rep["block_off_at"] == _ts("2026-11-29T10:05:00") and rep["block_on_at"] == _ts("2026-11-29T11:08:00")
    assert rep["flight"]["arrival_delay_min"] == -2 and rep["flight"]["on_time"] is True
    assert rep["flight"]["off_block_delay_min"] == 5


def test_punctuality_stats():
    lb = Logbook(":memory:")
    assert lb.flight_stats()["punctuality"] == {"n": 0}
    for arr, dep in ((-3, 0), (10, 4), (40, 30), (None, None)):
        rep = {"created_at": "2026-11-01T10:00:00", "origin": "EGLL", "destination": "LFPG", "aircraft": "A320",
               "times": {"block_min": 60, "air_min": 50}, "distance": {"flown_nm": 200}, "fuel": {"block_lb": 1},
               "score": {"total": 80, "grade": "B"}, "flight": {}}
        if arr is not None:
            rep["flight"] = {"arrival_delay_min": arr, "off_block_delay_min": dep, "on_time": arr <= 15}
        lb.add_flight(rep)
    p = lb.flight_stats()["punctuality"]
    assert p == {"n": 3, "on_time": 2, "pct": 67, "avg_delay_min": 16, "early": 1, "worst_delay_min": 40,
                 "left_late": 1, "departures": 3}
    assert sorted(e["arrival_delay_min"] for e in lb.logbook_entries() if e["arrival_delay_min"] is not None) == [-3, 10, 40]


def test_the_template_imports_cleanly(tmp_path):
    lb = Logbook(":memory:")
    r = importer.run(lb, importer.TEMPLATE, {}, commit=False)
    assert r["ready"] == 2 and not r["skipped_n"] and not r.get("unmapped")
    assert set(r["columns"]) == set(importer.FIELDS)
    assert r["fuel_unit"] == "kg"
