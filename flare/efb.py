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


_WIND = re.compile(r"^(\d{3}|VRB)(\d{2,3})(?:G(\d{2,3}))?(KT|MPS)$")
_TEMP = re.compile(r"^(M?\d{1,2})/(M?\d{1,2})?$")
_QNH = re.compile(r"^([QA])(\d{4})$")


def decode_metar(raw: str) -> dict:
    """What a pilot types into the performance page: wind, QNH and temperature (and dew point) from a METAR.

    wind: {dir (degrees, or None for variable), spd, gust, unit "kt"}; qnh_hpa, qnh_inhg; temp, dew in °C."""
    out: dict = {"wind": None, "qnh_hpa": None, "qnh_inhg": None, "qnh_unit": None, "temp": None, "dew": None}
    deg = lambda v: -int(v[1:]) if v.startswith("M") else int(v)
    for w in (raw or "").upper().split():
        if w == "RMK":
            break
        m = _WIND.match(w)
        if m and out["wind"] is None:
            k = 1.943844 if m.group(4) == "MPS" else 1.0          # m/s -> kt
            out["wind"] = {"dir": None if m.group(1) == "VRB" else int(m.group(1)), "spd": round(int(m.group(2)) * k),
                           "gust": round(int(m.group(3)) * k) if m.group(3) else None, "unit": "kt"}
            continue
        if w in ("00000KT", "00000MPS") and out["wind"] is None:
            out["wind"] = {"dir": 0, "spd": 0, "gust": None, "unit": "kt"}
            continue
        m = _TEMP.match(w)
        if m and out["temp"] is None:
            out["temp"] = deg(m.group(1))
            out["dew"] = deg(m.group(2)) if m.group(2) else None
            continue
        m = _QNH.match(w)
        if m and out["qnh_hpa"] is None:
            n = int(m.group(2))
            if m.group(1) == "Q":
                out["qnh_hpa"], out["qnh_inhg"], out["qnh_unit"] = n, round(n / 33.8639, 2), "hPa"
            else:
                out["qnh_inhg"], out["qnh_hpa"], out["qnh_unit"] = n / 100, round(n / 100 * 33.8639), "inHg"
    return out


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
                        raw = m.get("rawOb") or ""
                        self._cache[icao] = (now, {"raw": raw, "time": m.get("reportTime"), "station": m.get("name") or "",
                                                   "category": m.get("fltCat") or "", **decode_metar(raw)})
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
