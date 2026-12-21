"""Another pilot's filed route as points on the map: what the hover card and flight panel draw to their destination.

A filed route ("BPK7G BPK UL9 KONAN UL607 SPI T420 ... DCT") is turned into positions with the AIRAC navdata on this PC:
- Navigraph: the DFD database (SQLite) add-ons such as the Fenix keep current (see procedures.DFD_FILES).
- X-Plane: earth_fix.dat, earth_nav.dat and earth_awy.dat (Custom Data first, then X-Plane's default data).
Airways are followed fix by fix between where the pilot joins and leaves them. Coordinates written in the route
(50N020W, 5030N02015W, 4530N/01020E) need no navdata. SIDs and STARs, speeds and levels, DCT and anything not in
the navdata are left out, so without any navdata the route is the departure, any coordinates and the destination.
"""
from __future__ import annotations

import logging
import math
import re
import threading
import time
from pathlib import Path
from typing import Callable, Iterable, Optional

log = logging.getLogger(__name__)

SPEED_LEVEL = re.compile(r"^[NKM]\d{3,4}([FASM]\d{3,4}|VFR)?$")
AIRWAY = re.compile(r"^[A-Z]{1,3}\d{1,4}[A-Z]?$")
IDENT = re.compile(r"^[A-Z0-9]{2,5}$")
# 50N020W / 5030N02015W / 503000N0201500W, and the 4530N/01020E form with a slash
COORD = re.compile(r"^(\d{2})(\d{2})?(\d{2})?([NS])/?(\d{3})(\d{2})?(\d{2})?([EW])$")
ARINC = re.compile(r"^(\d{2})([NSEW])(\d{2})$|^(\d{2})(\d{2})([NSEW])$")   # 5020N: 50N 120W, 50E20: 50N 20E ...


def _coord(tok: str) -> Optional[tuple[float, float]]:
    m = COORD.match(tok)
    if m:
        la = int(m[1]) + int(m[2] or 0) / 60 + int(m[3] or 0) / 3600
        lo = int(m[5]) + int(m[6] or 0) / 60 + int(m[7] or 0) / 3600
        la, lo = (-la if m[4] == "S" else la), (-lo if m[8] == "W" else lo)
        return (la, lo) if abs(la) <= 90 and abs(lo) <= 180 else None
    m = ARINC.match(tok)
    if m:                                     # the ARINC 424 short form oceanic tracks use: 5020N is 50N 020W
        if m[1]:
            la, q, lo = int(m[1]), m[2], int(m[3]) + 100
        else:
            la, lo, q = int(m[4]), int(m[5]), m[6]
        sign = {"N": (1, -1), "E": (1, 1), "S": (-1, 1), "W": (-1, -1)}[q]     # N: NW, E: NE, S: SE, W: SW
        return sign[0] * la, sign[1] * lo
    return None


def _nm(a, b) -> float:
    p1, p2 = math.radians(a[0]), math.radians(b[0])
    h = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(b[1] - a[1]) / 2) ** 2
    return 2 * 3440.065 * math.asin(min(1.0, math.sqrt(h)))


def words(route: str) -> list[str]:
    """The route's fixes and airways, without speeds, levels, DCT or anything after a slash."""
    out = []
    for raw in re.sub(r"[^A-Z0-9 /.]", " ", (route or "").upper()).split():
        tok = raw if _coord(raw) else raw.split("/", 1)[0]
        if not tok or tok in ("DCT", "SID", "STAR", "IFR", "VFR") or SPEED_LEVEL.match(tok) or tok.startswith("."):
            continue
        out.append(tok)
    return out


# ------------------------------------------------------------------------------------------------ navdata sources
class Navdata:
    """Fixes (waypoints, VORs, NDBs) by ident and airways by name. Subclasses fill fixes() and airway()."""
    name = ""

    def fixes(self, idents: set) -> dict:
        """{ident: [(lat, lon)]}"""
        return {}

    def airway(self, name: str) -> list:
        """The airway's legs: [((ident, lat, lon), (ident, lat, lon))]."""
        return []


