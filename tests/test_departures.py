import json
import random
import threading
import urllib.request
from dataclasses import replace

import pytest

from flare.detector import LandingDetector
from flare.runways import BUNDLED_DEMO, RunwayDB
from flare.server import Engine, Hub, serve
from flare.simbrief import departure_context, landing_context
from flare.sources.demo import Scenario, TakeoffScenario, fly, fly_departure
from flare.storage import Logbook

DB = RunwayDB.load(BUNDLED_DEMO)


def end(ident):
    return next(e for e in DB.ends if e.ident == ident)


def depart(sc, ident="27L", seed=1, transform=None, runways=DB):
    det = LandingDetector(runways=runways)
    out = []
    for s in fly_departure(end(ident), sc, rng=random.Random(seed)):
        out += det.feed(transform(s) if transform else s)
    return out


def test_departure_detected_and_measured():
    sc = TakeoffScenario(vr_kt=140, rotation_rate=2.5, wind_dir=230, wind_kt=10, start_ft=300, gear_up_s=5,
                         drift_ft=8)
    ev = depart(sc)
    assert [e for e, _ in ev] == ["departure"]
    r = ev[0][1]
    assert r["type"] == "departure"
    assert r["runway"]["airport"] == "EGLL" and r["runway"]["ident"] == "27L"
    assert r["runway"]["roll_start_ft"] == pytest.approx(300, abs=60)
    assert r["runway"]["intersection_departure"] is False
    assert r["rotation"]["vr_kt"] == pytest.approx(140, abs=3)
    assert r["rotation"]["rotation_rate_dps"] == pytest.approx(2.5, abs=0.4)
    assert r["climb"]["gear_up_s"] == pytest.approx(5, abs=0.2)
    assert r["climb"]["time_to_1000ft_s"] > 10
    assert r["runway"]["max_centerline_dev_ft"] == pytest.approx(8, abs=3)
    assert r["liftoff"]["crosswind_kt"] < 0          # 230 wind on rwy 269: from the left
    assert r["score"]["total"] >= 90
    json.dumps(r)


def test_intersection_departure_and_bad_technique_scores_lower():
    good = depart(TakeoffScenario(start_ft=300))[0][1]
    bad = depart(TakeoffScenario(start_ft=2000, rotation_rate=5.5, target_pitch=17, drift_ft=45, gear_up_s=30))[0][1]
    assert bad["runway"]["intersection_departure"] is True
    assert bad["rotation"]["rotation_rate_dps"] > 4.5
    assert bad["score"]["breakdown"]["rotation"]["points"] < 15
    assert bad["score"]["breakdown"]["gear"]["points"] < 10
    assert bad["score"]["total"] < good["score"]["total"]


def test_fixed_gear_not_penalised():
    r = depart(TakeoffScenario(), transform=lambda s: replace(s, gear_down=True))[0][1]
    assert r["climb"]["retractable_gear"] is False
    assert "gear" not in r["score"]["breakdown"]


def test_departure_without_runway_db():
    r = depart(TakeoffScenario(), runways=None)[0][1]
    assert r["runway"] is None and "centerline" not in r["score"]["breakdown"]


def test_departure_then_landing_both_logged():
    det = LandingDetector(runways=DB)
    rng = random.Random(4)
    out = []
    last_t = 0
    for s in fly_departure(end("09R"), TakeoffScenario(), rng=rng):
        out += det.feed(s)
        last_t = s.t
    for s in fly(end("27L"), Scenario(), rng=rng, t0=last_t + 1):
        out += det.feed(s)
    kinds = [e for e, _ in out]
    assert kinds == ["departure", "touchdown", "landing"]


def test_simbrief_departure_and_weight_checks():
    flight = {"flight": "BAW117", "origin": "EGLL", "destination": "KJFK", "origin_rwy": "27L", "units": "kgs",
              "planned_tow": 60000, "max_tow": 70000, "planned_ldw": 55000, "max_ldw": 64000, "id": "1",
              "alternate": "KBOS", "destination_rwy": "04R"}
    rep = {"type": "departure", "runway": {"airport": "EGLL", "ident": "27L"}, "weight_lb": 66000 * 2.20462}
    ctx = departure_context(flight, rep)
    assert ctx["at_origin"] and ctx["planned_runway_used"] is True
    assert ctx["actual_weight"] == 66000 and ctx["weight_vs_plan"] == 6000 and ctx["overweight"] is False
    rep["runway"]["ident"] = "27R"
    assert departure_context(flight, rep)["planned_runway_used"] is False
    land = {"runway": {"airport": "KJFK", "ident": "04R"}, "touchdown": {"weight_lb": 65000 * 2.20462}}
    lc = landing_context(flight, land)
    assert lc["overweight"] is True and lc["actual_weight"] == 65000


