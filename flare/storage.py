"""SQLite landing logbook."""
from __future__ import annotations

import csv
import io
import json
import sqlite3
import threading
from pathlib import Path
from typing import Optional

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


class Logbook:
    def __init__(self, path: Path | str):
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._db = sqlite3.connect(self.path, check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._db.execute("""CREATE TABLE IF NOT EXISTS landings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT, aircraft TEXT, airport TEXT, runway TEXT, kind TEXT,
            vs_fpm REAL, g_peak REAL, score INTEGER, grade TEXT, report TEXT)""")
        self._db.commit()

    def add(self, report: dict) -> int:
        rwy = report.get("runway") or {}
        with self._lock:
            cur = self._db.execute(
                "INSERT INTO landings (created_at, aircraft, airport, runway, kind, vs_fpm, g_peak,"
                " score, grade, report) VALUES (?,?,?,?,?,?,?,?,?,?)",
                (report["created_at"], report.get("aircraft", ""), rwy.get("airport"), rwy.get("ident"),
                 report["kind"], report["touchdown"]["vs_fpm"], report["touchdown"]["g_peak"],
                 report["score"]["total"], report["score"]["grade"], json.dumps(report)))
            self._db.commit()
            report["id"] = cur.lastrowid
            return cur.lastrowid

    def get(self, lid: int) -> Optional[dict]:
        with self._lock:
            row = self._db.execute("SELECT id, report FROM landings WHERE id=?", (lid,)).fetchone()
        if not row:
            return None
        r = json.loads(row["report"])
        r["id"] = row["id"]
        return r

    def list(self, limit: int = 500) -> list[dict]:
        with self._lock:
            rows = self._db.execute(
                "SELECT id, created_at, aircraft, airport, runway, kind, vs_fpm, g_peak, score, grade, "
                "json_extract(report, '$.flight.flight') AS flight, "
                "json_extract(report, '$.flight.id') AS flight_id "
                "FROM landings ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]

    def delete(self, lid: int) -> bool:
        with self._lock:
            cur = self._db.execute("DELETE FROM landings WHERE id=?", (lid,))
            self._db.commit()
            return cur.rowcount > 0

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
