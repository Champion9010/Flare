"""EFB helpers: live METARs, the hangar (your aircraft by registration) and diversions."""
from __future__ import annotations

import json
import logging
import math
import re
import time
import urllib.request
from typing import Callable, Optional

from . import __version__

log = logging.getLogger(__name__)

METAR_URL = "https://aviationweather.gov/api/data/metar?format=json&ids={ids}"
METAR_TTL_S = 300
ICAO = re.compile(r"^[A-Z0-9]{3,4}$")


def _get(url: str, timeout: float = 15) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": f"Flare/{__version__}"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


class Metars:
    def __init__(self, fetch: Callable[[str], bytes] = _get):
        self.fetch = fetch
        self._cache: dict[str, tuple[float, dict]] = {}

    def get(self, ids: list[str]) -> dict:
        ids = [i.upper() for i in ids if i and ICAO.match(i.upper())][:8]
        now = time.time()
        want = [i for i in ids if i not in self._cache or now - self._cache[i][0] > METAR_TTL_S]
        error = None
        if want:
            try:
                for m in json.loads(self.fetch(METAR_URL.format(ids=",".join(want))) or b"[]"):
                    icao = (m.get("icaoId") or "").upper()
                    if icao:
                        self._cache[icao] = (now, {"raw": m.get("rawOb") or "", "time": m.get("reportTime"),
                                                   "category": m.get("fltCat") or ""})
                for i in want:                                   # no report: remember that too, briefly
                    self._cache.setdefault(i, (now, {"raw": "", "time": None, "category": ""}))
            except (OSError, ValueError) as e:
                log.info("METAR fetch failed: %s", e)
                error = "Couldn't get live weather"
        return {"metars": {i: self._cache[i][1] for i in ids if i in self._cache}, "error": error}


def nearest_airport(runways, lat: float, lon: float, max_nm: float = 3.0) -> Optional[str]:
    best, best_d = None, max_nm
    for e in getattr(runways, "ends", []) or []:
        if abs(e.lat - lat) > 0.2:
            continue
        d = math.hypot(e.lat - lat, (e.lon - lon) * math.cos(math.radians(lat))) * 60
        if d < best_d:
            best, best_d = e.airport, d
    return best


def airport_position(runways, icao: str, spy=None) -> Optional[tuple[float, float]]:
    pts = [(e.lat, e.lon) for e in getattr(runways, "ends", []) or [] if e.airport == icao]
    if pts:
        return sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
    if spy is not None and icao in getattr(spy, "airports", {}):
        a = spy.airports[icao]
        return a[0], a[1]
    return None


def hangar(logbook) -> list[dict]:
    """Your aircraft (by registration where known), with hours, flights and where each was left."""
    rows = logbook.query_all("""
        SELECT COALESCE(NULLIF(json_extract(s.summary, '$.flight.registration'), ''), aircraft) AS k,
               json_extract(s.summary, '$.flight.registration') AS reg, aircraft,
               COUNT(*) AS flights, COALESCE(SUM(block_min), 0) AS minutes, MAX(f.id) AS last_id
        FROM flights f LEFT JOIN summaries s ON s.kind = 'flight' AND s.id = f.id
        GROUP BY k ORDER BY MAX(f.id) DESC LIMIT 200""")
    out = []
    for r in rows:
        last = logbook.query_one("""SELECT destination, created_at, json_extract(s.summary, '$.stand_in') AS stand,
            json_extract(s.summary, '$.flight.aircraft') AS type FROM flights f
            LEFT JOIN summaries s ON s.kind = 'flight' AND s.id = f.id WHERE f.id = ?""", (r["last_id"],))
        out.append({"key": r["k"] or "", "registration": r["reg"] or "", "aircraft": r["aircraft"] or "",
                    "type": (last["type"] if last else "") or "", "flights": r["flights"], "minutes": round(r["minutes"] or 0),
                    "last_airport": (last["destination"] if last else "") or "", "last_stand": (last["stand"] if last else "") or "",
                    "last_flight": last["created_at"] if last else None})
    return out


def last_location(logbook, registration: str) -> Optional[dict]:
    if not registration:
        return None
    for a in hangar(logbook):
        if a["registration"] == registration:
            return a
    return None
