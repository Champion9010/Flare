"""Small in-flight helpers that watch the live data:

* Pause at top of descent: pauses the sim when you reach the descent point for your SimBrief
  destination, so you can step away during cruise (3 nm per 1,000 ft rule, plus 5 nm).
* Stand/gate detection: pre-loads the airport layout where you're parked and before arrival, so
  the flight log can say which stand you left from and arrived at.
* 1-second flight path for Flare Premium (5 seconds otherwise).
"""
from __future__ import annotations

import logging
import math
import threading
import time
from typing import Callable, Optional

log = logging.getLogger(__name__)

TICK_S = 3
TOD_BUFFER_NM = 5


def dist_nm(lat1, lon1, lat2, lon2) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    return 2 * 3440.065 * math.asin(math.sqrt(min(1.0, a)))


def destination(plan: Optional[dict]) -> Optional[tuple]:
    """(icao, lat, lon) of the SimBrief destination."""
    if not plan:
        return None
    pts = plan.get("route_points") or []
    if pts and pts[-1][1] is not None:
        return plan.get("destination") or pts[-1][0], pts[-1][1], pts[-1][2]
    return None


def tod_distance_nm(alt_ft: float, dest_elev_ft: float) -> float:
    return max(0.0, (alt_ft - dest_elev_ft) / 1000.0 * 3.0) + TOD_BUFFER_NM


class Copilot:
    def __init__(self, settings, engine, flight: Callable[[], Optional[dict]] = lambda: None, premium=None,
                 publish: Callable[[str, dict], None] = lambda e, d: None):
        self.settings, self.engine, self.flight, self.premium, self.publish = settings, engine, flight, premium, publish
        self.tod_done = False
        self._prefetched: set = set()

    def dest_elevation(self, icao: str) -> float:
        db = getattr(self.engine.detector, "runways", None)
        for e in getattr(db, "ends", []) or []:
            if e.airport == icao and e.elevation_ft is not None:
                return e.elevation_ft
        return 0.0

    def check_tod(self, s) -> Optional[dict]:
        """Pause at the top of descent once per flight. Returns what happened, for tests and the UI."""
        if s.on_ground:
            self.tod_done = False
            return None
        if self.tod_done or not self.settings.get("pause_tod"):
            return None
        dest = destination(self.flight())
        if not dest:
            return None
        icao, lat, lon = dest
        elev = self.dest_elevation(icao)
        if s.alt_ft - elev < 8000 or s.vs_fpm < -1000:      # already descending: too late to pause usefully
            return None
        d = dist_nm(s.lat, s.lon, lat, lon)
        tod = tod_distance_nm(s.alt_ft, elev)
        if d > tod:
            return None
        self.tod_done = True
        r = self.engine.sim_command("pause")
        msg = {"kind": "tod", "dist_nm": round(d), "dest": icao, "ok": not r.get("error"),
               "text": f"Paused at top of descent — {round(d)} nm to {icao}" if not r.get("error")
               else f"Top of descent — {round(d)} nm to {icao} (couldn't pause the sim)"}
        self.publish("notice", msg)
        log.info(msg["text"])
        return msg

    def prefetch_stands(self, s) -> None:
        """Load the airport layout (in this background thread) so stands can be named at block-on/off."""
        ground = getattr(self.engine, "ground", None)
        if ground is None:
            return
        spots = []
        if s.on_ground and s.gs_kt < 5:
            spots.append((s.lat, s.lon))
        dest = destination(self.flight())
        if dest and not s.on_ground and dist_nm(s.lat, s.lon, dest[1], dest[2]) < 60:
            spots.append((dest[1], dest[2]))
        for lat, lon in spots:
            key = ground.tile_key(lat, lon)
            if key not in self._prefetched:
                self._prefetched.add(key)
                try:
                    ground.tile(*ground.tile_xy(lat, lon))
                except Exception as e:
                    log.debug("Stand prefetch failed: %s", e)

    def track_rate(self) -> None:
        fl = getattr(self.engine, "flights", None)
        if fl is not None:
            fl.track_every_s = 1.0 if (self.premium is not None and self.premium.active) else 5.0

    def tick(self) -> None:
        s = self.engine.last_sample
        self.track_rate()
        if s is None or time.time() - getattr(self.engine, "last_sample_wall", 0) > 10:
            return
        self.check_tod(s)
        self.prefetch_stands(s)

    def run(self) -> None:
        while True:
            try:
                self.tick()
            except Exception:
                log.exception("Copilot tick failed")
            time.sleep(TICK_S)

    def start(self) -> None:
        threading.Thread(target=self.run, daemon=True, name="flare-copilot").start()
