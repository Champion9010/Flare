"""Weather at touchdown, personal bests, weekly trends and logbook backup/restore."""
from __future__ import annotations

import datetime as dt
import io
import json
import logging
import shutil
import sqlite3
import zipfile
from pathlib import Path
from typing import Optional, Sequence

from .models import Sample

log = logging.getLogger(__name__)


# ------------------------------------------------------------------------- weather
def weather_at(samples: Sequence[Sample], idx: int) -> Optional[dict]:
    """Wind (with gusts measured over the last 60 s), visibility, temperature, QNH and
    precipitation at touchdown, plus a METAR-style summary line."""
    td = samples[idx]
    window = [s for s in samples[max(0, idx - 3000):idx + 1] if s.t >= td.t - 60]
    winds = [s.wind_kt for s in window] or [td.wind_kt]
    mean = sum(winds) / len(winds)
    # 95th percentile, so one turbulence spike isn't reported as a gust
    gust = sorted(winds)[min(len(winds) - 1, int(len(winds) * 0.95))]
    gusting = gust - mean >= 5 and gust >= 10
    wdir = int(round(td.wind_dir_deg / 10.0) * 10) % 360 or 360
    wind = f"{wdir:03d}{round(mean):02d}{'G%02d' % round(gust) if gusting else ''}KT" if mean >= 2 else "00000KT"
    vis = td.visibility_m
    if vis is None:
        vis_txt = None
    elif vis >= 9999:
        vis_txt = "9999"
    else:
        vis_txt = f"{int(vis // 100 * 100):04d}"
    precip = {4: "RA", 8: "SN"}.get(td.precip or 0, "")
    temp = f"{'M' if td.temp_c is not None and td.temp_c < 0 else ''}{abs(round(td.temp_c)):02d}" \
        if td.temp_c is not None else None
    qnh = f"Q{round(td.qnh_hpa):04d}" if td.qnh_hpa else None
    parts = [wind, vis_txt, precip or None, temp, qnh]
    return {
        "wind_dir_deg": wdir, "wind_kt": round(mean), "gust_kt": round(gust) if gusting else None,
        "gust_spread_kt": round(gust - mean, 1), "visibility_m": round(vis) if vis is not None else None,
        "temp_c": round(td.temp_c, 1) if td.temp_c is not None else None,
        "qnh_hpa": round(td.qnh_hpa) if td.qnh_hpa else None, "precip": precip or None,
        "in_cloud": bool(td.in_cloud) if td.in_cloud is not None else None,
        "metar": " ".join(p for p in parts if p),
    }


# -------------------------------------------------------------------- personal bests
def personal_bests(logbook, kind: str, rep: dict) -> list[dict]:
    """Compare a just-saved report with the logbook. Returns the bests it set."""
    out: list[dict] = []
    if kind == "landing":
        if rep.get("kind") == "touch_and_go":
            return out
        vs = abs(rep["touchdown"]["vs_fpm"])
        score = rep["score"]["total"]
        rw = rep.get("runway") or {}
        ac = rep.get("aircraft") or ""
        q = "SELECT MIN(ABS(vs_fpm)) v, MAX(score) s, COUNT(*) n FROM landings WHERE id != ? AND kind != 'preliminary'"
        checks = [("softest landing", q, (rep["id"],)),
                  (f"softest landing in the {ac}", q + " AND aircraft = ?", (rep["id"], ac)) if ac else None,
                  (f"softest landing at {rw.get('airport')}", q + " AND airport = ?", (rep["id"], rw.get("airport")))
                  if rw.get("airport") else None]
        for chk in filter(None, checks):
            label, sql, args = chk
            row = logbook.query_one(sql, args)
            if row and row["n"] and row["v"] is not None and vs < row["v"]:
                out.append({"what": label, "value": f"{-vs:.0f} fpm", "previous": f"{-row['v']:.0f} fpm"})
        row = logbook.query_one(q, (rep["id"],))
        if row and row["n"] and row["s"] is not None and score > row["s"]:
            out.append({"what": "best landing score", "value": str(score), "previous": str(row["s"])})
    elif kind == "departure":
        row = logbook.query_one("SELECT MAX(score) s, COUNT(*) n FROM departures WHERE id != ?", (rep["id"],))
        if row and row["n"] and row["s"] is not None and rep["score"]["total"] > row["s"]:
            out.append({"what": "best departure score", "value": str(rep["score"]["total"]), "previous": str(row["s"])})
    return out


def bests_summary(logbook) -> dict:
    """All-time bests, plus the softest landing per aircraft and per airport."""
    def rows(sql, args=()):
        return [dict(r) for r in logbook.query_all(sql, args)]
    overall = {
        "softest": logbook.query_one("SELECT id, vs_fpm, aircraft, airport, runway, created_at FROM landings "
                                     "WHERE kind != 'preliminary' ORDER BY ABS(vs_fpm) LIMIT 1"),
        "best_landing": logbook.query_one("SELECT id, score, grade, aircraft, airport, runway, created_at FROM landings "
                                          "WHERE kind != 'preliminary' ORDER BY score DESC, ABS(vs_fpm) LIMIT 1"),
        "best_departure": logbook.query_one("SELECT id, score, grade, aircraft, airport, runway, created_at FROM departures "
                                            "ORDER BY score DESC LIMIT 1"),
        "longest_flight": logbook.query_one("SELECT id, distance_nm, origin, destination, created_at FROM flights "
                                            "ORDER BY distance_nm DESC LIMIT 1"),
    }
    per = "SELECT {k} AS name, COUNT(*) n, MIN(ABS(vs_fpm)) softest, ROUND(AVG(ABS(vs_fpm))) avg_vs, " \
          "ROUND(AVG(score)) avg_score FROM landings WHERE kind != 'preliminary' AND {k} IS NOT NULL AND {k} != '' " \
          "GROUP BY {k} ORDER BY n DESC, softest LIMIT 30"
    return {"overall": {k: (dict(v) if v else None) for k, v in overall.items()},
            "aircraft": rows(per.format(k="aircraft")), "airports": rows(per.format(k="airport")),
            "most_flown": logbook.most_flown(10)}


