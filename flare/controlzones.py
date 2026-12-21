"""The real control zones (CTR, or class B/C/D in the US) around airports, for the towers online.

Flare's own set comes first (OwnZones): flare/data/airspace.json.gz, made by tools/build_airspace.py from the FAA's data
(public domain) and openAIP's (credited on the map). For airports it doesn't have, ControlZones reads the navdata already
on this PC, which is never downloaded or passed on:
- Navigraph's DFD database (see procedures.py), table tbl_uc_controlled_airspace: every published control zone, on
  the current AIRAC;
- X-Plane's atc.dat, whose tower controllers have outlines.

Only airspace that reaches the ground counts: that's the part a tower works. Airports without a zone of their own that
sit inside a neighbour's (Le Bourget in Paris's) get the neighbour's.
"""
from __future__ import annotations

import gzip
import json
import logging
import math
import threading
import time
from pathlib import Path
from typing import Callable, Iterable, NamedTuple, Optional

log = logging.getLogger(__name__)

CHECK_S = 3600                  # how often to look for newer navdata
ARC_STEP_DEG = 3
NM_PER_DEG = 60.0
# airspace types in the DFD data: M control zone, Q military control zone; D, E, F are class B, C and D (mostly US)
CTR_TYPES, CLASS_TYPES = ("M", "Q"), ("F", "E", "D")
OWN = Path(__file__).parent / "data" / "airspace.json.gz"
OWN_TYPES = {"B": "D", "C": "E", "D": "F", "Q": "Q", "W": "W"}          # its types as the DFD data has them; the rest M
XP_ATC = (("Custom Data", "atc.dat"), ("Resources", "default scenery", "1200 atc data", "Earth nav data", "atc.dat"))


class Piece(NamedTuple):
    airport: str
    type: str
    cls: str
    code: str                   # which part of the zone; Z is the outline of all its parts
    name: str
    points: list                # [[lat, lon], ...], closed
    by: str = ""                # whose data it is, where it has to be credited


class Zone(NamedTuple):
    airport: str                # whose zone it is
    name: str
    polys: list                 # outlines, each [[lat, lon], ...]
    by: str = ""


# ------------------------------------------------------------------------------------------------------- shapes
def _arc(o: tuple, a: tuple, b: tuple, clockwise: bool) -> list:
    """Points between a and b (not included) round the arc centred on o; all (lat, lon)."""
    k = math.cos(math.radians(o[0])) or 1e-6

    def polar(p):
        x, y = (p[1] - o[1]) * k, p[0] - o[0]
        return math.degrees(math.atan2(x, y)) % 360, math.hypot(x, y)
    (a0, r0), (a1, r1) = polar(a), polar(b)
    sweep = (a1 - a0) % 360 if clockwise else -((a0 - a1) % 360)
    if abs(sweep) < 1e-6:
        sweep = 360 if clockwise else -360              # back to where it started: the whole circle
    n = max(1, math.ceil(abs(sweep) / ARC_STEP_DEG))
    out = []
    for i in range(1, n):
        t = i / n
        ang, r = math.radians(a0 + sweep * t), r0 + (r1 - r0) * t
        out.append((o[0] + r * math.cos(ang), o[1] + r * math.sin(ang) / k))
    return out


def outline(rows: list) -> list:
    """A boundary's points from its records (via, lat, lon, arc lat, arc lon, arc nm): each says how the line runs
    from its own point to the next one's (C circle, G/H straight, R/L arc)."""
    pts: list = []
    for i, (via, lat, lon, olat, olon, dist) in enumerate(rows):
        via = (via or "").strip()[:1]
        if via == "C":
            if olat is None or olon is None or not dist:
                return []
            top = (olat + dist / NM_PER_DEG, olon)
            pts = [top, *_arc((olat, olon), top, top, True)]
            break
        if lat is None or lon is None:
            continue
        pts.append((lat, lon))
        nxt = rows[(i + 1) % len(rows)]
        if via in ("R", "L") and olat is not None and olon is not None and nxt[1] is not None and nxt[2] is not None:
            pts += _arc((olat, olon), (lat, lon), (nxt[1], nxt[2]), via == "R")
    if len(pts) < 3:
        return []
    out = [[round(la, 5), round(lo, 5)] for la, lo in pts]
    return out if out[0] == out[-1] else out + [out[0]]


