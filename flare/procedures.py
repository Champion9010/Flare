"""STARs, their transitions and approach transitions (VIA) from the AIRAC navdata, to draw on the map.

Where they come from, in order (like missed.py):
- MSFS: the sim's own navdata (its AIRAC, or Navigraph's when that's installed), asked for over SimConnect
  (see sources/simconnect.py, "procedures"). Every leg comes with its fix's position.
- X-Plane: the CIFP files X-Plane ships (Custom Data/CIFP when Navigraph's data is installed, else
  Resources/default data/CIFP), with the fixes' positions from earth_fix.dat and earth_nav.dat next to them.
  These also serve MSFS pilots who have X-Plane installed when MSFS isn't running yet.

An airport's data, as get() returns it:
  {"icao", "source", "stars": [{"name", "common": [pt], "runways": {"12": [pt], "12B": [pt]}, "trans": {"ALESO": [pt]}}],
   "approaches": [{"name": "ILS 12", "kind": "ILS", "runway": "12", "final": [pt], "vias": {"BIG": [pt]}}]}
where pt is [ident, lat, lon]. build() turns the STAR, TRANS, VIA and runway a pilot picked into the
"procedures" entries the map draws.
"""
from __future__ import annotations

import logging
import re
import threading
import time
from pathlib import Path
from typing import Any, Callable, Iterable, Optional

from .missed import CIFP_KIND, PREFERENCE, SIM_DESIGNATOR, SIM_KIND

log = logging.getLogger(__name__)

RWY_TRANS = re.compile(r"^RW(\d{2})([LRCB]?)$")
# leg types without a fix of their own (heading/course to an altitude, a manual termination...)
SIM_NO_FIX = {2, 8, 11, 19, 22}             # CA, FA, FM, VA, VM (SimConnect leg TYPE)


def _rwy(num: int, des: int) -> Optional[str]:
    return f"{num:02d}{SIM_DESIGNATOR.get(des, '')}" if 0 < (num or 0) <= 36 else None


def _push(out: list, ident: str, lat: Optional[float], lon: Optional[float]) -> None:
    """Add a fix to a leg list, skipping fixes without a position and repeats (holds, IF after a TF)."""
    if lat is None or lon is None or (abs(lat) < 1e-9 and abs(lon) < 1e-9):
        return
    p = [ident or "", round(lat, 6), round(lon, 6)]
    if out and out[-1][0] == p[0] and abs(out[-1][1] - p[1]) < 1e-4 and abs(out[-1][2] - p[2]) < 1e-4:
        return
    out.append(p)


def _join(*parts: list) -> list:
    out: list = []
    for part in parts:
        for p in part or []:
            _push(out, p[0], p[1], p[2])
    return out


# ---------------------------------------------------------------------------------------------------------- MSFS
def from_sim(res: dict) -> dict:
    """SimConnect's answer to "procedures" ({arrivals, approaches} with legs) in get()'s shape."""
    def legs(rows: list, stop_at_map: bool = False) -> list:
        out: list = []
        for leg in rows or []:
            if leg.get("type") not in SIM_NO_FIX:
                _push(out, leg.get("ident") or "", leg.get("lat"), leg.get("lon"))
            if stop_at_map and leg.get("map"):
                break
        return out

    stars = []
    for a in res.get("arrivals") or []:
        if not a.get("name"):
            continue
        rw: dict = {}
        for t in a.get("runways") or []:
            r = _rwy(t.get("number") or 0, t.get("designator") or 0)
            if r:
                rw[r] = legs(t.get("legs"))
        stars.append({"name": a["name"], "common": legs(a.get("legs")), "runways": rw,
                      "trans": {t["name"]: legs(t.get("legs")) for t in a.get("trans") or [] if t.get("name")}})
    apps = []
    for ap in res.get("approaches") or []:
        kind = SIM_KIND.get(ap.get("type"), "Approach")
        rwy = _rwy(ap.get("runway") or 0, ap.get("designator") or 0)
        suffix = chr(ap["suffix"]) if 65 <= (ap.get("suffix") or 0) <= 90 else ""
        apps.append({"name": " ".join(x for x in (kind, suffix, rwy or "") if x), "kind": kind, "runway": rwy,
                     "final": legs(ap.get("final"), stop_at_map=True),
                     "vias": {t["name"]: legs(t.get("legs")) for t in ap.get("transitions") or [] if t.get("name")}})
    return {"stars": stars, "approaches": apps}


