import json
import random
import threading
import urllib.request

from flare.achievements import BADGES, BY_ID, Achievements, Tracker
from flare.detector import LandingDetector
from flare.runways import BUNDLED_DEMO, RunwayDB
from flare.server import Engine, Hub, serve
from flare.sources.demo import Scenario, TakeoffScenario, fly, fly_departure
from flare.storage import Logbook

DB = RunwayDB.load(BUNDLED_DEMO)


def landing(vs=-150, score=90, bounces=0, cl=2.0, td=1100, xw=0.0, hw=5.0, airport="EGLL", ident="27L",
            aircraft="A320", flight=None, stable=True, float_s=5.0, created="2026-01-01T00:00:00", rid=1):
    return {"id": rid, "created_at": created, "kind": "full_stop", "aircraft": aircraft,
            "touchdown": {"vs_fpm": vs, "crosswind_kt": xw, "headwind_kt": hw},
            "runway": {"airport": airport, "ident": ident, "centerline_offset_ft": cl, "touchdown_distance_ft": td},
            "bounces": [{}] * bounces, "score": {"total": score},
            "approach": {"gates": [{"reached": True, "stable": stable}, {"reached": True, "stable": stable}]},
            "flare": {"time_from_50ft_s": float_s}, "flight": flight}


def departure(rate=2.5, pitch=8.0, cl=3.0, score=96, gear=4.0, inter=False, flight=None, rid=1,
              created="2026-01-01T00:00:00"):
    return {"id": rid, "created_at": created, "type": "departure", "rotation": {"rotation_rate_dps": rate,
            "pitch_at_liftoff_deg": pitch}, "runway": {"max_centerline_dev_ft": cl, "intersection_departure": inter},
            "climb": {"gear_up_s": gear}, "score": {"total": score}, "flight": flight}


def test_badge_catalogue_is_consistent():
    assert len({b.id for b in BADGES}) == len(BADGES)
    assert all(b.tier in ("bronze", "silver", "gold", "platinum") for b in BADGES)


def test_landing_skill_badges():
    t = Tracker()
    hit = set(t.process("landing", landing(vs=-55, score=97, cl=1.0, td=1000)))
    assert {"first_landing", "smooth", "butter", "greaser", "perfect_landing", "on_the_line", "bullseye",
            "by_the_book", "no_float"} <= hit
    hit = set(t.process("landing", landing(vs=-650, score=30, bounces=2, cl=30, td=3000, stable=False)))
    assert {"inspection", "kangaroo"} <= hit and "smooth" not in hit
    hit = set(t.process("landing", landing(xw=26, vs=-280, score=85, hw=-12)))
    assert {"crosswind_15", "crosswind_25", "tailwind"} <= hit


def test_streaks_and_milestones():
    t = Tracker()
    for i in range(4):
        hit = t.process("landing", landing(vs=-120, score=90, airport=f"AP{i}", aircraft=f"T{i}"))
    assert "butter_streak_3" in hit and t.butter_run == 4
    t.process("landing", landing(vs=-400, score=60))                   # breaks the streaks
    assert t.butter_run == 0 and t.a_run == 0
    for i in range(5):
        hit = t.process("landing", landing(vs=-100, score=92, airport=f"X{i}", aircraft="T9"))
    assert {"butter_streak_5", "straight_a", "landings_10", "airports_10", "types_5"} <= set(hit)


def test_improver():
    t = Tracker()
    for _ in range(10):
        t.process("landing", landing(score=60))
    hits = [t.process("landing", landing(score=80)) for _ in range(10)]
    assert "improver" in hits[-1] and "improver" not in hits[0]


def test_departure_and_flight_badges():
    t = Tracker()
    fl = {"id": "77", "at_destination": True, "planned_runway_used": True}
    hit = set(t.process("departure", departure(flight={"id": "77"})))
    assert {"first_departure", "textbook_rotation", "on_rails", "perfect_departure", "positive_rate"} <= hit
    hit = set(t.process("landing", landing(score=93, flight=fl)))
    assert {"as_filed", "gate_to_gate", "perfect_flight"} <= hit
    hit = set(t.process("departure", departure(rate=5, pitch=13, inter=True, score=50)))
    assert {"tail_scraper", "short_cut"} <= hit and "textbook_rotation" not in hit


def test_unlocks_stored_once_and_backfilled(tmp_path):
    lb = Logbook(tmp_path / "l.db")
    for i in range(3):
        lb.add({**landing(vs=-90, created=f"2026-01-0{i + 1}T00:00:00"), "score": {"total": 90, "grade": "A"},
                "touchdown": {"vs_fpm": -90, "g_peak": 1.1, "crosswind_kt": 0, "headwind_kt": 3}})
    published = []
    ach = Achievements(lb, publish=lambda ev, d: published.append((ev, d)))
    assert "butter_streak_3" in ach.unlocked and "butter" in ach.unlocked
    assert ach.unlocked["butter"]["ev_id"] == 1                    # earned by the first landing
    assert published == []                                         # history backfill is silent
    # a reload doesn't duplicate, and new reports publish unlocks
    ach2 = Achievements(lb, publish=lambda ev, d: published.append((ev, d)))
    assert ach2.summary()["earned"] == len(ach.unlocked)
    new = ach2.record("landing", landing(vs=-700, bounces=2, score=40, rid=99))
    assert {b["id"] for b in new} == {"inspection", "kangaroo"}
    assert published and published[0][0] == "achievement"
    assert ach2.record("landing", landing(vs=-700, bounces=2, score=40, rid=100)) == []
    assert {b["id"] for b in ach2.for_report("landing", 99)} == {"inspection", "kangaroo"}
    s = ach2.summary()
    assert s["total"] == len(BADGES) and next(i for i in s["items"] if i["id"] == "landings_10")["progress"] == 5


def test_engine_awards_badges_and_api(tmp_path):
    lb = Logbook(tmp_path / "l.db")
    hub = Hub()
    det = LandingDetector(runways=DB)
    eng = Engine(iter(()), det, lb, hub)
    eng.achievements = Achievements(lb, publish=hub.publish)
    rng = random.Random(5)
    last_t = 0.0
    for s in fly_departure(DB.ends[0], TakeoffScenario(), rng=rng):
        for ev, rep in det.feed(s):
            eng._on_event(ev, rep)
        last_t = s.t
    for s in fly(DB.ends[1], Scenario(td_vs_fpm=-120), rng=rng, t0=last_t + 1):
        for ev, rep in det.feed(s):
            eng._on_event(ev, rep)
    assert {"first_departure", "first_landing"} <= set(eng.achievements.unlocked)
    srv = serve(eng, lb, hub, "127.0.0.1", 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        summ = json.load(urllib.request.urlopen(base + "/api/achievements"))
        assert summ["earned"] >= 2 and summ["total"] == len(BADGES)
        lid = lb.list(1)[0]["id"]
        rep = json.load(urllib.request.urlopen(base + f"/api/landings/{lid}"))
        assert "first_landing" in {b["id"] for b in rep["badges_earned"]}
        did = lb.list_departures(1)[0]["id"]
        rep = json.load(urllib.request.urlopen(base + f"/api/departures/{did}"))
        assert "first_departure" in {b["id"] for b in rep["badges_earned"]}
    finally:
        srv.shutdown()
    assert BY_ID["first_landing"].icon
