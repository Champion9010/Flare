"""Add-on airport scenery installed in the simulators: which airports you have scenery for, and from which package.

MSFS: each package in the Community folder (and add-ons bought in the Marketplace, in the Official folder) is read
for airport records in its BGL files; a package whose files can't be read (encrypted) is matched by the ICAO codes in
its name or title. X-Plane: each scenery pack in Custom Scenery lists its airports in Earth nav data/apt.dat.

Results are cached per package (by its files' modification times) in scenery.json, so a rescan is quick.
"""
from __future__ import annotations

import json
import logging
import os
import re
import struct
import sys
import threading
import time
from pathlib import Path
from typing import Callable, Iterable, Optional

from .geo import haversine_ft

log = logging.getLogger(__name__)

AIRPORT_SECTION = 0x3
MAX_BGL_FILES = 4000                     # per package (photo-scenery packages can have tens of thousands)
MAX_BGL_BYTES = 256 * 1024 * 1024
DEFAULT_PREFIXES = ("asobo-", "microsoft-", "fs-base", "fs-devmode", "fs20-", "fs24-", "fs2024-", "aeroplaneheaven-")
Known = Callable[[str], Optional[tuple]]     # icao -> (lat, lon) or None


# ------------------------------------------------------------------ BGL files
def _ident(v: int) -> str:
    """A packed BGL identifier (base 38: space, 0-9, A-Z) -> text."""
    out = []
    while v > 0:
        c = v % 38
        v //= 38
        out.append(" " if c == 0 else chr(48 + c - 2) if 2 <= c <= 11 else chr(65 + c - 12) if c >= 12 else "?")
    return "".join(reversed(out)).strip()


def _good(icao: str) -> bool:
    return bool(re.fullmatch(r"[A-Z0-9]{3,4}", icao)) and any(ch.isalpha() for ch in icao)


