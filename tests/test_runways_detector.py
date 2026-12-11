"""Runway database parsing and matching, and the landing detector's handling of odd sim behaviour."""
import random

import pytest

from flare.detector import LandingDetector
from flare.geo import destination
from flare.models import Sample
from flare.runways import BUNDLED_DEMO, RunwayDB
from flare.sources.demo import Scenario, fly

HEADER = ("airport_ident,length_ft,width_ft,closed,le_ident,le_latitude_deg,le_longitude_deg,le_elevation_ft,"
          "le_displaced_threshold_ft,he_ident,he_latitude_deg,he_longitude_deg,he_elevation_ft,he_displaced_threshold_ft\n")


def test_csv_parsing_skips_closed_and_incomplete_runways():
    text = HEADER + "\n".join([
        "AAAA,8000,150,0,09,50.0,0.0,100,1000,27,50.0,0.1600,110,",
        "BBBB,8000,150,1,09,51.0,0.0,100,,27,51.0,0.16,100,",      # closed
        "CCCC,,150,0,09,52.0,0.0,100,,27,52.0,0.16,100,",           # no length
        "DDDD,8000,150,0,09,,0.0,100,,27,53.0,0.16,100,",           # missing coordinates
        "EEEE,6000,,0,09,54.0,0.0,abc,,27,54.0,0.1,x,",             # bad numbers fall back
    ])
    db = RunwayDB.from_csv_text(text)
    assert sorted({e.airport for e in db.ends}) == ["AAAA", "EEEE"] and len(db) == 4
    le, he = [e for e in db.ends if e.airport == "AAAA"]
    assert (le.ident, he.ident) == ("09", "27")
    assert le.heading == pytest.approx(90, abs=0.2) and he.heading == pytest.approx(270, abs=0.2)
    assert le.length_ft == pytest.approx(37_500, rel=0.05)       # geometric length beats the listed one
    assert le.displaced_ft == 1000 and le.landing_distance_ft == pytest.approx(le.length_ft - 1000)
    assert he.displaced_ft == 0 and he.elevation_ft == 110
    e = next(e for e in db.ends if e.airport == "EEEE")
    assert e.width_ft == 100 and e.elevation_ft is None


def test_missing_database_loads_empty(tmp_path):
    assert len(RunwayDB.load(tmp_path / "nope.csv")) == 0


def test_match_on_centerline_and_reject_wrong_heading():
    db = RunwayDB.load(BUNDLED_DEMO)
    e = next(x for x in db.ends if x.airport == "EGLL" and x.ident == "09L")
    lat, lon = destination(*e.threshold, e.heading, 1500)
    m = db.match(lat, lon, e.heading)
    assert m.end.ident == "09L" and m.along_ft == pytest.approx(1500, abs=30) and abs(m.cross_ft) < 30
    assert db.match(lat, lon, e.heading + 90) is None              # crossing the runway, not landing on it
    assert db.match(lat + 1.5, lon, e.heading) is None              # nowhere near it
    off = destination(lat, lon, e.heading + 90, 100)                 # 100 ft right of centerline
    assert db.match(*off, e.heading).cross_ft == pytest.approx(100, abs=15)


def test_nearest_approach_finds_final():
    db = RunwayDB.load(BUNDLED_DEMO)
    e = next(x for x in db.ends if x.airport == "EGLL" and x.ident == "09L")
    lat, lon = destination(*e.threshold, e.heading + 180, 4 * 6076)  # 4 nm final
    m = db.nearest_approach(lat, lon, e.heading)
    assert m.end.ident == "09L" and m.along_ft == pytest.approx(-4 * 6076, rel=0.02)
    assert db.nearest(lat, lon, e.heading)["airport"] == "EGLL"


def _s(t, lat=51.0, lon=0.0, on_ground=False, agl=3000.0, gs=250.0):
    return Sample(t=t, lat=lat, lon=lon, alt_ft=agl, agl_ft=agl, on_ground=on_ground, vs_fpm=0, ias_kt=gs, gs_kt=gs,
                  pitch_deg=2, bank_deg=0, heading_deg=90, track_deg=90, g_force=1, wind_dir_deg=0, wind_kt=0)


