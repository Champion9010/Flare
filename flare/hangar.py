"""The hangar: the pilot's own aircraft, each with its registration, where it is now and its hours.

Aircraft live in the logbook database (so backups carry them). When a flight is logged it is
credited to the aircraft it was planned with (or the one with the plan's registration, added
to the hangar if it isn't there yet): the aircraft moves to the arrival airport and gains the
block time.
"""
from __future__ import annotations

import json
import re
import time
from typing import Optional

FIELDS = ("registration", "type", "name", "airline", "home_base", "location", "image", "notes")
KEEP_FLIGHTS = 200


def _reg(v) -> str:
    return re.sub(r"[^A-Z0-9-]", "", str(v or "").upper())[:10]


def _icao(v, n=4) -> str:
    return re.sub(r"[^A-Z0-9]", "", str(v or "").upper())[:n]


def _clean(data: dict) -> dict:
    out = {}
    if "registration" in data:
        out["registration"] = _reg(data["registration"])
    if "type" in data:
        out["type"] = _icao(data["type"])
    for k in ("home_base", "location"):
        if k in data:
            out[k] = _icao(data[k])
    for k, n in (("name", 40), ("airline", 40), ("notes", 500)):
        if k in data:
            out[k] = str(data[k] or "").strip()[:n]
    if "image" in data:
        img = str(data["image"] or "").strip()
        out["image"] = img if img.startswith("https://") and len(img) < 1000 else ""
    return out


