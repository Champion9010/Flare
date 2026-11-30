import itertools
import json
import random
import threading
import urllib.request
from dataclasses import replace

import pytest

from flare.detector import LandingDetector
from flare.flights import FlightBuilder, summarise
from flare.runways import BUNDLED_DEMO, RunwayDB
from flare.server import Engine, Hub, serve
from flare.simbrief import flight_context
from flare.sources.demo import (DemoSource, Scenario, TakeoffScenario, fly, fly_departure, gate_and_taxi,
                                with_fuel)
from flare.storage import Logbook

DB = RunwayDB.load(BUNDLED_DEMO)


def end(ident):
    return next(e for e in DB.ends if e.ident == ident)


def gate_to_gate(seed=1, dep="09R", arr="27L", parked_after=20.0, gap=1.0):
    """Samples for a full flight: parked, taxi, takeoff, slew to final, landing, parked."""
    rng = random.Random(seed)
    tsc = TakeoffScenario()

    def gen():
        t = 0.0
        for s in gate_and_taxi(end(dep), tsc, t0=0.0):
            t = s.t
            yield s
        for s in fly_departure(end(dep), tsc, t0=t + 1 / 30, rng=rng):
            t = s.t
            yield s
        last = None
        for s in fly(end(arr), Scenario(), t0=t + gap, rng=rng):
            last = s
            yield s
        for k in range(int(30 * parked_after)):
            yield replace(last, t=last.t + (k + 1) / 30)
    return list(with_fuel(gen(), random.Random(seed)))


def run_engine(samples, lb):
    hub = Hub()
    eng = Engine(iter(()), LandingDetector(runways=DB), lb, hub)
    for s in samples:
        eng.last_sample = s
        for ev, rep in eng.detector.feed(s):
            eng._on_event(ev, rep)
        for fl in eng.flights.feed(s):
            eng._on_flight(fl)
    return eng


def test_full_flight_logged(tmp_path):
    lb = Logbook(tmp_path / "l.db")
    run_engine(gate_to_gate(), lb)
    rows = lb.list_flights()
    assert len(rows) == 1
    f = lb.get_flight(rows[0]["id"])
    assert f["origin"] == "EGLL" and f["origin_rwy"] == "09R"
    assert f["destination"] == "EGLL" and f["destination_rwy"] == "27L"
    assert f["departure_id"] and f["landing_id"] and not f["air_start"]
    t = f["times"]
    assert t["taxi_out_min"] == pytest.approx((1200 / (15 * 1.68781) + 3 + 45) / 60, abs=0.4)
    assert 0.3 < t["taxi_in_min"] < 1.5
    assert t["block_min"] == pytest.approx(t["taxi_out_min"] + t["air_min"] + t["taxi_in_min"], abs=0.2)
    assert f["slewed"] is True                         # slew from the climb to final
    assert f["fuel"]["block_lb"] > f["fuel"]["trip_lb"] > 0
    assert f["distance"]["flown_nm"] > 3
    assert f["score"]["total"] == round(0.4 * f["departure_score"] + 0.6 * f["landing_score"])
    assert len(f["track"]) > 5


def test_air_start_flight():
    samples = [s for s in gate_to_gate() if True]
    # drop everything before the approach: spawned in the air on final
    first_air = next(i for i, s in enumerate(samples) if not s.on_ground and s.agl_ft > 1000 and s.vs_fpm < 0)
    lb = Logbook(":memory:")
    run_engine(samples[first_air:], lb)
    f = lb.get_flight(lb.list_flights()[0]["id"])
    assert f["air_start"] is True and f["departure_id"] is None and f["origin"] is None
    assert f["score"]["total"] == f["landing_score"]


def test_departure_without_landing_is_discarded():
    fb = FlightBuilder()
    s0 = gate_to_gate()[0]
    fb.feed(s0)
    fb.on_departure({"liftoff": {"lat": s0.lat, "lon": s0.lon, "sim_t": s0.t}, "score": {"total": 90}})
    assert fb.feed(replace(s0, t=s0.t + 1, lat=s0.lat + 2)) == []        # ground teleport: abandoned
    assert fb.flight is None


def test_simbrief_flight_context():
    plan = {"flight": "BAW1", "origin": "EGLL", "destination": "EGKK", "units": "kgs", "plan_burn": 1000,
            "block_min": 30, "id": "9"}
    rep = {"origin": "EGLL", "destination": "EGKK", "fuel": {"trip_lb": 1100 * 2.20462}, "times": {"block_min": 34}}
    c = flight_context(plan, rep)
    assert c["route_matches"] and c["actual_burn"] == 1100 and c["burn_vs_plan"] == 100 and c["block_vs_plan_min"] == 4
    assert flight_context(plan, {**rep, "destination": "EGSS"})["route_matches"] is False


