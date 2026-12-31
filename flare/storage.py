"""SQLite landing logbook."""
from __future__ import annotations

import csv
import io
import json
import logging
import re
import sqlite3
import threading
import time
from pathlib import Path
from typing import List, Optional

log = logging.getLogger(__name__)

CSV_FIELDS = [
    ("id", lambda r: r["id"]),
    ("date", lambda r: r["created_at"]),
    ("aircraft", lambda r: r["aircraft"]),
    ("airport", lambda r: (r.get("runway") or {}).get("airport", "")),
    ("runway", lambda r: (r.get("runway") or {}).get("ident", "")),
    ("type", lambda r: r["kind"]),
    ("flight", lambda r: (r.get("flight") or {}).get("flight", "")),
    ("origin", lambda r: (r.get("flight") or {}).get("origin", "")),
    ("destination", lambda r: (r.get("flight") or {}).get("destination", "")),
    ("planned_rwy", lambda r: (r.get("flight") or {}).get("destination_rwy", "")),
    ("vs_fpm", lambda r: r["touchdown"]["vs_fpm"]),
    ("g_peak", lambda r: r["touchdown"]["g_peak"]),
    ("ias_kt", lambda r: r["touchdown"]["ias_kt"]),
    ("gs_kt", lambda r: r["touchdown"]["gs_kt"]),
    ("pitch_deg", lambda r: r["touchdown"]["pitch_deg"]),
    ("bank_deg", lambda r: r["touchdown"]["bank_deg"]),
    ("drift_deg", lambda r: r["touchdown"]["drift_deg"]),
    ("headwind_kt", lambda r: r["touchdown"]["headwind_kt"]),
    ("crosswind_kt", lambda r: r["touchdown"]["crosswind_kt"]),
    ("bounces", lambda r: len(r["bounces"])),
    ("td_distance_ft", lambda r: (r.get("runway") or {}).get("touchdown_distance_ft", "")),
    ("centerline_ft", lambda r: (r.get("runway") or {}).get("centerline_offset_ft", "")),
    ("score", lambda r: r["score"]["total"]),
    ("grade", lambda r: r["score"]["grade"]),
]


HEAVY_KEYS = ("profile", "track")                   # chart data and flown track: most of a report's size
HEAVY_PATHS = ", ".join(f"'$.{k}'" for k in HEAVY_KEYS)
SUMMARY_TABLES = {"landing": "landings", "departure": "departures", "flight": "flights"}
TRASH_DAYS = 30                                     # deleted entries can be restored for this long
MAX_TAGS, MAX_TAG_LEN = 10, 24
_TAG_BAD = re.compile(r"[^\w \-/.&+#']", re.UNICODE)


def clean_tags(tags) -> List[str]:
    """Tags as typed: letters, digits, spaces and - / . & + # ' kept; trimmed, de-duplicated (case-insensitive)."""
    if isinstance(tags, str):
        tags = tags.split(",")
    out: List[str] = []
    seen = set()
    for t in tags if isinstance(tags, (list, tuple)) else []:
        t = " ".join(_TAG_BAD.sub("", str(t or "")).split())[:MAX_TAG_LEN].strip()
        if t and t.lower() not in seen:
            seen.add(t.lower())
            out.append(t)
        if len(out) >= MAX_TAGS:
            break
    return out