def inside(lat: float, lon: float, poly: list) -> bool:
    hit = False
    for (y1, x1), (y2, x2) in zip(poly, poly[1:]):
        if (y1 > lat) != (y2 > lat) and lon < (x2 - x1) * (lat - y1) / (y2 - y1) + x1:
            hit = not hit
    return hit


def clockwise(poly: list) -> list:
    """The outline run clockwise, so that one drawn inside another is filled too rather than left as a hole."""
    turn = sum((b[1] - a[1]) * (b[0] + a[0]) for a, b in zip(poly, poly[1:] + poly[:1]))
    return poly if turn > 0 else poly[::-1]


def _area(poly: list) -> float:
    return abs(sum(a[1] * b[0] - b[1] * a[0] for a, b in zip(poly, poly[1:]))) * math.cos(math.radians(poly[0][0]))


# ------------------------------------------------------------------------------------------------------ sources
def from_dfd(path: Path) -> list[Piece]:
    """Every piece of control zone that starts at the ground in a Navigraph DFD database."""
    from .procedures import _dfd_connect
    con = _dfd_connect(path)
    try:
        types = CTR_TYPES + CLASS_TYPES
        rows = con.execute(
            "SELECT airspace_center, airspace_type, airspace_classification, multiple_code, controlled_airspace_name, "
            "lower_limit, seqno, boundary_via, latitude, longitude, arc_origin_latitude, arc_origin_longitude, arc_distance "
            f"FROM tbl_uc_controlled_airspace WHERE airspace_type IN ({','.join('?' * len(types))}) ORDER BY rowid", types)
        out: list[Piece] = []
        head: Optional[tuple] = None
        pts: list = []

        def done():
            if head and head[5]:
                poly = outline(pts)
                if poly:
                    out.append(Piece(*head[:5], poly))
        for apt, typ, cls, code, name, low, _seq, *line in rows:
            if low is not None:                         # only a boundary's first record carries its limits and name
                done()
                name = (name or "").strip()
                ground = str(low).strip() in ("GND", "SFC", "00000") and "BUFFER" not in name
                head, pts = ((apt or "").strip(), typ, (cls or "").strip(), (code or "").strip(), name, ground), []
            if head and head[0] == (apt or "").strip():
                pts.append(tuple(line))
        done()
        return out
    finally:
        con.close()


def from_atc_dat(path: Path) -> list[Piece]:
    """The tower controllers' outlines in an X-Plane atc.dat."""
    out: list[Piece] = []
    c: dict = {}
    poly: Optional[list] = None
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            w = line.split()
            if not w:
                continue
            k = w[0]
            if k == "POINT":
                if poly is not None and len(w) >= 3:
                    try:
                        poly.append([round(float(w[1]), 5), round(float(w[2]), 5)])
                    except ValueError:
                        pass
            elif k == "CONTROLLER":
                c, poly = {"polys": []}, None
            elif k in ("NAME", "ROLE", "ICAO", "FACILITY_ID"):
                c[k] = " ".join(w[1:])
            elif k == "AIRSPACE_POLYGON_BEGIN":
                try:
                    floor = float(w[1])
                except (IndexError, ValueError):
                    floor = 0.0
                poly = [] if c.get("ROLE", "").lower() == "twr" else None
                if poly is not None:
                    c["polys"].append((floor, poly))
            elif k == "AIRSPACE_POLYGON_END":
                poly = None
            elif k == "CONTROLLER_END":
                polys = [(fl, p) for fl, p in c.get("polys", []) if len(p) >= 3]
                low = min((fl for fl, _ in polys), default=0)
                apt = (c.get("ICAO") or c.get("FACILITY_ID") or "").upper()
                out += [Piece(apt, "M", "", "", c.get("NAME", ""), p if p[0] == p[-1] else p + [p[0]])
                        for fl, p in polys if fl == low and apt]
                c = {}
    return out


def from_own(path: Path) -> list[Piece]:
    """Flare's own data. The FAA names airports by their three letters: they're kept as Kxxx, and the few that aren't
    (Alaska, Hawaii, Puerto Rico) are found by where they are."""
    zones = json.loads(gzip.decompress(path.read_bytes()))["zones"]
    return [Piece("K" + apt if by == "FAA" and len(apt) == 3 else apt, OWN_TYPES.get(typ, "M"), "", "", name, p, by)
            for apt, typ, name, by, polys in zones for p in polys]


