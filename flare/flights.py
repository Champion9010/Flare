"""Builds whole flights (gate to gate) from the sample stream plus departure and landing events.

A flight starts when the aircraft begins to taxi (or at the departure, if taxi
wasn't seen), runs through takeoff and landing, and ends at block-on: stopped with
the engines shut down after a full-stop landing (or, when the sim doesn't report
engines, stopped for a moment; with engines left running, parked for 10 minutes). A flight that starts in the
air (spawned on approach) is still recorded, without departure data. Slewing in
the air doesn't break a flight; a teleport on the ground ends it.
"""
from __future__ import annotations

import logging
import re
import time
from typing import Optional

from .geo import haversine_ft
from .models import Sample

log = logging.getLogger(__name__)

KT_TO_FTS = 1.68781
STOP_GS_KT = 1.0
BLOCK_ON_STILL_S = 15.0         # stopped this long after landing = block-on
TAXI_START_GS_KT = 3.0
TRACK_EVERY_S = 5.0
GATE_STILL_S = 60.0             # stopped at least this long = parked at a gate/stand
PARKED_S = 600.0


def _grade(total: int) -> str:
    return ("A+" if total >= 95 else "A" if total >= 88 else "B" if total >= 78 else
            "C" if total >= 65 else "D" if total >= 50 else "F")


