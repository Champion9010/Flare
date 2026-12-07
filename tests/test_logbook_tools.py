"""Flight tags, the trash (restorable deletes) and moving flights between aircraft."""
import json
import time

from flare.account import wipe_logbook
from flare.hangar import Hangar
from flare.storage import TRASH_DAYS, Logbook, clean_tags


def flight(created="2026-11-01T10:00:00", origin="EGJJ", dest="EGLL", block=60.0, nm=200.0, reg=None, **extra):
    return {"created_at": created, "origin": origin, "destination": dest, "aircraft": "A320",
            "times": {"block_min": block, "air_min": block - 10}, "distance": {"flown_nm": nm}, "fuel": {"block_lb": 3000},
            "score": {"total": 80, "grade": "B"}, "flight": {"registration": reg} if reg else {}, **extra}


# ------------------------------------------------------------------ tags
def test_clean_tags():
    assert clean_tags(["World tour", " world  TOUR ", "cargo", "", None]) == ["World tour", "cargo"]
    assert clean_tags("a-b, c/d , e<script>") == ["a-b", "c/d", "escript"]
    assert clean_tags(["x" * 40]) == ["x" * 24]
    assert len(clean_tags([str(i) for i in range(30)])) == 10
    assert clean_tags(42) == []


def test_tags_saved_listed_and_searchable():
    lb = Logbook(":memory:")
    a, b = lb.add_flight(flight()), lb.add_flight(flight(dest="LFPG"))
    assert lb.set_tags(a, ["cargo", "night ops"]) == ["cargo", "night ops"]
    assert lb.set_tags(b, ["Cargo"]) == ["Cargo"]
    assert lb.set_tags(999, ["x"]) is None
    assert lb.get_flight(a)["tags"] == ["cargo", "night ops"]
    entries = {e["id"]: e for e in lb.logbook_entries() if e["kind"] == "flight"}
    assert entries[a]["tags"] == ["cargo", "night ops"] and entries[b]["tags"] == ["Cargo"]
    assert lb.all_tags()[0]["n"] == 2 and {t["tag"].lower() for t in lb.all_tags()} == {"cargo", "night ops"}
    assert lb.set_tags(a, []) == [] and "tags" not in lb.get_flight(a)
    lb.update_flight(b, lb.get_flight(b))                     # editing times keeps the tags
    assert lb.get_flight(b)["tags"] == ["Cargo"]


def test_logbook_entries_carry_the_registration():
    lb = Logbook(":memory:")
    fid = lb.add_flight(flight(reg="G-EZAB"))
    assert next(e for e in lb.logbook_entries() if e["id"] == fid)["registration"] == "G-EZAB"


# ------------------------------------------------------------------ trash
def test_deleted_flight_goes_to_trash_and_comes_back():
    lb = Logbook(":memory:")
    fid = lb.add_flight(flight())
    lb.set_tags(fid, ["keep me"])
    assert lb.delete_flight(fid)
    assert lb.get_flight(fid) is None and lb.list_flights() == [] and lb.flight_stats()["n"] == 0
    items = lb.list_trash()
    assert len(items) == 1 and items[0]["kind"] == "flight" and items[0]["id"] == fid
    assert items[0]["origin"] == "EGJJ" and items[0]["destination"] == "EGLL" and items[0]["days_left"] == TRASH_DAYS
    assert lb.trashed("flight", fid)["origin"] == "EGJJ"
    rep = lb.restore("flight", fid)
    assert rep["id"] == fid and lb.get_flight(fid)["tags"] == ["keep me"] and lb.list_trash() == []
    assert next(e for e in lb.logbook_entries() if e["id"] == fid)["tags"] == ["keep me"]
    assert lb.restore("flight", fid) is None and lb.restore("nonsense", 1) is None


def test_landings_and_departures_use_the_trash_too():
    lb = Logbook(":memory:")
    lid = lb.add({"created_at": "2026-11-01T10:00:00", "kind": "full_stop", "aircraft": "A320",
                  "runway": {"airport": "EGLL", "ident": "27L"}, "touchdown": {"vs_fpm": -120, "g_peak": 1.1},
                  "score": {"total": 90, "grade": "A"}})
    did = lb.add_departure({"created_at": "2026-11-01T09:00:00", "aircraft": "A320", "runway": {"airport": "EGJJ", "ident": "26"},
                            "rotation": {"vr_kt": 140, "rotation_rate_dps": 2.5}, "score": {"total": 85, "grade": "B"}})
    assert lb.delete(lid) and lb.delete_departure(did) and not lb.delete(lid)
    kinds = {(i["kind"], i["destination"] or i["origin"]) for i in lb.list_trash()}
    assert kinds == {("landing", "EGLL"), ("departure", "EGJJ")}
    assert lb.restore("landing", lid)["touchdown"]["vs_fpm"] == -120 and lb.list()[0]["id"] == lid
    assert lb.purge_trash("departure", did) == 1 and lb.list_trash() == []


