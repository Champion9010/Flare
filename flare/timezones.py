"""The time zone an airport is in, worked out without a map of zone boundaries.

Each IANA zone has a main city (tzdata's zone.tab, copied into data/timezones.csv). An airport takes the zone
of the nearest of those cities in its own country (the country comes from the ICAO code, see countries.py).
Most countries have one zone, so that's exact. In the big countries the zones' main cities are far apart, so a
few more cities are added for them below: they keep, for example, Orlando on Eastern time and Pensacola on
Central. It can still be wrong right next to a zone line; the panel calls it "Local time" and shows the offset.
The offset itself (and summer time) is worked out by the browser from the zone name.
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Optional

from .countries import country

DATA = Path(__file__).parent / "data" / "timezones.csv"

# extra cities for countries whose zones' main cities leave big gaps: (country, zone, lat, lon)
EXTRA = [
    ("US", "America/New_York", 25.77, -80.19), ("US", "America/New_York", 28.54, -81.38),     # Miami, Orlando
    ("US", "America/New_York", 30.44, -84.28), ("US", "America/New_York", 33.75, -84.39),     # Tallahassee, Atlanta
    ("US", "America/New_York", 35.23, -80.84), ("US", "America/New_York", 38.9, -77.04),      # Charlotte, Washington
    ("US", "America/New_York", 42.36, -71.06), ("US", "America/New_York", 40.44, -80.0),      # Boston, Pittsburgh
    ("US", "America/New_York", 41.5, -81.69), ("US", "America/New_York", 39.96, -83.0),       # Cleveland, Columbus
    ("US", "America/Chicago", 30.42, -87.22), ("US", "America/Chicago", 29.95, -90.07),       # Pensacola, New Orleans
    ("US", "America/Chicago", 29.76, -95.37), ("US", "America/Chicago", 32.78, -96.8),        # Houston, Dallas
    ("US", "America/Chicago", 29.42, -98.49), ("US", "America/Chicago", 35.47, -97.52),       # San Antonio, Oklahoma City
    ("US", "America/Chicago", 39.1, -94.58), ("US", "America/Chicago", 38.63, -90.2),         # Kansas City, St Louis
    ("US", "America/Chicago", 35.15, -90.05), ("US", "America/Chicago", 36.16, -86.78),       # Memphis, Nashville
    ("US", "America/Chicago", 44.98, -93.27), ("US", "America/Chicago", 41.26, -95.93),       # Minneapolis, Omaha
    ("US", "America/Chicago", 46.88, -96.79), ("US", "America/Chicago", 33.52, -86.8),        # Fargo, Birmingham
    ("US", "America/Denver", 31.76, -106.49), ("US", "America/Denver", 35.08, -106.65),       # El Paso, Albuquerque
    ("US", "America/Denver", 40.76, -111.89), ("US", "America/Denver", 45.78, -108.5),        # Salt Lake City, Billings
    ("US", "America/Denver", 44.08, -103.23), ("US", "America/Phoenix", 32.22, -110.97),      # Rapid City, Tucson
    ("US", "America/Phoenix", 35.2, -111.65),                                                 # Flagstaff
    ("US", "America/Los_Angeles", 36.17, -115.14), ("US", "America/Los_Angeles", 37.77, -122.42),   # Las Vegas, San Francisco
    ("US", "America/Los_Angeles", 47.61, -122.33), ("US", "America/Los_Angeles", 45.52, -122.68),   # Seattle, Portland
    ("US", "America/Los_Angeles", 32.72, -117.16), ("US", "America/Los_Angeles", 47.66, -117.43),   # San Diego, Spokane
    ("CA", "America/Toronto", 45.42, -75.7), ("CA", "America/Edmonton", 51.05, -114.07),     # Ottawa, Calgary
    ("CA", "America/Vancouver", 48.43, -123.37),                                              # Victoria
    ("MX", "America/Mexico_City", 20.67, -103.35), ("MX", "America/Mexico_City", 25.69, -100.32),   # Guadalajara, Monterrey
    ("AU", "Australia/Sydney", -35.28, 149.13), ("AU", "Australia/Brisbane", -16.92, 145.77),   # Canberra, Cairns
    ("BR", "America/Sao_Paulo", -15.79, -47.88), ("BR", "America/Sao_Paulo", -22.91, -43.17),   # Brasilia, Rio
]

_ZONES: Optional[dict[str, list[tuple[str, float, float]]]] = None


def _load() -> dict[str, list[tuple[str, float, float]]]:
    global _ZONES
    if _ZONES is None:
        out: dict[str, list[tuple[str, float, float]]] = {}
        try:
            text = DATA.read_text(encoding="utf-8")
        except OSError:
            text = ""
        for line in text.splitlines():
            if not line or line.startswith("#"):
                continue
            cc, zone, la, lo = line.split(",")
            out.setdefault(cc, []).append((zone, float(la), float(lo)))
        for cc, zone, lat, lon in EXTRA:
            out.setdefault(cc, []).append((zone, lat, lon))
        _ZONES = out
    return _ZONES


def zone_for(icao: str, lat: Optional[float] = None, lon: Optional[float] = None) -> Optional[str]:
    """The IANA time zone (e.g. "America/New_York") of the airport, or None when it can't be told."""
    cc = country(icao)
    zones = _load().get(cc or "", [])
    if not zones:
        return None
    if len(zones) == 1 or lat is None or lon is None:
        return zones[0][0] if len({z[0] for z in zones}) == 1 else None
    cos = math.cos(math.radians(lat))
    return min(zones, key=lambda z: (z[1] - lat) ** 2 + ((z[2] - lon) * cos) ** 2)[0]
