import json
import math
import random
import threading
import urllib.error
import urllib.request
from dataclasses import replace

import pytest

from flare.analysis import landing_label, wind_components
from flare.detector import LandingDetector
from flare.geo import along_cross, angle_diff, destination
from flare.runways import BUNDLED_DEMO, RunwayDB
from flare.server import Engine, Hub, serve
from flare.sources.demo import Scenario, fly
from flare.storage import Logbook

DB = RunwayDB.load(BUNDLED_DEMO)


def end(ident):
    return next(e for e in DB.ends if e.ident == ident)


def run(scenario, ident="27L", seed=1, transform=None):
    det = LandingDetector(runways=DB)
    events, contact = [], {}
    prev = None
    for s in fly(end(ident), scenario, rng=random.Random(seed)):
        if prev and not prev.on_ground and s.on_ground and "vs" not in contact:
            contact = {"vs": s.vs_fpm, "lat": s.lat, "lon": s.lon, "latched": s.td_normal_fps}
        prev = s
        if transform:
            s = transform(s)
        events += det.feed(s)
    return events, contact


def test_geo_roundtrip():
    lat, lon = destination(51.0, -0.5, 77.0, 5000)
    al, cr = along_cross(51.0, -0.5, 77.0, lat, lon)
    assert al == pytest.approx(5000, abs=1)
    assert cr == pytest.approx(0, abs=1)
    lat2, lon2 = destination(lat, lon, 167.0, 40)
    assert along_cross(51.0, -0.5, 77.0, lat2, lon2)[1] == pytest.approx(40, abs=0.5)
    assert angle_diff(10, 350) == pytest.approx(20)
    assert angle_diff(350, 10) == pytest.approx(-20)


def test_wind_components():
    h, x = wind_components(270, 10, 270)
    assert (h, x) == (pytest.approx(10), pytest.approx(0, abs=1e-9))
    h, x = wind_components(360, 10, 270)   # from the right of a westbound aircraft
    assert h == pytest.approx(0, abs=1e-9) and x == pytest.approx(10)
    h, _ = wind_components(90, 10, 270)
    assert h == pytest.approx(-10)          # tailwind


def test_runway_db_parsing_and_displacement():
    e = end("09L")
    assert e.displaced_ft == 1004
    assert 85 < e.heading < 95
    tl = e.threshold
    al, _ = along_cross(e.lat, e.lon, e.heading, *tl)
    assert al == pytest.approx(1004, abs=2)


def test_smooth_landing_full_report():
    sc = Scenario(vapp_kt=135, wind_dir=230, wind_kt=10, td_vs_fpm=-150, lateral_ft=6)
    events, contact = run(sc)
    kinds = [e for e, _ in events]
    assert kinds == ["touchdown", "landing"]
    r = events[-1][1]
    assert r["kind"] == "full_stop"
    assert r["touchdown"]["vs_source"] == "simulator"
    assert r["touchdown"]["vs_fpm"] == pytest.approx(-abs(contact["latched"]) * 60, abs=1)
    assert r["runway"]["airport"] == "EGLL" and r["runway"]["ident"] == "27L"
    # touchdown point agrees with geometry
    thr = end("27L").threshold
    al, cr = along_cross(*thr, end("27L").heading, contact["lat"], contact["lon"])
    assert r["runway"]["touchdown_distance_ft"] == pytest.approx(al, abs=3)
    assert r["runway"]["centerline_offset_ft"] == pytest.approx(cr, abs=1)
    assert r["bounces"] == []
    assert all(g["reached"] and g["stable"] for g in r["approach"]["gates"])
    assert 40 <= r["runway"]["threshold_crossing_height_ft"] <= 70
    assert r["rollout"]["runway_remaining_ft"] > 0
    assert r["score"]["total"] >= 80
    assert r["touchdown"]["crosswind_kt"] < 0      # 230 wind on rwy 269 -> from the left
    json.dumps(r)                                  # serialisable


def test_fallback_without_sim_touchdown_value():
    sc = Scenario(td_vs_fpm=-320)
    events, contact = run(sc, transform=lambda s: replace(s, td_normal_fps=None))
    r = events[-1][1]
    assert r["touchdown"]["vs_source"] == "vertical-speed"
    assert r["touchdown"]["vs_fpm"] == pytest.approx(contact["vs"], abs=2)
    assert landing_label(r["touchdown"]["vs_fpm"]) in ("Acceptable", "Firm")


