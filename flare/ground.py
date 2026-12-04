"""Airport ground layout (taxiways, aprons, terminals, stands and gates) from OpenStreetMap.

The map asks for zoom-12 tiles (about 10 km across) when you zoom in on an airport. Each tile
is fetched once from the Overpass API, only if the runway database has a runway in it, and is
then kept on disk for 30 days.
"""
from __future__ import annotations

import json
import logging
import math
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable, Optional

from . import __version__

log = logging.getLogger(__name__)

TILE_Z = 12
CACHE_S = 30 * 24 * 3600
EMPTY_CACHE_S = 24 * 3600   # a tile with no runways or taxiways at all: ask again after a day, in case Overpass was having a bad day
RETRY_S = 120               # after a failed download, try that tile again this soon
FORMAT = 2                  # bump when simplify() changes what it keeps: older cached tiles are then fetched again
FIRST_TIMEOUT_S = 15        # the main Overpass server gets this long before we ask the backup one
OVERPASS = ("https://overpass-api.de/api/interpreter", "https://overpass.private.coffee/api/interpreter")
QUERY = """[out:json][timeout:40];
(way["aeroway"~"^(taxiway|taxilane|apron|terminal|parking_position|runway)$"]({s},{w},{n},{e});
 node["aeroway"~"^(parking_position|gate|holding_position)$"]({s},{w},{n},{e}););
out geom qt;"""


def tile_bounds(x: int, y: int, z: int = TILE_Z) -> tuple[float, float, float, float]:
    """(south, west, north, east) of a slippy-map tile."""
    def lat(yy):
        return math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * yy / 2 ** z))))
    return lat(y + 1), x / 2 ** z * 360 - 180, lat(y), (x + 1) / 2 ** z * 360 - 180


def _overpass(query: str, timeout: float = 60) -> bytes:
    last = None
    for i, url in enumerate(OVERPASS):
        try:
            req = urllib.request.Request(url, data=urllib.parse.urlencode({"data": query}).encode(),
                                         headers={"User-Agent": f"Flare/{__version__} (flight simulator logbook)"})
            with urllib.request.urlopen(req, timeout=FIRST_TIMEOUT_S if i == 0 and len(OVERPASS) > 1 else timeout) as r:
                return r.read()
        except OSError as e:
            last = e
    raise last or OSError("no Overpass server")


def stand_key(ref: str) -> str:
    """"Stand 12", "STAND 12" and "12" are the same stand."""
    r = " ".join(str(ref or "").split()).upper()
    for w in ("STAND ", "PARKING ", "BAY ", "GATE "):
        if r.startswith(w):
            return r[len(w):].strip()
    return r


def _metres(a, b) -> float:
    return math.hypot((a[0] - b[0]) * 111_320, (a[1] - b[1]) * 111_320 * math.cos(math.radians(a[0])))


def _dedupe_stands(stands: list, lines: list) -> list:
    """OpenStreetMap often maps a stand twice: as a point ("Stand 1") and as its lead-in line ("1"). Keep one of each
    stand, at the point when there is one, and named as the point names it."""
    out: list = []
    for st in stands + lines:                                   # points first: they win
        key = stand_key(st[0])
        if key and any(stand_key(o[0]) == key and _metres(o[1:], st[1:]) < 250 for o in out):
            continue
        if not key and any(_metres(o[1:], st[1:]) < 8 for o in out):
            continue
        out.append(st)
    return out


