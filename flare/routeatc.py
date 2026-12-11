"""Online ATC along your route (VATSIM or IVAO), in the order you'll meet them, and which one you're with now.

Departure: the origin's ATIS, delivery, ground, tower and approach. En route: every online centre (and approach
area) whose sector the planned route passes through, ordered by where the route enters it. Arrival: the
destination's ATIS, approach, tower and ground. With your position, each one is marked passed, now (you're
inside its sector, or at its airport), next, or ahead with the distance to it.

Areas along the way only count where you'll be inside them: within their levels at the point the route crosses them,
going by the plan's altitudes (SimBrief) or a typical climb and descent. An area's levels come from its name where it
says ("Up to FL245", "FL335+"); approach areas that don't say are taken to end at APP_CEILING_FT. Booked
positions (not online yet) are listed too, marked booked; they're never "now" or "next".
"""
from __future__ import annotations

import math
from typing import Optional

STEP_NM = 10.0              # route sampled this often to find the sectors it crosses
AIRPORT_NM = 25.0           # within this of an airport you're with its ground/tower
DEP_ORDER = {"ATIS": 0, "DEL": 1, "GND": 2, "TWR": 3, "APP": 4}
ARR_ORDER = {"ATIS": 0, "APP": 1, "TWR": 2, "GND": 3, "DEL": 4}
APP_CEILING_FT = 19500      # above this you're over an approach area, not in it
CLIMB_FT_PER_NM = 250       # a typical airliner climb (FL350 about 140 nm out)
DESCENT_FT_PER_NM = 320     # and descent (roughly 3 nm per 1,000 ft)
DEFAULT_CRUISE_FT = 35000


def _nm(a, b) -> float:
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 3440.065 * math.asin(min(1.0, math.sqrt(h)))


def _gc(a, b, f: float) -> list[float]:
    """The point a fraction f of the way from a to b along the great circle."""
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    d = _nm(a, b) / 3440.065
    if d < 1e-9:
        return [a[0], a[1]]
    A, B = math.sin((1 - f) * d) / math.sin(d), math.sin(f * d) / math.sin(d)
    x = A * math.cos(la1) * math.cos(lo1) + B * math.cos(la2) * math.cos(lo2)
    y = A * math.cos(la1) * math.sin(lo1) + B * math.cos(la2) * math.sin(lo2)
    z = A * math.sin(la1) + B * math.sin(la2)
    return [math.degrees(math.atan2(z, math.hypot(x, y))), math.degrees(math.atan2(y, x))]


def densify(points: list, step_nm: float = STEP_NM) -> list[tuple[list[float], float]]:
    """[(point, nm along the route), ...] every step_nm or so. points are [ident, lat, lon(, meta)]."""
    pts = [[float(p[1]), float(p[2])] for p in points if len(p) >= 3 and p[1] is not None and p[2] is not None]
    if not pts:
        return []
    out = [(pts[0], 0.0)]
    along = 0.0
    for a, b in zip(pts, pts[1:]):
        d = _nm(a, b)
        n = max(1, math.ceil(d / step_nm))
        for i in range(1, n + 1):
            out.append((_gc(a, b, i / n), along + d * i / n))
        along += d
    return out


def profile(points: list, route: list, cruise_ft: Optional[float] = None) -> list[float]:
    """The planned altitude (ft) at each densified route point. From the plan's own altitudes where it has them
    (SimBrief's meta "a"), interpolated by distance with the airports at 0, else a typical climb and descent."""
    if not route:
        return []
    known: list[tuple[float, float]] = []
    pts = [p for p in points if len(p) >= 3 and p[1] is not None and p[2] is not None]
    along, prev = 0.0, None
    for i, p in enumerate(pts):
        here = [float(p[1]), float(p[2])]
        if prev is not None:
            along += _nm(prev, here)
        prev = here
        meta = p[3] if len(p) > 3 and isinstance(p[3], dict) else {}
        if meta.get("a"):
            known.append((along, float(meta["a"])))
        elif i in (0, len(pts) - 1):
            known.append((along, 0.0))
    total = route[-1][1]
    if len(known) > 2:
        out = []
        for _, d in route:
            lo = max((k for k in known if k[0] <= d), key=lambda k: k[0], default=known[0])
            hi = min((k for k in known if k[0] >= d), key=lambda k: k[0], default=known[-1])
            f = 0.0 if hi[0] == lo[0] else (d - lo[0]) / (hi[0] - lo[0])
            out.append(lo[1] + (hi[1] - lo[1]) * f)
        return out
    cruise = float(cruise_ft or DEFAULT_CRUISE_FT)
    if cruise < 1000:                                  # "350": a flight level
        cruise *= 100
    return [min(cruise, d * CLIMB_FT_PER_NM, (total - d) * DESCENT_FT_PER_NM) for _, d in route]


def _rings(geom: Optional[dict]) -> list[list]:
    """Outer rings of a GeoJSON (Multi)Polygon, as [[lon, lat], ...]."""
    if not geom:
        return []
    if geom.get("type") == "Polygon":
        return [geom["coordinates"][0]] if geom.get("coordinates") else []
    if geom.get("type") == "MultiPolygon":
        return [poly[0] for poly in geom.get("coordinates") or [] if poly]
    return []