def test_departure_storage_and_api(tmp_path):
    lb = Logbook(tmp_path / "l.db")
    hub = Hub()
    det = LandingDetector(runways=DB)
    eng = Engine(iter(()), det, lb, hub)
    for s in fly_departure(end("26L"), TakeoffScenario(), rng=random.Random(2)):
        eng.last_sample = s
        for ev, rep in det.feed(s):
            eng._on_event(ev, rep)
    assert lb.departure_stats()["n"] == 1
    srv = serve(eng, lb, hub, "127.0.0.1", 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        get = lambda p: json.load(urllib.request.urlopen(base + p))
        rows = get("/api/departures")
        assert len(rows) == 1 and rows[0]["airport"] == "EGKK" and rows[0]["runway"] == "26L"
        d = get(f"/api/departures/{rows[0]['id']}")
        assert d["type"] == "departure" and get("/api/departures/latest")["id"] == d["id"]
        assert get("/api/departures/stats")["n"] == 1
        csv = urllib.request.urlopen(base + "/api/departures.csv").read().decode().splitlines()
        assert csv[0].startswith("id,date") and len(csv) == 2
        panel = get("/api/panel")
        assert panel["last"]["type"] == "departure" and panel["last"]["runway"] == "EGKK 26L"
        req = urllib.request.Request(base + f"/api/departures/{d['id']}", method="DELETE", headers={"X-Flare": "1"})
        assert json.load(urllib.request.urlopen(req))["deleted"] is True
    finally:
        srv.shutdown()


@pytest.mark.parametrize("seed", range(15))
def test_random_demo_departures_are_sane(seed):
    rng = random.Random(seed)
    e = rng.choice(DB.ends)
    sc = TakeoffScenario.random(rng, e.heading)
    ev = depart(sc, ident=e.ident, seed=seed)
    assert [k for k, _ in ev] == ["departure"]
    r = ev[0][1]
    assert r["runway"] and r["runway"]["ident"] == e.ident
    assert r["rotation"]["vr_kt"] == pytest.approx(sc.vr_kt, abs=4)
    assert 0 <= r["score"]["total"] <= 100


def test_runway_bump_during_roll_is_not_a_liftoff():
    """MSFS can briefly report the wheels off the ground on a bumpy runway."""
    samples = list(fly_departure(end("27L"), TakeoffScenario(start_ft=300), rng=random.Random(1)))
    bump = next(i for i, s in enumerate(samples) if s.gs_kt > 60)
    for k in range(bump, bump + 3):                # 0.1 s "airborne" at 60 kt
        samples[k] = replace(samples[k], on_ground=False)
    det = LandingDetector(runways=DB)
    out = []
    for s in samples:
        out += det.feed(s)
    assert [e for e, _ in out] == ["departure"]
    r = out[0][1]
    assert r["rotation"]["vr_kt"] == pytest.approx(140, abs=3)        # the real rotation, not the bump
    assert r["runway"]["roll_start_ft"] == pytest.approx(300, abs=60)


def test_slow_flight_load_resets_state_and_departure_still_logged():
    """MSFS 2024: aircraft 'airborne' in the menu, then a flight loads on the ground far away after a long
    gap in sim time. Must not log a bogus landing, and the takeoff that follows must be captured."""
    det = LandingDetector(runways=DB)
    samples = list(fly_departure(end("27L"), TakeoffScenario(), rng=random.Random(3)))
    first = samples[0]
    menu = [replace(first, t=float(k), lat=first.lat + 1.0, on_ground=False, agl_ft=5000, alt_ft=5000, gs_kt=0)
            for k in range(3)]
    out = []
    for s in menu + [replace(s, t=s.t + 60) for s in samples]:     # 57 s gap while the flight loads
        out += det.feed(s)
    assert [e for e, _ in out] == ["departure"]