def simplify(data: dict) -> dict:
    """Overpass JSON -> the few shapes the map draws."""
    out: dict[str, Any] = {"taxiways": [], "aprons": [], "terminals": [], "runways": [], "stands": [], "gates": [], "holds": []}
    lead_ins: list = []                                         # stands mapped as lead-in lines: [ref, geometry]
    for el in data.get("elements", []):
        tags = el.get("tags") or {}
        kind = tags.get("aeroway")
        ref = (tags.get("ref") or tags.get("name") or "")[:24]
        if el.get("type") == "node":
            if el.get("lat") is None:
                continue
            pt = [ref, round(el["lat"], 6), round(el["lon"], 6)]
            (out["gates"] if kind == "gate" else out["holds"] if kind == "holding_position" else out["stands"]).append(pt)
            continue
        geom = [[round(p["lat"], 6), round(p["lon"], 6)] for p in el.get("geometry") or [] if p]
        if len(geom) < 2:
            continue
        if kind in ("taxiway", "taxilane"):
            out["taxiways"].append([ref, geom])
        elif kind == "apron":
            out["aprons"].append(geom)
        elif kind == "terminal":
            out["terminals"].append(geom)
        elif kind == "runway":
            out["runways"].append([ref, geom, float(tags.get("width") or 45) if
                                   str(tags.get("width") or "").replace(".", "", 1).isdigit() else 45.0])
        elif kind == "parking_position":
            lead_ins.append([ref, geom])
    # a lead-in line runs from the taxiway to the stand, in either direction: the stand is the end away from the taxiways
    twy = {(p[0], p[1]) for _, g in out["taxiways"] for p in g}
    grid: dict = {}
    for la, lo in twy:
        grid.setdefault((round(la * 1000), round(lo * 1000)), []).append((la, lo))

    def near_twy(p) -> float:
        if (p[0], p[1]) in twy:
            return 0.0
        cx, cy = round(p[0] * 1000), round(p[1] * 1000)
        pts = [q for dx in (-1, 0, 1) for dy in (-1, 0, 1) for q in grid.get((cx + dx, cy + dy), ())]
        return min((_metres(p, q) for q in pts), default=1e9)
    lines = []
    for ref, g in lead_ins:
        end = g[0] if near_twy(g[0]) > near_twy(g[-1]) else g[-1]
        lines.append([ref, end[0], end[1]])
    out["stands"] = _dedupe_stands(out["stands"], lines)
    out["v"] = FORMAT
    return out