class Hangar:
    def __init__(self, logbook):
        self.lb = logbook
        with logbook._lock:
            logbook._db.execute("""CREATE TABLE IF NOT EXISTS hangar (
                id INTEGER PRIMARY KEY AUTOINCREMENT, registration TEXT UNIQUE, type TEXT, name TEXT, airline TEXT,
                home_base TEXT, location TEXT, image TEXT, notes TEXT, minutes REAL DEFAULT 0, flights INTEGER DEFAULT 0,
                distance_nm REAL DEFAULT 0, last_flown TEXT, created_at TEXT, flight_ids TEXT DEFAULT '[]')""")
            fresh = logbook._db.execute("SELECT COUNT(*) FROM hangar").fetchone()[0] == 0 and \
                logbook._db.execute("SELECT name FROM sqlite_master WHERE name='hangar_seeded'").fetchone() is None
            logbook._db.execute("CREATE TABLE IF NOT EXISTS hangar_seeded (at TEXT)")
            logbook._db.commit()
        if fresh:
            self._seed()

    def _seed(self) -> None:
        """First run: park every registration from past flights in the hangar, with its hours and last airport."""
        rows = self.lb.query_all("""
            SELECT UPPER(json_extract(report, '$.flight.registration')) AS reg, id, created_at, destination, block_min,
                   distance_nm, COALESCE(NULLIF(json_extract(report, '$.flight.aircraft'), ''), '') AS type, origin
            FROM flights WHERE COALESCE(json_extract(report, '$.flight.registration'), '') != '' ORDER BY id""")
        for r in rows:
            try:
                self.credit({"id": r["id"], "created_at": r["created_at"], "origin": r["origin"],
                             "destination": r["destination"], "times": {"block_min": r["block_min"]},
                             "distance": {"flown_nm": r["distance_nm"]},
                             "flight": {"registration": r["reg"], "aircraft": r["type"]}})
            except Exception:
                pass
        with self.lb._lock:
            self.lb._db.execute("INSERT INTO hangar_seeded VALUES (?)", (time.strftime("%Y-%m-%dT%H:%M:%S"),))
            self.lb._db.commit()

    # ------------------------------------------------------------------ reads
    @staticmethod
    def _row(r) -> dict:
        d = dict(r)
        d["flight_ids"] = json.loads(d.get("flight_ids") or "[]")
        d["minutes"] = round(d.get("minutes") or 0, 1)
        d["distance_nm"] = round(d.get("distance_nm") or 0, 1)
        return d

    def list(self) -> list[dict]:
        with self.lb._lock:
            rows = self.lb._db.execute("SELECT * FROM hangar ORDER BY registration COLLATE NOCASE").fetchall()
        return [self._row(r) for r in rows]

    def get(self, aid: int) -> Optional[dict]:
        with self.lb._lock:
            r = self.lb._db.execute("SELECT * FROM hangar WHERE id=?", (aid,)).fetchone()
        return self._row(r) if r else None

    def find(self, registration: str) -> Optional[dict]:
        reg = _reg(registration)
        if not reg:
            return None
        with self.lb._lock:
            r = self.lb._db.execute("SELECT * FROM hangar WHERE registration=?", (reg,)).fetchone()
        return self._row(r) if r else None

    def detail(self, aid: int) -> Optional[dict]:
        """An aircraft with its recent flights (newest first)."""
        a = self.get(aid)
        if not a:
            return None
        ids = list(reversed(a["flight_ids"]))[:50]
        flights = []
        if ids:
            with self.lb._lock:
                rows = self.lb._db.execute(
                    f"SELECT id, created_at, origin, destination, flight_no, block_min, distance_nm, score, grade"
                    f" FROM flights WHERE id IN ({','.join('?' * len(ids))}) ORDER BY id DESC", ids).fetchall()
            flights = [dict(r) for r in rows]
        a["recent"] = flights
        return a

    # ----------------------------------------------------------------- writes
    def save(self, data: dict) -> dict:
        """Add an aircraft, or update one when data has an id."""
        if not isinstance(data, dict):
            return {"error": "bad request"}
        vals = _clean(data)
        aid = data.get("id")
        if aid:
            cur = self.get(int(aid))
            if not cur:
                return {"error": "Aircraft not found"}
            if "registration" in vals and not vals["registration"]:
                return {"error": "Enter a registration"}
            other = self.find(vals.get("registration", ""))
            if other and other["id"] != cur["id"]:
                return {"error": f"{vals['registration']} is already in your hangar"}
            if vals:
                with self.lb._lock:
                    self.lb._db.execute(f"UPDATE hangar SET {', '.join(k + '=?' for k in vals)} WHERE id=?",
                                        (*vals.values(), cur["id"]))
                    self.lb._db.commit()
            return {"ok": True, "aircraft": self.get(cur["id"])}
        if not vals.get("registration"):
            return {"error": "Enter a registration"}
        if self.find(vals["registration"]):
            return {"error": f"{vals['registration']} is already in your hangar"}
        if not vals.get("location") and vals.get("home_base"):
            vals["location"] = vals["home_base"]
        row = {k: vals.get(k, "") for k in FIELDS}
        with self.lb._lock:
            cur = self.lb._db.execute(
                f"INSERT INTO hangar ({', '.join(FIELDS)}, created_at) VALUES ({', '.join('?' * len(FIELDS))}, ?)",
                (*row.values(), time.strftime("%Y-%m-%dT%H:%M:%S")))
            self.lb._db.commit()
        return {"ok": True, "aircraft": self.get(cur.lastrowid)}

    def delete(self, aid: int) -> bool:
        with self.lb._lock:
            cur = self.lb._db.execute("DELETE FROM hangar WHERE id=?", (aid,))
            self.lb._db.commit()
            return cur.rowcount > 0

    def credit(self, rep: dict) -> Optional[dict]:
        """Credit a logged flight to its aircraft: new location, hours, distance and flight count."""
        plan = rep.get("flight") or {}
        a = None
        if plan.get("hangar_id"):
            try:
                a = self.get(int(plan["hangar_id"]))
            except (TypeError, ValueError):
                a = None
        if a is None and plan.get("registration"):
            a = self.find(plan["registration"])
            if a is None:                                # first flight in this airframe: park it in the hangar
                res = self.save({"registration": plan["registration"], "type": plan.get("aircraft") or "",
                                 "home_base": rep.get("origin") or plan.get("origin") or ""})
                a = res.get("aircraft")
        if a is None:
            return None
        times = rep.get("times") or {}
        mins = times.get("block_min") or times.get("air_min") or 0
        dist = (rep.get("distance") or {}).get("flown_nm") or 0
        where = rep.get("destination") or a.get("location") or ""
        ids = (a["flight_ids"] + ([rep["id"]] if rep.get("id") else []))[-KEEP_FLIGHTS:]
        with self.lb._lock:
            self.lb._db.execute(
                "UPDATE hangar SET minutes=minutes+?, flights=flights+1, distance_nm=distance_nm+?, location=?,"
                " last_flown=?, flight_ids=? WHERE id=?",
                (float(mins), float(dist), where, rep.get("created_at") or time.strftime("%Y-%m-%dT%H:%M:%S"),
                 json.dumps(ids), a["id"]))
            self.lb._db.commit()
        rep["hangar_id"] = a["id"]
        return self.get(a["id"])
