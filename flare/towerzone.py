"""A tower's area drawn from the airport's own runways, for the map when a tower controller is online.

The networks publish outlines for centres and approach areas, but none for towers. Flare draws its own in the way
real control zones are usually shaped: a circle around the airfield, with a lobe out along each approach so arriving
aircraft are inside it on final. It's a guide to who you're talking to, not the airport's real control zone.

Every piece contains the airport's centre (each lobe runs from it out past a runway end), so the outline is the
furthest point of any piece in each direction from the centre, found every few degrees.
"""
from __future__ import annotations

import math
from typing import Optional

RADIUS_NM = 5.0          # circle around the airfield
FINAL_NM = 8.0           # lobes reach this far out beyond each runway end
LOBE_HALF_NM = 2.5       # half the width of a lobe
STEP_DEG = 5
NM_PER_DEG = 60.0


def _seg_dist(px: float, py: float, ax: float, ay: float, bx: float, by: float) -> float:
    dx, dy = bx - ax, by - ay
    t = 0.0 if dx == dy == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


def tower_zone(ends: list) -> Optional[list[list[float]]]:
    """Outline [[lat, lon], ...] around an airport's runway ends (objects with lat, lon, heading), or None."""
    ends = [e for e in ends if e.lat is not None and e.lon is not None]
    if not ends:
        return None
    clat = sum(e.lat for e in ends) / len(ends)
    clon = sum(e.lon for e in ends) / len(ends)
    k = math.cos(math.radians(clat))

    def xy(lat: float, lon: float) -> tuple[float, float]:        # nm east, nm north of the centre
        return (lon - clon) * NM_PER_DEG * k, (lat - clat) * NM_PER_DEG

    lobes = []                                                   # from the centre out past each runway end
    for e in ends:
        tx, ty = xy(e.lat, e.lon)
        out = math.radians((e.heading or 0) + 180)               # out along the approach, away from the runway
        lobes.append((tx + FINAL_NM * math.sin(out), ty + FINAL_NM * math.cos(out)))

    def inside(x: float, y: float) -> bool:
        if math.hypot(x, y) <= RADIUS_NM:
            return True
        return any(_seg_dist(x, y, 0, 0, fx, fy) <= LOBE_HALF_NM for fx, fy in lobes)

    pts = []
    for deg in range(0, 360, STEP_DEG):
        a = math.radians(deg)
        lo, hi = RADIUS_NM, RADIUS_NM + FINAL_NM + 40            # the edge is somewhere between these
        for _ in range(24):
            mid = (lo + hi) / 2
            if inside(mid * math.sin(a), mid * math.cos(a)):
                lo = mid
            else:
                hi = mid
        pts.append([round(clat + lo * math.cos(a) / NM_PER_DEG, 5), round(clon + lo * math.sin(a) / NM_PER_DEG / k, 5)])
    pts.append(pts[0])
    return pts