class FlightBuilder:
    def __init__(self):
        self.track_every_s = TRACK_EVERY_S          # 1 s for Flare Premium (set by the copilot)
        self.flight: Optional[dict] = None
        self.last: Optional[Sample] = None
        self.still_since: Optional[float] = None
        self.taxi_start: Optional[Sample] = None
        self.taxi_start_wall: Optional[float] = None    # real (UTC) time of the block-off, for the flight card

    # ------------------------------------------------------------------ samples
    def feed(self, s: Sample) -> list[dict]:
        """Returns finished flights (usually none)."""
        out: list[dict] = []
        last = self.last
        if last is not None and s.t <= last.t:
            if s.t < last.t - 1.0:                     # sim reset / new flight
                out += self._end("reset")
                self.taxi_start = self.still_since = None
            else:
                return out
        elif last is not None:
            dist = haversine_ft(last.lat, last.lon, s.lat, s.lon)
            if dist > max(3000.0, (s.t - last.t) * 1200 * KT_TO_FTS):
                if self.flight and not last.on_ground and not s.on_ground:
                    self.flight["slewed"] = True       # slew/teleport in the air: keep the flight
                else:
                    out += self._end("teleport")
                    self.taxi_start = self.still_since = None
                self.last = s
                return out
        self.last = s

        # ground movement bookkeeping (block-off / block-on)
        if s.on_ground:
            if s.gs_kt < STOP_GS_KT:
                if self.still_since is None:
                    self.still_since = s.t
                if self.flight is None and s.t - self.still_since > PARKED_S:
                    self.taxi_start = None             # parked again: the next move is a new block-off
            elif s.gs_kt >= TAXI_START_GS_KT:
                # block-off: first move after being parked (short holds at the runway don't reset it)
                if self.flight is None and (self.taxi_start is None or
                                            (self.still_since is not None and s.t - self.still_since >= GATE_STILL_S)):
                    self.taxi_start = s
                    self.taxi_start_wall = time.time()
                self.still_since = None
        else:
            self.still_since = None

        f = self.flight
        if f is not None:
            prev = f.get("_prev")
            if prev is not None and not s.on_ground and s.t > prev.t:
                f["distance_flown_ft"] += (s.t - prev.t) * s.gs_kt * KT_TO_FTS
            f["_prev"] = s
            f["max_alt_ft"] = max(f["max_alt_ft"], s.alt_ft)
            f["max_gs_kt"] = max(f["max_gs_kt"], s.gs_kt)
            if s.t - f["_track_t"] >= self.track_every_s:
                self._track(s)
            if f.get("landing") and s.on_ground and self.still_since is not None:
                still = s.t - self.still_since
                why: Optional[str]
                if s.engines_running is False:                 # shut down after landing: the flight is over
                    why = "engines_off"
                elif s.engines_running is None:                # the sim doesn't report engines: stopped a moment
                    why = "block_on" if still >= BLOCK_ON_STILL_S else None
                else:                                          # engines on: a hold on the taxiway, unless it's long
                    why = "parked" if still >= PARKED_S else None
                if why:
                    f["block_on"] = {**self._point(s), "t": self.still_since}   # when it stopped
                    f["block_on_wall"] = time.time() - (s.t - self.still_since)
                    out += self._end(why)
        return out

    # ------------------------------------------------------------------- events
    def on_departure(self, rep: dict) -> list[dict]:
        out: list[dict] = []
        if self.flight is not None:
            out += self._end("new_departure")
        s = self.last
        lift = rep.get("liftoff") or {}
        start = self.taxi_start
        f = self._new(start or s)
        f["departure"] = rep
        f["block_off"] = self._point(start) if start else None
        f["block_off_wall"] = self.taxi_start_wall if start else None
        f["takeoff"] = {"t": lift.get("sim_t", s.t if s else None), "fuel_lb": lift.get("fuel_lb"),
                        "lat": lift.get("lat"), "lon": lift.get("lon"), "created_at": rep.get("created_at")}
        if s is not None and lift.get("lat") is not None:
            # the departure is reported at ~1,500 ft: count the climb so far
            f["distance_flown_ft"] += haversine_ft(lift["lat"], lift["lon"], s.lat, s.lon)
            f["track"].append([round(lift.get("sim_t", s.t), 1), round(lift["lat"], 5), round(lift["lon"], 5),
                               None, None, lift.get("fuel_lb")])
            self._track(s)
        return out

    def on_landing(self, rep: dict) -> list[dict]:
        out: list[dict] = []
        if self.flight is None:                        # spawned in the air: flight without a departure
            self.flight = self._new(self.last)
        f = self.flight
        if rep.get("kind") == "touch_and_go":
            f["touch_and_gos"] += 1
            return out
        if f.get("landing"):                           # landed again without taking off: close the old one
            out += self._end("second_landing")
            self.flight = self._new(self.last)
            f = self.flight
        s = self.last
        t = rep.get("touchdown") or {}
        f["landing"] = rep
        f["touchdown"] = {"t": t.get("sim_t", s.t if s else None), "fuel_lb": t.get("fuel_lb"),
                          "lat": t.get("lat"), "lon": t.get("lon"), "created_at": rep.get("created_at")}
        return out

    def flush(self) -> list[dict]:
        """Finish whatever is in progress (e.g. on shutdown)."""
        return self._end("flush")

    # ---------------------------------------------------------------- internals
    def _new(self, s: Optional[Sample]) -> dict:
        f: dict = {"created_at": time.strftime("%Y-%m-%dT%H:%M:%S"), "aircraft": s.aircraft if s else "",
             "departure": None, "landing": None, "block_off": None, "takeoff": None, "touchdown": None,
             "block_on": None, "touch_and_gos": 0, "distance_flown_ft": 0.0, "slewed": False,
             "max_alt_ft": s.alt_ft if s else 0.0, "max_gs_kt": 0.0, "track": [], "_track_t": -1e9, "_prev": None}
        self.flight = f
        if s:
            self._track(s)
        return f

    def _track(self, s: Sample) -> None:
        f = self.flight
        if f is None:
            return
        f["_track_t"] = s.t
        f["track"].append([round(s.t, 1), round(s.lat, 5), round(s.lon, 5), round(s.alt_ft), round(s.gs_kt),
                           round(s.fuel_lb) if s.fuel_lb else None])

    @staticmethod
    def _point(s: Sample) -> dict:
        return {"t": s.t, "fuel_lb": s.fuel_lb, "lat": s.lat, "lon": s.lon,
                "created_at": time.strftime("%Y-%m-%dT%H:%M:%S")}

    def _end(self, why: str) -> list[dict]:
        f, self.flight = self.flight, None
        self.taxi_start = None
        if f is None:
            return []
        if f.get("landing") is None:
            log.info("Flight discarded (%s): no landing", why)
            return []
        if f.get("block_on") is None and self.last is not None and self.last.on_ground:
            f["block_on"] = self._point(self.last)
        return [summarise(f)]


def _mins(a: Optional[dict], b: Optional[dict]) -> Optional[float]:
    if not a or not b or a.get("t") is None or b.get("t") is None:
        return None
    m = round((b["t"] - a["t"]) / 60, 1)
    return m if m >= 0 else None             # the sim's clock was reset mid-flight


def _track_min(track) -> Optional[float]:
    """Minutes between the first and last track point: the flight time when the sim gave no take-off or block times."""
    pts = [p[0] for p in track or [] if p and isinstance(p[0], (int, float))]
    if len(pts) < 2 or pts[-1] <= pts[0]:
        return None
    return round((pts[-1] - pts[0]) / 60, 1)


def _wall_min(f: dict) -> Optional[float]:
    """Block time by the clock on the wall, when the sim's times don't give one."""
    a, b = f.get("block_off_wall"), f.get("block_on_wall")
    if not a or not b or b <= a or b - a > 24 * 3600:
        return None
    return round((b - a) / 60, 1)


def _fuel(a: Optional[dict], b: Optional[dict]) -> Optional[float]:
    if not a or not b or not a.get("fuel_lb") or not b.get("fuel_lb"):
        return None
    return round(a["fuel_lb"] - b["fuel_lb"])


