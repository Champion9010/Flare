"""Overweight landings explained from the OFP (overweight.py)."""
import copy
import json
import time

import pytest

from flare import coaching, simbrief
from flare.app import AppContext, Settings
from flare.friends import Friends
from flare.overweight import backfill, fits, takeoff_facts
from flare.simbrief import landing_context, parse_ofp
from flare.storage import Logbook
from flare.updater import Updater
from test_ofp import raw_ofp

LB = 2.20462


def ofp(max_ldw=66000, est_ldw=62000, zfw=58000, takeoff=11500, burn=7500, units="kgs", **over):
    r = raw_ofp()
    r["params"].update(units=units, time_generated=str(int(time.time()) - 3 * 3600))
    r["weights"].update(est_zfw=str(zfw), est_ldw=str(est_ldw), est_tow=str(zfw + takeoff), max_ldw=str(max_ldw))
    r["fuel"] = {"plan_takeoff": str(takeoff), "plan_ramp": str(takeoff + 200), "enroute_burn": str(burn),
                 "plan_landing": str(takeoff - burn), "reserve": "1000", "alternate_burn": "1500"}
    r.update(over)
    return r


def landing(zfw, to_fuel, left, airport="EGLL", origin="ENTC", aircraft="Fenix A320", k=LB):
    """A landing report; weights in the plan's units (k: lb per unit)."""
    return {"type": "landing", "kind": "landing", "created_at": "2026-12-22T20:47:05", "aircraft": aircraft,
            "runway": {"airport": airport, "ident": "27L", "touchdown_distance_ft": 1500, "centerline_offset_ft": 2},
            "touchdown": {"vs_fpm": -144, "g_peak": 1.06, "weight_lb": round((zfw + left) * k), "fuel_lb": round(left * k)},
            "takeoff": {"airport": origin, "weight_lb": round((zfw + to_fuel) * k), "fuel_lb": round(to_fuel * k)}}


def why(raw, rep):
    rep["flight"] = landing_context(parse_ofp(raw), rep)
    coaching.apply_landing(rep)
    return rep.get("overweight_why")


def ids(w):
    return [t["id"] for t in w["reasons"]]


@pytest.mark.parametrize("args,expected", [
    ((63000, 11500, 4000), ["ow_zfw"]),                     # loaded too heavy
    ((58000, 16500, 9000), ["ow_fuel"]),                    # too much fuel
    ((58000, 16500, 12000), ["ow_fuel", "ow_burn"]),        # too much fuel, and less of it burned
    ((61000, 14000, 6500), ["ow_zfw", "ow_fuel"]),
])
def test_names_what_was_heavier(args, expected):
    w = why(ofp(), landing(*args))
    assert ids(w) == expected
    zfw, to, left = args
    rows = {r["k"]: r for r in w["rows"]}
    assert abs(rows["zfw"]["actual"] - zfw) <= 1 and rows["zfw"]["plan"] == 58000
    assert abs(rows["burn"]["actual"] - (to - left)) <= 1 and rows["ldw"]["plan"] == 62000
    assert w["max"] == 66000 and abs(w["over_by"] - (zfw + left - 66000)) <= 1 and w["unit"] == "kg"


def test_landing_early_and_pounds():
    w = why(ofp(), landing(58000, 11500, 10500, airport="ENTC"))        # back to where it took off
    assert ids(w) == ["ow_early"] and "ENTC instead of EGLL" in w["reasons"][0]["text"]
    w = why(ofp(max_ldw=145000, est_ldw=140000, zfw=130000, takeoff=26000, burn=16000, units="lbs"),
            landing(137000, 26000, 10000, k=1))
    assert w["unit"] == "lb" and ids(w) == ["ow_zfw"] and "7,000 lb" in w["reasons"][0]["text"]


def test_plan_over_or_close_to_the_maximum():
    assert ids(why(ofp(max_ldw=61000), landing(58000, 11500, 4000))) == ["ow_plan"]
    w = why(ofp(max_ldw=62100), landing(58000, 11500, 4422))
    assert ids(w) == ["ow_tight", "ow_burn"] and w["reasons"][0]["p"]["margin"] == 100


def test_only_when_overweight_and_the_plan_is_for_this_flight():
    assert why(ofp(), landing(58000, 11500, 4000)) is None
    assert why(ofp(), landing(63000, 11500, 4000, origin="EGPH")) is None            # took off somewhere else
    rep = landing(63000, 11500, 4000, airport="KJFK")
    rep["takeoff"] = None
    assert why(ofp(), rep) is None
    assert ids(why(ofp(), landing(170000, 40000, 9000, aircraft="PMDG 777-300ER"))) == ["ow_type"]


