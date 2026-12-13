"""Published missed-approach (go-around) altitudes for an airport's approaches.

Where they come from, in order:
- MSFS: the sim's own approach data, asked for over SimConnect (see sources/simconnect.py, "missed_approach").
- X-Plane: the CIFP files X-Plane ships (Custom Data/CIFP, else Resources/default data/CIFP), which also serve MSFS
  pilots who have X-Plane installed when MSFS isn't running yet.

The missed-approach altitude of an approach is the highest altitude its missed-approach legs climb to (the altitude
you climb to and hold at after a go-around).
"""
from __future__ import annotations

import logging
import re
import threading
import time
from pathlib import Path
from typing import Any, Callable, Iterable, Optional

log = logging.getLogger(__name__)

# ARINC 424 route types of approaches, in the CIFP files
CIFP_KIND = {"I": "ILS", "L": "LOC", "R": "RNAV", "H": "RNP", "P": "GPS", "D": "VOR/DME", "V": "VOR", "S": "VOR",
             "N": "NDB", "Q": "NDB/DME", "B": "LOC BC", "X": "LDA", "U": "SDF", "G": "IGS", "J": "GLS", "M": "MLS"}
# SimConnect's approach types (SIMCONNECT approach TYPE)
SIM_KIND = {1: "GPS", 2: "VOR", 3: "NDB", 4: "ILS", 5: "LOC", 6: "SDF", 7: "LDA", 8: "VOR/DME", 9: "NDB/DME",
            10: "RNAV", 11: "LOC BC"}
SIM_DESIGNATOR = {1: "L", 2: "R", 3: "C"}
PREFERENCE = ["ILS", "GLS", "RNP", "RNAV", "GPS", "LOC", "LDA", "IGS", "SDF", "VOR/DME", "VOR", "NDB/DME", "NDB", "LOC BC"]


def _alt(s: str) -> Optional[int]:
    s = (s or "").strip().upper()
    try:
        return int(s[2:]) * 100 if s.startswith("FL") else int(s) if s else None
    except ValueError:
        return None


def parse_cifp(text: str) -> list[dict]:
    """The approaches in an X-Plane CIFP airport file: [{name, runway, alt_ft}] (alt_ft None if it has no
    missed-approach altitude)."""
    procs: dict = {}
    for line in text.splitlines():
        if not line.startswith("APPCH:"):
            continue
        f = [x.strip() for x in line[6:].rstrip(";\r\n").split(",")]
        if len(f) < 25 or f[1] == "A" or not f[2]:          # "A": the transitions to an approach
            continue
        raw = line[6:].split(",")
        desc = raw[8] if len(raw) > 8 else ""
        procs.setdefault((f[1], f[2]), []).append((desc, _alt(f[23]), _alt(f[24])))
    out = []
    for (kind, pid), legs in procs.items():
        start = next((i + 1 for i, l in enumerate(legs) if len(l[0]) >= 4 and l[0][3] == "M"), None)  # after the MAP
        if start is None:
            start = next((i for i, l in enumerate(legs) if len(l[0]) >= 3 and l[0][2] == "M"), None)
        alts = [a for l in (legs[start:] if start is not None else []) for a in l[1:] if a]
        m = re.match(r"^[A-Z](\d{2}[LRC]?)-?([A-Z])?$", pid)
        rwy = m.group(1) if m else None
        name = CIFP_KIND.get(kind, kind)
        if m and m.group(2):
            name += f" {m.group(2)}"
        out.append({"name": f"{name} {rwy}" if rwy else f"{name} ({pid})", "kind": CIFP_KIND.get(kind, kind),
                    "runway": rwy, "alt_ft": max(alts) if alts else None})
    return out


def cifp_file(roots: Iterable[Path], icao: str) -> Optional[Path]:
    for root in roots:
        for sub in (("Custom Data", "CIFP"), ("Resources", "default data", "CIFP")):
            p = Path(root).joinpath(*sub, f"{icao}.dat")
            if p.is_file():
                return p
    return None


def from_sim(rows: list) -> list[dict]:
    """The approaches SimConnect returned ([{type, suffix, runway, designator, alts_m}]) as [{name, runway, alt_ft}]."""
    out = []
    for r in rows:
        kind = SIM_KIND.get(r.get("type"), "Approach")
        num = r.get("runway") or 0
        rwy = f"{num:02d}{SIM_DESIGNATOR.get(r.get('designator'), '')}" if 0 < num <= 36 else None
        suffix = chr(r["suffix"]) if 65 <= (r.get("suffix") or 0) <= 90 else ""
        alts = [round(a * 3.28084 / 10) * 10 for a in r.get("alts_m") or [] if a and 0 < a < 10000]
        name = " ".join(x for x in (kind, suffix, rwy or "") if x)
        out.append({"name": name, "kind": kind, "runway": rwy, "alt_ft": max(alts) if alts else None})
    return out


def pick(approaches: list[dict], runway: Optional[str] = None) -> Optional[dict]:
    """The approach you'd most likely fly: on your arrival runway if it's known, precision approaches first."""
    rw = (runway or "").upper().lstrip("RW").strip() or None
    cands = [a for a in approaches if a.get("alt_ft")]
    if rw:
        cands = [a for a in cands if a.get("runway") == rw] or [a for a in cands if (a.get("runway") or "")[:2] == rw[:2]]
    if not cands:
        return None
    order: dict[Any, int] = {k: i for i, k in enumerate(PREFERENCE)}
    return min(cands, key=lambda a: (order.get(a.get("kind"), 99), a.get("name") or ""))


class MissedApproach:
    """Missed-approach altitudes per airport, kept once found."""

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
        if not re.fullmatch(r"[A-Z0-9]{3,4}", icao):
            return {"icao": icao, "approaches": [], "source": None}
        with self._lock:
            hit = self._cache.get(icao)
            if hit and (hit["approaches"] or time.time() - hit["at"] < 120):
                return hit
        res: dict[str, Any] = {"icao": icao, "approaches": [], "source": None, "at": time.time()}
        if self.sim_name() == "msfs":
            try:
                r = self.sim_command("missed_approach", timeout=8.0, icao=icao)
                if r.get("ok") and r.get("approaches"):
                    res.update(approaches=from_sim(r["approaches"]), source="MSFS")
            except Exception:
                log.exception("Couldn't ask MSFS for %s's approaches", icao)
        if not any(a["alt_ft"] for a in res["approaches"]):
            try:
                f = cifp_file(self.xplane_roots(), icao)
                if f is not None:
                    res.update(approaches=parse_cifp(f.read_text(encoding="utf-8", errors="replace")), source="X-Plane CIFP")
            except Exception:
                log.exception("Couldn't read the CIFP for %s", icao)
        res["approaches"].sort(key=lambda a: (a.get("runway") or "~", a["name"]))
        with self._lock:
            self._cache[icao] = res
        return res