def landing_details(land: Optional[dict]) -> dict:
    """From a landing report: how many times it bounced, and whether the approach was unstable at a gate
    (1,000 or 500 ft). None where it isn't known (no report, or no gate was flown through)."""
    if not land:
        return {"bounces": None, "unstable": None}
    gates = [g for g in (land.get("approach") or {}).get("gates") or [] if g.get("reached") and g.get("stable") is not None]
    return {"bounces": len(land.get("bounces") or []),
            "unstable": any(g["stable"] is False for g in gates) if gates else None}


def summarise(f: dict) -> dict:
    dep, land = f.get("departure"), f.get("landing")
    first = f.get("block_off") or f.get("takeoff")
    gc = None
    if f.get("takeoff") and f.get("touchdown") and f["takeoff"].get("lat") is not None:
        gc = haversine_ft(f["takeoff"]["lat"], f["takeoff"]["lon"], f["touchdown"]["lat"], f["touchdown"]["lon"]) / 6076.12
    scores = []
    if dep:
        scores.append((0.4, dep["score"]["total"]))
    if land:
        scores.append((0.6, land["score"]["total"]))
    total = round(sum(w * v for w, v in scores) / sum(w for w, _ in scores)) if scores else 0
    origin = ((dep or {}).get("runway") or {}).get("airport")
    dest = ((land or {}).get("runway") or {}).get("airport")
    rough = landing_details(land)
    return {
        "created_at": f["created_at"],
        "aircraft": f.get("aircraft") or (land or dep or {}).get("aircraft", ""),
        "origin": origin, "origin_rwy": ((dep or {}).get("runway") or {}).get("ident"),
        "destination": dest, "destination_rwy": ((land or {}).get("runway") or {}).get("ident"),
        "departure_id": (dep or {}).get("id"), "landing_id": (land or {}).get("id"),
        "departure_score": (dep or {}).get("score", {}).get("total"),
        "landing_score": (land or {}).get("score", {}).get("total"),
        "landing_vs_fpm": (land or {}).get("touchdown", {}).get("vs_fpm"),
        **({"landing_bounces": rough["bounces"], "landing_unstable": rough["unstable"]} if land else {}),
        "air_start": dep is None,
        "touch_and_gos": f["touch_and_gos"], "slewed": f["slewed"],
        "times": {
            "taxi_out_min": _mins(f.get("block_off"), f.get("takeoff")),
            "air_min": _mins(f.get("takeoff"), f.get("touchdown")),
            "taxi_in_min": _mins(f.get("touchdown"), f.get("block_on")),
            "block_min": (_mins(first, f.get("block_on") or f.get("touchdown")) or _wall_min(f)
                          or _track_min(f.get("track"))),
        },
        "distance": {"great_circle_nm": round(gc, 1) if gc is not None else None,
                     "flown_nm": round(f["distance_flown_ft"] / 6076.12, 1)},
        "max_alt_ft": round(f["max_alt_ft"]), "max_gs_kt": round(f["max_gs_kt"]),
        "fuel": {"block_lb": _fuel(first, f.get("block_on") or f.get("touchdown")),
                 "trip_lb": _fuel(f.get("takeoff"), f.get("touchdown")),
                 "remaining_lb": round((f.get("block_on") or f.get("touchdown") or {}).get("fuel_lb") or 0) or None},
        "track": f["track"],
        "score": {"total": total, "grade": _grade(total)},
        # real (unix) times of block-off and block-on, for punctuality against a schedule
        "block_off_at": _wall(f.get("block_off_wall")), "block_on_at": _wall(f.get("block_on_wall")),
    }


def _wall(v) -> Optional[float]:
    return round(v, 1) if isinstance(v, (int, float)) and v > 0 else None


# ------------------------------------------------------------------ fixing a flight's times by hand
CLOCK_KEYS = ("off_blocks", "airborne", "touchdown", "on_blocks")


def _hhmm(v) -> Optional[int]:
    """'17:59' (or '1759') as minutes after midnight, or None."""
    m = re.fullmatch(r"\s*(\d{1,2}):?(\d{2})\s*", str(v or ""))
    if not m or int(m[1]) > 23 or int(m[2]) > 59:
        return None
    return int(m[1]) * 60 + int(m[2])


def _fmt_hhmm(minute: float) -> str:
    m = int(round(minute)) % 1440
    return f"{m // 60:02d}:{m % 60:02d}"


