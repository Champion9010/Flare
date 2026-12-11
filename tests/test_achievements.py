import json
import random
import threading
import urllib.request

from flare.achievements import BADGES, BY_ID, EVENTS, LEVEL_COUNT, MILESTONES, Achievements, Tracker, describe, known
from flare.countries import continent, country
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
    assert {"landings:1", "smooth", "butter", "greaser", "perfect_landing", "on_the_line", "bullseye",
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
    assert {"butter_streak_5", "straight_a", "landings:2", "airports:2", "types:2"} <= set(hit)
    assert "types:3" not in hit                                        # 5 types, not 10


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
    assert {"departures:1", "textbook_rotation", "on_rails", "perfect_departure", "positive_rate"} <= hit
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
    assert s["total"] == len(BADGES) + LEVEL_COUNT + s["total"] - len(BADGES) - LEVEL_COUNT
    lm = next(m for m in s["milestones"] if m["id"] == "landings")
    assert lm["value"] == 5 and lm["level"] == 1 and lm["next"] == 10 and lm["progress"] == round(4 / 9, 3)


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
    assert {"departures:1", "landings:1"} <= set(eng.achievements.unlocked)
    srv = serve(eng, lb, hub, "127.0.0.1", 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        summ = json.load(urllib.request.urlopen(base + "/api/achievements"))
        assert summ["earned"] >= 2 and summ["total"] >= len(BADGES) + LEVEL_COUNT
        lid = lb.list(1)[0]["id"]
        rep = json.load(urllib.request.urlopen(base + f"/api/landings/{lid}"))
        assert "landings:1" in {b["id"] for b in rep["badges_earned"]}
        did = lb.list_departures(1)[0]["id"]
        rep = json.load(urllib.request.urlopen(base + f"/api/departures/{did}"))
        assert "departures:1" in {b["id"] for b in rep["badges_earned"]}
    finally:
        srv.shutdown()
    assert BY_ID["greaser"].icon


def test_milestone_catalogue():
    assert len({m.id for m in MILESTONES}) == len(MILESTONES)
    for m in MILESTONES:
        assert list(m.levels) == sorted(set(m.levels)), m.id
        tiers = [m.tier(i + 1) for i in range(len(m.levels))]
        assert tiers[0] == "bronze" and tiers[-1] == "platinum" and tiers.count("platinum") == 1
        assert "{n}" in m.many
    assert describe("landings:3")["desc"] == "Log 50 landings" and describe("landings:1")["desc"] == "Log your first landing"
    assert describe("landings:7")["desc"] == "Log 1,000 landings"
    assert known("landings:7") and not known("landings:8") and not known("landings_10") and known("greaser")


def test_countries_from_icao():
    assert country("EGLL") == "GB" and continent("EGLL") == "EU"
    assert country("KJFK") == "US" and country("PHNL") == "US" and continent("PHNL") == "OC"
    assert country("UTTT") == "UZ" and country("UUEE") == "RU" and country("UKBB") == "UA"
    assert country("ZBAA") == "CN" and country("ZKPY") == "KP" and country("YSSY") == "AU"
    assert country("LYPG") == "ME" and country("LYBE") == "RS" and country("TNCA") == "AW"
    assert country("SBGR") == "BR" and continent("FAOR") == "AF" and continent("CYYZ") == "NA"
    assert country("K2W5") is None and country("") is None and country("QQQQ") is None


def test_explorer_streak_and_smooth_milestones():
    t = Tracker()
    apts = ["EGLL", "LFPG", "EDDF", "KJFK", "RJTT", "YSSY", "FAOR", "SBGR"]
    for i, a in enumerate(apts):
        hit = t.process("landing", landing(vs=-120, airport=a, created=f"2026-03-{i + 1:02d}T10:00:00"))
    v = t.values()
    assert v["countries"] == 8 and v["continents"] == 6 and v["airports"] == 8
    assert v["streak"] == 8 and v["days"] == 8 and v["smooth_count"] == 8
    assert {"countries:2", "continents:5", "streak:2", "smooth_count:1", "days:1"} <= set(hit)
    assert "streak:3" not in hit
    # two landings the same day don't extend the streak; a gap starts it again
    t.process("landing", landing(created="2026-03-08T22:00:00"))
    t.process("landing", landing(created="2026-03-12T10:00:00"))
    assert t.day_run == 1 and t.best_day_run == 8
    assert t.current_streak("2026-03-13") == 1 and t.current_streak("2026-03-14") == 0


def test_christmas_event():
    e = EVENTS[0]
    t = Tracker()
    t.process("landing", landing(airport="EGLL", created="2026-11-30T10:00:00"))      # before it starts: no
    assert not t.ev_airports[e.id]
    apts = ["EGLL", "EGKK", "EGCC", "EGPH", "LFPG", "LFMN", "EDDF", "EDDM", "EHAM", "EHRD", "EBBR", "EIDW"]
    hits = [t.process("landing", landing(airport=a, created=f"2026-12-{i + 1:02d}T10:00:00")) for i, a in enumerate(apts)]
    assert e.id in hits[-1] and not any(e.id in h for h in hits[:-1])
    t2 = Tracker()                                                              # 12 airports in one country: not enough
    for i in range(12):
        hit = t2.process("landing", landing(airport=f"EG{chr(65 + i)}A", created="2026-12-20T10:00:00"))
    assert e.id not in hit
    t3 = Tracker()                                                              # after New Year: too late
    for i, a in enumerate(apts):
        hit = t3.process("landing", landing(airport=a, created=f"2027-01-{i + 1:02d}T10:00:00"))
    assert e.id not in hit


def test_summary_shapes_and_old_unlocks_retired(tmp_path):
    lb = Logbook(tmp_path / "l.db")
    lb.add_achievement({"id": "landings_10", "unlocked_at": "2025-01-01T00:00:00", "ev_type": "landing", "ev_id": 1})
    for i, a in enumerate(["EGLL", "LFPG", "EDDF"]):
        lb.add({**landing(vs=-90, airport=a, created=f"2026-12-0{i + 1}T00:00:00"), "score": {"total": 90, "grade": "A"},
                "touchdown": {"vs_fpm": -90, "g_peak": 1.1, "crosswind_kt": 0, "headwind_kt": 3}})
    ach = Achievements(lb)
    s = ach.summary("2026-12-04")
    assert s["total"] == len(BADGES) + LEVEL_COUNT + 1                          # the running event counts
    assert ach.summary("2027-02-01")["total"] == len(BADGES) + LEVEL_COUNT      # over, and not earned
    assert s["earned"] == sum(1 for u in ach.unlocked if known(u)) and "landings_10" in ach.unlocked
    ev = s["events"][0]
    assert ev["running"] and ev["airports"]["have"] == 3 and ev["countries"]["have"] == 3 and not ev["unlocked_at"]
    assert s["streak"] == {"current": 3, "best": 3, "last_day": "2026-12-03"}
    cm = next(m for m in s["milestones"] if m["id"] == "countries")
    assert cm["level"] == 1 and cm["next"] == 5 and cm["unlocks"][0]["unlocked_at"] == "2026-12-02T00:00:00"
    assert all("landings_10" != b["id"] for b in ach.for_report("landing", 1))
