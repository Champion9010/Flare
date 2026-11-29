"""The trail of the flight in progress, for the live map (independent of departure/landing events)."""
from __future__ import annotations

import threading
from typing import Optional

from .geo import haversine_ft
from .models import Sample

EVERY_S = 4.0
MAX_POINTS = 20000              # ~22 hours at 4 s
PARKED_RESET_S = 600            # parked this long: the next movement starts a new trail


class LiveTrack:
    def __init__(self):
        self.points: list[list] = []
        self._last: Optional[Sample] = None
        self._parked_since: Optional[float] = None
        self._lock = threading.Lock()

    def feed(self, s: Sample) -> None:
        with self._lock:
            last = self._last
            if last is not None:
                if s.t < last.t - 1:                                       # sim reset / new flight
                    self.points = []
                elif haversine_ft(last.lat, last.lon, s.lat, s.lon) > max(3000.0, (s.t - last.t) * 2000):
                    if s.on_ground or last.on_ground:                      # ground teleport: new flight
                        self.points = []
                    else:                                                  # slew in the air: break the line
                        self.points.append(None)
            if s.on_ground and s.gs_kt < 1:
                self._parked_since = self._parked_since if self._parked_since is not None else s.t
                if s.t - self._parked_since > PARKED_RESET_S and self.points:
                    self.points = []
            else:
                self._parked_since = None
            self._last = s
            moving = not s.on_ground or s.gs_kt > 2
            if moving and (not self.points or self.points[-1] is None or s.t - self.points[-1][0] >= EVERY_S):
                self.points.append([round(s.t, 1), round(s.lat, 5), round(s.lon, 5), round(s.alt_ft),
                                    round(s.gs_kt), round(s.heading_deg)])
                if len(self.points) > MAX_POINTS:
                    self.points = self.points[-MAX_POINTS:]

    def snapshot(self, since_t: Optional[float] = None) -> list:
        with self._lock:
            if since_t is None:
                return list(self.points)
            return [p for p in self.points if p is None or p[0] > since_t]