class DfdNavdata(Navdata):
    name = "Navigraph"

    def __init__(self, path: Path):
        self.path = Path(path)

    def _q(self, sql: str, args: Iterable) -> list:
        from .procedures import _dfd_connect
        con = _dfd_connect(self.path)
        try:
            return con.execute(sql, tuple(args)).fetchall()
        except Exception as e:                        # a table this cycle's database hasn't got
            log.debug("DFD query failed: %s", e)
            return []
        finally:
            con.close()

    def fixes(self, idents: set) -> dict:
        ids = sorted(idents)
        if not ids:
            return {}
        marks = ",".join("?" * len(ids))
        found: dict = {}
        for table, col, la, lo in (("tbl_enroute_waypoints", "waypoint_identifier", "waypoint_latitude", "waypoint_longitude"),
                                   ("tbl_vhfnavaids", "vor_identifier", "vor_latitude", "vor_longitude"),
                                   ("tbl_enroute_ndbnavaids", "ndb_identifier", "ndb_latitude", "ndb_longitude")):
            for ident, a, b in self._q(f"SELECT {col}, {la}, {lo} FROM {table} WHERE {col} IN ({marks})", ids):
                if a is not None and b is not None:
                    found.setdefault(str(ident).strip(), []).append((float(a), float(b)))
        return found

    def airway(self, name: str) -> list:
        rows = self._q("SELECT seqno, waypoint_identifier, waypoint_latitude, waypoint_longitude, waypoint_description_code "
                       "FROM tbl_enroute_airways WHERE route_identifier = ? ORDER BY area_code, seqno", (name,))
        legs, prev = [], None
        for seq, ident, la, lo, desc in rows:
            if la is None or lo is None:
                prev = None
                continue
            here = (str(ident).strip(), float(la), float(lo))
            if prev is not None and _nm(prev[1:], here[1:]) < 1500:       # one airway's separate parts aren't joined
                legs.append((prev, here))
            prev = None if str(desc or "")[1:2] == "E" else here          # E: the end of this part of the airway
        return legs


class XPlaneNavdata(Navdata):
    """X-Plane's earth_*.dat files, read once into memory (they're too big to scan on every hover)."""
    name = "X-Plane"

    def __init__(self, files: dict):
        self.files = files                          # {"fix": Path, "nav": Path, "awy": Path}
        self._fix: Optional[dict] = None            # ident -> [(lat, lon, region)]
        self._awy: Optional[dict] = None            # airway -> [((ident, region), (ident, region))]
        self._lock = threading.Lock()

    def _load(self) -> tuple[dict, dict]:
        with self._lock:
            if self._fix is not None and self._awy is not None:
                return self._fix, self._awy
            fix: dict = {}
            for kind in ("fix", "nav"):
                p = self.files.get(kind)
                if not p:
                    continue
                with open(p, encoding="utf-8", errors="replace") as fh:
                    for line in fh:
                        parts = line.split()
                        try:
                            if kind == "nav":
                                if len(parts) < 10 or parts[0] not in ("2", "3"):     # NDBs and VORs
                                    continue
                                fix.setdefault(parts[7], []).append((float(parts[1]), float(parts[2]), parts[9]))
                            elif len(parts) >= 5 and parts[0][:1] in "-0123456789" and "." in parts[0]:
                                fix.setdefault(parts[2], []).append((float(parts[0]), float(parts[1]), parts[4]))
                        except ValueError:
                            continue
            awy: dict = {}
            p = self.files.get("awy")
            if p:
                with open(p, encoding="utf-8", errors="replace") as fh:
                    for line in fh:
                        parts = line.split()
                        if len(parts) < 11 or not parts[2].isdigit():
                            continue
                        a, b = (parts[0], parts[1]), (parts[3], parts[4])
                        for name in parts[10].split("-"):
                            awy.setdefault(name, []).append((a, b))
            self._fix, self._awy = fix, awy
            log.info("X-Plane navdata: %d fixes, %d airways", len(fix), len(awy))
            return fix, awy

    def fixes(self, idents: set) -> dict:
        fix = self._load()[0]
        return {i: [(c[0], c[1]) for c in fix[i]] for i in idents if i in fix}

    def airway(self, name: str) -> list:
        awy = self._load()[1]
        out = []
        for a, b in awy.get(name, []):
            pa, pb = self._at(*a), self._at(*b)
            if pa and pb:
                out.append(((a[0], *pa), (b[0], *pb)))
        return out

    def _at(self, ident: str, region: str) -> Optional[tuple]:
        fix = self._load()[0]
        c = [x for x in fix.get(ident, []) if x[2] == region] or fix.get(ident, [])
        return (c[0][0], c[0][1]) if c else None


def xplane_files(roots: list) -> Optional[dict]:
    """earth_fix/nav/awy.dat from an X-Plane install: Navigraph's in Custom Data first, else X-Plane's own."""
    for root in roots:
        for sub in (("Custom Data",), ("Resources", "default data")):
            d = Path(root).joinpath(*sub)
            files = {k: d / f"earth_{k}.dat" for k in ("fix", "nav", "awy")}
            if files["fix"].is_file():
                return {k: v for k, v in files.items() if v.is_file()}
    return None


# ------------------------------------------------------------------------------------------------ the route itself
def _pick(cands: list, prev, dest) -> Optional[tuple]:
    """Of several fixes with the same ident, the one that fits the route: closest to the last point, and not a
    detour (a fix of the same name on the other side of the world)."""
    if not cands:
        return None
    best = min(cands, key=lambda c: _nm(prev, c) if prev else 0)
    if prev and dest:
        direct = _nm(prev, dest)
        if _nm(prev, best) + _nm(best, dest) > 1.6 * direct + 400:
            return None
    return best