def test_bounce_detected_and_penalised():
    sc = Scenario(td_vs_fpm=-380, bounce=True, flare_rate=0.8)
    events, _ = run(sc, ident="26L", seed=4)
    r = events[-1][1]
    assert len(r["bounces"]) == 1
    b = r["bounces"][0]
    assert b["air_time_s"] > 0.15
    assert r["score"]["breakdown"]["bounces"]["points"] < 10
    assert r["runway"]["airport"] == "EGKK"


def test_unstable_approach_flagged():
    def gear_up(s):
        return replace(s, gear_down=False)
    events, _ = run(Scenario(), transform=gear_up)
    gates = events[-1][1]["approach"]["gates"]
    assert all(not g["stable"] and "Gear not down" in g["violations"] for g in gates)


def test_touch_and_go():
    det = LandingDetector(runways=DB)
    rng = random.Random(2)
    out = []
    samples = list(fly(end("09R"), Scenario(), rng=rng))
    td = next(i for i, s in enumerate(samples) if s.on_ground)
    for s in samples[:td + 90]:              # 3 s on the ground
        out += det.feed(s)
    last = samples[td + 89]
    for k in range(1, 600):                  # climb away
        out += det.feed(replace(last, t=last.t + k / 30, on_ground=False, agl_ft=8 + k * 0.6,
                                alt_ft=last.alt_ft + k * 0.6, vs_fpm=1100))
    landing = [r for e, r in out if e == "landing"]
    assert len(landing) == 1 and landing[0]["kind"] == "touch_and_go"
    assert det.state == "air"


def test_pause_and_teleport_do_not_break_detection():
    samples = list(fly(end("27R"), Scenario(), rng=random.Random(5)))
    det = LandingDetector(runways=DB)
    out = []
    for i, s in enumerate(samples):
        out += det.feed(s)
        if i == 200:                          # pause: repeated frames
            for _ in range(50):
                out += det.feed(s)
    assert [e for e, _ in out] == ["touchdown", "landing"]
    # a slew to another airport resets state rather than producing a bogus landing
    det2 = LandingDetector(runways=DB)
    a = samples[:100]
    b = [replace(s, t=s.t + a[-1].t + 1 / 30) for s in fly(end("08R"), Scenario(), rng=random.Random(6))]
    ev = []
    for s in a + b:
        ev += det2.feed(s)
    assert [e for e, _ in ev] == ["touchdown", "landing"]
    assert ev[-1][1]["runway"]["airport"] == "EGKK"


def test_no_runway_db_still_works():
    det = LandingDetector(runways=None)
    out = []
    for s in fly(end("27L"), Scenario(), rng=random.Random(1)):
        out += det.feed(s)
    r = out[-1][1]
    assert r["runway"] is None and "touchdown_zone" not in r["score"]["breakdown"]
    assert 0 <= r["score"]["total"] <= 100


def test_logbook_and_http(tmp_path):
    events, _ = run(Scenario())
    rep = events[-1][1]
    lb = Logbook(tmp_path / "l.db")
    lid = lb.add(rep)
    assert lb.get(lid)["touchdown"]["vs_fpm"] == rep["touchdown"]["vs_fpm"]
    assert lb.stats()["n"] == 1
    csv = lb.export_csv().splitlines()
    assert csv[0].startswith("id,date") and len(csv) == 2

    hub = Hub()
    eng = Engine(iter(()), LandingDetector(runways=DB), lb, hub)
    srv = serve(eng, lb, hub, "127.0.0.1", 0)
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        get = lambda p: urllib.request.urlopen(base + p, timeout=5)
        assert b"Flare" in get("/").read()
        assert b"EventSource" in get("/overlay").read()
        rows = json.load(get("/api/landings"))
        assert rows[0]["id"] == lid
        assert json.load(get(f"/api/landings/{lid}"))["id"] == lid
        assert json.load(get("/api/landings/latest"))["id"] == lid
        assert get("/api/export.csv").read().count(b"\n") == 2
        req = urllib.request.Request(base + f"/api/landings/{lid}", method="DELETE")
        with pytest.raises(urllib.error.HTTPError):       # needs the X-Flare header
            urllib.request.urlopen(req)
        req = urllib.request.Request(base + f"/api/landings/{lid}", method="DELETE", headers={"X-Flare": "1"})
        assert json.load(urllib.request.urlopen(req))["deleted"] is True
    finally:
        srv.shutdown()


