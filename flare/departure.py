"""Departure (takeoff) analysis: ground roll, rotation, liftoff and initial climb."""
from __future__ import annotations

import logging
import statistics
import time
from typing import Optional, Sequence

from .analysis import KT_TO_FTS, _lerp
from .geo import along_cross, wind_components
from .models import Sample
from .runways import RunwayDB

log = logging.getLogger(__name__)

CLIMB_END_FT = 1500.0     # capture ends this high above the liftoff point
KG_TO_LB = 2.20462


def roll_start_index(samples: Sequence[Sample], lift_idx: int) -> int:
    """Where the takeoff run began: walk back from liftoff while the aircraft was on
    the ground and accelerating (compared over 1 s steps, so noise doesn't stop it)."""
    i = lift_idx - 1
    while i > 0:
        s = samples[i]
        j = i
        while j > 0 and samples[j].t > s.t - 1.0:
            j -= 1
        p = samples[j]
        if not p.on_ground or p.gs_kt >= s.gs_kt - 0.3 or s.gs_kt < 1.0:
            break
        i = j
    return max(0, i)


def _rotation(samples: Sequence[Sample], start: int, lift_idx: int) -> dict:
    lift = samples[lift_idx]
    # attitude during the roll (before rotation): median pitch from 15 s to 4 s before liftoff
    base = [s.pitch_deg for s in samples[start:lift_idx] if lift.t - 15 <= s.t <= lift.t - 4 and s.on_ground]
    if not base:
        base = [samples[start].pitch_deg]
    p0 = statistics.median(base)
    r = lift_idx - 1
    while r > start and samples[r].pitch_deg > p0 + 0.5 and lift.t - samples[r].t < 12:
        r -= 1
    rot = samples[r]
    after = [s for s in samples[lift_idx:] if s.t <= lift.t + 10]
    pmax = max((s.pitch_deg for s in after), default=lift.pitch_deg)
    target = p0 + 0.9 * (pmax - p0)
    reach = next((s for s in samples[r:] if s.pitch_deg >= target), None)
    rate = None
    if reach is not None and reach.t > rot.t and pmax - p0 > 2:
        rate = (target - p0) / (reach.t - rot.t)
    return {
        "rotate_idx": r,
        "vr_kt": round(rot.ias_kt) if r < lift_idx - 1 else None,
        "rotation_rate_dps": round(rate, 1) if rate else None,
        "rotation_to_liftoff_s": round(lift.t - rot.t, 1) if r < lift_idx - 1 else None,
        "pitch_at_liftoff_deg": round(lift.pitch_deg, 1),
        "max_pitch_10s_deg": round(pmax, 1),
        "ground_pitch_deg": round(p0, 1),
    }


def _climb(samples: Sequence[Sample], lift_idx: int) -> dict:
    lift = samples[lift_idx]
    after = samples[lift_idx:]
    hab = [s.alt_ft - lift.alt_ft for s in after]

    def first(h):
        return next((s for s, x in zip(after, hab) if x >= h), None)
    s35, s1000 = first(35), first(1000)
    below1000 = [s for s, x in zip(after, hab) if x < 1000]
    gear_up = next((s for s in after if not s.gear_down), None)
    climbing = [s for s, x in zip(after, hab) if x >= 35 and (s1000 is None or s.t <= s1000.t)]
    sink = min((s.vs_fpm for s in climbing), default=None)
    return {
        "ias_at_35ft_kt": round(s35.ias_kt) if s35 else None,
        "time_to_35ft_s": round(s35.t - lift.t, 1) if s35 else None,
        "time_to_1000ft_s": round(s1000.t - lift.t, 1) if s1000 else None,
        "avg_climb_fpm": round(1000 / (s1000.t - lift.t) * 60) if s1000 and s1000.t > lift.t else None,
        "max_bank_below_1000_deg": round(max((abs(s.bank_deg) for s in below1000), default=0.0), 1),
        "min_vs_after_35ft_fpm": round(sink) if sink is not None else None,
        "gear_up_s": round(gear_up.t - lift.t, 1) if gear_up else None,
        "gear_up_height_ft": round(gear_up.alt_ft - lift.alt_ft) if gear_up else None,
        "retractable_gear": gear_up is not None or not lift.gear_down,
    }


def score_departure(rep: dict) -> dict:
    parts: dict[str, tuple[float, float]] = {}
    rw, rot, cl = rep.get("runway"), rep["rotation"], rep["climb"]
    if rw:
        dev = rw["max_centerline_dev_ft"]
        half = rw["width_ft"] / 2
        s = 25.0 if dev <= 10 else _lerp(dev, 10, 25, 25, 15) if dev <= 25 else _lerp(dev, 25, half, 15, 3) if dev <= half else 0.0
        parts["centerline"] = (s, 25)
    rate = rot["rotation_rate_dps"]
    if rate is not None:
        if 1.5 <= rate <= 3.5:
            s = 25.0
        elif rate < 1.5:
            s = _lerp(rate, 0.5, 1.5, 5, 25)
        else:
            s = _lerp(rate, 3.5, 6, 25, 3)
        parts["rotation"] = (s, 25)
    p = rot["pitch_at_liftoff_deg"]
    parts["liftoff_attitude"] = (15.0 if p <= 10 else _lerp(p, 10, 13, 15, 0), 15)
    s = 10.0 if cl["max_bank_below_1000_deg"] <= 15 else _lerp(cl["max_bank_below_1000_deg"], 15, 30, 10, 0)
    sink = cl["min_vs_after_35ft_fpm"]
    s += 10.0 if sink is None or sink >= 0 else _lerp(sink, 0, -500, 10, 0)
    parts["initial_climb"] = (s, 20)
    if cl["retractable_gear"] and cl["gear_up_s"] is not None:
        g = cl["gear_up_s"]
        parts["gear"] = (15.0 if g <= 10 else _lerp(g, 10, 25, 15, 3), 15)
    elif cl["retractable_gear"]:
        parts["gear"] = (0.0, 15)
    got = sum(v[0] for v in parts.values())
    tot = sum(v[1] for v in parts.values())
    total = round(100 * got / tot) if tot else 0
    grade = ("A+" if total >= 95 else "A" if total >= 88 else "B" if total >= 78 else
             "C" if total >= 65 else "D" if total >= 50 else "F")
    return {"total": total, "grade": grade,
            "breakdown": {k: {"points": round(v[0], 1), "max": v[1]} for k, v in parts.items()}}