# ------------------------------------------------------------------------------------------------------- X-Plane
def _dms(s: str) -> Optional[float]:
    """A CIFP coordinate: N25475472 (DDMMSSss) or W080165790 (DDDMMSSss)."""
    s = (s or "").strip()
    m = re.fullmatch(r"([NSEW])(\d{2,3})(\d{2})(\d{2})(\d{2})", s)
    if not m:
        return None
    v = int(m.group(2)) + int(m.group(3)) / 60 + (int(m.group(4)) + int(m.group(5)) / 100) / 3600
    return -v if m.group(1) in "SW" else v


def parse_cifp_procs(text: str) -> dict:
    """The STARs, approaches and runway thresholds in an X-Plane CIFP airport file, with fixes not yet placed:
    {"stars": [...], "approaches": [...], "runways": {"RW12": (lat, lon)}} where each leg point is
    [ident, region, section, subsection] (see place())."""
    stars: dict = {}
    apps: dict = {}
    runways: dict = {}
    for line in text.splitlines():
        head, _, rest = line.partition(":")
        if head == "RWY":
            parts = rest.rstrip(";\r\n").split(";")
            ident = parts[0].split(",")[0].strip()
            if len(parts) > 1:
                ll = parts[1].split(",")
                la, lo = _dms(ll[0]) if ll else None, _dms(ll[1]) if len(ll) > 1 else None
                if la is not None and lo is not None:
                    runways[ident] = (la, lo)
            continue
        if head not in ("STAR", "APPCH"):
            continue
        raw = rest.rstrip(";\r\n").split(",")
        if len(raw) < 12:
            continue
        f = [x.strip() for x in raw]
        rtype, pid, trans, fix = f[1], f[2], f[3], f[4]
        leg = [fix, f[5], f[6], f[7], raw[8] if len(raw) > 8 else "", f[11]]
        if head == "STAR":
            st = stars.setdefault(pid, {"name": pid, "common": [], "runways": {}, "trans": {}})
            m = RWY_TRANS.match(trans)
            if not trans or trans == "ALL":
                st["common"].append(leg)
            elif m:
                st["runways"].setdefault(m.group(1) + m.group(2), []).append(leg)
            else:
                st["trans"].setdefault(trans, []).append(leg)
        else:
            ap = apps.setdefault(pid, {"pid": pid, "kind": rtype, "final": [], "vias": {}})
            if rtype == "A":                       # an approach transition (VIA)
                if trans:
                    ap["vias"].setdefault(trans, []).append(leg)
            else:
                ap["kind"] = rtype
                ap["final"].append(leg)
    out_apps = []
    for ap in apps.values():
        final = ap["final"]
        if not final:                              # transitions to an approach that isn't in the file
            continue
        # up to the missed approach point: the leg flagged M in the 4th character of the description
        end = next((i + 1 for i, l in enumerate(final) if len(l[4]) >= 4 and l[4][3] == "M"), None)
        m = re.match(r"^[A-Z](\d{2}[LRC]?)-?([A-Z])?$", ap["pid"])
        rwy = m.group(1) if m else None
        kind = CIFP_KIND.get(ap["kind"], ap["kind"])
        name = kind + (f" {m.group(2)}" if m and m.group(2) else "")
        out_apps.append({"name": f"{name} {rwy}" if rwy else f"{name} ({ap['pid']})", "kind": kind, "runway": rwy,
                         "final": final[:end] if end else final, "vias": ap["vias"]})
    return {"stars": list(stars.values()), "approaches": out_apps, "runways": runways}


def _navdata_files(cifp: Path) -> list[Path]:
    """earth_fix.dat and earth_nav.dat next to a CIFP folder, then X-Plane's own as a fallback."""
    base = cifp.parent.parent                       # .../Custom Data or .../Resources/default data
    root = base.parent if base.name == "Custom Data" else base.parent.parent
    dirs = [base, root / "Custom Data", root / "Resources" / "default data"]
    out: list[Path] = []
    for name in ("earth_fix.dat", "earth_nav.dat"):
        p = next((d / name for d in dirs if (d / name).is_file()), None)
        if p is not None:
            out.append(p)
    return out