@pytest.mark.parametrize("seed", range(25))
def test_random_demo_landings_are_sane(seed):
    rng = random.Random(seed)
    e = rng.choice(DB.ends)
    sc = Scenario.random(rng, e.heading)
    events, contact = run(sc, ident=e.ident, seed=seed)
    finals = [r for k, r in events if k == "landing"]
    assert len(finals) == 1
    r = finals[0]
    assert r["runway"] is not None
    assert r["touchdown"]["vs_fpm"] < 0
    assert math.isfinite(r["score"]["total"])
    if sc.bounce and abs(contact["vs"]) > 120:
        assert len(r["bounces"]) >= 1


def test_runway_matched_by_heading_when_track_is_bad():
    # e.g. GPS GROUND TRUE TRACK reading 0 because the GPS isn't providing it
    events, _ = run(Scenario(), transform=lambda s: replace(s, track_deg=0.0))
    r = events[-1][1]
    assert r["runway"] and r["runway"]["ident"] == "27L"


def test_unmatched_runway_reports_nearest():
    # displace the whole flight 1500 ft north of the runway: nothing should match
    def shift(s):
        lat, lon = destination(s.lat, s.lon, 0, 1500)
        return replace(s, lat=lat, lon=lon)
    events, _ = run(Scenario(), transform=shift)
    r = events[-1][1]
    assert r["runway"] is None
    assert r["runway_info"]["db_size"] == len(DB)
    n = r["runway_info"]["nearest"]
    assert n["airport"] == "EGLL" and 1200 < n["distance_ft"] < 1800


def test_profile_is_dense_around_touchdown():
    events, contact = run(Scenario(td_vs_fpm=-300))
    r = events[-1][1]
    p = r["profile"]
    near = [t for t in p["t"] if -20 <= t <= 0]
    assert len(near) >= 20 * 29                   # every 30 Hz frame in the last 20 s
    assert 0.0 in p["t"]                          # the touchdown frame itself
    i = p["t"].index(0.0)
    assert p["vs"][i] == pytest.approx(contact["vs"], abs=1)
    assert r["touchdown"]["vs_contact_fpm"] == pytest.approx(contact["vs"], abs=1)


BIKF = RunwayDB.load(__import__("pathlib").Path(__file__).parent / "data" / "bikf_runways.csv")


def test_real_bikf_touchdown_matches_runway_01():
    # Values from a real MSFS landing (iniBuilds Global, BIKF rwy 01, tailwind)
    m = BIKF.match(63.96817304468891, -22.605575515708566, 359.3)
    assert m and (m.end.airport, m.end.ident) == ("BIKF", "01")
    assert m.along_ft == pytest.approx(1346, abs=10)
    assert m.cross_ft == pytest.approx(-24, abs=3)
    # also with heading only (track unavailable)
    assert BIKF.match(63.96817304468891, -22.605575515708566, 7.3).end.ident == "01"


def test_fast_taxi_after_landing_ends_rollout_at_taxi_speed():
    """After a real landing the pilot taxied at 31-38 kt for a minute: the rollout
    must end once below taxi speed, not run to the 90 s timeout."""
    samples = list(fly(end("27L"), Scenario(), rng=random.Random(3)))
    k = next(i for i, s in enumerate(samples) if s.on_ground and s.gs_kt < 36)
    last = samples[k]
    taxi = [replace(last, t=last.t + j / 30, gs_kt=35.0, ias_kt=35.0) for j in range(1, 30 * 70)]
    det = LandingDetector(runways=DB)
    out = []
    for s in samples[:k + 1] + taxi:
        out += det.feed(s)
    r = [rep for e, rep in out if e == "landing"][0]
    ro = r["rollout"]
    assert ro["reached_taxi_speed"] is True
    assert ro["time_to_taxi_s"] < 40
    assert ro["distance_to_taxi_ft"] < 5000
