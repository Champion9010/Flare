import json
import random
import threading
import urllib.request
import zipfile
import io
from dataclasses import replace

import pytest

from flare.detector import LandingDetector
from flare.insights import (apply_pending_restore, bests_summary, make_backup, personal_bests, stage_restore,
                            validate_backup, weather_at, weekly_trends)
from flare.runways import BUNDLED_DEMO, RunwayDB
from flare.server import Engine, Hub, serve
from flare.sources.demo import Scenario, fly
from flare.storage import Logbook

DB = RunwayDB.load(BUNDLED_DEMO)


def samples(**wx):
    out = list(fly(DB.ends[3], Scenario(wind_dir=255, wind_kt=14), rng=random.Random(1)))
    return [replace(s, visibility_m=wx.get("vis", 9999), temp_c=wx.get("temp", 12.3), qnh_hpa=1013.2,
                    precip=wx.get("precip", 2), in_cloud=False,
                    wind_kt=s.wind_kt + (wx.get("gust", 0) if i % 10 == 0 else 0)) for i, s in enumerate(out)]


def test_single_spike_is_not_a_gust():
    ss = samples()
    i = td_index(ss)
    ss[i - 5] = replace(ss[i - 5], wind_kt=40)
    assert weather_at(ss, i)["gust_kt"] is None


def td_index(ss):
    return next(i for i, s in enumerate(ss) if s.on_ground)


def test_weather_metar():
    ss = samples()
    w = weather_at(ss, td_index(ss))
    assert w["metar"] == "26014KT 9999 12 Q1013" and w["gust_kt"] is None
    ss = samples(gust=12, vis=3500, temp=-3, precip=4)
    w = weather_at(ss, td_index(ss))
    assert w["gust_kt"] == 26 and w["metar"].startswith("26015G26KT 3500 RA M03 Q1013")


def test_weather_in_landing_report_and_gust_badge():
    det = LandingDetector(runways=DB)
    out = []
    for s in samples(gust=12):
        out += det.feed(s)
    rep = [r for e, r in out if e == "landing"][0]
    assert rep["weather"]["gust_kt"] == 26
    from flare.achievements import Tracker
    rep["score"]["total"] = 90
    assert "gust_buster" in Tracker().process("landing", rep)


def _land(lb, vs, score, ac="A320", ap="EGLL", created="2026-11-02T10:00:00"):
    rep = {"created_at": created, "kind": "full_stop", "aircraft": ac, "runway": {"airport": ap, "ident": "27L"},
           "touchdown": {"vs_fpm": vs, "g_peak": 1.1}, "score": {"total": score, "grade": "A"}}
    lb.add(rep)
    return rep


def test_personal_bests(tmp_path):
    lb = Logbook(tmp_path / "l.db")
    first = _land(lb, -200, 80)
    assert personal_bests(lb, "landing", first) == []            # nothing to beat yet
    r = _land(lb, -120, 85, ac="B738")
    pbs = {b["what"] for b in personal_bests(lb, "landing", r)}
    assert pbs == {"softest landing", "softest landing at EGLL", "best landing score"}   # first B738: no per-type PB
    r = _land(lb, -150, 70, ac="A320", ap="EGKK")
    assert {b["what"] for b in personal_bests(lb, "landing", r)} == {"softest landing in the A320"}
    s = bests_summary(lb)
    assert s["overall"]["softest"]["vs_fpm"] == -120 and {a["name"] for a in s["aircraft"]} == {"A320", "B738"}


def test_weekly_trends(tmp_path):
    lb = Logbook(tmp_path / "l.db")
    import datetime as dt
    today = dt.date.today()
    for d, vs, sc in ((0, -100, 90), (0, -300, 70), (8, -200, 80)):
        _land(lb, vs, sc, created=(today - dt.timedelta(days=d)).isoformat() + "T12:00:00")
    tr = weekly_trends(lb)
    assert sum(w["landings"] for w in tr) == 3
    this_week = tr[-1]
    assert this_week["landings"] >= 2 and this_week["avg_vs"] in (200, 150, 100)


def test_backup_restore_roundtrip(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    db = home / "logbook.db"
    lb = Logbook(db)
    _land(lb, -150, 90)
    (home / "settings.json").write_text('{"simbrief_user": "pilot42"}', encoding="utf-8")
    data = make_backup(home, db)
    assert validate_backup(data) == {"landings": 1, "departures": 0, "flights": 0}
    # more flying after the backup, then restore it
    _land(lb, -400, 50)
    lb._db.close()
    stage_restore(home, data)
    assert (home / "restore-pending.zip").exists()
    assert apply_pending_restore(home, db) is True
    assert not (home / "restore-pending.zip").exists()
    assert len(Logbook(db).list()) == 1
    assert list(home.glob("logbook-before-restore-*.db"))          # the old logbook is kept
    assert apply_pending_restore(home, db) is False


@pytest.mark.parametrize("bad,msg", [
    (b"not a zip", "not a zip"),
    (None, "isn't a Flare backup"),
    ("evil", "unexpected files"),
])
def test_bad_backups_rejected(tmp_path, bad, msg):
    if bad is None:
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("something.txt", "x")
        bad = buf.getvalue()
    elif bad == "evil":
        home = tmp_path
        Logbook(tmp_path / "logbook.db")
        good = make_backup(home, tmp_path / "logbook.db")
        buf = io.BytesIO(good)
        with zipfile.ZipFile(buf, "a") as z:
            z.writestr("../../evil.exe", "x")
        bad = buf.getvalue()
    with pytest.raises(ValueError, match=msg):
        validate_backup(bad)


def test_api(tmp_path, monkeypatch):
    monkeypatch.setenv("FLARE_BACKUP_DIR", str(tmp_path / "bk"))
    lb = Logbook(tmp_path / "logbook.db")
    _land(lb, -150, 90)
    hub = Hub()
    eng = Engine(iter(()), LandingDetector(runways=DB), lb, hub)
    srv = serve(eng, lb, hub, "127.0.0.1", 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        assert json.load(urllib.request.urlopen(base + "/api/bests"))["overall"]["softest"]["vs_fpm"] == -150
        assert isinstance(json.load(urllib.request.urlopen(base + "/api/trends")), list)
        r = urllib.request.urlopen(base + "/api/backup")
        assert r.headers["Content-Type"] == "application/zip"
        assert validate_backup(r.read())["landings"] == 1
    finally:
        srv.shutdown()


def test_most_flown_aircraft(tmp_path):
    lb = Logbook(tmp_path / "lb.db")
    def flight(ac, block, nm, score, day):
        lb.add_flight({"created_at": f"2026-12-{day:02d}T10:00:00", "aircraft": ac, "origin": "EGKK", "destination": "LEMG",
                       "times": {"block_min": block, "air_min": block - 20}, "distance": {"flown_nm": nm},
                       "fuel": {"block_lb": 0}, "score": {"total": score, "grade": "A"}})
    flight("A320", 150, 950, 90, 1)
    flight("A320", 160, 960, 80, 3)
    flight("B738", 300, 2000, 70, 2)
    flight("", 60, 100, 50, 2)                              # unknown aircraft: left out
    top = lb.most_flown()
    assert [r["name"] for r in top] == ["A320", "B738"]
    a = top[0]
    assert (a["flights"], a["block_min"], a["air_min"], a["distance_nm"], a["avg_score"], a["last_flown"]) == \
        (2, 310, 270, 1910, 85, "2026-12-03T10:00:00")
    assert [r["name"] for r in lb.flight_stats()["top_aircraft"]] == ["A320", "B738"]
    assert bests_summary(lb)["most_flown"][1]["name"] == "B738"