def clock_times(rep: dict, touchdown_at: Optional[str] = None) -> dict:
    """The flight's off-blocks, airborne, touchdown and on-blocks times (HH:MM, local) for the edit form."""
    if rep.get("clock"):
        return {k: rep["clock"].get(k) or "" for k in CLOCK_KEYS}
    out = dict.fromkeys(CLOCK_KEYS, "")
    td = _hhmm((touchdown_at or "")[11:16])
    if td is None:
        return out
    tm = rep.get("times") or {}
    out["touchdown"] = _fmt_hhmm(td)
    if tm.get("air_min") is not None:
        out["airborne"] = _fmt_hhmm(td - tm["air_min"])
        if tm.get("taxi_out_min") is not None:
            out["off_blocks"] = _fmt_hhmm(td - tm["air_min"] - tm["taxi_out_min"])
    if tm.get("taxi_in_min") is not None:
        out["on_blocks"] = _fmt_hhmm(td + tm["taxi_in_min"])
    return out


def _clock_epochs(rep: dict, abs_: dict) -> None:
    """Real block-off / block-on times from typed clock times (local), on the day closest to when the flight was
    logged, and the punctuality against its schedule worked out again."""
    from datetime import datetime, timedelta
    try:
        logged = datetime.strptime(rep.get("created_at") or "", "%Y-%m-%dT%H:%M:%S")
    except ValueError:
        return
    day = logged.replace(hour=0, minute=0, second=0)
    first = min(abs_.values())

    def at(minute):
        t0 = min((day + timedelta(days=d, minutes=first) for d in (-1, 0, 1)), key=lambda c: abs((c - logged).total_seconds()))
        return round((t0 + timedelta(minutes=minute - first)).timestamp(), 1)
    rep["block_off_at"] = at(abs_["off_blocks"]) if "off_blocks" in abs_ else None
    rep["block_on_at"] = at(abs_["on_blocks"]) if "on_blocks" in abs_ else None
    plan = rep.get("flight")
    if isinstance(plan, dict) and (plan.get("sched_out") or plan.get("sched_in")):
        from .simbrief import on_time
        for k in ("off_block_delay_min", "arrival_delay_min", "on_time"):
            plan.pop(k, None)
        plan.update(on_time(plan, rep))


def edit_times(rep: dict, data: dict) -> dict:
    """Set a flight's times (and fuel used) from what the pilot enters, e.g. when Flare was started late.

    data: off_blocks / airborne / touchdown / on_blocks as "HH:MM" (any may be blank) and fuel_used_lb.
    Times run forward, so a flight past midnight works. Returns {"ok": True} or {"error": ...}; rep is changed in place.
    """
    raw = {k: str(data.get(k) or "").strip() for k in CLOCK_KEYS}
    mins: dict = {}
    for k in CLOCK_KEYS:
        if raw[k]:
            mins[k] = _hhmm(raw[k])
            if mins[k] is None:
                return {"error": f"Enter times as HH:MM ({raw[k]!r} isn't one)"}
    start = mins.get("off_blocks", mins.get("airborne"))
    end = mins.get("on_blocks", mins.get("touchdown"))
    if start is None or end is None:
        return {"error": "Enter at least when you left (off blocks or airborne) and when you arrived (touchdown or on blocks)"}
    # each time after the one before it, rolling past midnight
    seq: list = []
    abs_: dict = {}
    prev: Optional[int] = None
    for k in CLOCK_KEYS:
        if k in mins:
            v = mins[k]
            if prev is not None:
                v = prev + (v - prev) % 1440
            abs_[k], prev = v, v
            seq.append(k)
    span = abs_[seq[-1]] - abs_[seq[0]]
    if span <= 0 or span > 20 * 60:
        return {"error": "Those times don't make a flight (it would last more than 20 hours or no time at all)"}

    def gap(a, b):
        return float(abs_[b] - abs_[a]) if a in abs_ and b in abs_ else None
    tm = dict(rep.get("times") or {})
    tm["taxi_out_min"] = gap("off_blocks", "airborne")
    tm["air_min"] = gap("airborne", "touchdown")
    tm["taxi_in_min"] = gap("touchdown", "on_blocks")
    tm["block_min"] = float(abs_[seq[-1]] - abs_[seq[0]])
    rep["times"] = tm
    rep["clock"] = {k: _fmt_hhmm(abs_[k]) if k in abs_ else "" for k in CLOCK_KEYS}
    _clock_epochs(rep, abs_)
    fuel = data.get("fuel_used_lb")
    if fuel not in (None, ""):
        try:
            f = float(fuel)
        except (TypeError, ValueError):
            return {"error": "Enter the fuel used as a number"}
        if f < 0 or f > 2_000_000:
            return {"error": "That fuel figure doesn't look right"}
        rep["fuel"] = {**(rep.get("fuel") or {}), "block_lb": round(f) or None}
    origin = re.sub(r"[^A-Z0-9]", "", str(data.get("origin") or "").upper())[:4]
    if origin:
        if len(origin) < 3:
            return {"error": "Enter the departure airport's ICAO code"}
        rep["origin"] = origin
    rep["times_edited"] = True
    return {"ok": True}