def test_detector_ignores_duplicates_and_resets_on_time_jump_or_teleport():
    det = LandingDetector()
    det.feed(_s(10))
    assert det.state == "air"
    det.feed(_s(10))                                    # same frame again (paused)
    assert len(det.buf) == 1
    det.feed(_s(11, lon=0.001))
    det.state = "landing"                              # pretend we were mid-landing
    det.feed(_s(2))                                    # sim time went back: a new flight was loaded
    assert det.state == "air" and len(det.buf) == 1
    det.state = "landing"
    det.feed(_s(3, lat=40.0))                          # 600 nm in a second: slew / map teleport
    assert det.state == "air" and len(det.buf) == 1


def test_detector_keeps_only_recent_history():
    det = LandingDetector(history_s=10)
    for i in range(50):
        det.feed(_s(i, lon=i * 0.001))
    assert det.buf[0].t >= 39 and len(det.buf) <= 11


def test_full_landing_events_in_order():
    db = RunwayDB.load(BUNDLED_DEMO)
    det = LandingDetector(runways=db)
    evs = []
    for s in fly(db.ends[0], Scenario(), rng=random.Random(5)):
        evs += [ev for ev, _ in det.feed(s)]
    assert evs[:2] == ["touchdown", "landing"]


def test_loading_into_the_sim_is_not_a_landing():
    # MSFS can report "not on ground" for a few frames while a flight loads and the aircraft settles onto its gear
    det = LandingDetector()
    evs = []
    for i in range(4):
        evs += det.feed(_s(i * 0.1, on_ground=False, agl=2.0, gs=0.0))
    assert det.state == "unknown"
    for i in range(4, 100):
        evs += det.feed(_s(i * 0.1, on_ground=True, agl=0.0, gs=0.0))
    assert det.state == "ground" and evs == []


def test_starting_in_the_air_still_finds_the_landing():
    det = LandingDetector()
    det.feed(_s(0, agl=60.0, gs=140.0))                  # loaded on a short final
    assert det.state == "air"


def _landing_then_turnoff(det, rwy):
    """A demo landing down to 20 kt, then a 90° turn off the runway at 15 kt."""
    from dataclasses import replace
    events, last = [], None
    for s in fly(rwy, Scenario(), rng=random.Random(3)):
        events += det.feed(s)
        last = s
        if s.on_ground and s.gs_kt < 20:
            break
    assert not [e for e in events if e[0] == "landing"]          # slowed to taxi speed, still on the runway
    hdg = (rwy.heading + 90) % 360
    lat, lon, t = last.lat, last.lon, last.t
    for i in range(1, 400):
        t += 0.1
        lat, lon = destination(lat, lon, hdg, 15 * 1.68781 * 0.1)
        events += det.feed(replace(last, t=t, lat=lat, lon=lon, gs_kt=15.0, heading_deg=hdg, track_deg=hdg,
                                   vs_fpm=0.0, g_force=1.0))
        if any(e[0] == "landing" for e in events):
            break
    return events


def test_landing_is_logged_at_the_turn_off_and_draws_the_path_off_the_runway():
    db = RunwayDB.load(BUNDLED_DEMO)
    rwy = next(e for e in db.ends if e.ident == "27L")
    events = _landing_then_turnoff(LandingDetector(runways=db), rwy)
    rep = next(r for e, r in events if e == "landing")
    assert rep["kind"] == "full_stop"
    assert rep["rollout"]["reached_taxi_speed"] and rep["rollout"]["max_decel_kt_s"] < 10
    cross = rep["profile"]["cross"]
    assert max(abs(c) for c in cross[-20:]) > rep["runway"]["width_ft"] / 2      # the path leaves the runway


def test_ending_the_flight_logs_a_landing_still_taxiing_to_the_turn_off():
    db = RunwayDB.load(BUNDLED_DEMO)
    rwy = next(e for e in db.ends if e.ident == "27L")
    det = LandingDetector(runways=db)
    for s in fly(rwy, Scenario(), rng=random.Random(3)):
        det.feed(s)
        if s.on_ground and s.gs_kt < 20:
            break
    out = det.flush()
    assert [e for e, _ in out] == ["landing"] and det.state == "ground"
    assert det.flush() == []
