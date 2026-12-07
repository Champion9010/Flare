"""The logbook database: reports survive a restart, old databases open and upgrade without losing anything."""
import json
import random
import sqlite3

from flare.detector import LandingDetector
from flare.hangar import PHOTO_COLS, Hangar
from flare.runways import BUNDLED_DEMO, RunwayDB
from flare.sources.demo import Scenario, fly
from flare.storage import Logbook

DB = RunwayDB.load(BUNDLED_DEMO)


def _landing():
    det = LandingDetector(runways=DB)
    out = []
    for s in fly(DB.ends[0], Scenario(), rng=random.Random(3)):
        out += det.feed(s)
    return next(rep for ev, rep in out if ev == "landing")


def test_landing_round_trip_and_reopen(tmp_path):
    p = tmp_path / "logbook.db"
    lb = Logbook(p)
    rep = _landing()
    lid = lb.add(rep)
    assert lid == rep["id"] == 1
    lb._db.close()

    lb = Logbook(p)                                   # a restart
    got = lb.get(lid)
    assert got["touchdown"]["vs_fpm"] == rep["touchdown"]["vs_fpm"]
    assert got["runway"]["ident"] == rep["runway"]["ident"]
    row = lb.list()[0]
    assert row["id"] == lid and row["airport"] == "EGLL" and row["score"] == rep["score"]["total"]
    assert lb.get(999) is None
    assert lb.delete(lid) and not lb.delete(lid) and lb.list() == []


def test_csv_export_has_header_and_rows(tmp_path):
    lb = Logbook(tmp_path / "l.db")
    lb.add(_landing())
    lines = lb.export_csv().strip().splitlines()
    assert lines[0].startswith("id,date,aircraft,airport,runway")
    assert len(lines) == 2 and ",EGLL," in lines[1]


def test_loose_landing_listed_until_part_of_a_flight(tmp_path):
    lb = Logbook(tmp_path / "l.db")
    rep = _landing()
    lid = lb.add(rep)
    entries = lb.logbook_entries()
    assert [(e["kind"], e["id"]) for e in entries] == [("landing", lid)]
    fl = {"created_at": rep["created_at"], "origin": "EGKK", "destination": "EGLL", "landing_id": lid,
          "times": {"block_min": 60, "air_min": 45}, "distance": {"flown_nm": 30}, "fuel": {"block_lb": 900},
          "score": {"total": 90, "grade": "A"}}
    fid = lb.add_flight(fl)
    entries = lb.logbook_entries()
    assert [(e["kind"], e["id"]) for e in entries] == [("flight", fid)]   # the landing now lives inside the flight
    assert entries[0]["landing_id"] == lid