class Logbook:
    def __init__(self, path: Path | str):
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._routes: dict = {}                 # (flight id, report size) -> thinned route; flights don't change
        self._db = sqlite3.connect(self.path, check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._db.execute("""CREATE TABLE IF NOT EXISTS landings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT, aircraft TEXT, airport TEXT, runway TEXT, kind TEXT,
            vs_fpm REAL, g_peak REAL, score INTEGER, grade TEXT, report TEXT)""")
        self._db.commit()
        self._init_departures()
        self._db.execute("""CREATE TABLE IF NOT EXISTS flights (
            id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT, origin TEXT, destination TEXT, flight_no TEXT,
            aircraft TEXT, block_min REAL, air_min REAL, distance_nm REAL, fuel_lb REAL, score INTEGER, grade TEXT,
            report TEXT)""")
        self._db.execute("""CREATE TABLE IF NOT EXISTS achievements (
            id TEXT PRIMARY KEY, unlocked_at TEXT, ev_type TEXT, ev_id INTEGER)""")
        # A slim copy of each report (without its chart data and track) for the lists, stats and badges:
        # reading a small value out of a full report means reading and parsing all of it (up to ~100 KB).
        self._db.execute("""CREATE TABLE IF NOT EXISTS summaries (
            kind TEXT NOT NULL, id INTEGER NOT NULL, summary TEXT NOT NULL, PRIMARY KEY (kind, id)) WITHOUT ROWID""")
        # Deleted flights, landings and departures wait here (the whole row) for TRASH_DAYS before going for good.
        self._db.execute("""CREATE TABLE IF NOT EXISTS trash (
            kind TEXT NOT NULL, id INTEGER NOT NULL, deleted_at REAL NOT NULL, row TEXT NOT NULL,
            PRIMARY KEY (kind, id)) WITHOUT ROWID""")
        self._db.commit()
        self.sync_summaries()
        self.purge_trash()

    def sync_summaries(self) -> int:
        """Add missing summaries (a logbook from before they existed, or a restored backup) and drop stale ones."""
        added = 0
        with self._lock:
            for kind, table in SUMMARY_TABLES.items():
                self._db.execute(f"DELETE FROM summaries WHERE kind = ? AND id NOT IN (SELECT id FROM {table})", (kind,))
                cur = self._db.execute(
                    f"INSERT INTO summaries (kind, id, summary) SELECT ?, id, json_remove(report, {HEAVY_PATHS}) FROM {table}"
                    f" WHERE id NOT IN (SELECT id FROM summaries WHERE kind = ?)", (kind, kind))
                added += max(cur.rowcount, 0)
            self._db.commit()
        if added:
            log.info("Indexed %d logbook entries for fast lists", added)
        return added

    def _put_summary(self, kind: str, rid: int, rep: dict) -> None:
        """Call with the lock held, before the commit."""
        self._db.execute("INSERT OR REPLACE INTO summaries (kind, id, summary) VALUES (?, ?, ?)",
                         (kind, rid, json.dumps({k: v for k, v in rep.items() if k not in HEAVY_KEYS})))

    def _drop_summary(self, kind: str, rid: int) -> None:
        self._db.execute("DELETE FROM summaries WHERE kind = ? AND id = ?", (kind, rid))

    def add(self, report: dict) -> int:
        rwy = report.get("runway") or {}
        with self._lock:
            cur = self._db.execute(
                "INSERT INTO landings (created_at, aircraft, airport, runway, kind, vs_fpm, g_peak,"
                " score, grade, report) VALUES (?,?,?,?,?,?,?,?,?,?)",
                (report["created_at"], report.get("aircraft", ""), rwy.get("airport"), rwy.get("ident"),
                 report["kind"], report["touchdown"]["vs_fpm"], report["touchdown"]["g_peak"],
                 report["score"]["total"], report["score"]["grade"], json.dumps(report)))
            lid = cur.lastrowid
            assert lid is not None
            self._put_summary("landing", lid, report)
            self._db.commit()
            report["id"] = lid
            return lid

    def update_landing(self, lid: int, report: dict) -> bool:
        """Replace a landing's report (its OFP came in after it was logged)."""
        with self._lock:
            cur = self._db.execute("UPDATE landings SET report=? WHERE id=?", (json.dumps(report), lid))
            if cur.rowcount:
                self._put_summary("landing", lid, report)
            self._db.commit()
            return cur.rowcount > 0

    def flight_of_landing(self, lid: int) -> Optional[dict]:
        """The logged flight that ended with this landing."""
        row = self.query_one("SELECT id FROM summaries WHERE kind = 'flight' AND json_extract(summary, '$.landing_id') = ?"
                             " AND json_extract(summary, '$.cloud_uid') IS NULL ORDER BY id DESC", (lid,))
        return self.get_flight(row["id"]) if row else None

    def get(self, lid: int) -> Optional[dict]:
        with self._lock:
            row = self._db.execute("SELECT id, report FROM landings WHERE id=?", (lid,)).fetchone()
        if not row:
            return None
        r = json.loads(row["report"])
        r["id"] = row["id"]
        return r

    def list(self, limit: int = 500) -> List[dict]:
        with self._lock:
            rows = self._db.execute(
                "SELECT l.id, created_at, aircraft, airport, runway, l.kind, vs_fpm, g_peak, score, grade, "
                "json_extract(s.summary, '$.flight.flight') AS flight, "
                "json_extract(s.summary, '$.flight.id') AS flight_id "
                "FROM landings l LEFT JOIN summaries s ON s.kind = 'landing' AND s.id = l.id "
                "ORDER BY l.id DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]

    def delete(self, lid: int) -> bool:
        return self._to_trash("landing", lid)

    # ------------------------------------------------------------------ trash
    def _to_trash(self, kind: str, rid: int, now: Optional[float] = None) -> bool:
        """Move an entry to the trash (restorable for TRASH_DAYS)."""
        table = SUMMARY_TABLES[kind]
        with self._lock:
            row = self._db.execute(f"SELECT * FROM {table} WHERE id=?", (rid,)).fetchone()
            if row is None:
                return False
            self._db.execute("INSERT OR REPLACE INTO trash (kind, id, deleted_at, row) VALUES (?,?,?,?)",
                             (kind, rid, time.time() if now is None else now, json.dumps(dict(row))))
            self._db.execute(f"DELETE FROM {table} WHERE id=?", (rid,))
            self._drop_summary(kind, rid)
            self._db.commit()
            return True

    def list_trash(self, now: Optional[float] = None) -> List[dict]:
        """What's in the trash, newest deletion first, with how many days each has left."""
        now = time.time() if now is None else now
        with self._lock:
            rows = self._db.execute("SELECT kind, id, deleted_at, row FROM trash ORDER BY deleted_at DESC").fetchall()
        out = []
        for r in rows:
            try:
                d = json.loads(r["row"])
            except ValueError:
                continue
            out.append({"kind": r["kind"], "id": r["id"], "deleted_at": r["deleted_at"],
                        "days_left": max(0, int(TRASH_DAYS - (now - r["deleted_at"]) // 86400)),
                        "created_at": d.get("created_at"), "aircraft": d.get("aircraft"),
                        "origin": d.get("origin") if r["kind"] == "flight" else
                        (d.get("airport") if r["kind"] == "departure" else None),
                        "destination": d.get("destination") if r["kind"] == "flight" else
                        (d.get("airport") if r["kind"] == "landing" else None),
                        "flight_no": d.get("flight_no"), "runway": d.get("runway"),
                        "score": d.get("score"), "grade": d.get("grade")})
        return out

    def restore(self, kind: str, rid: int) -> Optional[dict]:
        """Put a deleted entry back, under its old number. Returns its report, or None."""
        table = SUMMARY_TABLES.get(kind)
        if table is None:
            return None
        with self._lock:
            r = self._db.execute("SELECT row FROM trash WHERE kind=? AND id=?", (kind, rid)).fetchone()
            if r is None:
                return None
            row = json.loads(r["row"])
            have = {c[1] for c in self._db.execute(f"PRAGMA table_info({table})").fetchall()}
            row = {k: v for k, v in row.items() if k in have}
            self._db.execute(f"INSERT OR REPLACE INTO {table} ({', '.join(row)}) VALUES ({', '.join('?' * len(row))})",
                             tuple(row.values()))
            self._db.execute("DELETE FROM trash WHERE kind=? AND id=?", (kind, rid))
            rep = json.loads(row.get("report") or "{}")
            self._put_summary(kind, rid, rep)
            self._db.commit()
        rep["id"] = rid
        return rep

    def purge_trash(self, kind: Optional[str] = None, rid: Optional[int] = None, now: Optional[float] = None) -> int:
        """Delete for good: one entry (kind and rid), everything (kind "all"), or what's older than TRASH_DAYS."""
        with self._lock:
            if kind == "all":
                cur = self._db.execute("DELETE FROM trash")
            elif kind is not None and rid is not None:
                cur = self._db.execute("DELETE FROM trash WHERE kind=? AND id=?", (kind, rid))
            else:
                cutoff = (time.time() if now is None else now) - TRASH_DAYS * 86400
                cur = self._db.execute("DELETE FROM trash WHERE deleted_at < ?", (cutoff,))
            self._db.commit()
            return max(cur.rowcount, 0)

    def trashed(self, kind: str, rid: int) -> Optional[dict]:
        """A deleted entry's report (to unshare it from friends, say)."""
        with self._lock:
            r = self._db.execute("SELECT row FROM trash WHERE kind=? AND id=?", (kind, rid)).fetchone()
        try:
            return json.loads(json.loads(r["row"]).get("report") or "{}") if r else None
        except ValueError:
            return None

    # ------------------------------------------------------------------- tags
    def set_tags(self, fid: int, tags) -> Optional[List[str]]:
        """Set a flight's tags. Returns them as saved, or None if there's no such flight."""
        tags = clean_tags(tags)
        with self._lock:
            row = self._db.execute("SELECT report FROM flights WHERE id=?", (fid,)).fetchone()
            if row is None:
                return None
            rep = json.loads(row["report"])
            if tags:
                rep["tags"] = tags
            else:
                rep.pop("tags", None)
            self._db.execute("UPDATE flights SET report=? WHERE id=?", (json.dumps(rep), fid))
            self._put_summary("flight", fid, rep)
            self._db.commit()
        return tags

    def all_tags(self) -> List[dict]:
        """Every tag in use with how many flights carry it, most used first."""
        with self._lock:
            rows = self._db.execute(
                "SELECT j.value AS tag, COUNT(*) AS n FROM summaries s, json_each(s.summary, '$.tags') j"
                " WHERE s.kind = 'flight' GROUP BY LOWER(j.value) ORDER BY n DESC, tag COLLATE NOCASE").fetchall()
        return [dict(r) for r in rows]

    # ------------------------------------------------------------- departures
    def query_one(self, sql: str, args=()) -> Optional[sqlite3.Row]:
        with self._lock:
            return self._db.execute(sql, args).fetchone()

    def query_all(self, sql: str, args=()) -> List:
        with self._lock:
            return self._db.execute(sql, args).fetchall()

    # ---------------------------------------------------------------- flights
    def add_flight(self, rep: dict) -> int:
        with self._lock:
            cur = self._db.execute(
                "INSERT INTO flights (created_at, origin, destination, flight_no, aircraft, block_min, air_min,"
                " distance_nm, fuel_lb, score, grade, report) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (rep["created_at"], rep.get("origin"), rep.get("destination"),
                 (rep.get("flight") or {}).get("flight"), rep.get("aircraft"), rep["times"]["block_min"],
                 rep["times"]["air_min"], rep["distance"]["flown_nm"], rep["fuel"]["block_lb"],
                 rep["score"]["total"], rep["score"]["grade"], json.dumps(rep)))
            lid = cur.lastrowid
            assert lid is not None
            self._put_summary("flight", lid, rep)
            self._db.commit()
            rep["id"] = lid
            return lid

    def update_flight(self, fid: int, rep: dict) -> bool:
        """Save an edited flight report (its times or fuel), keeping the list columns in step."""
        rep = {k: v for k, v in rep.items() if k != "id"}
        with self._lock:
            cur = self._db.execute(
                "UPDATE flights SET origin=?, block_min=?, air_min=?, fuel_lb=?, report=? WHERE id=?",
                (rep.get("origin"), (rep.get("times") or {}).get("block_min"), (rep.get("times") or {}).get("air_min"),
                 (rep.get("fuel") or {}).get("block_lb"), json.dumps(rep), fid))
            if cur.rowcount:
                self._put_summary("flight", fid, rep)
            self._db.commit()
            return cur.rowcount > 0

    def get_flight(self, fid: int) -> Optional[dict]:
        with self._lock:
            row = self._db.execute("SELECT id, report FROM flights WHERE id=?", (fid,)).fetchone()
        if not row:
            return None
        r = json.loads(row["report"])
        r["id"] = row["id"]
        return r

    def list_flights(self, limit: int = 500) -> List[dict]:
        with self._lock:
            rows = self._db.execute(
                "SELECT id, created_at, origin, destination, flight_no, aircraft, block_min, air_min, distance_nm,"
                " fuel_lb, score, grade FROM flights ORDER BY created_at DESC, id DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]

    def logbook_entries(self, limit: int = 500) -> List[dict]:
        """One list for the logbook: every flight (its departure and landing are inside it), plus any landing or
        departure that never became part of a flight, so nothing goes missing. Newest first."""
        with self._lock:
            flights = [dict(r) for r in self._db.execute(
                "SELECT 'flight' AS kind, f.id, created_at, origin, destination, flight_no, aircraft, block_min, air_min,"
                " distance_nm, fuel_lb, score, grade, json_extract(s.summary, '$.departure_id') AS departure_id,"
                " json_extract(s.summary, '$.landing_id') AS landing_id, json_extract(s.summary, '$.air_start') AS air_start,"
                " json_extract(s.summary, '$.tags') AS tags, json_extract(s.summary, '$.flight.registration') AS registration,"
                " json_extract(s.summary, '$.flight.arrival_delay_min') AS arrival_delay_min,"
                " json_extract(s.summary, '$.imported') AS imported"
                " FROM flights f LEFT JOIN summaries s ON s.kind = 'flight' AND s.id = f.id"
                " ORDER BY f.created_at DESC, f.id DESC LIMIT ?", (limit,)).fetchall()]
            for f in flights:
                try:
                    f["tags"] = json.loads(f["tags"]) if f["tags"] else []
                except ValueError:
                    f["tags"] = []
            used = self._db.execute(
                "SELECT json_extract(summary, '$.landing_id'), json_extract(summary, '$.departure_id')"
                " FROM summaries WHERE kind = 'flight'").fetchall()
            used_l = {r[0] for r in used if r[0] is not None}
            used_d = {r[1] for r in used if r[1] is not None}
            lands = [dict(r) for r in self._db.execute(
                "SELECT 'landing' AS kind, l.id, created_at, aircraft, airport AS destination, runway, score, grade,"
                " json_extract(s.summary, '$.flight.origin') AS origin, json_extract(s.summary, '$.flight.flight') AS flight_no,"
                " vs_fpm FROM landings l LEFT JOIN summaries s ON s.kind = 'landing' AND s.id = l.id"
                " WHERE COALESCE(l.kind, '') != 'touch_and_go' ORDER BY l.id DESC LIMIT ?", (limit,))
                if r["id"] not in used_l]
            deps = [dict(r) for r in self._db.execute(
                "SELECT 'departure' AS kind, d.id, created_at, aircraft, airport AS origin, runway, score, grade,"
                " json_extract(s.summary, '$.flight.destination') AS destination,"
                " json_extract(s.summary, '$.flight.flight') AS flight_no"
                " FROM departures d LEFT JOIN summaries s ON s.kind = 'departure' AND s.id = d.id"
                " ORDER BY d.id DESC LIMIT ?", (limit,))
                if r["id"] not in used_d]
        return sorted(flights + lands + deps, key=lambda e: e["created_at"] or "", reverse=True)[:limit]

    def route_history(self, origin: str, destination: str) -> dict:
        """How often you've flown origin to destination: {count, back (the other way), last, last_id, best_score,
        best_grade, avg_block_min}."""
        o, d = (origin or "").strip().upper(), (destination or "").strip().upper()
        if not o or not d:
            return {"count": 0, "back": 0}
        with self._lock:
            r = self._db.execute(
                "SELECT COUNT(*) AS n, MAX(created_at) AS last, AVG(block_min) AS blk, MAX(score) AS best"
                " FROM flights WHERE UPPER(origin) = ? AND UPPER(destination) = ?", (o, d)).fetchone()
            back = self._db.execute("SELECT COUNT(*) FROM flights WHERE UPPER(origin) = ? AND UPPER(destination) = ?",
                                    (d, o)).fetchone()[0]
            last = self._db.execute(
                "SELECT id FROM flights WHERE UPPER(origin) = ? AND UPPER(destination) = ? ORDER BY created_at DESC, id DESC LIMIT 1",
                (o, d)).fetchone()
            best = self._db.execute(
                "SELECT grade FROM flights WHERE UPPER(origin) = ? AND UPPER(destination) = ? AND score IS NOT NULL"
                " ORDER BY score DESC LIMIT 1", (o, d)).fetchone()
        return {"count": r["n"], "back": back, "last": r["last"], "last_id": last[0] if last else None,
                "best_score": r["best"], "best_grade": best[0] if best else None,
                "avg_block_min": round(r["blk"], 1) if r["blk"] is not None else None}

    def flight_routes(self, limit: int = 1000, max_points: int = 150) -> List[dict]:
        """The routes of the latest flights, thinned for drawing many at once: [{id, origin, destination, pts}]."""
        with self._lock:
            rows = self._db.execute("SELECT id, origin, destination, created_at, report FROM flights ORDER BY created_at DESC, id DESC LIMIT ?",
                                    (limit,)).fetchall()
        out = []
        for r in rows:
            key = (r["id"], len(r["report"] or ""))
            hit = self._routes.get(key)
            if hit is None:
                try:
                    track = json.loads(r["report"]).get("track") or []
                except (ValueError, TypeError, AttributeError):
                    track = []
                pts = [p for p in track if p and len(p) > 3 and p[1] is not None and p[2] is not None]
                step = max(1, -(-len(pts) // max_points))
                thin = pts[::step] + ([pts[-1]] if pts and (len(pts) - 1) % step else [])
                hit = self._routes[key] = [[round(p[1], 4), round(p[2], 4), round(p[3] or 0)] for p in thin]
            if len(hit) > 1:
                out.append({"id": r["id"], "origin": r["origin"], "destination": r["destination"],
                            "created_at": r["created_at"], "pts": hit})
        return out

    def delete_flight(self, fid: int) -> bool:
        return self._to_trash("flight", fid)

    def flight_stats(self) -> dict:
        with self._lock:
            r = self._db.execute(
                "SELECT COUNT(*) n, SUM(block_min) block_min, SUM(air_min) air_min, SUM(distance_nm) distance_nm,"
                " AVG(score) avg_score, MAX(score) best_score, COUNT(DISTINCT destination) airports FROM flights").fetchone()
        out = {k: (round(r[k], 1) if isinstance(r[k], float) else r[k]) for k in r.keys()}
        out["top_aircraft"] = self.most_flown(3)
        out["punctuality"] = self.punctuality()
        return out

    def punctuality(self, late_after_min: int = 15) -> dict:
        """On-time performance of the flights flown to a schedule: how many, how many on time (arrived no more than
        15 minutes late), the average and worst arrival delay, and how many left late."""
        with self._lock:
            rows = self._db.execute(
                "SELECT json_extract(summary, '$.flight.arrival_delay_min') AS arr,"
                " json_extract(summary, '$.flight.off_block_delay_min') AS dep FROM summaries"
                " WHERE kind = 'flight' AND json_extract(summary, '$.flight.arrival_delay_min') IS NOT NULL").fetchall()
        arr = [r["arr"] for r in rows if isinstance(r["arr"], (int, float))]
        dep = [r["dep"] for r in rows if isinstance(r["dep"], (int, float))]
        if not arr:
            return {"n": 0}
        on = sum(1 for d in arr if d <= late_after_min)
        return {"n": len(arr), "on_time": on, "pct": round(100 * on / len(arr)), "avg_delay_min": round(sum(arr) / len(arr)),
                "early": sum(1 for d in arr if d < 0), "worst_delay_min": max(arr),
                "left_late": sum(1 for d in dep if d > 5), "departures": len(dep)}

    def most_flown(self, limit: int = 10) -> List[dict]:
        """Your aircraft by number of flights (then block time): flights, block and air minutes, distance, score, last flown."""
        with self._lock:
            rows = self._db.execute(
                "SELECT aircraft AS name, COUNT(*) flights, ROUND(SUM(COALESCE(block_min, 0))) block_min,"
                " ROUND(SUM(COALESCE(air_min, 0))) air_min, ROUND(SUM(COALESCE(distance_nm, 0))) distance_nm,"
                " ROUND(AVG(score)) avg_score, MAX(created_at) last_flown FROM flights"
                " WHERE aircraft IS NOT NULL AND TRIM(aircraft) != '' GROUP BY aircraft"
                " ORDER BY flights DESC, block_min DESC, name LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]

    def export_flights_csv(self) -> str:
        fields = ["id", "created_at", "flight_no", "aircraft", "origin", "destination", "block_min", "air_min",
                  "distance_nm", "fuel_lb", "score", "grade"]
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(fields)
        with self._lock:
            rows = self._db.execute(f"SELECT {', '.join(fields)} FROM flights ORDER BY id").fetchall()
        for row in rows:
            w.writerow([row[f] for f in fields])
        return buf.getvalue()

    # ----------------------------------------------------------- achievements
    def list_achievements(self) -> List[dict]:
        with self._lock:
            rows = self._db.execute("SELECT id, unlocked_at, ev_type, ev_id FROM achievements").fetchall()
        return [dict(r) for r in rows]

    def add_achievement(self, row: dict) -> None:
        with self._lock:
            self._db.execute("INSERT OR IGNORE INTO achievements (id, unlocked_at, ev_type, ev_id) VALUES (?,?,?,?)",
                             (row["id"], row["unlocked_at"], row["ev_type"], row["ev_id"]))
            self._db.commit()

    def history_for_achievements(self):
        """All landings and departures, oldest first, without the bulky chart data."""
        with self._lock:
            rows = self._db.execute(
                "SELECT 'landing' AS kind, l.id AS id, created_at, s.summary AS report FROM landings l"
                " JOIN summaries s ON s.kind = 'landing' AND s.id = l.id WHERE l.kind != 'preliminary' UNION ALL "
                "SELECT 'departure', d.id, created_at, s.summary FROM departures d"
                " JOIN summaries s ON s.kind = 'departure' AND s.id = d.id "
                "ORDER BY created_at, kind DESC, id").fetchall()
        for r in rows:
            rep = json.loads(r["report"])
            rep["id"] = r["id"]
            yield r["kind"], rep

    def _init_departures(self) -> None:
        self._db.execute("""CREATE TABLE IF NOT EXISTS departures (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT, aircraft TEXT, airport TEXT, runway TEXT,
            vr_kt REAL, rotation_rate REAL, score INTEGER, grade TEXT, report TEXT)""")
        self._db.commit()

    def add_departure(self, rep: dict) -> int:
        rwy = rep.get("runway") or {}
        with self._lock:
            cur = self._db.execute(
                "INSERT INTO departures (created_at, aircraft, airport, runway, vr_kt, rotation_rate, score, grade,"
                " report) VALUES (?,?,?,?,?,?,?,?,?)",
                (rep["created_at"], rep.get("aircraft", ""), rwy.get("airport"), rwy.get("ident"),
                 rep["rotation"]["vr_kt"], rep["rotation"]["rotation_rate_dps"], rep["score"]["total"],
                 rep["score"]["grade"], json.dumps(rep)))
            lid = cur.lastrowid
            assert lid is not None
            self._put_summary("departure", lid, rep)
            self._db.commit()
            rep["id"] = lid
            return lid

    def update_departure(self, did: int, report: dict) -> bool:
        """Replace a departure's report (the aircraft was changed after take-off)."""
        with self._lock:
            cur = self._db.execute("UPDATE departures SET report=? WHERE id=?", (json.dumps(report), did))
            if cur.rowcount:
                self._put_summary("departure", did, report)
            self._db.commit()
            return cur.rowcount > 0

    def get_departure(self, did: int) -> Optional[dict]:
        with self._lock:
            row = self._db.execute("SELECT id, report FROM departures WHERE id=?", (did,)).fetchone()
        if not row:
            return None
        r = json.loads(row["report"])
        r["id"] = row["id"]
        return r

    def list_departures(self, limit: int = 500) -> List[dict]:
        with self._lock:
            rows = self._db.execute(
                "SELECT d.id, created_at, aircraft, airport, runway, vr_kt, rotation_rate, score, grade, "
                "json_extract(s.summary, '$.flight.flight') AS flight, "
                "json_extract(s.summary, '$.runway.max_centerline_dev_ft') AS centerline_ft "
                "FROM departures d LEFT JOIN summaries s ON s.kind = 'departure' AND s.id = d.id "
                "ORDER BY d.id DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]

    def delete_departure(self, did: int) -> bool:
        return self._to_trash("departure", did)

    def departure_stats(self) -> dict:
        with self._lock:
            r = self._db.execute(
                "SELECT COUNT(*) n, AVG(score) avg_score, MAX(score) best_score, AVG(rotation_rate) avg_rotation,"
                " AVG(json_extract(s.summary, '$.runway.max_centerline_dev_ft')) avg_centerline,"
                " AVG(json_extract(s.summary, '$.climb.gear_up_s')) avg_gear_up"
                " FROM departures d LEFT JOIN summaries s ON s.kind = 'departure' AND s.id = d.id").fetchone()
        return {k: (round(r[k], 1) if isinstance(r[k], float) else r[k]) for k in r.keys()}

    def export_departures_csv(self) -> str:
        fields = [
            ("id", lambda r: r["id"]), ("date", lambda r: r["created_at"]), ("aircraft", lambda r: r["aircraft"]),
            ("airport", lambda r: (r.get("runway") or {}).get("airport", "")),
            ("runway", lambda r: (r.get("runway") or {}).get("ident", "")),
            ("flight", lambda r: (r.get("flight") or {}).get("flight", "")),
            ("vr_kt", lambda r: r["rotation"]["vr_kt"]), ("liftoff_kt", lambda r: r["liftoff"]["ias_kt"]),
            ("rotation_dps", lambda r: r["rotation"]["rotation_rate_dps"]),
            ("pitch_at_liftoff", lambda r: r["rotation"]["pitch_at_liftoff_deg"]),
            ("ground_roll_ft", lambda r: r["roll"]["distance_ft"]),
            ("remaining_at_liftoff_ft", lambda r: (r.get("runway") or {}).get("remaining_at_liftoff_ft", "")),
            ("max_centerline_ft", lambda r: (r.get("runway") or {}).get("max_centerline_dev_ft", "")),
            ("headwind_kt", lambda r: r["liftoff"]["headwind_kt"]), ("crosswind_kt", lambda r: r["liftoff"]["crosswind_kt"]),
            ("time_to_1000ft_s", lambda r: r["climb"]["time_to_1000ft_s"]), ("gear_up_s", lambda r: r["climb"]["gear_up_s"]),
            ("score", lambda r: r["score"]["total"]), ("grade", lambda r: r["score"]["grade"]),
        ]
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow([f for f, _ in fields])
        with self._lock:
            rows = self._db.execute("SELECT id, report FROM departures ORDER BY id").fetchall()
        for row in rows:
            r = json.loads(row["report"])
            r["id"] = row["id"]
            w.writerow([fn(r) for _, fn in fields])
        return buf.getvalue()

    def stats(self) -> dict:
        with self._lock:
            r = self._db.execute(
                "SELECT COUNT(*) n, AVG(ABS(vs_fpm)) avg_vs, MIN(ABS(vs_fpm)) best_vs, AVG(score) avg_score,"
                " MAX(score) best_score FROM landings WHERE kind != 'preliminary'").fetchone()
        return {k: (round(r[k], 1) if isinstance(r[k], float) else r[k]) for k in r.keys()}

    def export_csv(self) -> str:
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow([f for f, _ in CSV_FIELDS])
        with self._lock:
            rows = self._db.execute("SELECT id, report FROM landings ORDER BY id").fetchall()
        for row in rows:
            r = json.loads(row["report"])
            r["id"] = row["id"]
            w.writerow([fn(r) for _, fn in CSV_FIELDS])
        return buf.getvalue()