class Ground:
    def __init__(self, home: Path, runways: Callable = lambda: None, fetch: Callable[[str], bytes] = _overpass,
                 airports: Callable = lambda: None):
        self.dir = Path(home) / "ground"
        self.runways, self.fetch = runways, fetch
        self.airports = airports                    # VATSpy's airports {icao: (lat, lon, name)}: some airports' runways have no
                                                    # coordinates in OurAirports (Biggin Hill), so they'd never get a layout
        self._failed: dict[str, float] = {}
        self._slots = threading.BoundedSemaphore(2)  # Overpass gives each user two requests at once (fair use)
        self._locks: dict[str, threading.Lock] = {}  # one download per tile, however many ask for it
        self._locks_lock = threading.Lock()
        self._prefetched: set[str] = set()

    @staticmethod
    def tile_xy(lat: float, lon: float) -> tuple[int, int]:
        n = 2 ** TILE_Z
        r = math.radians(lat)
        return int((lon + 180) / 360 * n), int((1 - math.log(math.tan(r) + 1 / math.cos(r)) / math.pi) / 2 * n)

    def tile_key(self, lat: float, lon: float) -> str:
        x, y = self.tile_xy(lat, lon)
        return f"{TILE_Z}_{x}_{y}"

    def nearest_stand(self, lat: Optional[float], lon: Optional[float], max_m: float = 60.0) -> Optional[str]:
        """Name of the stand or gate you're parked at, from the cached airport layout (never fetches)."""
        if lat is None or lon is None:
            return None
        p = self.dir / f"{self.tile_key(lat, lon)}.json"
        try:
            d = self._read(p)
        except (OSError, ValueError):
            return None
        best, best_m = None, max_m
        for kind in ("stands", "gates"):
            for ref, la, lo in d.get(kind) or []:
                if not ref:
                    continue
                m = math.hypot((la - lat) * 111_320, (lo - lon) * 111_320 * math.cos(math.radians(lat)))
                if m < best_m:
                    best, best_m = str(ref), m
        return best

    @staticmethod
    def _fresh(p: Path) -> bool:
        """Cached within CACHE_S, and from a version that keeps holding points (older tiles are fetched again)."""
        if not p.is_file():
            return False
        age = time.time() - p.stat().st_mtime
        try:
            raw = p.read_bytes()
        except OSError:
            return False
        if b'"runways":[]' in raw and b'"taxiways":[]' in raw and age >= EMPTY_CACHE_S:
            return False
        return age < CACHE_S and b'"holds"' in raw and f'"v":{FORMAT}'.encode() in raw

    @staticmethod
    def _read(p: Path) -> dict:
        """A cached tile. Tiles saved before the stand fix still have each stand twice ("Stand 1" and "1"): tidy them
        here too, so they look right even while (or if) the fresh download fails."""
        d = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(d, dict) and d.get("v") != FORMAT and d.get("stands"):
            # which entry was the point is lost: keep the one named "Stand 1" over the lead-in line's "1"
            named = sorted(d["stands"], key=lambda st: stand_key(st[0]) == " ".join(str(st[0]).split()).upper())
            d["stands"] = _dedupe_stands(named, [])
        return d

    def has_airport(self, s: float, w: float, n: float, e: float) -> bool:
        ends = getattr(self.runways(), "ends", None)
        if not ends:
            return True                              # no runway data: let Overpass decide
        if any(s <= r.lat <= n and w <= r.lon <= e for r in ends):
            return True
        try:
            apts = self.airports() or {}
        except Exception:                            # the airport list is only a fallback: never break the map over it
            apts = {}
        return any(s <= a[0] <= n and w <= a[1] <= e for a in apts.values())

    def tile(self, x: int, y: int) -> dict:
        if not (0 <= x < 2 ** TILE_Z and 0 <= y < 2 ** TILE_Z):
            raise ValueError("bad tile")
        key = f"{TILE_Z}_{x}_{y}"
        s, w, n, e = tile_bounds(x, y)
        if not self.has_airport(s, w, n, e):
            return {"empty": True}
        p = self.dir / f"{key}.json"
        if self._fresh(p):
            try:
                return self._read(p)
            except ValueError:
                pass
        if time.time() - self._failed.get(key, 0) < RETRY_S:
            return {"error": "Airport layout unavailable right now"}
        with self._locks_lock:
            lock = self._locks.setdefault(key, threading.Lock())
        with lock, self._slots:
            if self._fresh(p):                       # fetched while we waited
                return self._read(p)
            if time.time() - self._failed.get(key, 0) < RETRY_S:
                return self._read(p) if p.is_file() else {"error": "Airport layout unavailable right now"}
            try:
                raw = json.loads(self.fetch(QUERY.format(s=s, w=w, n=n, e=e)))
                remark = str(raw.get("remark") or "")
                if "error" in remark.lower() or "timed out" in remark.lower():
                    # a busy Overpass answers 200 with no elements and says why in "remark": that's a failure, not an empty airport
                    raise OSError(remark[:200])
                d = simplify(raw)
            except (OSError, ValueError) as ex:
                log.warning("Airport layout for tile %s unavailable: %s", key, ex)
                self._failed[key] = time.time()
                if p.is_file():                      # stale beats nothing
                    return self._read(p)
                return {"error": "Airport layout unavailable right now"}
            self.dir.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps(d, separators=(",", ":")), encoding="utf-8")
            return d

    def airport_tiles(self, icao: str) -> list[tuple[int, int]]:
        """The layout tiles an airport's runways (or, failing that, its reference point) fall in."""
        icao = str(icao or "").strip().upper()
        if not icao:
            return []
        pts = [(e.lat, e.lon) for e in getattr(self.runways(), "ends", None) or [] if e.airport == icao]
        if not pts:
            try:
                a = (self.airports() or {}).get(icao)
            except Exception:
                a = None
            if a:
                pts = [(a[0], a[1])]
        return sorted({self.tile_xy(la, lo) for la, lo in pts})

    def is_cached(self, x: int, y: int) -> bool:
        return self._fresh(self.dir / f"{TILE_Z}_{x}_{y}.json")

    def prefetch(self, icaos, wait: bool = False) -> None:
        """Download the layout of these airports (your departure and destination) in the background, so it's there
        before you zoom in. Each airport is asked for once per run."""
        todo = []
        for icao in icaos:
            icao = str(icao or "").strip().upper()
            if not icao or icao in self._prefetched:
                continue
            self._prefetched.add(icao)
            todo += [t for t in self.airport_tiles(icao) if not self.is_cached(*t)]
        if not todo:
            return

        def run():
            for x, y in todo:
                try:
                    self.tile(x, y)
                except Exception:
                    log.exception("Preloading airport layout tile %s/%s failed", x, y)
        if wait:
            run()
        else:
            threading.Thread(target=run, daemon=True, name="flare-ground-prefetch").start()

    def taxi_route(self, clearance: str, lat: float, lon: float, start=None) -> dict:
        """A taxi clearance drawn along this airport's taxiways (see taxi.py). lat/lon picks the airport; start is the
        aircraft's [lat, lon] when it's on the ground there."""
        from .taxi import find_route
        x, y = self.tile_xy(lat, lon)
        layouts = []
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                try:
                    d = self.tile(x + dx, y + dy)
                except ValueError:
                    continue
                if not d.get("error") and not d.get("empty"):
                    layouts.append(d)
        return find_route(layouts, clearance, start)
