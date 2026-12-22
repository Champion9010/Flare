"""Builds flare/data/airspace.json.gz, Flare's own set of control zones, from sources that let it be used.

- United States: the FAA's class B, C and D surface areas (public domain), from the 28-day NASR subscription.
- Everywhere else: openAIP's control zones and aerodrome traffic zones (https://www.openaip.net, CC BY-NC 4.0; openAIP lets
  paid apps ship its data as long as the data itself isn't what's sold). Its daily exports need no key.
- What's missing from both: the FAA's copy of other countries' control zones (public domain), and tools/airspace_fixes.json,
  zones worked out by us from the descriptions countries publish in their AIPs, which win over everything else.

Never copy or trace VATGlasses, Navigraph or any other licensed data into the fixes: only published charts (AIPs) or
the sources above. Usage: python tools/build_airspace.py [--keep FOLDER]   (needs: pip install pyshp)
"""
from __future__ import annotations

import argparse
import datetime as dt
import gzip
import io
import json
import math
import re
import sys
import tempfile
import unicodedata
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Iterable, Optional

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from flare.controlzones import inside, outline  # noqa: E402

OUT = ROOT / "flare" / "data" / "airspace.json.gz"
FIXES = ROOT / "tools" / "airspace_fixes.json"
OPENAIP = "https://storage.openaip.net/openaip-system-exports/"
FAA = "https://nfdc.faa.gov/webContent/28DaySub/{}/class_airspace_shape_files.zip"
FAA_ABROAD = ("https://services6.arcgis.com/ssFJjBXIUyZDrSYZ/ArcGIS/rest/services/Class_Airspace/FeatureServer/0/query"
              "?where=TYPE_CODE%3D%27CTR%27&outFields=ICAO_ID,NAME,LOWER_VAL&outSR=4326&f=geojson")
FAA_CYCLE = dt.date(2026, 11, 26)       # any date the FAA's 28-day data changed
# openAIP's airspace types, best first: control zone (M), traffic zone (A), traffic information zone (T), military (Q)
KINDS = {4: "M", 36: "M", 13: "A", 23: "T", 14: "Q"}
RANK = "MATQ"
CTR = 4
# Approach areas the tower works too when no approach controller is on, by the unit their country's AIP names for them
# ("Faro TWR / Faro Approach", Portugal's ENR 2.1): {ICAO: (country, openAIP's name)}. They're kept as type W.
SHARED = {"LPFR": ("pt", "FARO TMA"), "LPMA": ("pt", "MADEIRA TMA")}
OTHER = 0                               # where Canada's control zones ("VANCOUVER CZ") are filed
TOWER = 14                              # openAIP's frequency type
TOLERANCE_NM = 0.03                     # how far a simplified outline may stray from the published one
MAX_NM = 60                             # a "control zone" reaching further than this from its middle is something else
NEAR_NM = 30                            # parts of one zone are no further apart than this
SHRINK_OK = 0.9                         # refuse to replace the data with much less of it
WORDS = re.compile(r"\b(CTR\d?|CZ|TIZ|RMZ|MCTR|ATZ|MATZ|TWR|TOWER|CONTROL ZONE|CONTROL|ZONE|HX|H24|NOTAM|SEE AIP|SECTOR|PART|AREA|ZONA|INSTRUMENT|NORTH|SOUTH|EAST|WEST|NZA\d+|[A-Z]|Z?\d+[A-Z]?)\b")


# ------------------------------------------------------------------------------------------------------- shapes
def nm(a, b) -> float:
    return math.hypot(a[0] - b[0], (a[1] - b[1]) * math.cos(math.radians(a[0]))) * 60


def simplify(pts: list, tol: float = TOLERANCE_NM) -> list:
    """The outline without the points it hardly needs (Douglas-Peucker), closed, [lat, lon] to 4 places."""
    if pts[0] != pts[-1]:
        pts = pts + [pts[0]]
    k = math.cos(math.radians(pts[0][0])) or 1e-6
    xy = [(p[1] * k * 60, p[0] * 60) for p in pts]
    far = max(range(len(pts)), key=lambda i: math.dist(xy[0], xy[i]))
    keep, todo = {0, far, len(pts) - 1}, [(0, far), (far, len(pts) - 1)]
    while todo:
        a, b = todo.pop()
        (x1, y1), (x2, y2) = xy[a], xy[b]
        dx, dy = x2 - x1, y2 - y1
        d2 = dx * dx + dy * dy
        best, at = tol, -1
        for i in range(a + 1, b):
            t = max(0.0, min(1.0, ((xy[i][0] - x1) * dx + (xy[i][1] - y1) * dy) / d2)) if d2 else 0.0
            d = math.hypot(xy[i][0] - x1 - t * dx, xy[i][1] - y1 - t * dy)
            if d > best:
                best, at = d, i
        if at > 0:
            keep.add(at)
            todo += [(a, at), (at, b)]
    out = [[round(pts[i][0], 4), round(pts[i][1], 4)] for i in sorted(keep)]
    return out if len(out) >= 4 else []