def test_missing_numbers_fall_back():
    rep = landing(63000, 11500, 4000)
    rep["takeoff"] = None                                                            # started in the air
    assert ids(why(ofp(), rep)) == ["ow_zfw"]
    rep = landing(63000, 11500, 4000)
    rep["touchdown"]["fuel_lb"] = None
    rep["takeoff"] = None
    w = why(ofp(), rep)
    assert ids(w) == ["ow_more"] and [r["k"] for r in w["rows"]] == ["ldw"]


def old_reports():
    """EZY8110's landing as logged before 1.17: 64,841 kg, 422 over the plan, nothing kept of the OFP's fuel."""
    land = {"aircraft": "FenixA320 CFM SL", "touchdown": {"weight_lb": round(64841 * LB), "fuel_lb": round(4151 * LB)},
            "flight": {"id": "7", "flight": "EZY8110", "origin": "LEAL", "destination": "EGKK", "landed_at": "EGKK",
                       "at_destination": True, "units": "kgs", "planned_ldw": 64419, "max_ldw": 64500, "overweight": True}}
    dep = {"runway": {"airport": "LEAL"}, "weight_lb": round(70600 * LB), "liftoff": {"fuel_lb": round(9900 * LB)},
           "flight": {"id": "7", "planned_tow": 70500}}
    return land, dep, {"flight": {"id": "7", "plan_burn": 6081}}


def test_older_landings_are_explained_from_their_flight():
    land, dep, fl = old_reports()
    backfill(land, dep, fl)
    w = land["overweight_why"]
    assert ids(w) == ["ow_tight", "ow_burn", "ow_tow"] and w["over_by"] == 341 and w["reasons"][0]["p"]["margin"] == 81
    assert [r["k"] for r in w["rows"]] == ["tow", "burn", "ldw"]
    land, _, _ = old_reports()
    backfill(land, None, None)                                                       # only the landing is known
    assert ids(land["overweight_why"]) == ["ow_tight"]


def test_a_friends_older_landing_is_explained_too():
    land, dep, fl = old_reports()
    doc = json.dumps({"flight": fl, "landing": land, "departure": dep})
    fr = Friends({}, None, lambda: "k" * 32, post=lambda url, body: {"fid": 1, "uid": "u", "data": doc})
    fr._call = lambda path, body=None: {"fid": 1, "uid": "u", "data": doc}
    assert ids(fr.flight(1, "u")["landing"]["overweight_why"])[0] == "ow_tight"


def test_logbook_finds_the_flight_and_updates_the_landing():
    lb = Logbook(":memory:")
    rep = {**landing(63000, 11500, 4000), "score": {"total": 90, "grade": "A"}}
    lid = lb.add(rep)
    fid = lb.add_flight({"type": "flight", "created_at": "x", "aircraft": "A", "origin": "ENTC", "destination": "EGLL", "landing_id": lid,
                         "times": {"block_min": 1, "air_min": 1}, "distance": {"flown_nm": 1}, "fuel": {"block_lb": 1},
                         "score": {"total": 90, "grade": "A"}})
    assert lb.flight_of_landing(lid)["id"] == fid and lb.flight_of_landing(99) is None
    assert lb.update_landing(lid, {**rep, "extra": 1}) and lb.get(lid)["extra"] == 1 and not lb.update_landing(99, rep)


def test_ofp_is_pulled_after_the_landing_when_none_was_loaded(tmp_path, monkeypatch):
    s = Settings(tmp_path / "s.json")
    app = AppContext(tmp_path, Updater("0.0.0", tmp_path), s)
    asked = []
    monkeypatch.setattr(simbrief, "fetch_latest", lambda user: asked.append(user) or parse_ofp(ofp()))
    rep = landing(63000, 11500, 4000)
    before = copy.deepcopy(rep)
    assert app.late_ofp(rep) is None and not asked                                   # no SimBrief name in Settings
    s.update({"simbrief_user": "pilot42"})
    new = app.late_ofp(rep)
    coaching.apply_landing(new)
    assert ids(new["overweight_why"]) == ["ow_zfw"] and rep == before and app.flight is None
    assert app.late_ofp(landing(63000, 11500, 4000, origin="EGPH")) is None          # the latest OFP is for another flight


def test_a_late_ofp_must_be_recent():
    f, rep, now = parse_ofp(ofp()), landing(63000, 11500, 4000), time.time()
    assert fits(f, rep) and not fits(f, rep, now + 3 * 86400) and not fits({**f, "generated": None}, rep)
    assert takeoff_facts(None) is None