def analyze_departure(samples: Sequence[Sample], lift_idx: int, runways: Optional[RunwayDB] = None) -> dict:
    lift = samples[lift_idx]
    start = roll_start_index(samples, lift_idx)
    s0 = samples[start]
    roll = samples[start:lift_idx]
    dist = sum((b.t - a.t) * a.gs_kt * KT_TO_FTS for a, b in zip(roll, list(roll[1:]) + [lift]))

    rwy = None
    if runways and len(runways):
        # match where the roll was under way (15 kt+), on the heading used for the roll
        ref = next((s for s in roll if s.gs_kt >= 15), s0)
        rwy = runways.match(ref.lat, ref.lon, ref.heading_deg)
    ref_hdg = rwy.end.heading if rwy else s0.heading_deg
    head, cross = wind_components(lift.wind_dir_deg, lift.wind_kt, ref_hdg)
    rot = _rotation(samples, start, lift_idx)

    rep: dict = {
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "type": "departure",
        "aircraft": lift.aircraft,
        "liftoff": {
            "ias_kt": round(lift.ias_kt), "gs_kt": round(lift.gs_kt), "pitch_deg": round(lift.pitch_deg, 1),
            "bank_deg": round(lift.bank_deg, 1), "heading_deg": round(lift.heading_deg, 1),
            "wind_dir_deg": round(lift.wind_dir_deg), "wind_kt": round(lift.wind_kt, 1),
            "headwind_kt": round(head, 1), "crosswind_kt": round(cross, 1),
            "lat": lift.lat, "lon": lift.lon,
            "fuel_lb": round(lift.fuel_lb) if lift.fuel_lb else None, "sim_t": lift.t,
        },
        "roll": {
            "distance_ft": round(dist), "time_s": round(lift.t - s0.t, 1),
            "start_gs_kt": round(s0.gs_kt), "avg_accel_kt_s": round((lift.gs_kt - s0.gs_kt) / (lift.t - s0.t), 1)
            if lift.t > s0.t else None,
        },
        "rotation": {k: v for k, v in rot.items() if k != "rotate_idx"},
        "climb": _climb(samples, lift_idx),
        "weight_lb": round(s0.weight_lb) if s0.weight_lb else None,
        "runway": None,
    }
    if rwy:
        e = rwy.end
        devs: list[float] = []
        lift_along = 0.0                                 # set by the loop, which always reaches liftoff
        rot_along: Optional[float] = None
        for k, s in enumerate(samples[start:lift_idx + 1], start):
            al, cr = along_cross(e.lat, e.lon, e.heading, s.lat, s.lon)
            devs.append(abs(cr))
            if k == rot["rotate_idx"]:
                rot_along = al
            lift_along = al
        start_along, _ = along_cross(e.lat, e.lon, e.heading, s0.lat, s0.lon)
        rep["runway"] = {
            "airport": e.airport, "ident": e.ident, "heading_deg": round(e.heading, 1),
            "length_ft": round(e.length_ft), "width_ft": round(e.width_ft),
            "roll_start_ft": round(max(0.0, start_along)),          # from the physical runway end
            "intersection_departure": start_along > 1000,
            "rotate_at_ft": round(rot_along) if rot_along is not None else None,
            "liftoff_at_ft": round(lift_along),
            "remaining_at_liftoff_ft": round(e.length_ft - lift_along),
            "max_centerline_dev_ft": round(max(devs), 1) if devs else 0.0,
            "centerline_at_liftoff_ft": round(along_cross(e.lat, e.lon, e.heading, lift.lat, lift.lon)[1], 1),
        }
    rep["profile"] = _profile(samples, start, lift_idx, rwy)
    rep["score"] = score_departure(rep)
    return rep


def _profile(samples, start, lift_idx, rwy, max_points: int = 400) -> dict:
    lift = samples[lift_idx]
    seg = samples[max(0, start - 30):]
    step = max(1, len(seg) // max_points)
    pts = [s for i, s in enumerate(seg) if i % step == 0 or s is lift]
    out: dict = {k: [] for k in ("t", "hab", "vs", "ias", "gs", "pitch", "bank", "along", "cross")}
    for s in pts:
        out["t"].append(round(s.t - lift.t, 2))
        out["hab"].append(round(s.alt_ft - lift.alt_ft, 1))
        out["vs"].append(round(s.vs_fpm))
        out["ias"].append(round(s.ias_kt, 1))
        out["gs"].append(round(s.gs_kt, 1))
        out["pitch"].append(round(s.pitch_deg, 1))
        out["bank"].append(round(s.bank_deg, 1))
        if rwy:
            al, cr = along_cross(rwy.end.lat, rwy.end.lon, rwy.end.heading, s.lat, s.lon)
            out["along"].append(round(al))
            out["cross"].append(round(cr, 1))
    if not rwy:
        out["along"] = out["cross"] = None
    return out
