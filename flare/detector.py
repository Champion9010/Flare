"""State machine that finds landings in a telemetry stream."""
from __future__ import annotations

import logging
from collections import deque
from typing import Any, Optional

from .analysis import TAXI_SPEED_KT, analyze
from .departure import CLIMB_END_FT, analyze_departure
from .geo import angle_diff, haversine_ft
from .models import Sample
from .runways import RunwayDB

log = logging.getLogger(__name__)


class LandingDetector:
    """Feed it samples; it returns ("touchdown", report) about a second after
    first contact and ("landing", report) once the aircraft turns off the runway
    (or stops, or goes around for a touch-and-go). The rollout figures still end at
    taxi speed; the extra samples draw the path to the turn-off."""

    SPAWN_AIR_GS_KT = 40.0   # below this (and low), a first "airborne" frame is the sim loading, not flight

    def __init__(self, runways: Optional[RunwayDB] = None, history_s: float = 240.0,
                 arm_agl_ft: float = 100.0, go_around_agl_ft: float = 150.0,
                 stop_gs_kt: float = TAXI_SPEED_KT, max_rollout_s: float = 180.0,
                 max_turnoff_s: float = 60.0,
                 min_bounce_air_s: float = 0.15, prelim_delay_s: float = 1.0):
        self.runways = runways
        self.history_s = history_s
        self.arm_agl_ft = arm_agl_ft
        self.go_around_agl_ft = go_around_agl_ft
        self.stop_gs_kt = stop_gs_kt
        self.max_rollout_s = max_rollout_s
        self.max_turnoff_s = max_turnoff_s
        self.min_bounce_air_s = min_bounce_air_s
        self.prelim_delay_s = prelim_delay_s
        self.reset()

    def reset(self) -> None:
        self.state = "unknown"
        self.buf: deque[Sample] = deque()
        self.win: list[Sample] = []
        self.td_idx = 0
        self.contacts: list[tuple[int, Optional[int]]] = []
        self._lift_idx: Optional[int] = None
        self._prelim_sent = False
        self._slow_t: Optional[float] = None    # when the rollout slowed to taxi speed
        self._rwy: Any = None                   # runway matched at touchdown (for the turn-off), False if none
        self.last: Optional[Sample] = None
        self.dep: Optional[dict] = None        # departure being captured

    # ------------------------------------------------------------------ feed
    def feed(self, s: Sample) -> list[tuple[str, dict]]:
        events: list[tuple[str, dict]] = []
        last = self.last
        if last is not None:
            if s.t <= last.t:
                if s.t < last.t - 1.0:          # sim time jumped back: new flight / reload
                    log.info("Simulation time reset; clearing state")
                    events += self.flush()
                    self.reset()
                else:
                    return events               # paused / duplicate frame
            else:
                # A jump no aircraft could fly (loading a flight, slew, map teleport), however
                # long the gap; flight loading in MSFS 2024 can take many seconds of sim time.
                dist = haversine_ft(last.lat, last.lon, s.lat, s.lon)
                if dist > max(3000.0, (s.t - last.t) * 1200 * 1.68781):
                    log.info("Teleport/slew detected (%.1f nm in %.1f s); clearing state",
                             dist / 6076.12, s.t - last.t)
                    events += self.flush()
                    self.reset()
        self.last = s

        self.buf.append(s)
        while self.buf and self.buf[0].t < s.t - self.history_s:
            self.buf.popleft()

        started_dep = False
        if self.state == "unknown":
            # While a flight loads, the sim can report "not on ground" for a moment as the aircraft settles onto
            # its gear: that isn't flying. Only start in the air when the aircraft clearly is airborne.
            if s.on_ground:
                self._set_state("ground", s)
            elif s.agl_ft > self.arm_agl_ft or s.gs_kt > self.SPAWN_AIR_GS_KT:
                self._set_state("air", s)
        elif self.state == "ground":
            prev = self.buf[-2] if len(self.buf) > 1 else None
            if self.dep is None and prev is not None and prev.on_ground and not s.on_ground and s.gs_kt > 30:
                self.dep = {"win": list(self.buf), "lift": len(self.buf) - 1}
                started_dep = True
                log.info("Liftoff at %.0f kt IAS / %.0f kt GS; capturing departure", s.ias_kt, s.gs_kt)
            if not s.on_ground and s.agl_ft > self.arm_agl_ft:
                self._set_state("air", s)
        elif self.state == "air":
            if s.on_ground:
                self._begin_landing()
        elif self.state == "landing":
            events += self._landing_step(s)

        if self.dep is not None and not started_dep:
            events += self._departure_step(s)
        return events

    def _set_state(self, new: str, s: Sample) -> None:
        if new != self.state:
            log.info("Flight phase %s -> %s (on ground %s, AGL %.0f ft, GS %.0f kt)",
                     self.state, new, s.on_ground, s.agl_ft, s.gs_kt)
            self.state = new

    # -------------------------------------------------------------- internals
    def _departure_step(self, s: Sample) -> list[tuple[str, dict]]:
        d = self.dep
        if d is None:
            return []
        d["win"].append(s)
        lift = d["win"][d["lift"]]
        d["max_h"] = max(d.get("max_h", 0.0), s.alt_ft - lift.alt_ft)
        if s.on_ground and d["max_h"] < 20:
            # wheels left the ground only briefly (runway bump): not the real liftoff yet
            log.info("Liftoff at %.0f kt was a bump on the runway (max %.0f ft); still on the roll",
                     lift.ias_kt, d["max_h"])
            self.dep = None
            return []
        if s.alt_ft - lift.alt_ft < CLIMB_END_FT and s.t - lift.t < 150 and not \
                (s.on_ground and s.t - lift.t > 5):
            return []
        self.dep = None
        try:
            return [("departure", analyze_departure(d["win"], d["lift"], runways=self.runways))]
        except Exception:
            log.exception("Departure analysis failed")
            return []

    def _begin_landing(self) -> None:
        if self.last is not None:
            self._set_state("landing", self.last)
        self.state = "landing"
        self.win = list(self.buf)
        self.td_idx = len(self.win) - 1
        self.contacts = [(self.td_idx, None)]
        self._lift_idx = None
        self._prelim_sent = False
        self._slow_t = None
        self._rwy = None

    def _landing_step(self, s: Sample) -> list[tuple[str, dict]]:
        events = []
        prev = self.win[-1]
        self.win.append(s)
        i = len(self.win) - 1
        td = self.win[self.td_idx]

        if prev.on_ground and not s.on_ground:
            self._lift_idx = i
        elif not prev.on_ground and s.on_ground and self._lift_idx is not None:
            if s.t - self.win[self._lift_idx].t >= self.min_bounce_air_s:
                c_idx, _ = self.contacts[-1]
                self.contacts[-1] = (c_idx, self._lift_idx)
                self.contacts.append((i, None))
            self._lift_idx = None

        if not self._prelim_sent and s.t - td.t >= self.prelim_delay_s:
            self._prelim_sent = True
            events.append(("touchdown", self._analyze("preliminary")))

        if self._slow_t is None and s.on_ground and s.gs_kt < self.stop_gs_kt and s.t - td.t > 2.0:
            self._slow_t = s.t
        if not s.on_ground and s.agl_ft > self.go_around_agl_ft:
            events += self._finish("touch_and_go", next_state="air")
        elif self._slow_t is not None and s.on_ground and self._turned_off(s):
            events += self._finish("full_stop", next_state="ground")
        elif s.t - td.t > self.max_rollout_s:
            events += self._finish("full_stop", next_state="ground" if s.on_ground else "air")
        return events

    TURNOFF_CLEAR_FT = 40.0  # this far past the runway edge: off the runway
    TURNOFF_HDG_DEG = 30.0   # with no runway matched, heading this far from the landing heading: turning off
    STOPPED_KT = 3.0

    def _turned_off(self, s: Sample) -> bool:
        """Slowed to taxi speed: has the aircraft left the runway, stopped, or been at it too long?"""
        assert self._slow_t is not None                  # set when the rollout slowed, before this is asked
        if s.gs_kt < self.STOPPED_KT or s.t - self._slow_t > self.max_turnoff_s:
            return True
        td = self.win[self.td_idx]
        if self._rwy is None:
            self._rwy = False
            if self.runways is not None and len(self.runways):
                try:
                    self._rwy = self.runways.match(td.lat, td.lon, td.track_deg if td.gs_kt > 20 else td.heading_deg) \
                        or self.runways.match(td.lat, td.lon, td.heading_deg) or False
                except Exception:
                    log.exception("Runway match for the turn-off failed")
        if self._rwy:
            e = self._rwy.end
            from .geo import along_cross
            tlat, tlon = e.threshold
            al, cr = along_cross(tlat, tlon, e.heading, s.lat, s.lon)
            return abs(cr) > e.width_ft / 2 + self.TURNOFF_CLEAR_FT or al > e.landing_distance_ft
        return abs(angle_diff(s.heading_deg, td.heading_deg)) > self.TURNOFF_HDG_DEG   # no runway: the turn itself

    def flush(self) -> list[tuple[str, dict]]:
        """Finish a landing still waiting for the turn-off (the flight is ending, or the sim reloaded)."""
        if self.state != "landing" or not self.win:
            return []
        if self._slow_t is None:
            return []           # still rolling fast: not a finished landing yet
        return self._finish("full_stop", next_state="ground")

    def _analyze(self, kind: str) -> dict:
        contacts = list(self.contacts)
        if self._lift_idx is not None:   # currently airborne in a bounce
            c_idx, _ = contacts[-1]
            contacts[-1] = (c_idx, self._lift_idx)
        return analyze(self.win, self.td_idx, contacts, kind=kind, runways=self.runways)

    def _finish(self, kind: str, next_state: str) -> list[tuple[str, dict]]:
        events = []
        if not self._prelim_sent:
            self._prelim_sent = True
            events.append(("touchdown", self._analyze("preliminary")))
        try:
            events.append(("landing", self._analyze(kind)))
        except Exception:  # never let one bad analysis kill the stream
            log.exception("Landing analysis failed")
        if self.last is not None:
            self._set_state(next_state, self.last)
        self.state = next_state
        self.win = []
        self.contacts = []
        self._lift_idx = None
        return events