# --------------------------------------------------------------------------- trends
def weekly_trends(logbook, weeks: int = 16) -> list[dict]:
    """Per ISO week: landings, average landing rate and score; departures and their average score."""
    since = (dt.date.today() - dt.timedelta(weeks=weeks)).isoformat()
    out: dict[str, dict] = {}

    def key(created: str) -> str:
        d = dt.date.fromisoformat(created[:10])
        y, w, _ = d.isocalendar()
        return f"{y}-W{w:02d}"
    for r in logbook.query_all("SELECT created_at, vs_fpm, score FROM landings WHERE kind != 'preliminary' "
                               "AND created_at >= ?", (since,)):
        e = out.setdefault(key(r["created_at"]), {"landings": 0, "vs": 0.0, "score": 0.0, "departures": 0, "dscore": 0.0})
        e["landings"] += 1
        e["vs"] += abs(r["vs_fpm"])
        e["score"] += r["score"]
    for r in logbook.query_all("SELECT created_at, score FROM departures WHERE created_at >= ?", (since,)):
        e = out.setdefault(key(r["created_at"]), {"landings": 0, "vs": 0.0, "score": 0.0, "departures": 0, "dscore": 0.0})
        e["departures"] += 1
        e["dscore"] += r["score"]
    res = []
    for wk in sorted(out):
        e = out[wk]
        res.append({"week": wk, "landings": e["landings"], "departures": e["departures"],
                    "avg_vs": round(e["vs"] / e["landings"]) if e["landings"] else None,
                    "avg_score": round(e["score"] / e["landings"]) if e["landings"] else None,
                    "avg_departure_score": round(e["dscore"] / e["departures"]) if e["departures"] else None})
    return res


# -------------------------------------------------------------------- backup/restore
BACKUP_FILES = ("settings.json", "simbrief.json")


def make_backup(home: Path, db_path: Path) -> bytes:
    """Zip of a consistent copy of the logbook database plus settings."""
    buf = io.BytesIO()
    tmp = Path(home) / "backup-tmp.db"
    src = sqlite3.connect(str(db_path))
    dst = sqlite3.connect(str(tmp))
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(tmp, "logbook.db")
        for name in BACKUP_FILES:
            p = Path(home) / name
            if p.is_file():
                z.write(p, name)
        z.writestr("flare-backup.json", json.dumps({"format": 1, "created": dt.datetime.now().isoformat(timespec="seconds")}))
    tmp.unlink(missing_ok=True)
    return buf.getvalue()


def validate_backup(data: bytes) -> dict:
    """Checks a backup zip; returns counts. Raises ValueError if it isn't a usable Flare backup."""
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        raise ValueError("That file isn't a Flare backup (not a zip)") from None
    names = set(z.namelist())
    if "logbook.db" not in names or "flare-backup.json" not in names:
        raise ValueError("That zip isn't a Flare backup")
    if any(n not in {"logbook.db", "flare-backup.json", *BACKUP_FILES} for n in names):
        raise ValueError("The backup contains unexpected files")
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "check.db"
        p.write_bytes(z.read("logbook.db"))
        try:
            con = sqlite3.connect(str(p))
            counts = {t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                      for t in ("landings", "departures", "flights")
                      if con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (t,)).fetchone()}
            con.close()
        except sqlite3.DatabaseError:
            raise ValueError("The logbook in that backup is damaged") from None
    if "landings" not in counts:
        raise ValueError("The backup's logbook has no landings table")
    return counts


def stage_restore(home: Path, data: bytes) -> dict:
    counts = validate_backup(data)
    (Path(home) / "restore-pending.zip").write_bytes(data)
    return counts


def apply_pending_restore(home: Path, db_path: Path) -> bool:
    """At start-up, before the logbook is opened: swap in a staged backup (keeping the old logbook)."""
    pending = Path(home) / "restore-pending.zip"
    if not pending.is_file():
        return False
    try:
        data = pending.read_bytes()
        validate_backup(data)
        z = zipfile.ZipFile(io.BytesIO(data))
        if Path(db_path).is_file():
            stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
            shutil.copy2(db_path, Path(db_path).with_name(f"logbook-before-restore-{stamp}.db"))
        Path(db_path).write_bytes(z.read("logbook.db"))
        for name in BACKUP_FILES:
            if name in z.namelist():
                (Path(home) / name).write_bytes(z.read(name))
        log.info("Restored logbook from backup")
        return True
    except Exception:
        log.exception("Restore failed; keeping the current logbook")
        return False
    finally:
        pending.unlink(missing_ok=True)