def test_trash_empties_itself_after_30_days(tmp_path):
    p = tmp_path / "l.db"
    lb = Logbook(p)
    old, new = lb.add_flight(flight()), lb.add_flight(flight())
    lb._to_trash("flight", old, now=time.time() - (TRASH_DAYS + 1) * 86400)
    lb.delete_flight(new)
    lb._db.close()
    lb = Logbook(p)                                            # opening the logbook clears out old trash
    assert [i["id"] for i in lb.list_trash()] == [new]
    assert lb.purge_trash("all") == 1 and lb.list_trash() == []


def test_wipe_empties_the_trash():
    lb = Logbook(":memory:")
    lb.delete_flight(lb.add_flight(flight()))
    wipe_logbook(lb)
    assert lb.list_trash() == []


# ------------------------------------------------------------------ moving flights between aircraft
def _hangar_with_flights():
    lb = Logbook(":memory:")
    h = Hangar(lb)
    wrong = h.save({"registration": "G-EZAA", "type": "A320", "home_base": "EGJJ"})["aircraft"]
    right = h.save({"registration": "G-EZBB", "type": "A20N", "home_base": "EGKK", "location": "EGKK"})["aircraft"]
    ids = []
    for created, dest, block in (("2026-11-01T10:00:00", "EGLL", 60.0), ("2026-11-02T10:00:00", "LFPG", 90.0)):
        rep = flight(created, dest=dest, block=block, reg="G-EZAA")
        rep["id"] = lb.add_flight(rep)
        h.credit(rep)
        ids.append(rep["id"])
    return lb, h, wrong, right, ids


def test_move_all_flights_to_another_aircraft():
    lb, h, wrong, right, ids = _hangar_with_flights()
    assert h.get(wrong["id"])["location"] == "LFPG"
    r = h.move_flights(wrong["id"], right["id"])
    assert r["ok"] and r["moved"] == 2
    src, dst = r["from"], r["to"]
    assert src["flights"] == 0 and src["minutes"] == 0 and src["distance_nm"] == 0 and src["flight_ids"] == []
    assert dst["flights"] == 2 and dst["minutes"] == 150 and dst["distance_nm"] == 400 and dst["flight_ids"] == ids
    assert dst["location"] == "LFPG" and dst["last_flown"] == "2026-11-02T10:00:00"
    for fid in ids:
        rep = lb.get_flight(fid)
        assert rep["flight"]["registration"] == "G-EZBB" and rep["flight"]["hangar_id"] == right["id"]
    assert {e["registration"] for e in lb.logbook_entries()} == {"G-EZBB"}


def test_move_some_flights_keeps_each_aircraft_where_its_newest_flight_ended():
    lb, h, wrong, right, ids = _hangar_with_flights()
    r = h.move_flights(wrong["id"], right["id"], [ids[1]])     # just the newer one
    assert r["from"]["flight_ids"] == [ids[0]] and r["from"]["location"] == "EGLL" and r["from"]["minutes"] == 60
    assert r["to"]["flight_ids"] == [ids[1]] and r["to"]["location"] == "LFPG"
    back = h.move_flights(right["id"], wrong["id"], [ids[1]])
    assert back["to"]["location"] == "LFPG" and back["to"]["flights"] == 2
    assert back["from"]["location"] == "LFPG"                 # nothing older left to say where it is


def test_move_flights_errors():
    lb, h, wrong, right, ids = _hangar_with_flights()
    assert h.move_flights(wrong["id"], wrong["id"])["error"]
    assert h.move_flights(wrong["id"], 999)["error"]
    assert h.move_flights(right["id"], wrong["id"])["error"]          # it has no flights
    assert h.move_flights(wrong["id"], right["id"], [12345])["error"]  # not one of its flights
    assert json.loads(json.dumps(h.get(wrong["id"])))["flights"] == 2