def test_flights_api(tmp_path):
    lb = Logbook(tmp_path / "l.db")
    eng = run_engine(gate_to_gate(), lb)
    srv = serve(eng, lb, eng.hub, "127.0.0.1", 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        get = lambda p: json.load(urllib.request.urlopen(base + p))
        rows = get("/api/flights")
        assert len(rows) == 1 and rows[0]["origin"] == "EGLL"
        f = get(f"/api/flights/{rows[0]['id']}")
        assert f["type"] == "flight" and get("/api/flights/latest")["id"] == f["id"]
        st = get("/api/flights/stats")
        assert st["n"] == 1 and st["block_min"] > 0
        csv = urllib.request.urlopen(base + "/api/flights.csv").read().decode().splitlines()
        assert csv[0].startswith("id,created_at") and len(csv) == 2
        req = urllib.request.Request(base + f"/api/flights/{f['id']}", method="DELETE", headers={"X-Flare": "1"})
        assert json.load(urllib.request.urlopen(req))["deleted"] is True
        assert lb.list(1) and lb.list_departures(1)          # landing and departure are kept
    finally:
        srv.shutdown()


def test_demo_source_produces_flights():
    src = DemoSource(realtime=False, seed=3)
    lb = Logbook(":memory:")
    hub = Hub()
    eng = Engine(iter(()), LandingDetector(runways=src.runways), lb, hub)
    for s in itertools.islice(iter(src), 30 * 60 * 30):
        for ev, rep in eng.detector.feed(s):
            eng._on_event(ev, rep)
        for fl in eng.flights.feed(s):
            eng._on_flight(fl)
        if len(lb.list_flights()) >= 2:
            break
    fl = lb.list_flights()
    assert len(fl) >= 2 and all(r["block_min"] and r["block_min"] > 2 for r in fl)


def test_summarise_handles_missing_parts():
    s = summarise({"created_at": "x", "departure": None, "landing": {"score": {"total": 80}, "touchdown": {"vs_fpm": -200}},
                   "block_off": None, "takeoff": None, "touchdown": {"t": 10, "fuel_lb": None}, "block_on": None,
                   "touch_and_gos": 0, "distance_flown_ft": 0.0, "slewed": False, "max_alt_ft": 0, "max_gs_kt": 0,
                   "track": []})
    assert s["times"]["air_min"] is None and s["fuel"]["block_lb"] is None and s["score"]["grade"] == "B"


def test_engine_shutdown_ends_flight(tmp_path):
    """With engine data, a stop on the taxiway doesn't end the flight; shutting the engines down does."""
    samples = [replace(s, engines_running=True) for s in gate_to_gate(parked_after=60.0)]
    lb = Logbook(tmp_path / "l.db")
    eng = run_engine(samples, lb)
    assert lb.list_flights() == [] and eng.flights.flight is not None      # stopped 60 s, engines still on
    done = []
    eng.flight_done = done.append
    last = samples[-1]
    for k in range(3):
        for fl in eng.flights.feed(replace(last, t=last.t + 1 + k, engines_running=False)):
            eng._on_flight(fl)
    assert len(lb.list_flights()) == 1 and len(done) == 1 and eng.flights.flight is None


def test_end_flight_now_logs_a_landed_flight(tmp_path):
    samples = [replace(s, engines_running=True) for s in gate_to_gate(parked_after=5.0)]
    lb = Logbook(tmp_path / "l.db")
    eng = run_engine(samples, lb)
    assert lb.list_flights() == []
    eng.end_requested = True
    eng.end_flight_now()
    assert len(lb.list_flights()) == 1 and eng.end_requested is False


def test_live_landing_markers(tmp_path):
    lb = Logbook(tmp_path / "l.db")
    eng = run_engine(gate_to_gate(parked_after=5.0), lb)       # landed, not yet logged as a flight
    [m] = eng.live.landings_snapshot()
    assert m["id"] and m["vs_fpm"] < 0 and m["runway"] == "EGLL 27L" and m["score"] is not None
    assert abs(m["lat"] - 51.47) < 0.05
    eng.live._reset()
    assert eng.live.landings_snapshot() == []


def test_live_trail_clears_when_the_flight_is_logged(tmp_path):
    from flare.livetrack import LiveTrack
    s0 = gate_to_gate()[0]
    lt = LiveTrack()
    for k in range(5):
        lt.feed(replace(s0, t=s0.t + k * 5, gs_kt=20, on_ground=True))
    lt.add_landing({"id": 1, "touchdown": {"lat": s0.lat, "lon": s0.lon, "vs_fpm": -150}})
    gen = lt.gen
    lt.flight_ended()                                         # logged: the map starts clean
    assert lt.snapshot() == [] and lt.landings_snapshot() == [] and lt.gen == gen + 1
    lt.feed(replace(s0, t=s0.t + 60, gs_kt=0))                # parked: nothing new is drawn
    assert lt.snapshot() == []


def test_flight_routes_for_the_logbook_map(tmp_path):
    lb = Logbook(tmp_path / "l.db")
    run_engine(gate_to_gate(), lb)
    [r] = lb.flight_routes(max_points=20)
    full = lb.get_flight(r["id"])["track"]
    assert r["origin"] == "EGLL" and 2 < len(r["pts"]) <= 21
    real = [p for p in full if p and p[1] is not None]
    assert r["pts"][0][:2] == [round(real[0][1], 4), round(real[0][2], 4)]
    assert r["pts"][-1][:2] == [round(real[-1][1], 4), round(real[-1][2], 4)]      # always ends where the flight ended
    assert lb.flight_routes(max_points=20) == [r]                                    # served from the cache the second time


def test_logbook_is_one_list_with_loose_landings(tmp_path):
    lb = Logbook(tmp_path / "l.db")
    run_engine(gate_to_gate(), lb)                              # a whole flight: its takeoff and landing are inside it
    entries = lb.logbook_entries()
    assert [e["kind"] for e in entries] == ["flight"]
    assert entries[0]["departure_id"] and entries[0]["landing_id"]
    samples = gate_to_gate(seed=2, parked_after=5.0)           # landed, but stopped before it became a flight
    first_air = next(i for i, s in enumerate(samples) if not s.on_ground and s.agl_ft > 1000 and s.vs_fpm < 0)
    run_engine(samples[first_air:], lb)
    entries = lb.logbook_entries()
    kinds = sorted(e["kind"] for e in entries)
    assert kinds == ["flight", "landing"]
    loose = next(e for e in entries if e["kind"] == "landing")
    assert loose["destination"] == "EGLL" and loose["vs_fpm"] < 0