# ------------------------------------------------------------------------------------------------------ openAIP
def plain(name: str) -> str:
    s = unicodedata.normalize("NFKD", name or "").encode("ascii", "ignore").decode().upper()
    return re.sub(r"[^A-Z0-9]+", " ", s).strip()


# filed as zones but not a tower's: China's approach sectors (ZBAAAP01S), Australia's uncontrolled strips
NOT_ZONES = re.compile(r"\bZ[A-Z]{3}AP(P|\d)|\bUNCR\b")
HELIPORTS = (4, 7)                      # openAIP's airport types


def base(name: str) -> str:
    """A zone's name without the words and part numbers that only say it's a zone: "CTR DINARD 2" is DINARD."""
    return re.sub(r"\s+", " ", WORDS.sub(" ", plain(name))).strip()


def kind(p: dict) -> str:
    """The sort of zone it is, "" when it's not one a tower would work."""
    if (p.get("lowerLimit") or {}).get("value") or NOT_ZONES.search(plain(p.get("name") or "")):
        return ""                                       # doesn't start at the ground, or isn't a zone
    if p.get("type") == OTHER:
        return "M" if plain(p.get("name") or "").endswith(" CZ") else ""
    return KINDS.get(p.get("type") or -1, "")


def airports(features: Iterable[dict]) -> list[dict]:
    out = []
    for f in features:
        p, c = f["properties"], (f.get("geometry") or {}).get("coordinates")
        icao = (p.get("icaoCode") or "").upper()
        if re.fullmatch(r"[A-Z]{2}[A-Z0-9]{2}", icao) and c:
            out.append({"icao": icao, "name": plain(p.get("name") or ""), "pos": (c[1], c[0]), "country": p.get("country"),
                        "field": p.get("type") not in HELIPORTS,
                        "tower": any(q.get("type") == TOWER for q in p.get("frequencies") or [])})
    return out


def _reach(poly: list) -> float:
    las, los = [q[0] for q in poly], [q[1] for q in poly]
    mid = ((min(las) + max(las)) / 2, (min(los) + max(los)) / 2)
    return max(nm(mid, q) for q in poly)


def _title(name: str, apt: Optional[dict]) -> str:
    """The zone's name to show: without the source's codes, hours and class ("NZA652_A, WELLINGTON ...", "[H24]")."""
    if "\ufffd" in name and apt:                        # its accents got lost on the way
        name = apt["name"] + " CZ"
    name = re.sub(r"\[.*?\]|\((C|D|HX)\)|^NZA\d+(_[A-Z])?,?", "", name)
    name = re.sub(r"( INSTRUMENT| EAST| WEST| NORTH| SOUTH)? SECTOR\b,?|(?<=CTR)(-P)?[ /]*[CD]?$", "", name)
    return re.sub(r"\s+", " ", name).strip(" ,-")


def _owner(zone: dict, apts: list[dict]) -> Optional[dict]:
    """The airport a zone is for: named after it, else the one with a tower, nearest the middle."""
    las, los = [q[0] for p in zone["polys"] for q in p], [q[1] for p in zone["polys"] for q in p]
    s, n, w, e = min(las), max(las), min(los), max(los)
    within = [a for a in apts if s <= a["pos"][0] <= n and w <= a["pos"][1] <= e
              and any(inside(*a["pos"], p) for p in zone["polys"])]
    if not within:
        return None
    words = set(zone["base"].split())
    mid = ((s + n) / 2, (w + e) / 2)
    return max(within, key=lambda a: (a["icao"] in words, len(words & set(a["name"].split())), a["field"], a["tower"], -nm(mid, a["pos"])))


