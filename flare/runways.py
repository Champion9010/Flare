"""Runway database (OurAirports runways.csv format) and touchdown matching."""
from __future__ import annotations

import csv
import io
import logging
import math
import os
import urllib.request
from collections import defaultdict
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Iterable, Optional

from .geo import along_cross, angle_diff, bearing_deg, destination, haversine_ft

log = logging.getLogger(__name__)

OURAIRPORTS_URL = "https://davidmegginson.github.io/ourairports-data/runways.csv"
DEFAULT_PATH = Path(os.environ.get("FLARE_HOME", Path.home() / ".flare")) / "runways.csv"
BUNDLED_DEMO = Path(__file__).parent / "data" / "demo_runways.csv"


@dataclass
class RunwayEnd:
    airport: str
    ident: str
    lat: float              # physical runway end
    lon: float
    heading: float          # true, direction of landing
    length_ft: float
    width_ft: float
    displaced_ft: float
    elevation_ft: Optional[float]

    @property
    def threshold(self) -> tuple[float, float]:
        """Landing threshold (after any displacement)."""
        if self.displaced_ft > 0:
            return destination(self.lat, self.lon, self.heading, self.displaced_ft)
        return self.lat, self.lon

    @property
    def landing_distance_ft(self) -> float:
        return self.length_ft - self.displaced_ft


@dataclass
class RunwayMatch:
    end: RunwayEnd
    along_ft: float         # from landing threshold (negative = before threshold)
    cross_ft: float         # from centerline, positive = right of centerline

    def to_dict(self) -> dict:
        d = asdict(self.end)
        d.update(along_ft=self.along_ft, cross_ft=self.cross_ft)
        return d


def _f(v: str) -> Optional[float]:
    try:
        return float(v) if v not in (None, "") else None
    except ValueError:
        return None