class Sector:
    def __init__(self, geom: Optional[dict]):
        self.rings = [r for r in _rings(geom) if len(r) >= 3]
        self.boxes = [(min(p[1] for p in r), max(p[1] for p in r), min(p[0] for p in r), max(p[0] for p in r)) for r in self.rings]

    def contains(self, p) -> bool:
        lat, lon = p[0], p[1]
        for ring, (s, n, w, e) in zip(self.rings, self.boxes):
            if not (s <= lat <= n and w <= lon <= e):
                continue
            inside = False
            j = len(ring) - 1
            for i in range(len(ring)):
                xi, yi, xj, yj = ring[i][0], ring[i][1], ring[j][0], ring[j][1]
                if (yi > lat) != (yj > lat) and lon < (xj - xi) * (lat - yi) / ((yj - yi) or 1e-12) + xi:
                    inside = not inside
                j = i
            if inside:
                return True
        return False


def _icao(callsign: str) -> str:
    return (callsign or "").upper().split("_")[0]


def _approach_area(fir: Optional[str]) -> bool:
    return str(fir or "").startswith("T:")          # approach/terminal areas (the SimAware TRACON data)


def levels(a: dict) -> tuple[float, float]:
    """The (floor, ceiling) in ft a controller's area covers: from its name, else an approach area's usual ceiling."""
    floor = a.get("floor_ft") or 0
    ceil = a.get("ceil_ft") or (APP_CEILING_FT if _approach_area(a.get("fir")) else math.inf)
    return float(floor), float(ceil)


def within(a: dict, alt_ft: Optional[float]) -> bool:
    if alt_ft is None:
        return True
    floor, ceil = levels(a)
    return floor <= alt_ft <= ceil


def plan_atc(online: dict, points: list, origin: str, dest: str, cruise_ft: Optional[float] = None) -> dict:
    """The part that doesn't depend on where you are (worked out once per feed update)."""
    origin, dest = (origin or "").upper(), (dest or "").upper()
    route = densify(points)
    alts = profile(points, route, cruise_ft)
    total = route[-1][1] if route else 0.0
    sectors = {**(online.get("booked_sectors") or {}), **(online.get("sectors") or {})}
    shapes: dict[str, Sector] = {}
    items = []
    for a in list(online.get("atc") or []) + list(online.get("booked") or []):
        kind, cs = a.get("kind"), a.get("callsign") or ""
        ap = _icao(cs)
        base = {k: a.get(k) for k in ("callsign", "kind", "freq", "name", "facility", "controller", "rating", "since",
                                      "info", "code", "fir", "lat", "lon", "booked", "start", "end", "floor_ft", "ceil_ft") if a.get(k) is not None}
        base.setdefault("fir", None)
        if ap in (origin, dest) and kind in DEP_ORDER:
            phase = "dep" if ap == origin else "arr"
            if origin == dest:
                phase = "dep"
            items.append({**base, "phase": phase, "airport": ap, "in_nm": 0.0 if phase == "dep" else total,
                          "out_nm": 0.0 if phase == "dep" else total})
            continue
        if kind not in ("CTR", "FSS", "APP") or not a.get("fir"):
            continue
        sh = shapes.get(a["fir"]) or shapes.setdefault(a["fir"], Sector(sectors.get(a["fir"])))
        inside = [d for (p, d), alt in zip(route, alts) if within(base, alt) and sh.contains(p)]
        if inside:
            items.append({**base, "phase": "enroute", "in_nm": round(min(inside), 1), "out_nm": round(max(inside), 1)})
    items.sort(key=lambda x: ({"dep": 0, "enroute": 1, "arr": 2}[x["phase"]], x["in_nm"],
                              (DEP_ORDER if x["phase"] == "dep" else ARR_ORDER).get(x["kind"], 9), x["callsign"]))
    return {"items": items, "total_nm": round(total, 1), "route": route, "shapes": shapes}


def where_now(plan: dict, pos: Optional[list], on_ground: bool = False, alt_ft: Optional[float] = None) -> dict:
    """Mark each controller passed / now / next / ahead for an aircraft at pos [lat, lon] and alt_ft."""
    route, items = plan["route"], [dict(x) for x in plan["items"]]
    along = None
    if pos is not None and route:
        along = min(route, key=lambda r: _nm(pos, r[0]))[1]
    total = plan["total_nm"]
    for it in items:
        it["state"] = "ahead"
        if along is None:
            continue
        if it["phase"] in ("dep", "arr"):
            ap_at = 0.0 if it["phase"] == "dep" else total
            near = abs(along - ap_at) <= AIRPORT_NM
            if near:
                it["state"] = "now"
            elif it["phase"] == "dep":
                it["state"] = "passed"
            else:
                it["dist_nm"] = round(total - along)
            continue
        sh = plan["shapes"].get(it.get("fir"))
        if sh is not None and pos is not None and within(it, alt_ft) and sh.contains(pos):
            it["state"] = "now"
        elif it["out_nm"] < along:
            it["state"] = "passed"
        else:
            it["dist_nm"] = round(max(0.0, it["in_nm"] - along))
    for it in items:                    # a booked position isn't on yet: you can't be with it
        if it.get("booked") and it["state"] == "now":
            it["state"] = "ahead"
    # the first one you're not yet with is next (the airport's controllers count as one stop)
    for it in items:
        if it["state"] == "ahead" and not it.get("booked"):
            it["state"] = "next"
            first = it
            for other in items:
                if other is not first and other["state"] == "ahead" and not other.get("booked") \
                        and other["phase"] == first["phase"] \
                        and other["in_nm"] == first["in_nm"] and other["phase"] != "enroute":
                    other["state"] = "next"
            break
    # once you've left, the departure airport's controllers are behind you for good: drop them
    items = [it for it in items if not (it["phase"] == "dep" and it["state"] == "passed")]
    return {"items": items, "total_nm": total, "along_nm": None if along is None else round(along, 1)}