def find_fixes(files: Iterable[Path], idents: set) -> dict:
    """Every position of the named fixes in X-Plane's earth_fix.dat / earth_nav.dat: {ident: [(lat, lon, area, region)]}."""
    found: dict = {}
    for path in files:
        nav = path.name.lower().startswith("earth_nav")
        with open(path, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                parts = line.split()
                if nav:
                    if len(parts) < 10 or parts[0] not in ("2", "3", "12", "13") or parts[7] not in idents:
                        continue
                    ident, la, lo, area, region = parts[7], parts[1], parts[2], parts[8], parts[9]
                else:
                    if len(parts) < 5 or parts[2] not in idents:
                        continue
                    ident, la, lo, area, region = parts[2], parts[0], parts[1], parts[3], parts[4]
                try:
                    found.setdefault(ident, []).append((float(la), float(lo), area, region))
                except ValueError:
                    continue
    return found


def place(parsed: dict, icao: str, fixes: dict) -> dict:
    """parse_cifp_procs()'s legs with positions: runways from the CIFP's own RWY lines, the rest from the fix files
    (the one in the leg's region, in this airport's terminal area first, then the closest to the airport)."""
    rw = parsed.get("runways") or {}
    if rw:
        alat, alon = sum(v[0] for v in rw.values()) / len(rw), sum(v[1] for v in rw.values()) / len(rw)
    else:
        alat = alon = None

    def where(leg) -> Optional[tuple]:
        ident, region = leg[0], leg[1]
        if not ident:
            return None
        if ident in rw:
            return rw[ident]
        cands = fixes.get(ident) or []
        cands = [c for c in cands if c[3] == region] or cands
        if not cands:
            return None
        local = [c for c in cands if c[2] == icao]
        cands = local or cands
        if alat is not None:
            cands = sorted(cands, key=lambda c: (c[0] - alat) ** 2 + ((c[1] - alon) * 0.8) ** 2)
        return cands[0][0], cands[0][1]

    def legs(rows: list) -> list:
        out: list = []
        for leg in rows:
            p = where(leg)
            if p:
                _push(out, leg[0], p[0], p[1])
        return out

    stars = [{"name": s["name"], "common": legs(s["common"]),
              "runways": {k: legs(v) for k, v in s["runways"].items()},
              "trans": {k: legs(v) for k, v in s["trans"].items()}} for s in parsed["stars"]]
    apps = [{**{k: a[k] for k in ("name", "kind", "runway")}, "final": legs(a["final"]),
             "vias": {k: legs(v) for k, v in a["vias"].items()}} for a in parsed["approaches"]]
    return {"stars": stars, "approaches": apps}


def idents_in(parsed: dict) -> set:
    rows = [leg for s in parsed["stars"] for part in [s["common"], *s["runways"].values(), *s["trans"].values()] for leg in part]
    rows += [leg for a in parsed["approaches"] for part in [a["final"], *a["vias"].values()] for leg in part]
    return {leg[0] for leg in rows if leg[0]}


def from_cifp(cifp: Path, icao: str) -> dict:
    parsed = parse_cifp_procs(cifp.read_text(encoding="utf-8", errors="replace"))
    fixes = find_fixes(_navdata_files(cifp), idents_in(parsed) - set(parsed["runways"]))
    return place(parsed, icao, fixes)


# ------------------------------------------------------------------------------------------------ picking & drawing
def _runway_key(table: dict, rwy: str) -> Optional[str]:
    """The runway transition for a runway: 12L, else 12B (both parallels), else 12."""
    rwy = (rwy or "").upper().removeprefix("RW")
    if not rwy:
        return None
    for k in (rwy, rwy[:2] + "B", rwy[:2]):
        if k in table:
            return k
    return None


def summary(data: dict, runway: Optional[str] = None) -> dict:
    """The names for the form's lists: STARs (with the runways and transitions each serves), approaches with their VIAs."""
    stars = [{"name": s["name"], "runways": sorted(s["runways"]), "trans": sorted(s["trans"]),
              "for_runway": bool(not runway or not s["runways"] or _runway_key(s["runways"], runway))} for s in data.get("stars") or []]
    apps = [{"name": a["name"], "kind": a["kind"], "runway": a["runway"], "vias": sorted(a["vias"])} for a in data.get("approaches") or []]
    return {"stars": sorted(stars, key=lambda s: s["name"]), "approaches": sorted(apps, key=lambda a: (a["runway"] or "~", a["name"]))}


def best_approach(data: dict, runway: Optional[str], via: str = "") -> Optional[dict]:
    """The approach to the runway you'd most likely fly: one with your VIA when you gave one, precision first."""
    rw = (runway or "").upper().removeprefix("RW")
    if not rw:
        return None
    cands = [a for a in data.get("approaches") or [] if a.get("runway") == rw and len(a.get("final") or []) >= 2]
    if via:
        cands = [a for a in cands if via in a["vias"]] or cands
    order: dict[Any, int] = {k: i for i, k in enumerate(PREFERENCE)}
    return min(cands, key=lambda a: (0 if via in a["vias"] else 1, order.get(a["kind"], 99), a["name"])) if cands else None


def build(data: dict, star: str, trans: str = "", runway: str = "", via: str = "") -> list[dict]:
    """The map's entries for what the pilot picked: the STAR (its transition, the common part and the runway's
    part) and the approach (the VIA, then the final approach to the runway). Each is {kind, name, points, src}."""
    out = []
    s = next((x for x in data.get("stars") or [] if x["name"] == star), None) if star else None
    if s:
        rk = _runway_key(s["runways"], runway)
        pts = _join(s["trans"].get(trans) if trans else None, s["common"], s["runways"].get(rk) if rk else None)
        if len(pts) >= 2:
            out.append({"kind": "star", "name": star, "points": pts, "src": "airac",
                        **({"trans": trans} if trans and trans in s["trans"] else {})})
    a = best_approach(data, runway, via)
    if a:
        has_via = bool(via and via in a["vias"])
        pts = _join(a["vias"][via] if has_via else None, a["final"])
        if len(pts) >= 2:
            out.append({"kind": "app", "name": a["name"] + (f" via {via}" if has_via else ""), "points": pts, "src": "airac"})
    return out


class Procedures:
    """Each airport's STARs and approaches, kept once found."""

    def __init__(self, sim_command: Callable[..., dict], sim_name: Callable[[], str],
                 xplane_roots: Optional[Callable[[], list]] = None):
        self.sim_command, self.sim_name = sim_command, sim_name
        if xplane_roots is None:
            from .scenery import xplane_roots as default_roots
            xplane_roots = default_roots
        self.xplane_roots: Callable[[], list] = xplane_roots
        self._cache: dict = {}
        self._lock = threading.Lock()

    def get(self, icao: str) -> dict:
        icao = (icao or "").strip().upper()
        empty = {"icao": icao, "stars": [], "approaches": [], "source": None}
        if not re.fullmatch(r"[A-Z0-9]{3,4}", icao):
            return empty
        with self._lock:
            hit = self._cache.get(icao)
            if hit and (hit["stars"] or hit["approaches"] or time.time() - hit["at"] < 120):
                return hit
        res: dict[str, Any] = {**empty, "at": time.time()}
        if self.sim_name() == "msfs":
            try:
                r = self.sim_command("procedures", timeout=12.0, icao=icao)
                if r.get("ok"):
                    d = from_sim(r)
                    if d["stars"] or d["approaches"]:
                        res.update(d, source="MSFS")
            except Exception:
                log.exception("Couldn't ask MSFS for %s's procedures", icao)
        if not res["stars"] and not res["approaches"]:
            try:
                from .missed import cifp_file
                f = cifp_file(self.xplane_roots(), icao)
                if f is not None:
                    res.update(from_cifp(f, icao), source="X-Plane CIFP")
            except Exception:
                log.exception("Couldn't read the CIFP procedures for %s", icao)
        with self._lock:
            self._cache[icao] = res
        return res