# ------------------------------------------------------------------------------------------------------ picking
def _own(pieces: list[Piece], pos: Optional[tuple]) -> Optional[Zone]:
    """An airport's zone from its own pieces."""
    for types in (CTR_TYPES, *((t,) for t in CLASS_TYPES)):
        ps = [p for p in pieces if p.type in types]
        if not ps:
            continue
        whole = [p for p in ps if p.code == "Z"]
        parts = [p for p in ps if p.code != "Z"]
        # the controlled part of a zone whose edges are only class E to G (Canada's, for one)
        parts = [p for p in parts if p.cls in ("A", "B", "C", "D")] or parts
        if types == ("D",) and pos:                     # class B's surface areas can include another airport's
            parts = [p for p in parts if inside(pos[0], pos[1], p.points)] or parts
        if whole and (not parts or (len(parts) > 1 and types[0] in ("M", "F"))):
            parts = whole[:1]
        return Zone(parts[0].airport, parts[0].name, [p.points for p in parts], parts[0].by)
    return None


class ControlZones:
    def __init__(self, dfd_files: Optional[Callable[[], Iterable]] = None,
                 xplane_roots: Optional[Callable[[], Iterable]] = None):
        from . import procedures
        from .scenery import xplane_roots as default_roots
        self.dfd_files = dfd_files or (lambda: procedures.DFD_FILES)
        self.xplane_roots = xplane_roots or default_roots
        self._lock = threading.Lock()
        self._checked = 0.0
        self._from: Optional[tuple] = None              # (path, modified) of the navdata in use
        self._pieces: list = []                         # [(south, west, north, east, area, piece)]
        self._by_apt: dict[str, list[Piece]] = {}
        self._zones: dict[str, Optional[Zone]] = {}

    def _sources(self) -> list:
        from .procedures import find_dfd
        out: list = []
        hit = find_dfd(self.dfd_files())
        if hit:
            out.append((hit[0], from_dfd))
        for root in self.xplane_roots():
            out += [(p, from_atc_dat) for p in (Path(root).joinpath(*s) for s in XP_ATC) if p.is_file()]
        return out

    def _refresh(self) -> None:
        now = time.time()
        if self._checked and now - self._checked < CHECK_S:
            return
        self._checked = now
        for path, read in self._sources():
            try:
                key = (str(path), path.stat().st_mtime)
                if key == self._from:
                    return
                pieces = read(path)
            except Exception as e:
                log.warning("Couldn't read control zones from %s: %s", path, e)
                continue
            if not pieces:
                continue
            self._from, self._by_apt, self._zones, self._pieces = key, {}, {}, []
            for p in pieces:
                self._by_apt.setdefault(p.airport, []).append(p)
                las, los = [q[0] for q in p.points], [q[1] for q in p.points]
                self._pieces.append((min(las), min(los), max(las), max(los), _area(p.points), p))
            log.info("Control zones: %d airports from %s", len(self._by_apt), path)
            return

    def get(self, icao: str, pos: Optional[tuple] = None) -> Optional[Zone]:
        """An airport's control zone, or the smallest neighbouring one it's in. pos: the airport's (lat, lon)."""
        with self._lock:
            self._refresh()
            if icao not in self._zones:
                z = _own(self._by_apt.get(icao, []), pos)
                if z is None and pos:
                    la, lo = pos[0], pos[1]
                    around = [(a, p) for s, w, n, e, a, p in self._pieces
                              if s <= la <= n and w <= lo <= e and p.code != "Z" and p.type != "W" and inside(la, lo, p.points)]
                    if around:
                        p = min(around, key=lambda x: x[0])[1]
                        z = Zone(p.airport, p.name, [p.points], p.by)
                self._zones[icao] = z
            return self._zones[icao]

    def wider(self, icao: str) -> Optional[Zone]:
        """The approach area an airport's tower works too when no approach controller is on, where that's published."""
        with self._lock:
            self._refresh()
            p = next((p for p in self._by_apt.get(icao, []) if p.type == "W"), None)
            return Zone(p.airport, p.name, [p.points], p.by) if p else None


class OwnZones(ControlZones):
    """Flare's own control zones, shipped with it."""
    def __init__(self, path: Path = OWN):
        super().__init__(lambda: [], lambda: [])
        self.path = path

    def _sources(self) -> list:
        return [(self.path, from_own)]
