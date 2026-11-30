"""Closing Flare mid-flight (e.g. to update) and opening it again carries on with the same flight."""
import time
from dataclasses import replace
from types import SimpleNamespace

from flare.resume import Resume
from flare.server import Engine, Hub
from flare.detector import LandingDetector
from flare.storage import Logbook
from test_flights import DB, gate_to_gate


def engine(lb):
    return Engine(iter(()), LandingDetector(runways=DB), lb, Hub())


def feed(eng, samples):
    for s in samples:
        eng.last_sample = s
        for ev, rep in eng.detector.feed(s):
            eng._on_event(ev, rep)
        for fl in eng.flights.feed(s):
            eng._on_flight(fl)
        eng.live.feed(s)


def split_flight():
    samples = gate_to_gate()
    cut = next(i for i, s in enumerate(samples) if not s.on_ground and s.agl_ft > 1650)   # departure logged, climbing
    return samples[:cut], samples[cut:]


def app():
    return SimpleNamespace(flight={"origin": "EGLL", "destination": "EGLL", "callsign": "BAW1"}, diversion=None)


def test_restart_mid_flight_carries_on(tmp_path):
    before, after = split_flight()
    lb = Logbook(tmp_path / "l.db")
    eng = engine(lb)
    feed(eng, before)
    assert eng.flights.flight["departure"] and eng.live.snapshot()
    Resume(tmp_path / "inflight.json", eng, app()).save()          # Flare closes here

    eng2, app2 = engine(lb), SimpleNamespace(flight=None, diversion=None)
    r = Resume(tmp_path / "inflight.json", eng2, app2)
    assert r.restore()
    assert app2.flight["callsign"] == "BAW1" and eng2.flights.flight["departure"]
    assert r.check(after[0])                                         # same flight, the sim kept running
    feed(eng2, after)
    [f] = lb.list_flights()
    full = lb.get_flight(f["id"])
    assert full["departure_id"] and full["landing_id"] and not full["air_start"]     # nothing lost


def test_a_different_flight_drops_the_saved_progress(tmp_path):
    before, after = split_flight()
    lb = Logbook(tmp_path / "l.db")
    eng = engine(lb)
    feed(eng, before)
    Resume(tmp_path / "inflight.json", eng, app()).save()
    eng2 = engine(lb)
    r = Resume(tmp_path / "inflight.json", eng2, SimpleNamespace(flight=None, diversion=None))
    assert r.restore()
    far = replace(after[0], lat=after[0].lat + 20)                   # 1,200 nm away a moment later
    assert not r.check(far)
    assert eng2.flights.flight is None and eng2.live.snapshot() == [] and lb.list_flights() == []


def test_old_or_missing_file_is_ignored(tmp_path):
    eng = engine(Logbook(":memory:"))
    r = Resume(tmp_path / "inflight.json", eng, SimpleNamespace(flight=None, diversion=None))
    assert not r.restore()
    r.save()
    assert not (tmp_path / "inflight.json").exists()                 # nothing in progress: no file
    a = app()
    Resume(tmp_path / "inflight.json", eng, a).save()
    assert not Resume(tmp_path / "inflight.json", eng, SimpleNamespace(flight=None, diversion=None)).restore(
        now=time.time() + 7 * 3600)
    assert not (tmp_path / "inflight.json").exists()


def test_a_logged_flights_trail_is_not_restored(tmp_path):
    """Files saved by 0.28-0.30 kept the logged flight's trail (marked ended): it mustn't come back stuck on the map."""
    import json
    eng = engine(Logbook(":memory:"))
    (tmp_path / "inflight.json").write_text(json.dumps({
        "format": 1, "saved_at": time.time(), "plan": None, "diversion": None, "flight": None,
        "live": {"points": [[1, 43.6, 7.2, 100, 0, 0]], "landings": [{"id": 1, "lat": 43.6, "lon": 7.2}], "gen": 3, "ended": True},
        "last": None}))
    assert Resume(tmp_path / "inflight.json", eng, SimpleNamespace(flight=None, diversion=None)).restore()
    assert eng.live.snapshot() == [] and eng.live.landings_snapshot() == []
    eng.live.points = [[1, 0, 0, 0, 0, 0]]
    eng.live.clear()
    assert eng.live.snapshot() == []
