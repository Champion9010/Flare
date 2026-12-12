"""Add-on airport scenery installed in the simulators: which airports you have scenery for, and from which package.

MSFS: each package the user added to the Community folder is read for airport records in its BGL files; a package
whose files can't be read (encrypted) is matched by the ICAO codes in its name or title. The sim's own Official folder
isn't read, and packages that cover the whole world (navdata, AIRAC updates, global airport packs) aren't add-on
scenery, so they're left out. X-Plane: each scenery pack in Custom Scenery lists its airports in Earth nav data/apt.dat.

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
MAX_BGL_FILES = 6000                     # read per package (photo-scenery packages can have tens of thousands)
MAX_BGL_LIST = 200000                    # listed per package; the likeliest airport files are read first
SCAN_VERSION = 3                         # bump to rescan every package when the way packages are read changes
MAX_BGL_BYTES = 256 * 1024 * 1024
MAX_PACKAGE_AIRPORTS = 400              # more than this in one package: world data (navdata), not add-on scenery
NOT_SCENERY = re.compile(r"navdata|nav-data|navigraph|airac|fs-base|asobo-|microsoft-|fs20-|fs24-|fs2024-"
                         r"|flare-|generic-?airports|global-?airports|ai-?traffic|fsltl"
                         r"|exclusion|removal|xpguard|bars-|-bars\b|^bars$", re.I)   # light/object removers, not airports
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
                    off, dsize = struct.unpack_from("<2I", e, entry - 8)
                    if off + dsize > size or dsize > 64 * 1024 * 1024:
                        continue
                    f.seek(off)
                    data = f.read(dsize)
                    pos = 0
                    # every record in the subsection, by walking the record sizes (the record count sits at a
                    # different place in 16- and 20-byte subsection entries, so it isn't relied on)
                    for _ in range(100000):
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


def _walk(top: Path):
    """os.walk that follows linked folders (add-on linkers link scenery in) without going round in circles."""
    seen: set = set()
    for root, dirs, files in os.walk(top, followlinks=True):
        try:
            real = os.path.realpath(root)
        except OSError:
            real = root
        if real in seen:
            dirs[:] = []
            continue
        seen.add(real)
        yield root, dirs, files


_AIRPORTISH = re.compile(r"airport|apt|cvx", re.I)


def _bgl_files(pkg: Path) -> list[Path]:
    """The package's BGL files, the ones likeliest to hold the airport first."""
    out: list[Path] = []
    for root, _dirs, files in _walk(pkg):
        for fn in files:
            if fn.lower().endswith(".bgl"):
                out.append(Path(root) / fn)
                if len(out) >= MAX_BGL_LIST:
                    break
        if len(out) >= MAX_BGL_LIST:
            break
    if len(out) > MAX_BGL_FILES:
        out.sort(key=lambda p: (not _AIRPORTISH.search(str(p.relative_to(pkg))), len(p.parts), str(p)))
    return out


def scan_msfs_package(pkg: Path, known: Optional[Known] = None) -> Optional[dict]:
    """{name, title, creator, airports: [{icao, lat, lon}], how} for a scenery package, or None for other packages."""
    m = _manifest(pkg)
    if NOT_SCENERY.search(pkg.name) or NOT_SCENERY.search(str(m.get("title") or "")):
        return None
    ctype = str(m.get("content_type") or "").upper()
    if ctype and ctype not in ("SCENERY", "AIRPORT", "MISC", "CUSTOM", "CORE"):
        return None
    title, creator = str(m.get("title") or pkg.name)[:120], str(m.get("creator") or "")[:80]
    found: dict = {}
    bgls = _bgl_files(pkg)
    for f in bgls[:MAX_BGL_FILES]:
        for icao, lat, lon in bgl_airports(f, known):
            found.setdefault(icao, {"icao": icao, "lat": lat, "lon": lon})
    how = "files"
    if not found:
        if not bgls and not ctype:
            return None
        # the files can't be read (Marketplace packages are encrypted): the ICAO codes in the package's name or
        # title, else in the names of its BGL files and their folders ("LOWI_airport.bgl", "scenery/lowi/...")
        how = "name"
        icaos = _name_icaos(f"{pkg.name} {title}", known)
        if not icaos:
            names = " ".join({str(f.relative_to(pkg).with_suffix("")) for f in bgls[:MAX_BGL_FILES]})
            if not bgls:                     # no BGL files (MSFS 2024 packages): the names of its scenery folders
                sc = _child(pkg, "scenery")
                names = " ".join(os.path.relpath(r, pkg) for r, _d, _f in _walk(sc)) if sc and sc.is_dir() else ""
            icaos = _name_icaos(names, known)[:10]
        for icao in icaos:
            p = known(icao) if known else None
            found[icao] = {"icao": icao, "lat": p[0] if p else None, "lon": p[1] if p else None}
    if not found or len(found) > MAX_PACKAGE_AIRPORTS:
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


def _child(folder: Path, name: str) -> Optional[Path]:
    """folder/name, whatever the case of its letters ("Earth Nav Data" on a case-sensitive disk)."""
    p = folder / name
    if p.exists():
        return p
    try:
        for c in folder.iterdir():
            if c.name.lower() == name.lower():
                return c
    except OSError:
        pass
    return None


