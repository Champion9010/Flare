"""The hangar: the pilot's own aircraft, each with its registration, where it is now and its hours.

Aircraft live in the logbook database (so backups carry them). When a flight is logged it is
credited to the aircraft it was planned with (or the one with the plan's registration, added
to the hangar if it isn't there yet): the aircraft moves to the arrival airport and gains the
block time.
"""
from __future__ import annotations

import json
import logging
import queue
import re
import threading
import time
import urllib.request
from typing import Callable, Optional, Sequence

log = logging.getLogger(__name__)

FIELDS = ("registration", "type", "name", "airline", "home_base", "location", "image", "notes")
KEEP_FLIGHTS = 200
PHOTO_API = "https://api.planespotters.net/pub/photos/reg/"
PHOTO_RETRY_S = 86400              # no photo found: look again a day later
PHOTO_RECHECK_S = 6 * 3600         # while Flare runs, look again for aircraft still without a photo
PHOTO_COLS = (("photo_auto", "TEXT"), ("photo_credit", "TEXT"), ("photo_link", "TEXT"), ("photo_checked", "REAL DEFAULT 0"),
              ("photo_note", "TEXT"))


def _get_json(url: str, timeout: float = 15) -> dict:
    from . import __version__
    req = urllib.request.Request(url, headers={"User-Agent": f"Flare/{__version__} (flight simulator logbook)"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def _planespotters_image(ph: dict) -> bool:
    """Every picture in this entry is an https image on Planespotters' own servers (plnspttrs.net / planespotters.net)."""
    raw = [(v.get("src") if isinstance(v, dict) else v) for k, v in ph.items() if k.startswith("thumbnail")]
    srcs: list[str] = [str(x) for x in raw if x]
    return bool(srcs) and all(re.match(r"https://([a-z0-9-]+\.)*(plnspttrs|planespotters)\.net/", x) for x in srcs)


def fetch_photo(registration: str, get: Callable[[str], dict] = _get_json) -> Optional[dict]:
    """A photo of this airframe from Planespotters.net's public API, with the photographer's credit, or None."""
    reg = _reg(registration)
    if not reg:
        return None
    d = get(PHOTO_API + reg)
    for ph in (d or {}).get("photos") or []:
        if not isinstance(ph, dict):
            continue
        src = ""
        for k in ("thumbnail_large", "thumbnail"):          # the bigger picture when there is one
            v = ph.get(k)
            src = str((v.get("src") if isinstance(v, dict) else v) or "")
            if src.startswith("https://"):
                break
        link = str(ph.get("link") or "")
        if not re.match(r"https://([a-z0-9-]+\.)*planespotters\.net/", link):
            link = f"https://www.planespotters.net/photos/reg/{reg}"   # the credit must still lead to Planespotters
        if src.startswith("https://"):
            return {"photo_auto": src[:1000], "photo_credit": str(ph.get("photographer") or "")[:80], "photo_link": link[:1000]}
    return None
    d = get(PHOTO_API + reg)
    for ph in (d or {}).get("photos") or []:
        src = ((ph.get("thumbnail_large") or {}).get("src") or (ph.get("thumbnail") or {}).get("src") or "")
        link = str(ph.get("link") or "")
        if src.startswith("https://") and link.startswith("https://www.planespotters.net/"):
            return {"photo_auto": src[:1000], "photo_credit": str(ph.get("photographer") or "")[:80], "photo_link": link[:1000]}
    return None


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
            have = {r[1] for r in logbook._db.execute("PRAGMA table_info(hangar)").fetchall()}
            for col, typ in PHOTO_COLS:
                if col not in have:
                    logbook._db.execute(f"ALTER TABLE hangar ADD COLUMN {col} {typ}")
            logbook._db.execute("CREATE TABLE IF NOT EXISTS hangar_seeded (at TEXT)")
            logbook._db.commit()
        if fresh:
            self._seed()
        else:
            self._repair_hours()

    def _flight_minutes(self, fid: int) -> float:
        """A logged flight's time: block time, else air time, else the span of its track."""
        r = self.lb.query_one("SELECT block_min, air_min, report FROM flights WHERE id = ?", (fid,))
        if not r:
            return 0.0
        m = r["block_min"] or r["air_min"]
        if not m or m < 0:
            try:
                from .flights import _track_min
                m = _track_min(json.loads(r["report"] or "{}").get("track"))
            except Exception:
                m = None
        return float(m) if m and m > 0 else 0.0

    def _repair_hours(self) -> None:
        """Aircraft whose flights were credited with no time (an air start or a sim clock reset): count it again."""
        with self.lb._lock:
            rows = self.lb._db.execute("SELECT id, flight_ids FROM hangar WHERE flights > 0 AND COALESCE(minutes, 0) <= 0").fetchall()
        for r in rows:
            try:
                mins = sum(self._flight_minutes(int(i)) for i in json.loads(r["flight_ids"] or "[]"))
            except Exception:
                log.exception("Couldn't recount hangar hours")
                continue
            if mins > 0:
                with self.lb._lock:
                    self.lb._db.execute("UPDATE hangar SET minutes=? WHERE id=?", (mins, r["id"]))
                    self.lb._db.commit()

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
    # ------------------------------------------------------------------ photos
    def start_photos(self, get: Callable[[str], dict] = _get_json) -> None:
        """Look up photos in the background for aircraft without one of your own (Planespotters.net)."""
        self._photo_q: queue.Queue = queue.Queue()
        self._photo_get = get
        threading.Thread(target=self._photo_worker, daemon=True, name="flare-hangar-photos").start()
        for a in self.list():
            self.want_photo(a["id"])

        def recheck():
            while True:
                time.sleep(PHOTO_RECHECK_S)
                for a in self.list():
                    if not a["photo"]:
                        self.want_photo(a["id"])
        threading.Thread(target=recheck, daemon=True, name="flare-hangar-photo-recheck").start()

    def want_photo(self, aid: int) -> None:
        q = getattr(self, "_photo_q", None)
        if q is not None:
            q.put(aid)

    def fill_photo(self, aid: int, get: Optional[Callable[[str], dict]] = None, now: Optional[float] = None,
                   force: bool = False) -> Optional[dict]:
        """Fetch an automatic photo if the aircraft has no photo of its own and hasn't been looked up lately
        (force: look now, for "Look again"). The outcome is kept in photo_note so the app can show it."""
        a = self.get(aid)
        now = time.time() if now is None else now
        checked = a.get("photo_checked") if a else 0
        if not a or a.get("image") or (a.get("photo_auto") and not force) or \
                (not force and checked and now - checked < PHOTO_RETRY_S):
            return a
        try:
            ph = fetch_photo(a["registration"], get or getattr(self, "_photo_get", None) or _get_json) or {}
        except Exception as e:                       # offline or the service is down: tried again later
            log.warning("Couldn't look up a photo of %s on Planespotters.net: %s", a["registration"], e)
            self._note(aid, f"Couldn't reach Planespotters.net ({e})")
            return self.get(aid)
        vals = {"photo_auto": ph.get("photo_auto", ""), "photo_credit": ph.get("photo_credit", ""),
                "photo_link": ph.get("photo_link", ""), "photo_checked": now,
                "photo_note": "found" if ph else f"Planespotters.net has no photo of {a['registration']}"}
        with self.lb._lock:
            self.lb._db.execute(f"UPDATE hangar SET {', '.join(k + '=?' for k in vals)} WHERE id=?", (*vals.values(), aid))
            self.lb._db.commit()
        if ph:
            log.info("Photo of %s from Planespotters.net (%s)", a["registration"], ph.get("photo_credit") or "unknown photographer")
        else:
            log.info("Planespotters.net has no photo of %s", a["registration"])
        return self.get(aid)

    def photo_from_reply(self, aid: int, reply: dict) -> Optional[dict]:
        """A Planespotters.net reply fetched by Flare's window (Planespotters turns Flare's own requests away with
        403). Only photos hosted by Planespotters itself are taken."""
        photos = [p for p in (reply.get("photos") or []) if isinstance(p, dict) and _planespotters_image(p)]
        return self.fill_photo(aid, get=lambda url: {"photos": photos}, force=True)

    def photo_failed(self, aid: int, error: str) -> Optional[dict]:
        a = self.get(aid)
        if a:
            log.warning("Couldn't look up a photo of %s from Flare's window either: %s", a["registration"], error)
            self._note(aid, f"Couldn't reach Planespotters.net ({error[:120]})")
        return self.get(aid)

    def _note(self, aid: int, note: str) -> None:
        with self.lb._lock:
            self.lb._db.execute("UPDATE hangar SET photo_note=? WHERE id=?", (note[:300], aid))
            self.lb._db.commit()

    def _photo_worker(self) -> None:
        while True:
            aid = self._photo_q.get()
            try:
                self.fill_photo(aid)
            except Exception:
                log.exception("Hangar photo lookup failed")
            time.sleep(1.5)                           # gentle on the free API

    @staticmethod
    def _row(r) -> dict:
        d = dict(r)
        d["flight_ids"] = json.loads(d.get("flight_ids") or "[]")
        d["minutes"] = round(d.get("minutes") or 0, 1)
        d["distance_nm"] = round(d.get("distance_nm") or 0, 1)
        # the photo to show: your own wins; otherwise the automatic one, which must carry its credit
        own = d.get("image") or ""
        d["photo"] = own or d.get("photo_auto") or ""
        d["photo_by"] = None if own or not d.get("photo_auto") else {"name": d.get("photo_credit") or "",
                                                                      "link": d.get("photo_link") or ""}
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
                    f" FROM flights WHERE id IN ({','.join('?' * len(ids))}) ORDER BY created_at DESC, id DESC", ids).fetchall()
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
            if vals.get("registration") and vals["registration"] != cur["registration"]:
                # another airframe: its old automatic photo no longer fits
                vals.update({"photo_auto": "", "photo_credit": "", "photo_link": "", "photo_checked": 0, "photo_note": ""})
            if vals:
                with self.lb._lock:
                    self.lb._db.execute(f"UPDATE hangar SET {', '.join(k + '=?' for k in vals)} WHERE id=?",
                                        (*vals.values(), cur["id"]))
                    self.lb._db.commit()
            self.want_photo(cur["id"])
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
        self.want_photo(cur.lastrowid)
        return {"ok": True, "aircraft": self.get(cur.lastrowid)}

    def delete(self, aid: int) -> bool:
        with self.lb._lock:
            cur = self.lb._db.execute("DELETE FROM hangar WHERE id=?", (aid,))
            self.lb._db.commit()
            return cur.rowcount > 0

    def retime(self, fid: int, old_min: float) -> Optional[dict]:
        """A logged flight's times were edited: its aircraft's hours follow."""
        new_min = self._flight_minutes(fid)
        with self.lb._lock:
            rows = self.lb._db.execute("SELECT id, flight_ids FROM hangar").fetchall()
        for r in rows:
            try:
                ids = json.loads(r["flight_ids"] or "[]")
            except ValueError:
                continue
            if fid in ids:
                with self.lb._lock:
                    self.lb._db.execute("UPDATE hangar SET minutes=MAX(0, minutes+?) WHERE id=?", (new_min - old_min, r["id"]))
                    self.lb._db.commit()
                return self.get(r["id"])
        return None

    def move_flights(self, src_id: int, dst_id: int, flight_ids: Optional[Sequence[int]] = None) -> dict:
        """Move flights (all of them when flight_ids is None) from one aircraft to another: their hours, distance and
        count go with them, the flights' reports name the new registration, and each aircraft is parked where its
        newest flight ended."""
        src, dst = self.get(int(src_id)), self.get(int(dst_id))
        if not src or not dst:
            return {"error": "Aircraft not found"}
        if src["id"] == dst["id"]:
            return {"error": "Pick a different aircraft"}
        want = src["flight_ids"] if flight_ids is None else [int(i) for i in flight_ids if int(i) in src["flight_ids"]]
        if not want:
            return {"error": "No flights to move"}
        moving = set(want)
        mins = sum(self._flight_minutes(i) for i in want)
        with self.lb._lock:
            rows = self.lb._db.execute(
                f"SELECT id, created_at, destination, distance_nm, report FROM flights WHERE id IN ({','.join('?' * len(want))})",
                want).fetchall()
            dist = sum(r["distance_nm"] or 0 for r in rows)
            for r in rows:                              # the reports now name the aircraft they were flown in
                try:
                    rep = json.loads(r["report"] or "{}")
                except ValueError:
                    continue
                plan = rep.get("flight") if isinstance(rep.get("flight"), dict) else {}
                plan = {**plan, "registration": dst["registration"], "hangar_id": dst["id"]}
                if dst.get("type"):
                    plan["aircraft"] = plan.get("aircraft") or dst["type"]
                rep["flight"], rep["hangar_id"] = plan, dst["id"]
                self.lb._db.execute("UPDATE flights SET report=? WHERE id=?", (json.dumps(rep), r["id"]))
                self.lb._put_summary("flight", r["id"], rep)
            left = [i for i in src["flight_ids"] if i not in moving]
            into = sorted(set(dst["flight_ids"]) | moving)[-KEEP_FLIGHTS:]

            def newest(ids):
                if not ids:
                    return None
                return self.lb._db.execute(
                    f"SELECT created_at, destination FROM flights WHERE id IN ({','.join('?' * len(ids))})"
                    " ORDER BY created_at DESC LIMIT 1", ids).fetchone()
            last_src, last_dst = newest(left), newest(into)
            moved_last = max((r["created_at"] or "" for r in rows), default="")
            # an aircraft only moves if its newest flight changed: the source if its newest flight left it,
            # the destination if a moved flight is newer than anything it flew
            src_loc = (last_src["destination"] or None) if last_src and moved_last >= (src.get("last_flown") or "") else None
            dst_new = moved_last > (dst.get("last_flown") or "")
            self.lb._db.execute(
                "UPDATE hangar SET minutes=MAX(0, minutes-?), distance_nm=MAX(0, distance_nm-?), flights=MAX(0, flights-?),"
                " flight_ids=?, last_flown=?, location=COALESCE(?, location) WHERE id=?",
                (mins, dist, len(want), json.dumps(left), last_src["created_at"] if last_src else None, src_loc, src["id"]))
            self.lb._db.execute(
                "UPDATE hangar SET minutes=minutes+?, distance_nm=distance_nm+?, flights=flights+?, flight_ids=?,"
                " last_flown=?, location=COALESCE(?, location) WHERE id=?",
                (mins, dist, len(want), json.dumps(into), moved_last if dst_new else dst.get("last_flown"),
                 ((last_dst["destination"] or None) if last_dst else None) if dst_new else None, dst["id"]))
            self.lb._db.commit()
        return {"ok": True, "moved": len(want), "from": self.get(src["id"]), "to": self.get(dst["id"])}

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
        if (not mins or mins < 0) and rep.get("id"):
            mins = self._flight_minutes(int(rep["id"]))
        mins = max(0.0, float(mins or 0))
        dist = (rep.get("distance") or {}).get("flown_nm") or 0
        # an older flight (an imported one, say) adds its hours but doesn't move the aircraft
        newer = (rep.get("created_at") or "9") >= (a.get("last_flown") or "")
        where = (rep.get("destination") or a.get("location") or "") if newer else (a.get("location") or "")
        flown = (rep.get("created_at") or time.strftime("%Y-%m-%dT%H:%M:%S")) if newer else a.get("last_flown")
        ids = (a["flight_ids"] + ([rep["id"]] if rep.get("id") else []))[-KEEP_FLIGHTS:]
        with self.lb._lock:
            self.lb._db.execute(
                "UPDATE hangar SET minutes=minutes+?, flights=flights+1, distance_nm=distance_nm+?, location=?,"
                " last_flown=?, flight_ids=? WHERE id=?",
                (float(mins), float(dist), where, flown, json.dumps(ids), a["id"]))
            self.lb._db.commit()
        rep["hangar_id"] = a["id"]
        return self.get(a["id"])
