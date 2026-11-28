"""Small geodesy helpers. Distances are in feet, angles in degrees."""
from __future__ import annotations

import math

EARTH_RADIUS_FT = 20_925_646.3
FT_PER_NM = 6076.12


def norm360(a: float) -> float:
    return a % 360.0


def angle_diff(a: float, b: float) -> float:
    """Signed smallest difference a - b, in (-180, 180]."""
    d = (a - b + 180.0) % 360.0 - 180.0
    return 180.0 if d == -180.0 else d


def haversine_ft(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_FT * math.asin(min(1.0, math.sqrt(a)))


def bearing_deg(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dl = math.radians(lon2 - lon1)
    y = math.sin(dl) * math.cos(p2)
    x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return norm360(math.degrees(math.atan2(y, x)))


def destination(lat: float, lon: float, brg: float, dist_ft: float) -> tuple[float, float]:
    d = dist_ft / EARTH_RADIUS_FT
    b = math.radians(brg)
    p1, l1 = math.radians(lat), math.radians(lon)
    p2 = math.asin(math.sin(p1) * math.cos(d) + math.cos(p1) * math.sin(d) * math.cos(b))
    l2 = l1 + math.atan2(math.sin(b) * math.sin(d) * math.cos(p1),
                         math.cos(d) - math.sin(p1) * math.sin(p2))
    return math.degrees(p2), (math.degrees(l2) + 540.0) % 360.0 - 180.0


def along_cross(lat0: float, lon0: float, hdg: float, lat: float, lon: float) -> tuple[float, float]:
    """Position of (lat, lon) relative to a line starting at (lat0, lon0) on heading hdg.

    Returns (along_ft, cross_ft); cross is positive to the right of the line.
    """
    d = haversine_ft(lat0, lon0, lat, lon)
    if d < 1e-6:
        return 0.0, 0.0
    rel = math.radians(angle_diff(bearing_deg(lat0, lon0, lat, lon), hdg))
    return d * math.cos(rel), d * math.sin(rel)


def wind_components(wind_from_deg: float, wind_kt: float, ref_hdg: float) -> tuple[float, float]:
    """(headwind, crosswind) in knots. Headwind positive = on the nose,
    crosswind positive = from the right."""
    rel = math.radians(angle_diff(wind_from_deg, ref_hdg))
    return wind_kt * math.cos(rel), wind_kt * math.sin(rel)
