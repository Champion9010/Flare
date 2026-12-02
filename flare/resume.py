"""Keep the flight in progress across a Flare restart (an update, a crash, or closing it by mistake).

Every few seconds, and when Flare quits, the flight so far is written to inflight.json: the plan and any
diversion, the gate-to-gate flight being built (block-off, departure, track, fuel), and the live map's trail
and landing markers. On the next start it's put back, then checked against the first sample from the
simulator: if the aircraft is where it could be by now and the sim's clock kept running, the flight simply
carries on. If not (a different flight, or the sim was restarted), the old progress is dropped, and a flight
that had already landed is logged rather than lost.
"""
from __future__ import annotations

import json
import logging
import os
import threading
import time
from dataclasses import asdict, fields
from pathlib import Path
from typing import Optional

from .geo import haversine_ft
from .models import Sample

log = logging.getLogger(__name__)

SAVE_EVERY_S = 10.0
MAX_AGE_S = 6 * 3600            # older than this, it's not the same flight any more
FT_PER_NM = 6076.12
MAX_SPEED_NM_S = 700 / 3600     # how far the aircraft could have gone while Flare was closed
SAMPLE_FIELDS = {f.name for f in fields(Sample)}


def _sample(d: Optional[dict]) -> Optional[Sample]:
    if not d:
        return None
    try:
        return Sample(**{k: v for k, v in d.items() if k in SAMPLE_FIELDS})
    except TypeError:
        return None


class Resume:
    def __init__(self, path: Path, engine, app):
        self.path, self.engine, self.app = Path(path), engine, app
        self.pending: Optional[dict] = None       # restored, waiting for the first sample to confirm it
        self._lock = threading.Lock()

    # ------------------------------------------------------------------ save
    def snapshot(self) -> Optional[dict]:
        fb, live, s = self.engine.flights, self.engine.live, self.engine.last_sample
        flight = ({k: (list(v) if isinstance(v, list) else v) for k, v in list(fb.flight.items()) if k != "_prev"}
                  if fb.flight else None)
        with live._lock:
            points, landings = list(live.points), list(live.landings)
            live_state = {"gen": live.gen, "ended": live._ended}
        if not (flight or self.app.flight or points):
            return None
        return {
            "format": 1, "saved_at": time.time(),
            "plan": self.app.flight, "diversion": self.app.diversion,
            "flight": flight, "taxi_start": asdict(fb.taxi_start) if fb.taxi_start else None,
            "still_since": fb.still_since, "taxi_start_wall": fb.taxi_start_wall,
            "live": {"points": points, "landings": landings, **live_state},
            "last": {"lat": s.lat, "lon": s.lon, "t": s.t, "on_ground": s.on_ground} if s else None,
        }

    def save(self) -> None:
        with self._lock:
            if self.pending is not None:          # not confirmed yet: keep the saved copy as it is
                return
            try:
                snap = self.snapshot()
            except RuntimeError:                  # changed while copying: the next save gets it
                return
            if snap is None:
                self.path.unlink(missing_ok=True)
                return
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(snap), encoding="utf-8")
            os.replace(tmp, self.path)            # never a half-written file

    # ------------------------------------------------------------------ restore
    def restore(self, now: Optional[float] = None) -> bool:
        """Put back a recent flight in progress. Returns True if there was one."""
        now = time.time() if now is None else now
        try:
            snap = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return False
        if snap.get("format") != 1 or now - (snap.get("saved_at") or 0) > MAX_AGE_S:
            self.path.unlink(missing_ok=True)
            return False
        self.app.flight, self.app.diversion = snap.get("plan"), snap.get("diversion")
        fb, live = self.engine.flights, self.engine.live
        if snap.get("flight"):
            fb.flight = {**snap["flight"], "_prev": None, "_track_t": -1e9}
        fb.taxi_start = _sample(snap.get("taxi_start"))
        fb.still_since = snap.get("still_since")
        fb.taxi_start_wall = snap.get("taxi_start_wall")
        lv = snap.get("live") or {}
        if lv.get("ended") or not (snap.get("flight") or snap.get("plan")):
            # that flight was logged, cancelled or ended: there's nothing to carry on, so its trail stays gone
            lv = {"gen": lv.get("gen")}
        with live._lock:                          # the trail goes back on the map once the sim confirms the flight
            live.points, live.landings = [], []
            live.gen, live._ended = int(lv.get("gen") or 0) + 1, False
        self._live = lv
        self.pending = snap
        log.info("Resumed the flight in progress from %s ago%s", f"{(now - snap['saved_at']) / 60:.0f} min",
                 f" ({(snap.get('plan') or {}).get('origin')} → {(snap.get('plan') or {}).get('destination')})"
                 if snap.get("plan") else "")
        return True

    def check(self, s: Sample, now: Optional[float] = None) -> bool:
        """First sample after a restore: carry on if it's plausibly the same flight. Returns True if kept."""
        snap, self.pending = self.pending, None
        if snap is None:
            return True
        now = time.time() if now is None else now
        last = snap.get("last")
        same = True
        if last:
            away_nm = haversine_ft(last["lat"], last["lon"], s.lat, s.lon) / FT_PER_NM
            reach_nm = max(5.0, (now - snap["saved_at"]) * MAX_SPEED_NM_S)
            same = away_nm <= reach_nm and s.t >= last["t"] - 5        # the sim's clock kept running
        if same:
            log.info("Same flight: carrying on")
            lv, live = getattr(self, "_live", {}) or {}, self.engine.live
            with live._lock:                      # now put the trail and landing markers back
                live.points = (lv.get("points") or []) + live.points
                live.landings = (lv.get("landings") or []) + live.landings
                live.gen += 1
            return True
        log.info("A different flight (or the sim restarted): the saved progress is dropped")
        fb, live = self.engine.flights, self.engine.live
        fb.last = None
        for fl in fb.flush():                    # it had landed: log it rather than lose it
            self.engine._on_flight(fl)
        fb.taxi_start = fb.still_since = None
        live._reset()
        return False

    def discard(self) -> None:
        """The flight was ended, cancelled or the map cleared: nothing saved is put back, and the file goes."""
        with self._lock:
            self.pending, self._live = None, {}
            if self.engine.on_first_sample == self.check:
                self.engine.on_first_sample = None
            self.path.unlink(missing_ok=True)

    # ------------------------------------------------------------------ running
    def run(self) -> None:
        while True:
            time.sleep(SAVE_EVERY_S)
            try:
                self.save()
            except Exception:
                log.exception("Couldn't save the flight in progress")

    def start(self) -> None:
        threading.Thread(target=self.run, daemon=True, name="flare-resume").start()