class RunwayDB:
    def __init__(self, ends: Iterable[RunwayEnd] = ()):
        self.ends: list[RunwayEnd] = []
        self._grid: dict[tuple[int, int], list[RunwayEnd]] = defaultdict(list)
        for e in ends:
            self.add(e)

    def __len__(self) -> int:
        return len(self.ends)

    def add(self, e: RunwayEnd) -> None:
        self.ends.append(e)
        self._grid[(math.floor(e.lat), math.floor(e.lon))].append(e)

    # ---------------------------------------------------------------- loading
    @classmethod
    def from_csv_text(cls, text: str) -> "RunwayDB":
        db = cls()
        for row in csv.DictReader(io.StringIO(text)):
            if row.get("closed") == "1":
                continue
            length = _f(row.get("length_ft", ""))
            if not length:
                continue
            width = _f(row.get("width_ft", "")) or 100.0
            raw = {p: (_f(row.get(f"{p}_latitude_deg", "")), _f(row.get(f"{p}_longitude_deg", ""))) for p in ("le", "he")}
            coords: dict[str, tuple[float, float]] = {}
            for p, (la_, lo_) in raw.items():
                if la_ is not None and lo_ is not None:
                    coords[p] = (la_, lo_)
            if len(coords) < 2:
                continue
            for p, q in (("le", "he"), ("he", "le")):
                (la, lo), (qa, qo) = coords[p], coords[q]
                hdg = bearing_deg(la, lo, qa, qo)
                # Prefer geometric length when the coordinates are good.
                geo_len = haversine_ft(la, lo, qa, qo)
                db.add(RunwayEnd(
                    airport=row.get("airport_ident", ""),
                    ident=row.get(f"{p}_ident", ""),
                    lat=la, lon=lo, heading=hdg,
                    length_ft=geo_len if geo_len > 500 else length,
                    width_ft=width,
                    displaced_ft=_f(row.get(f"{p}_displaced_threshold_ft", "")) or 0.0,
                    elevation_ft=_f(row.get(f"{p}_elevation_ft", "")),
                ))
        return db

    @classmethod
    def load(cls, path: Optional[Path] = None) -> "RunwayDB":
        path = Path(path) if path else DEFAULT_PATH
        if not path.exists():
            log.warning("Runway database %s not found; runway analysis disabled. "
                        "Run `flare update-runways` to download it.", path)
            return cls()
        db = cls.from_csv_text(path.read_text(encoding="utf-8", errors="replace"))
        log.info("Loaded %d runway ends from %s", len(db), path)
        return db

    @staticmethod
    def download(path: Optional[Path] = None, url: str = OURAIRPORTS_URL) -> Path:
        path = Path(path) if path else DEFAULT_PATH
        path.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(url, headers={"User-Agent": "flare-landing-analyzer"})
        with urllib.request.urlopen(req, timeout=60) as r:
            data = r.read()
        tmp = path.with_suffix(".tmp")
        tmp.write_bytes(data)
        tmp.replace(path)
        return path

    # --------------------------------------------------------------- matching
    def match(self, lat: float, lon: float, track: float) -> Optional[RunwayMatch]:
        """Find the runway the aircraft touched down on (or is lined up with)."""
        cy, cx = math.floor(lat), math.floor(lon)
        best, best_score = None, float("inf")
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                for e in self._grid.get((cy + dy, cx + dx), ()):
                    hd = abs(angle_diff(track, e.heading))
                    if hd > 30:
                        continue
                    along, cross = along_cross(e.lat, e.lon, e.heading, lat, lon)
                    if not (-3000 <= along <= e.length_ft + 1000):
                        continue
                    if abs(cross) > max(e.width_ft / 2 + 250, 350):
                        continue
                    score = abs(cross) + 20 * hd
                    if score < best_score:
                        best, best_score = (e, along, cross), score
        if not best:
            return None
        e, along, cross = best
        return RunwayMatch(end=e, along_ft=along - e.displaced_ft, cross_ft=cross)

    def nearest_approach(self, lat: float, lon: float, track: float,
                         max_dist_ft: float = 12 * 6076) -> Optional[RunwayMatch]:
        """Runway the aircraft is on final for (looser lateral limits, out to ~12 nm)."""
        cy, cx = math.floor(lat), math.floor(lon)
        best, best_score = None, float("inf")
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                for e in self._grid.get((cy + dy, cx + dx), ()):
                    if abs(angle_diff(track, e.heading)) > 30:
                        continue
                    tlat, tlon = e.threshold
                    along, cross = along_cross(tlat, tlon, e.heading, lat, lon)
                    if not (-max_dist_ft <= along <= e.landing_distance_ft):
                        continue
                    # lateral cone: allow 3 degrees + 500 ft
                    if abs(cross) > 500 + abs(along) * math.tan(math.radians(3)):
                        continue
                    score = abs(cross) / (1 + abs(along) / 6076)
                    if score < best_score:
                        best, best_score = RunwayMatch(e, along, cross), score
        return best

    def nearest(self, lat: float, lon: float, heading: float) -> Optional[dict]:
        """Closest runway end (by distance to its centerline segment), for diagnostics."""
        best = None
        cy, cx = math.floor(lat), math.floor(lon)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                for e in self._grid.get((cy + dy, cx + dx), ()):
                    along, cross = along_cross(e.lat, e.lon, e.heading, lat, lon)
                    off_end = max(0.0, -along, along - e.length_ft)
                    dist = math.hypot(off_end, cross)
                    if best is None or dist < best[0]:
                        best = (dist, e, along, cross)
        if not best:
            return None
        dist, e, along, cross = best
        return {"airport": e.airport, "ident": e.ident, "distance_ft": round(dist),
                "cross_ft": round(cross), "along_ft": round(along - e.displaced_ft),
                "heading_deg": round(e.heading, 1),
                "heading_diff_deg": round(angle_diff(heading, e.heading), 1)}