def test_opens_a_database_from_an_old_version(tmp_path):
    """A logbook from before departures, flights, badges and the hangar existed (landings table only)."""
    p = tmp_path / "old.db"
    rep = _landing()
    con = sqlite3.connect(p)
    con.execute("""CREATE TABLE landings (id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT, aircraft TEXT,
        airport TEXT, runway TEXT, kind TEXT, vs_fpm REAL, g_peak REAL, score INTEGER, grade TEXT, report TEXT)""")
    con.execute("INSERT INTO landings (created_at, aircraft, airport, runway, kind, vs_fpm, g_peak, score, grade, report)"
                " VALUES (?,?,?,?,?,?,?,?,?,?)", (rep["created_at"], "Old plane", "EGLL", "09L", "full_stop",
                                                  -150, 1.2, 88, "A", json.dumps(rep)))
    con.commit()
    con.close()

    lb = Logbook(p)
    Hangar(lb)
    tables = {r[0] for r in lb.query_all("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"landings", "departures", "flights", "achievements", "hangar"} <= tables
    assert len(lb.list()) == 1 and lb.get(1)["touchdown"]["vs_fpm"] == rep["touchdown"]["vs_fpm"]
    assert lb.list_flights() == [] and lb.list_achievements() == []
    assert [e["kind"] for e in lb.logbook_entries()] == ["landing"]


def test_hangar_from_before_photos_gets_the_photo_columns(tmp_path):
    p = tmp_path / "h.db"
    con = sqlite3.connect(p)
    con.execute("""CREATE TABLE hangar (
        id INTEGER PRIMARY KEY AUTOINCREMENT, registration TEXT UNIQUE, type TEXT, name TEXT, airline TEXT,
        home_base TEXT, location TEXT, image TEXT, notes TEXT, minutes REAL DEFAULT 0, flights INTEGER DEFAULT 0,
        distance_nm REAL DEFAULT 0, last_flown TEXT, created_at TEXT, flight_ids TEXT DEFAULT '[]')""")
    con.execute("CREATE TABLE hangar_seeded (at TEXT)")
    con.execute("INSERT INTO hangar (registration, type, location, minutes, flights) VALUES ('G-EUPT', 'A319', 'EGLL', 600, 7)")
    con.commit()
    con.close()

    lb = Logbook(p)
    h = Hangar(lb)
    cols = {r[1] for r in lb.query_all("PRAGMA table_info(hangar)")}
    assert {c for c, _ in PHOTO_COLS} <= cols
    (a,) = h.list()
    assert a["registration"] == "G-EUPT" and a["location"] == "EGLL" and a["flights"] == 7
    Hangar(lb)                                         # opening again changes nothing
    assert len(h.list()) == 1


def _summary(lb, kind, rid):
    row = lb.query_one("SELECT summary FROM summaries WHERE kind = ? AND id = ?", (kind, rid))
    return json.loads(row["summary"]) if row else None


def test_slim_summaries_follow_adds_and_deletes(tmp_path):
    lb = Logbook(tmp_path / "l.db")
    rep = _landing()
    assert rep.get("profile")
    lid = lb.add(rep)
    s = _summary(lb, "landing", lid)
    assert "profile" not in s and s["touchdown"]["vs_fpm"] == rep["touchdown"]["vs_fpm"]
    assert lb.get(lid)["profile"] == rep["profile"]                       # the full report is untouched
    fid = lb.add_flight({"created_at": "2026-01-01T10:00:00", "landing_id": lid, "track": [[0, 51, 0, 0, 0, 0]] * 50,
                         "times": {"block_min": 1, "air_min": 1}, "distance": {"flown_nm": 1}, "fuel": {"block_lb": 1},
                         "score": {"total": 1, "grade": "F"}})
    assert "track" not in _summary(lb, "flight", fid) and _summary(lb, "flight", fid)["landing_id"] == lid
    assert lb.delete(lid) and _summary(lb, "landing", lid) is None
    assert lb.delete_flight(fid) and _summary(lb, "flight", fid) is None


def test_summaries_filled_in_for_an_older_logbook_and_repaired(tmp_path):
    p = tmp_path / "l.db"
    lb = Logbook(p)
    ids = [lb.add(_landing()) for _ in range(3)]
    lb._db.execute("DROP TABLE summaries")                               # as saved by a version before summaries
    lb._db.commit()
    lb._db.close()

    lb = Logbook(p)
    assert all(_summary(lb, "landing", i) for i in ids)
    assert "profile" not in _summary(lb, "landing", ids[0])
    assert [e["id"] for e in lb.logbook_entries()] == list(reversed(ids))
    lb._db.execute("INSERT INTO summaries VALUES ('landing', 999, '{}')")  # left behind by something else
    lb._db.execute("DELETE FROM summaries WHERE id = ?", (ids[1],))
    lb._db.commit()
    assert lb.sync_summaries() == 1
    assert _summary(lb, "landing", 999) is None and _summary(lb, "landing", ids[1])


def test_wipe_clears_summaries(tmp_path):
    from flare.account import wipe_logbook
    lb = Logbook(tmp_path / "l.db")
    lb.add(_landing())
    wipe_logbook(lb)
    assert lb.query_one("SELECT COUNT(*) AS n FROM summaries")["n"] == 0 and lb.logbook_entries() == []


def test_route_history():
    from flare.storage import Logbook
    lb = Logbook(":memory:")
    assert lb.route_history("EGLL", "LFPG") == {"count": 0, "back": 0, "last": None, "last_id": None, "best_score": None,
                                                "best_grade": None, "avg_block_min": None}
    for i, (o, d, sc, g, blk) in enumerate([("EGLL", "LFPG", 70, "C", 70), ("EGLL", "LFPG", 90, "A", 80),
                                           ("LFPG", "EGLL", 60, "D", 75), ("egll", "lfpg", None, None, 60)]):
        lb.add_flight({"created_at": f"2026-11-0{i + 1}T10:00:00", "origin": o, "destination": d,
                       "times": {"block_min": blk, "air_min": blk - 10}, "distance": {"flown_nm": 200.0},
                       "fuel": {"block_lb": 1}, "score": {"total": sc, "grade": g}})
    h = lb.route_history("egll", "LFPG")
    assert h == {"count": 3, "back": 1, "last": "2026-11-04T10:00:00", "last_id": 4, "best_score": 90, "best_grade": "A",
                 "avg_block_min": 70.0}
    assert lb.route_history("", "LFPG")["count"] == 0