def bgl_airports(path: Path, known: Optional[Known] = None) -> list[tuple[str, float, float]]:
    """The airports a BGL file defines: [(icao, lat, lon)]. Empty if it has none or can't be read."""
    out: list[tuple[str, float, float]] = []
    try:
        size = path.stat().st_size
        if size < 0x38 or size > MAX_BGL_BYTES:
            return out
        with open(path, "rb") as f:
            head = f.read(0x38)
            if len(head) < 0x38 or head[0:2] != b"\x01\x02":
                return out
            n_sections = struct.unpack_from("<I", head, 0x14)[0]
            if n_sections > 5000:
                return out
            secs = f.read(20 * n_sections)
            for i in range(len(secs) // 20):
                kind, flag, n_sub, sub_off, _total = struct.unpack_from("<5I", secs, i * 20)
                if kind != AIRPORT_SECTION or n_sub > 100000:
                    continue
                entry = ((flag & 0x10000) | 0x40000) >> 0x0E          # 16 or 20 bytes per subsection
                f.seek(sub_off)
                subs = f.read(entry * n_sub)
                for j in range(len(subs) // entry):
                    e = subs[j * entry:(j + 1) * entry]
                    n_rec = struct.unpack_from("<I", e, 4)[0]
                    off, dsize = struct.unpack_from("<2I", e, entry - 8)
                    if off + dsize > size or n_rec > 10000:
                        continue
                    f.seek(off)
                    data = f.read(dsize)
                    pos = 0
                    for _ in range(n_rec):
                        if pos + 0x30 > len(data):
                            break
                        rsize = struct.unpack_from("<I", data, pos + 2)[0]
                        rec = _airport_record(data, pos, known)
                        if rec:
                            out.append(rec)
                        if rsize < 6:
                            break
                        pos += rsize
    except (OSError, struct.error):
        return out
    return out


def _airport_record(data: bytes, pos: int, known: Optional[Known]) -> Optional[tuple[str, float, float]]:
    lon_raw, lat_raw = struct.unpack_from("<2I", data, pos + 0x0C)
    lon = lon_raw * (360.0 / (3 * 0x10000000)) - 180.0
    lat = 90.0 - lat_raw * (180.0 / (2 * 0x10000000))
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    raw = struct.unpack_from("<I", data, pos + 0x28)[0]
    cands = [c for c in (_ident(raw), _ident(raw >> 5)) if _good(c)]
    if not cands:
        return None
    if known is not None:                       # the reading that's a real airport near where the record says
        for c in cands:
            p = known(c)
            if p and haversine_ft(lat, lon, p[0], p[1]) < 30 * 6076.12:
                return c, round(lat, 5), round(lon, 5)
    return cands[0], round(lat, 5), round(lon, 5)


# ------------------------------------------------------------------ packages
def _manifest(pkg: Path) -> dict:
    try:
        m = json.loads((pkg / "manifest.json").read_text(encoding="utf-8-sig", errors="replace"))
        return m if isinstance(m, dict) else {}
    except (OSError, ValueError):
        return {}


def _name_icaos(text: str, known: Optional[Known]) -> list[str]:
    """ICAO codes in a package's name or title ("flytampa-egll-heathrow", "LFPG Paris CDG"): real airports only."""
    if known is None:
        return []
    out = []
    for tok in re.split(r"[^A-Za-z0-9]+", text or ""):
        t = tok.upper()
        if len(t) == 4 and t.isalpha() and t not in out and known(t):
            out.append(t)
    return out


def scan_msfs_package(pkg: Path, known: Optional[Known] = None) -> Optional[dict]:
    """{name, title, creator, airports: [{icao, lat, lon}], how} for a scenery package, or None for other packages."""
    m = _manifest(pkg)
    ctype = str(m.get("content_type") or "").upper()
    if ctype and ctype not in ("SCENERY", "AIRPORT", "MISC", "CUSTOM", "CORE"):
        return None
    title, creator = str(m.get("title") or pkg.name)[:120], str(m.get("creator") or "")[:80]
    found: dict = {}
    n = 0
    for root, _dirs, files in os.walk(pkg):
        for fn in files:
            if not fn.lower().endswith(".bgl"):
                continue
            n += 1
            if n > MAX_BGL_FILES:
                break
            for icao, lat, lon in bgl_airports(Path(root) / fn, known):
                found.setdefault(icao, {"icao": icao, "lat": lat, "lon": lon})
        if n > MAX_BGL_FILES:
            break
    how = "files"
    if not found:
        if n == 0 and not ctype:
            return None
        how = "name"
        for icao in _name_icaos(f"{pkg.name} {title}", known):
            p = known(icao) if known else None
            found[icao] = {"icao": icao, "lat": p[0] if p else None, "lon": p[1] if p else None}
    if not found:
        return None
    return {"name": pkg.name, "title": title, "creator": creator, "airports": sorted(found.values(), key=lambda a: a["icao"]),
            "how": how}


def apt_dat_airports(path: Path) -> list[dict]:
    """Airports in an X-Plane apt.dat: [{icao, name, lat, lon}]."""
    out: list[dict] = []
    cur: Optional[dict] = None
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                parts = line.split()
                if not parts:
                    continue
                code = parts[0]
                if code in ("1", "16", "17") and len(parts) >= 5:
                    cur = {"icao": parts[4].upper()[:7], "name": " ".join(parts[5:])[:80], "lat": None, "lon": None}
                    out.append(cur)
                elif cur is not None and code == "1302" and len(parts) >= 3:
                    key, val = parts[1], parts[2]
                    if key == "icao_code" and _good(val.upper()):
                        cur["icao"] = val.upper()
                    elif key in ("datum_lat", "datum_lon"):
                        try:
                            cur["lat" if key == "datum_lat" else "lon"] = round(float(val), 5)
                        except ValueError:
                            pass
                elif cur is not None and code == "100" and len(parts) >= 11 and cur["lat"] is None:
                    try:
                        cur["lat"], cur["lon"] = round(float(parts[9]), 5), round(float(parts[10]), 5)
                    except ValueError:
                        pass
                elif code == "99":
                    break
    except OSError:
        return []
    return out


def scan_xplane_pack(pack: Path) -> Optional[dict]:
    apt = pack / "Earth nav data" / "apt.dat"
    if not apt.is_file():
        return None
    airports = [a for a in apt_dat_airports(apt) if _good(a["icao"])]
    if not airports:
        return None
    return {"name": pack.name, "title": pack.name[:120], "creator": "", "airports": airports, "how": "files"}


# ------------------------------------------------------------------ where the simulators keep scenery
def msfs_folders(communities: Iterable[dict]) -> list[tuple[str, Path, bool]]:
    """(sim, folder holding packages, is the Official folder) for each MSFS install."""
    out = []
    for c in communities:
        com = Path(c["path"])
        out.append((c["sim"], com, False))
        off = com.parent / "Official"
        for sub in ("OneStore", "Steam"):
            if (off / sub).is_dir():
                out.append((c["sim"], off / sub, True))
    return out


def xplane_roots() -> list[Path]:
    """X-Plane installs, from the x-plane_install_*.txt files X-Plane writes."""
    if sys.platform == "win32":
        base = [Path(os.environ.get("LOCALAPPDATA", ""))]
    elif sys.platform == "darwin":
        base = [Path.home() / "Library" / "Preferences"]
    else:
        base = [Path.home() / ".x-plane"]
    out: list[Path] = []
    for b in base:
        for v in ("12", "11", "10"):
            try:
                lines = (b / f"x-plane_install_{v}.txt").read_text(encoding="utf-8", errors="replace").splitlines()
            except OSError:
                continue
            for ln in lines:
                p = Path(ln.strip())
                if ln.strip() and (p / "Custom Scenery").is_dir() and p not in out:
                    out.append(p)
    return out


def _stamp(pkg: Path, xplane: bool) -> float:
    files = [pkg / "Earth nav data" / "apt.dat"] if xplane else [pkg / "manifest.json", pkg / "layout.json"]
    st = 0.0
    for f in files + [pkg]:
        try:
            st = max(st, f.stat().st_mtime)
        except OSError:
            pass
    return round(st, 1)


# ------------------------------------------------------------------ the scanner
class Scenery:
    """Scans in the background and keeps the result: which airports have add-on scenery."""

    def __init__(self, home: Path, communities: Callable[[], list], known: Callable[[], Optional[Known]] = lambda: None,
                 xplane: Optional[Callable[[], list]] = None, publish: Optional[Callable[[str, dict], None]] = None):
        self.path = home / "scenery.json"
        self.communities, self.known, self.xplane = communities, known, xplane or xplane_roots
        self.publish = publish or (lambda ev, data: None)
        self.status = "idle"
        self._lock = threading.Lock()
        self.data: dict = {"packages": [], "scanned_at": None, "cache": {}}
        try:
            d = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(d, dict) and isinstance(d.get("packages"), list):
                self.data = {"packages": d["packages"], "scanned_at": d.get("scanned_at"), "cache": d.get("cache") or {}}
        except (OSError, ValueError):
            pass

    def airports(self) -> dict:
        """{ICAO: [{title, creator, sim}]} for every airport with add-on scenery."""
        out: dict = {}
        for p in self.data["packages"]:
            for a in p.get("airports") or []:
                out.setdefault(a["icao"], []).append({"title": p["title"], "creator": p.get("creator") or "", "sim": p["sim"],
                                                      "lat": a.get("lat"), "lon": a.get("lon")})
        return out

    def info(self) -> dict:
        pk = self.data["packages"]
        return {"status": self.status, "scanned_at": self.data["scanned_at"], "packages": [
            {k: p.get(k) for k in ("name", "title", "creator", "sim", "how")} | {"airports": [a["icao"] for a in p["airports"]]}
            for p in pk], "airports": self.airports(), "n_airports": len({a["icao"] for p in pk for a in p["airports"]})}

    def scan_async(self) -> None:
        if self.status == "scanning":
            return
        self.status = "scanning"
        threading.Thread(target=self.scan, daemon=True, name="flare-scenery").start()

    def scan(self) -> dict:
        self.status = "scanning"
        t0 = time.time()
        try:
            known = self.known()
            cache: dict = self.data.get("cache") or {}
            new_cache: dict = {}
            packages: list = []
            places: list = []
            try:
                places += [(sim, folder, off, False) for sim, folder, off in msfs_folders(self.communities())]
            except Exception:
                log.exception("Couldn't find the MSFS Community folder")
            try:
                places += [(f"X-Plane {self._xp_version(r)}".strip(), r / "Custom Scenery", False, True) for r in self.xplane()]
            except Exception:
                log.exception("Couldn't find X-Plane")
            for sim, folder, official, xp in places:
                try:
                    pkgs = sorted(p for p in folder.iterdir() if p.is_dir())
                except OSError:
                    continue
                for pkg in pkgs:
                    if official and pkg.name.lower().startswith(DEFAULT_PREFIXES):
                        continue                          # the sim's own airports, not add-ons
                    key, st = str(pkg), _stamp(pkg, xp)
                    hit = cache.get(key)
                    if hit and hit.get("stamp") == st and hit.get("known") == bool(known):
                        res = hit.get("result")
                    else:
                        try:
                            res = scan_xplane_pack(pkg) if xp else scan_msfs_package(pkg, known)
                        except Exception:
                            log.exception("Couldn't read scenery package %s", pkg)
                            res = None
                    new_cache[key] = {"stamp": st, "known": bool(known), "result": res}
                    if res:
                        packages.append({**res, "sim": sim})
            with self._lock:
                self.data = {"packages": packages, "scanned_at": time.time(), "cache": new_cache}
                try:
                    tmp = self.path.with_suffix(".tmp")
                    tmp.write_text(json.dumps(self.data), encoding="utf-8")
                    tmp.replace(self.path)
                except OSError:
                    log.exception("Couldn't save the scenery list")
            n = len({a["icao"] for p in packages for a in p["airports"]})
            log.info("Scenery: %d airports in %d packages (%.1f s)", n, len(packages), time.time() - t0)
        finally:
            self.status = "done"
        info = self.info()
        self.publish("scenery", {"status": "done", "n_airports": info["n_airports"]})
        return info

    @staticmethod
    def _xp_version(root: Path) -> str:
        m = re.search(r"(\d{2})", root.name)
        return m.group(1) if m else ""


def known_from(runways: Callable[[], object], vatspy: Callable[[], object] = lambda: None) -> Callable[[], Optional[Known]]:
    """A lookup of real airports' positions (from the runway database, else the VATSpy airport list), built once
    per database."""
    memo: dict = {}

    def get() -> Optional[Known]:
        db = runways()
        ends = getattr(db, "ends", None) or []
        if memo.get("db") is not db or memo.get("n") != len(ends):
            idx: dict = {}
            for e in ends:
                idx.setdefault(e.airport, []).append((e.lat, e.lon))
            memo.update(db=db, n=len(ends), idx={k: (sum(p[0] for p in v) / len(v), sum(p[1] for p in v) / len(v))
                                                 for k, v in idx.items()})
        idx = memo["idx"]
        try:
            spy = getattr(vatspy(), "airports", None) or {}
        except Exception:
            spy = {}
        if not idx and not spy:
            return None

        def known(icao: str):
            p = idx.get(icao)
            if p:
                return p
            a = spy.get(icao)
            return (a[0], a[1]) if a else None
        return known
    return get
