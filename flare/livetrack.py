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
        self.points: list[Optional[list]] = []      # None breaks the line (slew)
        self.landings: list[dict] = []          # touchdowns on this trail, for the map's landing markers
        self._last: Optional[Sample] = None
        self._parked_since: Optional[float] = None
        self.gen = 0                            # bumped on every reset, so the map knows to drop the old trail
        self._ended = False                     # kept for saved in-flight files from older versions
        self._lock = threading.Lock()

    def feed(self, s: Sample) -> None:
        with self._lock:
            last = self._last
            if last is not None:
                if s.t < last.t - 1:                                       # sim reset / new flight
                    self._reset()
                elif haversine_ft(last.lat, last.lon, s.lat, s.lon) > max(3000.0, (s.t - last.t) * 2000):
                    if s.on_ground or last.on_ground:                      # ground teleport: new flight
                        self._reset()
                    else:                                                  # slew in the air: break the line
                        self.points.append(None)
            if s.on_ground and s.gs_kt < 1:
                self._parked_since = self._parked_since if self._parked_since is not None else s.t
                if s.t - self._parked_since > PARKED_RESET_S and self.points:
                    self._reset()
            else:
                self._parked_since = None
            self._last = s
            moving = not s.on_ground or s.gs_kt > 2
            if moving and (not self.points or self.points[-1] is None or s.t - self.points[-1][0] >= EVERY_S):
                self.points.append([round(s.t, 1), round(s.lat, 5), round(s.lon, 5), round(s.alt_ft),
                                    round(s.gs_kt), round(s.heading_deg)])
                if len(self.points) > MAX_POINTS:
                    self.points = self.points[-MAX_POINTS:]

    def _reset(self) -> None:
        self.points, self.landings, self._ended = [], [], False
        self.gen += 1

    def clear(self) -> None:
        """'Clear map': start the live trail afresh (the logbook keeps every flight's route)."""
        with self._lock:
            self._reset()

    def flight_ended(self) -> None:
        """The flight was logged: clear its trail and landing markers, so the map is ready for the next one."""
        with self._lock:
            self._reset()

    def add_landing(self, rep: dict) -> None:
        """A logged landing: remember where it touched down and how it went, for its marker on the map."""
        td = rep.get("touchdown") or {}
        if td.get("lat") is None or td.get("lon") is None:
            return
        sc = rep.get("score") or {}
        rw = rep.get("runway") or {}
        with self._lock:
            self.landings.append({
                "id": rep.get("id"), "lat": round(td["lat"], 6), "lon": round(td["lon"], 6),
                "vs_fpm": td.get("vs_fpm"), "ias_kt": td.get("ias_kt"), "gs_kt": td.get("gs_kt"), "g": td.get("g_peak"),
                "wind_dir": td.get("wind_dir_deg"), "wind_kt": td.get("wind_kt"), "label": td.get("label"),
                "score": sc.get("total"), "grade": sc.get("grade"),
                "runway": f"{rw.get('airport', '')} {rw.get('ident', '')}".strip() if rw else "",
                "bounces": len(rep.get("bounces") or []), "kind": rep.get("kind") or "landing",
            })
            self.landings = self.landings[-20:]

    def landings_snapshot(self) -> list:
        with self._lock:
            return list(self.landings)

    def snapshot(self, since_t: Optional[float] = None) -> list:
        with self._lock:
            if since_t is None:
                return list(self.points)
            # the points after since_t, and only the breaks among them (or right after the map's last point):
            # sending every old break again would cut each new point off from the next
            out: list = []
            last_t: Optional[float] = None
            for p in self.points:
                if p is None:
                    if last_t is not None and last_t >= since_t:
                        out.append(None)
                    continue
                last_t = p[0]
                if p[0] > since_t:
                    out.append(p)
            return out
