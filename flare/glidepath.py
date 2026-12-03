"""The glidepath angle a landing should be judged against.

Most approaches are 3°, but some are much steeper (London City 5.5°, Lugano 6.65°). Judging those
against 3° marks a perfectly flown approach as off the glidepath. In order of preference Flare uses:

1. the ILS the pilot flew: MSFS reports the tuned glideslope's angle, and it counts when the localizer
   needle was near the centre on short final, so the ILS belongs to the runway that was landed on;
2. the published angle of a known steep approach (for approaches without an ILS glideslope);
3. the standard 3°.
"""
from __future__ import annotations

import statistics
from typing import Optional, Sequence

from .models import Sample

DEFAULT_DEG = 3.0
MIN_DEG, MAX_DEG = 2.5, 8.0         # anything outside this is a bad reading, not a real glidepath

# (airport, runway) -> published approach angle, for approaches that aren't 3° and may not have an ILS
# glideslope in the sim. The runway is None when the angle applies to every runway at the airport.
PUBLISHED: dict[tuple[str, Optional[str]], float] = {
    ("EGLC", None): 5.5,            # London City, both directions
    ("LSZA", "01"): 6.65,           # Lugano LOC/DME 01
}


def published(airport: str, runway: str) -> Optional[float]:
    airport, runway = (airport or "").upper(), (runway or "").upper()
    return PUBLISHED.get((airport, runway)) or PUBLISHED.get((airport, None))


def from_ils(app: Sequence[Sample], td_alt: float) -> Optional[float]:
    """The tuned ILS glideslope's angle, if it was the ILS for the landing runway.

    Uses the samples from 1000 ft down to 100 ft above touchdown where the localizer needle was within
    half scale: a parallel runway's localizer is at full scale on short final, so a centred needle means
    the ILS was for this runway."""
    angles = []
    for s in app:
        h = s.alt_ft - td_alt
        if 100 <= h <= 1000 and s.ils_gs_deg is not None and s.ils_loc_dev is not None \
                and abs(s.ils_loc_dev) <= 0.5 and MIN_DEG <= s.ils_gs_deg <= MAX_DEG:
            angles.append(s.ils_gs_deg)
    if len(angles) < 3:
        return None
    return round(statistics.median(angles), 2)


def for_landing(app: Sequence[Sample], td_alt: float, airport: str = "", runway: str = "") -> tuple[float, str]:
    """(angle, source) with source "ils", "published" or "default"."""
    ils = from_ils(app, td_alt)
    if ils is not None:
        return ils, "ils"
    pub = published(airport, runway)
    if pub is not None:
        return pub, "published"
    return DEFAULT_DEG, "default"
