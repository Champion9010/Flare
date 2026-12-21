"""Flight plans brought in from a file or typed as a route, for the New flight card.

Files: MSFS .pln (also what most planners export for MSFS), Little Navmap .lnmpln, X-Plane .fms (v3 and 1100),
Navigraph / Aerosoft .flp, Garmin .fpl, and anything else read as a plain route (.txt, .rte ...).
Each gives the same shape, which fills in the Plan your flight form:
  {origin, destination, route, cruise_alt (ft or None), waypoints: [[ident, lat, lon], ...], format}
Waypoints come from the file's own coordinates (none for a plain route or .flp: the route is looked up in the
navdata when the flight starts, see routeplan.py).
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from typing import Optional

from .routeplan import SPEED_LEVEL

ICAO = re.compile(r"^[A-Z]{4}$")
MAX_BYTES = 2_000_000
MAX_POINTS = 400
# N51° 28' 39.00",W0° 27' 41.00",+000083.00 (the degree sign may come through as anything)
PLN_POS = re.compile(r"([NS])\s*(\d+)\D+(\d+)\D+([\d.]+)\D*?,\s*([EW])\s*(\d+)\D+(\d+)\D+([\d.]+)")
SKIP_VIA = {"", "DCT", "DRCT", "DIRECT", "ADEP", "ADES", "SID", "STAR", "APP", "APPROACH"}


def _num(v) -> Optional[float]:
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _ok(la, lo) -> bool:
    return la is not None and lo is not None and abs(la) <= 90 and abs(lo) <= 180 and not (la == 0 and lo == 0)


def _alt(v) -> Optional[int]:
    """35000, "FL350", "F350", 350 -> feet."""
    s = re.sub(r"[^0-9]", "", str(v or ""))
    if not s:
        return None
    n = int(s)
    if n <= 0:
        return None
    return n * 100 if n < 1000 else n


def _tag(el) -> str:
    return el.tag.rsplit("}", 1)[-1] if isinstance(el.tag, str) else ""


def _find(root, name: str):
    """The first element called name anywhere under root, whatever its namespace."""
    for el in root.iter():
        if _tag(el) == name:
            return el
    return None


def _all(root, name: str) -> list:
    return [el for el in root.iter() if _tag(el) == name]


def _text(root, name: str) -> str:
    el = _find(root, name)
    return (el.text or "").strip() if el is not None and el.text else ""


def _route_from(legs: list) -> str:
    """'CPT UL9 KONAN DCT ...' from [(ident, airway it was reached by)], airports at either end left out."""
    out: list = []
    for i, (ident, via) in enumerate(legs):
        if i > 0 and via and via.upper() not in SKIP_VIA:
            if len(out) >= 2 and out[-2] == via and legs[i - 1][1] == via:
                out.pop()                             # still on the same airway: only its exit fix counts
            else:
                out.append(via)
        out.append(ident)
    while out and out[0] == (legs[0][0] if legs else None):
        out.pop(0)
    if legs and out and out[-1] == legs[-1][0]:
        out.pop()
    return " ".join(x for x in out if x)


def _finish(origin: str, dest: str, route: str, alt, points: list, fmt: str) -> dict:
    origin, dest = (origin or "").upper().strip()[:4], (dest or "").upper().strip()[:4]
    pts: list = []
    for p in points[:MAX_POINTS]:
        if _ok(p[1], p[2]) and (not pts or pts[-1][1:3] != [round(p[1], 5), round(p[2], 5)]):
            pts.append([str(p[0] or "")[:12].upper(), round(p[1], 5), round(p[2], 5)])
    route = re.sub(r"\s+", " ", re.sub(r"[^A-Z0-9 /.+-]", " ", (route or "").upper())).strip()[:600]
    return {"origin": origin, "destination": dest, "route": route, "cruise_alt": _alt(alt),
            "waypoints": pts if len(pts) >= 2 else [], "format": fmt}


# ---------------------------------------------------------------------------------------------------- formats
def _pln(root) -> dict:
    legs, pts = [], []
    for w in _all(root, "ATCWaypoint"):
        ident = (_text(w, "ICAOIdent") or w.get("id") or "").upper()
        via = _text(w, "ATCAirway").upper()
        m = PLN_POS.search(_text(w, "WorldPosition"))
        if m:
            la = int(m[2]) + int(m[3]) / 60 + float(m[4]) / 3600
            lo = int(m[6]) + int(m[7]) / 60 + float(m[8]) / 3600
            pts.append([ident, -la if m[1] == "S" else la, -lo if m[5] == "W" else lo])
        legs.append((ident, via))
    origin, dest = _text(root, "DepartureID"), _text(root, "DestinationID")
    return _finish(origin or (legs[0][0] if legs else ""), dest or (legs[-1][0] if legs else ""),
                   _route_from(legs), _text(root, "CruisingAlt"), pts, "MSFS")


def _lnm(root) -> dict:
    legs, pts = [], []
    for w in _all(root, "Waypoint"):
        ident = _text(w, "Ident").upper()
        via = _text(w, "Airway").upper()
        pos = _find(w, "Pos")
        if pos is not None:
            pts.append([ident, _num(pos.get("Lat")), _num(pos.get("Lon"))])
        legs.append((ident, via))
    head = _find(root, "Header")
    alt = _text(head, "CruisingAlt") if head is not None else ""
    return _finish(legs[0][0] if legs else "", legs[-1][0] if legs else "", _route_from(legs), alt, pts, "Little Navmap")


def _garmin(root) -> dict:
    table = {}
    for w in _all(root, "waypoint"):
        ident = _text(w, "identifier").upper()
        if ident:
            table[ident] = (_num(_text(w, "lat")), _num(_text(w, "lon")))
    order = [_text(rp, "waypoint-identifier").upper() for rp in _all(root, "route-point")] or list(table)
    pts = [[i, *table[i]] for i in order if i in table]
    legs = [(i, "") for i in order]
    return _finish(order[0] if order else "", order[-1] if order else "", _route_from(legs), None, pts, "Garmin")


def _fms(text: str) -> dict:
    head: dict = {}
    legs, pts = [], []
    for line in text.splitlines():
        p = line.split()
        if not p:
            continue
        if len(p) >= 2 and p[0] in ("ADEP", "ADES", "DEP", "DES", "CRUISE", "CRZALT"):
            head[p[0]] = p[1]
            continue
        if not re.fullmatch(r"\d{1,3}", p[0]) or len(p) < 5:
            continue
        la, lo = _num(p[-2]), _num(p[-1])
        if la is None or lo is None:
            continue
        ident = p[1].upper()
        via = p[2].upper() if len(p) >= 6 and not re.fullmatch(r"-?[\d.]+", p[2]) else ""
        if ident in ("-------", "LATLON") or ident.startswith("+"):     # a lat/lon user point
            ident = ""
        legs.append((ident, via))
        pts.append([ident, la, lo])
    origin = head.get("ADEP") or head.get("DEP") or (legs[0][0] if legs else "")
    dest = head.get("ADES") or head.get("DES") or (legs[-1][0] if legs else "")
    alt = head.get("CRUISE") or head.get("CRZALT")
    return _finish(origin, dest, _route_from([l for l in legs if l[0]]), alt, pts, "X-Plane")


def _flp(text: str) -> dict:
    kv, order = {}, []
    for line in text.splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            k, v = k.strip(), v.strip()
            kv[k.lower()] = v
            m = re.fullmatch(r"(DctWpt|Airway)(\d+)", k, re.I)
            if m:
                order.append((int(m[2]), m[1].lower(), v.upper()))
    route, pts = [], []
    for n, kind, v in sorted(order):
        if kind == "dctwpt":
            route.append(v)
            c = kv.get(f"dctwpt{n}coordinates", "").split(",")
            if len(c) == 2:
                pts.append([v, _num(c[0]), _num(c[1])])
        else:
            to = kv.get(f"airway{n}to", "").upper()
            frm = kv.get(f"airway{n}from", "").upper()
            if frm and (not route or route[-1] != frm):
                route.append(frm)
            route += [v, to] if to else [v]
    # only some of the points have coordinates here: leave the drawing to the navdata
    return _finish(kv.get("arptdep", ""), kv.get("arptarr", ""), " ".join(route), kv.get("cruiselevel"), [], "Navigraph")


def parse_text_route(text: str) -> dict:
    """A typed or pasted route: 'EGLL/27R CPT3F CPT UL9 KONAN DCT EIDW', or an ICAO field 15 with a speed/level
    group first. The first and last airport codes become the departure and destination."""
    toks = re.sub(r"[^A-Z0-9 /.+-]", " ", (text or "").upper()).split()
    alt = None
    keep = []
    for tok in toks:
        sl = SPEED_LEVEL.match(tok.split("/")[0])
        if sl:
            m = re.search(r"[FA](\d{3})", tok)
            if m and alt is None:
                alt = int(m[1]) * 100
            continue
        if tok.startswith("FL") and tok[2:].isdigit():
            alt = alt or int(tok[2:]) * 100
            continue
        keep.append(tok)
    origin = dest = ""
    if keep and ICAO.match(keep[0].split("/")[0]):
        origin = keep.pop(0).split("/")[0]
    if keep and ICAO.match(keep[-1].split("/")[0]):
        dest = keep.pop().split("/")[0]
    while keep and keep[-1] == "DCT":
        keep.pop()
    while keep and keep[0] == "DCT":
        keep.pop(0)
    return _finish(origin, dest, " ".join(keep), alt, [], "Route")


def parse_plan(name: str, data) -> dict:
    """A flight plan file (its name tells the format, or the contents do). {"error": ...} when it can't be read."""
    if isinstance(data, bytes):
        if len(data) > MAX_BYTES:
            return {"error": "That file is too big for a flight plan"}
        for enc in ("utf-8-sig", "utf-16", "latin-1"):
            try:
                data = data.decode(enc)
                break
            except UnicodeDecodeError:
                continue
    text = str(data or "")[:MAX_BYTES]
    if not text.strip():
        return {"error": "That file is empty"}
    ext = (name or "").lower().rsplit(".", 1)[-1] if "." in (name or "") else ""
    try:
        start = text.lstrip()[:400]
        if start.startswith("<"):
            root = ET.fromstring(text.lstrip().encode("utf-8"))
            tag = _tag(root)
            if tag == "LittleNavmap" or ext == "lnmpln":
                r = _lnm(root)
            elif tag == "flight-plan" or ext == "fpl":
                r = _garmin(root)
            elif _find(root, "ATCWaypoint") is not None or _find(root, "DepartureID") is not None:
                r = _pln(root)
            else:
                return {"error": "Flare doesn't know this kind of flight plan"}
        elif ext == "fms" or re.match(r"^\s*[IA]\s*\n\s*(3|11\d\d)\b", text):
            r = _fms(text)
        elif ext == "flp" or "[corte]" in start.lower():
            r = _flp(text)
        else:
            r = parse_text_route(" ".join(text.split()[:300]))
    except ET.ParseError:
        return {"error": "That flight plan file is damaged"}
    if not r["origin"] and not r["destination"] and not r["route"] and not r["waypoints"]:
        return {"error": "Couldn't find a route in that file"}
    return r