def _follow(legs: list, entry, exit_ident: str) -> list:
    """The fixes along an airway from entry ((ident, lat, lon)) to the fix named exit_ident, exit included."""
    def key(n):
        return n[0], round(n[1], 2), round(n[2], 2)
    nodes: dict = {}
    nbr: dict = {}
    for a, b in legs:
        ka, kb = key(a), key(b)
        nodes[ka], nodes[kb] = a, b
        nbr.setdefault(ka, []).append(kb)
        nbr.setdefault(kb, []).append(ka)
    starts = [k for k in nodes if k[0] == entry[0]]
    if not starts:
        return []
    start = min(starts, key=lambda k: _nm(entry[1:], nodes[k][1:]))
    if _nm(entry[1:], nodes[start][1:]) > 50:
        return []
    seen, queue = {start: None}, [start]
    for k in queue:                                   # breadth first: the airway is a line, so this is its one way
        if k[0] == exit_ident and k != start:
            path = []
            while k is not None and k != start:
                path.append(nodes[k])
                k = seen[k]
            return path[::-1]
        for n in nbr.get(k, []):
            if n not in seen:
                seen[n] = k
                queue.append(n)
    return []


def resolve(route: str, dep: Optional[tuple], arr: Optional[tuple], nav: Optional[Navdata]) -> list:
    """[[lat, lon, ident], ...] from the departure along the filed route to the destination (either end left out
    when its position isn't known)."""
    toks = words(route)
    idents = {t for t in toks if IDENT.match(t) and not _coord(t)}
    fixes = nav.fixes(idents) if nav and idents else {}
    out: list = []
    if dep:
        out.append([dep[0], dep[1], dep[2] if len(dep) > 2 else ""])
    i = 0
    while i < len(toks):
        tok, prev = toks[i], (out[-1][0], out[-1][1]) if out else None
        c = _coord(tok)
        if c:
            out.append([round(c[0], 4), round(c[1], 4), tok])
            i += 1
            continue
        nxt = toks[i + 1] if i + 1 < len(toks) else None
        if nav and out and nxt and AIRWAY.match(tok) and tok not in fixes:
            legs = nav.airway(tok)
            path = _follow(legs, (out[-1][2], out[-1][0], out[-1][1]), nxt) if legs else []
            if path:
                out.extend([round(p[1], 5), round(p[2], 5), p[0]] for p in path)
                i += 2                                # the exit fix came with the airway
                continue
        p = _pick(fixes.get(tok, []), prev, arr)
        if p:
            out.append([round(p[0], 5), round(p[1], 5), tok])
        i += 1
    if arr:
        if out and _nm(out[-1][:2], arr[:2]) < 1:
            out.pop()
        out.append([arr[0], arr[1], arr[2] if len(arr) > 2 else ""])
    return out


class RoutePlans:
    """Filed routes turned into points, kept a while (routes don't change often, and hovering goes back and forth)."""

    TTL_S = 600

    def __init__(self, xplane_roots: Optional[Callable[[], list]] = None, dfd_files: Optional[Callable[[], list]] = None):
        if xplane_roots is None:
            from .scenery import xplane_roots as default_roots
            xplane_roots = default_roots
        self.xplane_roots = xplane_roots
        self.dfd_files = dfd_files
        self._nav: Optional[Navdata] = None
        self._nav_at = 0.0
        self._cache: dict = {}
        self._lock = threading.Lock()

    def navdata(self) -> Optional[Navdata]:
        if self._nav_at and time.time() - self._nav_at < 3600:
            return self._nav
        nav: Optional[Navdata] = None
        try:
            from .procedures import DFD_FILES, find_dfd
            hit = find_dfd(self.dfd_files() if self.dfd_files else DFD_FILES)
            if hit is not None:
                nav = DfdNavdata(hit[0])
        except Exception:
            log.exception("Couldn't open Navigraph's navdata")
        if nav is None:
            try:
                files = xplane_files(self.xplane_roots())
                if files:
                    nav = XPlaneNavdata(files)
            except Exception:
                log.exception("Couldn't find X-Plane's navdata")
        self._nav, self._nav_at = nav, time.time()
        return nav

    def get(self, route: str, dep: Optional[tuple], arr: Optional[tuple]) -> dict:
        key = (route or "", dep, arr)
        with self._lock:
            hit = self._cache.get(key)
            if hit and time.time() - hit[0] < self.TTL_S:
                return hit[1]
        nav = self.navdata() if route else None
        try:
            pts = resolve(route, dep, arr, nav)
        except Exception:
            log.exception("Couldn't resolve the route %r", route[:80])
            pts = [list(p) for p in (dep, arr) if p]
        named = sum(1 for p in pts[1:-1] if p[2])
        res = {"points": pts, "fixes": named, "route": route or "", "source": nav.name if nav and named else None}
        with self._lock:
            self._cache[key] = (time.time(), res)
            if len(self._cache) > 500:
                self._cache.pop(next(iter(self._cache)))
        return res
