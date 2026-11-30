"""Trails for other traffic (online networks and Flare pilots).

The feeds only give each aircraft's current position, so Flare remembers where it has seen them
while it runs. Every aircraft gets a short recent trail; the full history (up to 2 hours) is there
for the one you click on.
"""
from __future__ import annotations

import threading
import time
from collections import deque
from typing import Optional

MAX_POINTS = 480           # ~2 h at one point every 15 s
SHORT = 24                 # points sent with every aircraft (~6-12 min)
FORGET_S = 600             # drop aircraft not seen for 10 minutes
MIN_MOVE_DEG = 0.0002      # ~20 m: keeps taxiing, skips parked aircraft unless 2 minutes have passed
JUMP_DEG = 3.0             # a jump this big (reconnect, slew) starts a new trail


class TrailStore:
    def __init__(self, now=time.time):
        self.now = now
        self._t: dict[str, deque] = {}
        self._seen: dict[str, float] = {}
        self._lock = threading.Lock()

    def add(self, key: str, lat, lon, alt) -> None:
        if lat is None or lon is None:
            return
        t = self.now()
        with self._lock:
            d = self._t.get(key)
            if d is None:
                d = self._t[key] = deque(maxlen=MAX_POINTS)
            self._seen[key] = t
            if d:
                pt, plat, plon, _ = d[-1]
                moved = max(abs(lat - plat), abs(lon - plon))
                if moved > JUMP_DEG:
                    d.clear()
                elif moved < MIN_MOVE_DEG and t - pt < 120:
                    return
            d.append((t, round(lat, 5), round(lon, 5), round(alt or 0)))

    def feed(self, prefix: str, pilots: list, key: str = "callsign") -> None:
        for p in pilots:
            k = p.get(key)
            if k:
                self.add(f"{prefix}:{k}", p.get("lat"), p.get("lon"), p.get("alt"))
        self.prune()

    def prune(self) -> None:
        cut = self.now() - FORGET_S
        with self._lock:
            for k in [k for k, s in self._seen.items() if s < cut]:
                self._t.pop(k, None)
                self._seen.pop(k, None)

    def seed(self, key: str, pts: list, spacing_s: float = 15.0) -> bool:
        """Take a longer history recorded by the Flare live service (oldest first: [[lat, lon, alt], ...])."""
        if not pts:
            return False
        now = self.now()
        with self._lock:
            d = self._t.get(key)
            if d is not None and len(d) >= len(pts):
                return False
            nd = deque(((now - (len(pts) - i) * spacing_s, round(p[0], 5), round(p[1], 5), round(p[2] or 0)) for i, p in enumerate(pts)),
                       maxlen=MAX_POINTS)
            if d:                                          # keep what we've seen since, if it's newer
                nd.append(d[-1])
            self._t[key] = nd
            self._seen[key] = now
        return True

    def short(self, key: str, n: int = SHORT) -> list:
        with self._lock:
            d = self._t.get(key)
            return [[p[1], p[2], p[3]] for p in list(d)[-n:]] if d else []

    def full(self, key: str) -> Optional[list]:
        with self._lock:
            d = self._t.get(key)
            return [[p[1], p[2], p[3]] for p in d] if d else None

    def attach(self, prefix: str, pilots: list, key: str = "callsign") -> list:
        """Copies of the pilots with their recent trail."""
        return [{**p, "trail": self.short(f"{prefix}:{p.get(key)}")} for p in pilots]