def _apt_dat(pack: Path) -> Optional[Path]:
    end = _child(pack, "Earth nav data")
    apt = _child(end, "apt.dat") if end else None
    return apt if apt and apt.is_file() else None


def scan_xplane_pack(pack: Path) -> Optional[dict]:
    if pack.name.lower() == "global airports":       # X-Plane's own airports, not an add-on
        return None
    apt = _apt_dat(pack)
    if apt is None:
        return None
    airports = [a for a in apt_dat_airports(apt) if _good(a["icao"])]
    if not airports:
        return None
    return {"name": pack.name, "title": pack.name[:120], "creator": "", "airports": airports, "how": "files"}


# ------------------------------------------------------------------ where the simulators keep scenery
def msfs_folders(communities: Iterable[dict]) -> list[tuple[str, Path]]:
    """(sim, Community folder) for each MSFS install, and the Community2024 folder beside it (MSFS 2024 reads that
    one too, so a Packages folder shared by both sims can keep 2024-only add-ons apart). Only the Community folders:
    that's where the user's own add-ons go; the Official folder holds the sim's own content."""
    out: list[tuple[str, Path]] = []
    seen: set = set()
    for c in communities:
        com = Path(c["path"])
        cands = [(c["sim"], com)]
        try:
            cands += [("MSFS 2024", p) for p in com.parent.iterdir()
                      if p.is_dir() and p.name.lower() == "community2024" and p != com]
        except OSError:
            pass
        for sim, f in cands:
            key = os.path.normcase(str(f))
            if key not in seen:
                seen.add(key)
                out.append((sim, f))
    return out


def msfs_packages(folder: Path, depth: int = 4) -> list[Path]:
    """The packages in a Community folder, including those kept in folders of their own, however the user sorts
    them ("Community/Airports/Europe/UK/flytampa-egll"); a folder without a manifest.json is only looked into."""
    out: list[Path] = []
    try:
        kids = sorted(p for p in folder.iterdir() if p.is_dir())
    except OSError:
        return out
    for p in kids:
        if (p / "manifest.json").is_file():
            out.append(p)
        elif depth > 1:
            out += msfs_packages(p, depth - 1)
    return out


def xplane_packs(root: Path) -> list[Path]:
    """X-Plane's scenery packs: each folder in Custom Scenery, and each pack scenery_packs.ini lists elsewhere
    (scenery kept on another disk)."""
    cs = root / "Custom Scenery"
    out: list[Path] = []
    try:
        out = sorted(p for p in cs.iterdir() if p.is_dir())
    except OSError:
        pass
    try:
        lines = (cs / "scenery_packs.ini").read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        lines = []
    seen = {os.path.normcase(str(p)) for p in out}
    for ln in lines:
        m = re.match(r"\s*SCENERY_PACK\s+(.+?)\s*$", ln)
        if not m:
            continue
        raw = m.group(1).rstrip("/\\")
        if raw.startswith("*"):                  # *GLOBAL_AIRPORTS*: X-Plane's own
            continue
        if re.match(r"^/[A-Za-z]:", raw):        # "/D:/X-Plane Scenery/...": a drive letter after a slash
            raw = raw[1:]
        p = Path(raw)
        if not p.is_absolute():
            p = root / p
        key = os.path.normcase(str(p))
        if key not in seen and p.is_dir():
            seen.add(key)
            out.append(p)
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
    files = [_apt_dat(pkg) or pkg] if xplane else [pkg / "manifest.json", pkg / "layout.json"]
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
        self._again = False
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
        with self._lock:
            if self.status == "scanning":
                self._again = True                # something changed mid-scan: scan once more after it
                return
            self.status = "scanning"

        def run():
            while True:
                self._again = False
                self.scan()
                if not self._again:
                    break
        threading.Thread(target=run, daemon=True, name="flare-scenery").start()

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
                places += [(sim, folder, False) for sim, folder in msfs_folders(self.communities())]
            except Exception:
                log.exception("Couldn't find the MSFS Community folder")
            try:
                places += [(f"X-Plane {self._xp_version(r)}".strip(), r, True) for r in self.xplane()]
            except Exception:
                log.exception("Couldn't find X-Plane")
            for sim, folder, xp in places:
                try:
                    pkgs = xplane_packs(folder) if xp else msfs_packages(folder)
                except OSError:
                    continue
                for pkg in pkgs:
                    key, st = str(pkg), _stamp(pkg, xp)
                    hit = cache.get(key)
                    if hit and hit.get("stamp") == st and hit.get("known") == bool(known) and hit.get("v") == SCAN_VERSION:
                        res = hit.get("result")
                    else:
                        try:
                            res = scan_xplane_pack(pkg) if xp else scan_msfs_package(pkg, known)
                        except Exception:
                            log.exception("Couldn't read scenery package %s", pkg)
                            res = None
                    new_cache[key] = {"stamp": st, "known": bool(known), "v": SCAN_VERSION, "result": res}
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