def from_openaip(country: str, spaces: Iterable[dict], apts: list[dict]) -> list[dict]:
    """One country's zones: {apt, type, name, polys, home} (home: the airport is in that country)."""
    groups: list[dict] = []
    for f in spaces:
        p, g = f["properties"], f.get("geometry") or {}
        typ = kind(p)
        if not typ:
            continue
        rings = [g["coordinates"][0]] if g.get("type") == "Polygon" else [r[0] for r in g.get("coordinates") or []]
        polys = [s for s in (simplify([[q[1], q[0]] for q in r]) for r in rings if len(r) >= 4) if s and _reach(s) <= MAX_NM]
        if not polys:
            continue
        b = base(p.get("name") or "")
        mate = next((z for z in groups if b and z["base"] == b and z["type"] == typ
                     and nm(z["polys"][0][0], polys[0][0]) < NEAR_NM), None)
        if mate:                                        # another part of the same zone
            mate["polys"] += [q for q in polys if q not in mate["polys"]]
        else:
            groups.append({"base": b, "type": typ, "name": (p.get("name") or "").strip(), "polys": polys,
                           "sector": "SECTOR" in plain(p.get("name") or "").split()})
    for z in groups:
        a = _owner(z, apts)
        z["apt"], z["home"] = (a["icao"], a["country"] == country.upper()) if a else ("", True)
        z["name"] = _title(z["name"], a)
        if len(z["polys"]) > 1:                         # "ARLANDA CTR EAST", now with its west
            z["name"] = re.sub(r" (NORTH|SOUTH|EAST|WEST|\d)$", "", z["name"])
    # sectors with names of their own ("WELLINGTON SOMES SECTOR") belong to the zone they're named after
    owned = [z for z in groups if z["apt"] and z["type"] == "M"]
    out = []
    for z in groups:
        first = z["base"].split()[:1]
        whole = next((o for o in owned if not z["apt"] and z["type"] == "M" and z["sector"]
                      and first == o["base"].split()[:1] and nm(z["polys"][0][0], o["polys"][0][0]) < NEAR_NM), None)
        if whole:
            whole["polys"] += z["polys"]
        else:
            out.append(z)
    return out


def pick(zones: list[dict]) -> list[dict]:
    """An airport's control zone wins over its traffic zones, and its own country's data over a neighbour's."""
    by: dict[str, list[dict]] = {}
    out = []
    for z in zones:
        if z["apt"]:
            by.setdefault(z["apt"], []).append(z)
        else:
            out.append(z)
    for zs in by.values():
        first = min((not z["home"], RANK.index(z["type"])) for z in zs)
        out += [z for z in zs if (not z["home"], RANK.index(z["type"])) == first]
    return out


