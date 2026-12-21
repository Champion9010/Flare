"""Tower airspace from the VATGlasses data project, drawn up by VATSIM's local controllers.

Data: VATGlasses contributors, https://github.com/lennycolton/vatglasses-data, CC BY-NC-SA 4.0. Non-commercial use
only, with credit (the map shows it whenever one of these areas is drawn). It's downloaded from the project by each PC,
weekly, and not shipped with Flare; only the towers' areas are kept.
"""
from __future__ import annotations

import io
import json
import logging
import threading
import time
import zipfile
from pathlib import Path
from typing import Callable, Iterable, Optional

from .controlzones import inside

log = logging.getLogger(__name__)

URL = "https://codeload.github.com/lennycolton/vatglasses-data/zip/refs/heads/main"
TTL_S = 7 * 24 * 3600
RETRY_S = 600
VERSION = 1                     # of the kept file: a change here downloads the data again
LOW_FL = 10                     # areas starting above this aren't what a tower works around its airport


def _deg(v) -> Optional[float]:
    """A coordinate: "-0221945" is 22°19'45" west."""
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip()
    sign, s = (-1 if s.startswith("-") else 1), s.lstrip("+-")
    if "." in s and len(s.split(".")[0]) <= 3:
        return sign * float(s)
    if len(s.split(".")[0]) < 5:
        return None
    whole, _, frac = s.partition(".")
    return sign * (int(whole[:-4]) + int(whole[-4:-2]) / 60 + float(whole[-2:] + "." + (frac or "0")) / 3600)


def _outline(points) -> list:
    out = []
    for p in points or []:
        try:
            la, lo = _deg(p[0]), _deg(p[1])
        except (ValueError, TypeError, IndexError):
            continue
        if la is not None and lo is not None and abs(la) <= 90 and abs(lo) <= 180:
            out.append([round(la, 5), round(lo, 5)])
    if len(out) < 3:
        return []
    return out if out[0] == out[-1] else out + [out[0]]


def _lowest(sectors: list) -> tuple[float, list]:
    """(level, outlines) of an airspace's lowest blocks. Blocks that depend on the runways in use: the first setup."""
    setup = next((s["runways"] for s in sectors if s.get("runways")), None)
    blocks = [(float(s.get("min") or 0), _outline(s.get("points"))) for s in sectors
              if not s.get("runways") or s["runways"] == setup]
    blocks = [b for b in blocks if b[1]]
    low = min((b[0] for b in blocks), default=0.0)
    return low, [p for lv, p in blocks if lv == low]


def towers(datasets: Iterable[tuple[dict, list]]) -> dict:
    """{callsign prefix: {name, polys}} for every tower with airspace of its own: the areas whose first owner is it.
    datasets: (positions, [(owners, sectors), ...]) for each country."""
    found: dict[str, dict] = {}
    for positions, areas in datasets:
        for owners, sectors in areas:
            pos = positions.get(owners[0]) if owners else None
            if not isinstance(pos, dict) or pos.get("type") != "TWR":
                continue
            low, polys = _lowest(sectors)
            if not polys:
                continue
            pre = pos.get("pre") or []
            for key in {str(x).upper().split("_")[0] for x in ([pre] if isinstance(pre, str) else pre)}:
                f = found.setdefault(key, {"name": pos.get("callsign") or "", "areas": []})
                f["areas"].append((low, polys))
    out = {}
    for key, f in found.items():
        low = max(LOW_FL, min(lv for lv, _ in f["areas"]))
        kept: list = []
        for lv, ps in f["areas"]:
            kept += [p for p in ps if lv <= low and p not in kept]
        # an area wholly inside another of the same tower's adds nothing but clutter
        whole = [p for p in kept if not any(q is not p and all(inside(la, lo, q) for la, lo in p) for q in kept)]
        out[key] = {"name": f["name"], "polys": whole}
    return out


def read_zip(data: bytes) -> dict:
    """towers() from the project's zip: a country is one file, or a folder with its ownership kept separately."""
    single: list[tuple[dict, list]] = []
    folders: dict[str, dict] = {}
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for n in z.namelist():
            parts = n.split("/")[1:]
            if len(parts) < 2 or parts[0] != "data" or not n.endswith(".json"):
                continue
            name = "/".join(parts[2:])
            if name not in ("", "airspace.json", "positions.json", "ownership/default.json"):
                continue
            try:
                d = json.loads(z.read(n).decode("utf-8-sig"))
            except ValueError as e:
                log.warning("VATGlasses: couldn't read %s: %s", n, e)
                continue
            if not isinstance(d, dict):
                continue
            if name:
                folders.setdefault(parts[1], {})[name] = d
            else:
                single.append((d.get("positions") or {}, [(a.get("owner") or [], a.get("sectors") or [])
                                                          for a in d.get("airspace") or [] if isinstance(a, dict)]))
    for f in folders.values():
        own = f.get("ownership/default.json", {}).get("airspace") or {}
        areas = f.get("airspace.json", {}).get("airspace") or {}
        single.append((f.get("positions.json", {}).get("positions") or {},
                       [(own.get(k) or [], a.get("sectors") or []) for k, a in areas.items() if isinstance(a, dict)]))
    return towers(single)


class VatGlasses:
    def __init__(self, folder: Path, fetch: Callable[[str], bytes], background: bool = True):
        self.path = Path(folder) / "vatglasses-towers.json"
        self.fetch, self.background = fetch, background
        self._towers: Optional[dict] = None
        self._tried = 0.0
        self._lock = threading.Lock()

    def _load(self) -> bool:
        """Read the kept file; True when it's still fresh."""
        try:
            d = json.loads(self.path.read_text(encoding="utf-8"))
            if d.get("version") != VERSION:
                return False
            self._towers = d["towers"]
            return time.time() - self.path.stat().st_mtime < TTL_S
        except (OSError, ValueError, KeyError):
            return False

    def _download(self) -> None:
        try:
            t = read_zip(self.fetch(URL))
            if not t:
                raise ValueError("no towers in the data")
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps({"version": VERSION, "towers": t}, separators=(",", ":")), encoding="utf-8")
            self._towers = t
            log.info("VATGlasses: airspace for %d towers", len(t))
        except Exception as e:
            log.warning("Couldn't download the VATGlasses airspace: %s", e)

    def get(self, *prefixes: str) -> Optional[dict]:
        """{name, polys} for the first of these callsign prefixes (EGLL, JFK, KJFK) that has a tower area. The data
        downloads in the background the first time, and weekly; until then there's nothing (or last week's)."""
        with self._lock:
            now = time.time()
            if now - self._tried > RETRY_S:
                self._tried = now
                if not self._load():
                    if self.background:
                        threading.Thread(target=self._download, daemon=True, name="flare-vatglasses").start()
                    else:
                        self._download()
            t = self._towers or {}
        return next((t[p] for p in prefixes if p in t), None)