# ---------------------------------------------------------------------------------------------------------- FAA
def faa_cycle(today: dt.date) -> dt.date:
    return FAA_CYCLE + dt.timedelta(days=(today - FAA_CYCLE).days // 28 * 28)


def from_faa(data: bytes) -> list[dict]:
    import shapefile                                    # pyshp
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        part = {n.rsplit(".", 1)[-1].lower(): io.BytesIO(z.read(n)) for n in z.namelist() if n.lower().endswith((".shp", ".dbf", ".shx"))}
    out = []
    with shapefile.Reader(**part) as r:
        for i, rec in enumerate(r.iterRecords()):
            d = rec.as_dict()
            if d["CLASS"] not in ("B", "C", "D") or d["LOWER_CODE"] != "SFC" or not d["IDENT"]:
                continue
            s = r.shape(i)
            ends = [*s.parts, len(s.points)]
            polys = []
            for a, b in zip(ends, ends[1:]):
                ring = [[q[1], q[0]] for q in s.points[a:b]]
                # shapefiles list outer rings clockwise and holes the other way
                if sum((q[1] - p[1]) * (q[0] + p[0]) for p, q in zip(ring, ring[1:])) > 0:
                    polys.append(simplify(ring))
            polys = [p for p in polys if p]
            if polys:
                out.append({"apt": d["IDENT"].strip(), "type": d["CLASS"], "name": d["NAME"].strip(), "polys": polys, "us": True})
    top: dict[str, str] = {}                            # class D as well as B: scraps round the edges (LAX)
    for x in out:
        top[x["apt"]] = min(x["type"], top.get(x["apt"], "D"))
    return [x for x in out if x["type"] == top[x["apt"]]]


def from_faa_abroad(features: Iterable[dict], apts: list[dict]) -> list[dict]:
    """The FAA's data on control zones outside the US (Canada, the Bahamas, Papua New Guinea), in from_openaip's form."""
    spaces, codes = [], {}
    for f in features:
        name = re.sub(r",? (CTLZ|CLTZ)\b", " CZ", f["properties"].get("NAME") or "")
        if name.endswith(" CZ") and f.get("geometry"):
            codes[_title(name, None)] = f["properties"].get("ICAO_ID")
            spaces.append({"properties": {"name": name, "type": CTR, "lowerLimit": {"value": f["properties"].get("LOWER_VAL")}},
                           "geometry": f["geometry"]})
    zones = [{**z, "us": True, "apt": z["apt"] or codes.get(z["name"]) or ""} for z in from_openaip("", spaces, apts)]
    return [z for z in zones if z["apt"]]


# -------------------------------------------------------------------------------------------------------- build
def fetch(url: str) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Flare airspace build"}), timeout=120) as r:
        return r.read()


def cached(folder: Path, url: str) -> bytes:
    p = folder / re.sub(r"[^\w.-]+", "_", url.split("://")[1])
    if not p.is_file():
        p.write_bytes(fetch(url))
    return p.read_bytes()


def countries() -> list[str]:
    keys: list[str] = []
    while True:
        x = fetch(f"{OPENAIP}?max-keys=1000&marker={keys[-1] if keys else ''}").decode()
        new = re.findall(r"<Key>(.*?)</Key>", x)
        keys += new
        if "<IsTruncated>true" not in x or not new:
            return sorted({k[:2] for k in keys if re.fullmatch(r"[a-z]{2}_asp\.geojson", k)})


def apply_fixes(zones: list[dict], fixes: dict) -> list[dict]:
    """fixes: {ICAO: {name, source, and circle ([lat, lon, nm]) or polys}}, or {ICAO: null} to drop a zone."""
    out = [z for z in zones if z["apt"] not in fixes]
    for k, f in fixes.items():
        if f:
            polys = f.get("polys") or [outline([("CE", None, None, *f["circle"])])]
            out.append({"apt": k, "type": "M", "name": f["name"], "polys": [simplify(p) for p in polys], "by": "AIP"})
    return out


def shared(country: str, spaces: Iterable[dict]) -> list[dict]:
    """The approach areas in SHARED that are this country's."""
    spaces = list(spaces)
    return [{"apt": icao, "type": "W", "name": name, "polys": [simplify([[q[1], q[0]] for q in f["geometry"]["coordinates"][0]])]}
            for icao, (cc, name) in SHARED.items() if cc == country
            for f in spaces if f["properties"].get("name") == name and f["geometry"]["type"] == "Polygon"]


def build(folder: Path, today: dt.date) -> dict:
    ccs = countries()
    urls = [f"{OPENAIP}{c}_{k}.geojson" for c in ccs for k in ("asp", "apt")]
    with ThreadPoolExecutor(8) as ex:
        files = dict(zip(urls, ex.map(lambda u: cached(folder, u), urls)))

    def features(c, k):
        return json.loads(files[f"{OPENAIP}{c}_{k}.geojson"])["features"]
    apts = [a for c in ccs for a in airports(features(c, "apt"))]
    cycle = faa_cycle(today)
    us = from_faa(cached(folder, FAA.format(cycle)))
    world: list[dict] = []
    for c in ccs:
        if c != "us":
            world += from_openaip(c, features(c, "asp"), apts)
    world = pick(world)
    have = {z["apt"] for z in world}
    us += [z for z in from_faa_abroad(json.loads(cached(folder, FAA_ABROAD))["features"], apts) if z["apt"] not in have]
    zones = apply_fixes(us + world, json.loads(FIXES.read_text(encoding="utf-8")))
    for c in sorted({cc for cc, _ in SHARED.values()}):
        zones += shared(c, features(c, "asp"))
    zones.sort(key=lambda z: (z["apt"], z["type"], z["name"], z["polys"]))
    return {"version": 1, "built": today.isoformat(), "faa": cycle.isoformat(),
            "zones": [[z["apt"], z["type"], z["name"], "FAA" if z.get("us") else z.get("by", "openAIP"), z["polys"]] for z in zones]}


def main() -> None:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("--keep", type=Path, help="keep the downloads here, and use the ones already there")
    ap.add_argument("--force", action="store_true", help="write the data even if it has shrunk a lot")
    a = ap.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        folder = a.keep or Path(tmp)
        folder.mkdir(parents=True, exist_ok=True)
        d = build(folder, dt.datetime.now(dt.timezone.utc).date())
    old = json.loads(gzip.decompress(OUT.read_bytes())) if OUT.is_file() else {"zones": []}
    for who in ("FAA", "openAIP"):
        n, was = (sum(z[3] == who for z in x["zones"]) for x in (d, old))
        print(f"{who}: {n} zones (was {was})")
        if n < was * SHRINK_OK and not a.force:
            sys.exit(f"{who}'s data has shrunk too much to trust; look at it, then use --force")
    if d["zones"] == old["zones"]:
        print("Nothing changed")
        return
    OUT.write_bytes(gzip.compress(json.dumps(d, separators=(",", ":"), ensure_ascii=False).encode(), 9, mtime=0))
    print(f"Wrote {OUT.relative_to(ROOT)}: {OUT.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
