"""Turns a window of telemetry around a landing into a full landing report."""
from __future__ import annotations

import logging
import math
import statistics
import time
from typing import Optional, Sequence

from .geo import angle_diff, wind_components
from .models import Sample
from .runways import RunwayDB, RunwayMatch

log = logging.getLogger(__name__)

GLIDEPATH_DEG = 3.0
TAXI_SPEED_KT = 40.0      # rollout counts as finished below this ground speed
AIM_POINT_FT = 984.0      # 300 m, the ICAO aiming point
KT_TO_FTS = 1.68781


# --------------------------------------------------------------------------- helpers
def _idx_at_or_after(samples: Sequence[Sample], t: float, start: int = 0) -> int:
    for i in range(start, len(samples)):
        if samples[i].t >= t:
            return i
    return len(samples) - 1


def _time_beyond(samples: Sequence[Sample], pred) -> float:
    """Total seconds for which pred(sample) is true."""
    total = 0.0
    for a, b in zip(samples, samples[1:]):
        if pred(a):
            total += max(0.0, b.t - a.t)
    return total


def touchdown_rate(samples: Sequence[Sample], idx: int) -> tuple[float, str, float, float]:
    """Vertical speed at the moment of contact.

    Prefers MSFS's latched PLANE TOUCHDOWN NORMAL VELOCITY (exact contact
    frame, independent of polling rate). Falls back to the most negative
    vertical speed of the last airborne frame / contact frame.
    Returns (vs_fpm, source, pitch, bank).
    """
    s = samples[idx]
    prev = samples[idx - 1] if idx > 0 else s
    before = prev.td_normal_fps
    for j in range(idx, len(samples)):
        sj = samples[j]
        if sj.t - s.t > 1.0:
            break
        v = sj.td_normal_fps
        if v is not None and v != 0 and (before is None or abs(v - before) > 1e-6):
            pitch = sj.td_pitch_deg if sj.td_pitch_deg is not None else s.pitch_deg
            bank = sj.td_bank_deg if sj.td_bank_deg is not None else s.bank_deg
            return -abs(v) * 60.0, "simulator", pitch, bank
    vs = min(s.vs_fpm, prev.vs_fpm)
    return vs, "vertical-speed", prev.pitch_deg, prev.bank_deg


def landing_label(vs_fpm: float) -> str:
    v = abs(vs_fpm)
    if v <= 100:
        return "Butter"
    if v <= 200:
        return "Smooth"
    if v <= 300:
        return "Acceptable"
    if v <= 450:
        return "Firm"
    if v <= 600:
        return "Hard"
    return "Inspection required"


# --------------------------------------------------------------------------- sections
def _bounces(samples: Sequence[Sample], contacts: Sequence[tuple[int, Optional[int]]]) -> list[dict]:
    out = []
    for n in range(1, len(contacts)):
        c_idx, _ = contacts[n]
        lift = contacts[n - 1][1]
        if lift is None:
            continue
        air = samples[lift:c_idx + 1]
        vs, _, _, _ = touchdown_rate(samples, c_idx)
        out.append({
            "t_rel": round(samples[c_idx].t - samples[contacts[0][0]].t, 2),
            "air_time_s": round(samples[c_idx].t - samples[lift].t, 2),
            "max_height_ft": round(max((s.agl_ft for s in air), default=0.0) -
                                   min((s.agl_ft for s in air), default=0.0), 1),
            "vs_fpm": round(vs),
            "g_peak": round(max(s.g_force for s in samples[c_idx:_idx_at_or_after(
                samples, samples[c_idx].t + 1.0, c_idx) + 1]), 2),
        })
    return out


def _stability(app: Sequence[Sample], td: Sample, td_alt: float,
               rwy: Optional[RunwayMatch], runways: Optional[RunwayDB],
               gp_deg: float = GLIDEPATH_DEG) -> list[dict]:
    gates: list[dict] = []
    hat = [s.alt_ft - td_alt for s in app]
    # reference approach speed: median IAS from 500 to 100 ft above touchdown
    ref_band = [s.ias_kt for s, h in zip(app, hat) if 100 <= h <= 500]
    vapp = statistics.median(ref_band) if ref_band else None

    end = rwy.end if rwy else None
    for gate, bank_lim in ((1000, 30.0), (500, 15.0)):
        # last time we descended through the gate
        g_idx = None
        for i in range(len(app) - 1, 0, -1):
            if hat[i] <= gate < hat[i - 1]:
                g_idx = i
                break
        if g_idx is None:
            gates.append({"gate_ft": gate, "reached": False, "stable": None, "violations": []})
            continue
        seg = [s for s, h in zip(app[g_idx:], hat[g_idx:]) if h >= 50]
        seg_hat = [h for h in hat[g_idx:] if h >= 50]
        g = app[g_idx]
        v: list[str] = []
        if not g.gear_down:
            v.append("Gear not down")
        sink_t = _time_beyond(seg, lambda s: s.vs_fpm < -1000)
        if sink_t > 2.0:
            v.append(f"Sink rate > 1000 fpm for {sink_t:.0f}s")
        bank_t = _time_beyond(seg, lambda s: abs(s.bank_deg) > bank_lim)
        if bank_t > 2.0:
            v.append(f"Bank > {bank_lim:.0f}° for {bank_t:.0f}s")
        if vapp:
            hi = _time_beyond(seg, lambda s: s.ias_kt > vapp + 15)
            lo = _time_beyond(seg, lambda s: s.ias_kt < vapp - 7)
            if hi > 3.0:
                v.append(f"Speed > Vapp+15 for {hi:.0f}s")
            if lo > 2.0:
                v.append(f"Speed < Vapp-7 for {lo:.0f}s")
        if end:
            from .geo import along_cross
            tlat, tlon = end.threshold
            gp_bad = loc_bad = 0.0
            for a, b, h in zip(seg, seg[1:], seg_hat):
                if h < 200:
                    break
                al, cr = along_cross(tlat, tlon, end.heading, a.lat, a.lon)
                dist_aim = AIM_POINT_FT - al
                if dist_aim > 500:
                    ang = math.degrees(math.atan2(h, dist_aim))
                    if abs(ang - gp_deg) > 0.7:
                        gp_bad += b.t - a.t
                dist_far = end.landing_distance_ft - al
                if dist_far > 0 and abs(math.degrees(math.atan2(cr, dist_far))) > 1.0:
                    loc_bad += b.t - a.t
            if gp_bad > 3.0:
                v.append(f"Off glidepath (>0.7°) for {gp_bad:.0f}s")
            if loc_bad > 3.0:
                v.append(f"Off centerline (>1°) for {loc_bad:.0f}s")
        gates.append({
            "gate_ft": gate, "reached": True, "stable": not v, "violations": v,
            "at_gate": {"ias_kt": round(g.ias_kt), "vs_fpm": round(g.vs_fpm),
                        "bank_deg": round(g.bank_deg, 1), "gear_down": g.gear_down,
                        "flaps_pct": round(g.flaps_pct)},
        })
    return gates


def _flare(app: Sequence[Sample], td: Sample, td_vs: float, td_alt: float) -> dict:
    hat = [s.alt_ft - td_alt for s in app]
    band = [s.vs_fpm for s, h in zip(app, hat) if 100 <= h <= 300]
    out: dict = {"approach_vs_fpm": None, "flare_height_ft": None, "flare_time_s": None,
                 "vs_reduction_pct": None, "time_from_50ft_s": None, "dist_from_50ft_ft": None}
    if band:
        avs = statistics.median(band)
        out["approach_vs_fpm"] = round(avs)
        if avs < -100:
            # flare starts where descent rate drops below 75 % of the approach rate and stays there
            k = None
            for i in range(len(app) - 1, -1, -1):
                if hat[i] > 100:
                    break
                if app[i].vs_fpm > 0.75 * avs:
                    k = i
                else:
                    break
            if k is not None:
                out["flare_height_ft"] = round(max(0.0, hat[k]), 1)
                out["flare_time_s"] = round(td.t - app[k].t, 1)
            out["vs_reduction_pct"] = round(100 * (1 - td_vs / avs))
    i50 = None
    for i in range(len(app) - 1, 0, -1):
        if hat[i] <= 50 < hat[i - 1]:
            i50 = i
            break
    if i50 is not None:
        seg = list(app[i50:]) + [td]
        out["time_from_50ft_s"] = round(td.t - app[i50].t, 1)
        out["dist_from_50ft_ft"] = round(sum((b.t - a.t) * a.gs_kt * KT_TO_FTS
                                             for a, b in zip(seg, seg[1:])))
    return out


def _rollout(samples: Sequence[Sample], td_idx: int, runways: Optional[RunwayDB],
             rwy: Optional[RunwayMatch]) -> dict:
    roll = samples[td_idx:]
    dist = 0.0
    stop_idx = len(roll) - 1
    for i, (a, b) in enumerate(zip(roll, roll[1:])):
        dist += (b.t - a.t) * a.gs_kt * KT_TO_FTS
        if b.gs_kt < TAXI_SPEED_KT:
            stop_idx = i + 1
            break
    max_dec = 0.0
    roll_end = roll[:stop_idx + 1]        # past taxi speed is the taxi to the turn-off, not the rollout
    for i in range(len(roll_end)):
        j = _idx_at_or_after(roll_end, roll_end[i].t + 1.0, i)
        dt = roll_end[j].t - roll_end[i].t
        if dt > 0.5:
            max_dec = max(max_dec, (roll_end[i].gs_kt - roll_end[j].gs_kt) / dt)
    t_roll = roll[stop_idx].t - roll[0].t
    out = {
        "taxi_speed_kt": TAXI_SPEED_KT,
        "reached_taxi_speed": roll[stop_idx].gs_kt < TAXI_SPEED_KT,
        "distance_to_taxi_ft": round(dist),
        "time_to_taxi_s": round(t_roll, 1),
        "max_decel_kt_s": round(max_dec, 1),
        "avg_decel_kt_s": round((roll[0].gs_kt - roll[stop_idx].gs_kt) / t_roll, 1) if t_roll > 0 else None,
        "max_centerline_dev_ft": None,
        "runway_remaining_ft": None,
    }
    if rwy:
        from .geo import along_cross
        tlat, tlon = rwy.end.threshold
        devs, last_along = [], None
        for s in roll[:stop_idx + 1]:
            al, cr = along_cross(tlat, tlon, rwy.end.heading, s.lat, s.lon)
            devs.append(abs(cr))
            last_along = al
        out["max_centerline_dev_ft"] = round(max(devs), 1) if devs else None
        if last_along is not None:
            out["runway_remaining_ft"] = round(rwy.end.landing_distance_ft - last_along)
    return out


# --------------------------------------------------------------------------- scoring
def _lerp(x: float, x0: float, x1: float, y0: float, y1: float) -> float:
    if x1 == x0:
        return y1
    f = min(1.0, max(0.0, (x - x0) / (x1 - x0)))
    return y0 + f * (y1 - y0)


def score(report: dict) -> dict:
    td = report["touchdown"]
    vs = abs(td["vs_fpm"])
    parts: dict[str, tuple[float, float]] = {}

    if vs < 60:
        s = 30.0  # very soft is often a long float; don't reward it fully
    elif vs <= 200:
        s = 35.0
    elif vs <= 300:
        s = _lerp(vs, 200, 300, 35, 25)
    elif vs <= 600:
        s = _lerp(vs, 300, 600, 25, 3)
    else:
        s = 0.0
    parts["landing_rate"] = (s, 35)

    g = td["g_peak"]
    parts["g_force"] = (10.0 if g <= 1.3 else _lerp(g, 1.3, 2.0, 10, 0), 10)

    nb = len(report["bounces"])
    parts["bounces"] = ({0: 10.0, 1: 4.0}.get(nb, 0.0), 10)

    drift = abs(td["drift_deg"])
    al = 10.0 if drift <= 2 else _lerp(drift, 2, 10, 10, 0)
    if abs(td["bank_deg"]) > 5:
        al = max(0.0, al - 3)
    parts["alignment"] = (al, 10)

    rwy = report.get("runway")
    if rwy:
        d = rwy["touchdown_distance_ft"]
        if d < 0:
            s = 0.0
        elif 750 <= d <= 2000:
            s = 15.0
        elif d < 750:
            s = _lerp(d, 0, 750, 3, 15)
        else:
            s = _lerp(d, 2000, 3500, 15, 2)
        parts["touchdown_zone"] = (s, 15)
        off = abs(rwy["centerline_offset_ft"])
        half = rwy["width_ft"] / 2
        if off <= 5:
            s = 10.0
        elif off <= 15:
            s = _lerp(off, 5, 15, 10, 6)
        elif off <= half:
            s = _lerp(off, 15, half, 6, 1)
        else:
            s = 0.0
        parts["centerline"] = (s, 10)

    gates = {g["gate_ft"]: g for g in report["approach"]["gates"]}
    st, mx = 0.0, 0.0
    for gate, w in ((1000, 4.0), (500, 6.0)):
        gi = gates.get(gate)
        if gi and gi["reached"]:
            mx += w
            st += w if gi["stable"] else 0.0
    if mx:
        parts["stability"] = (st, mx)

    got = sum(p[0] for p in parts.values())
    tot = sum(p[1] for p in parts.values())
    total = round(100 * got / tot) if tot else 0
    grade = ("A+" if total >= 95 else "A" if total >= 88 else "B" if total >= 78 else
             "C" if total >= 65 else "D" if total >= 50 else "F")
    return {"total": total, "grade": grade,
            "breakdown": {k: {"points": round(v[0], 1), "max": v[1]} for k, v in parts.items()}}


# --------------------------------------------------------------------------- main entry
def analyze(samples: Sequence[Sample], td_idx: int,
            contacts: Sequence[tuple[int, Optional[int]]],
            kind: str = "full_stop", runways: Optional[RunwayDB] = None) -> dict:
    td = samples[td_idx]
    vs, vs_src, td_pitch, td_bank = touchdown_rate(samples, td_idx)
    prev = samples[td_idx - 1] if td_idx > 0 else td
    vs_contact = min(td.vs_fpm, prev.vs_fpm)
    g_end = _idx_at_or_after(samples, td.t + 1.5, td_idx)
    g_start = _idx_at_or_after(samples, td.t - 0.2)
    g_peak = max(s.g_force for s in samples[g_start:g_end + 1])

    rwy = None
    runway_info: dict = {"db_size": len(runways) if runways else 0, "nearest": None}
    if runways and len(runways):
        # Ground track is best (it's where the aircraft is going), but fall back to
        # heading in case the track simvar is unavailable or noisy.
        for ref in ((td.track_deg, td.heading_deg) if td.gs_kt > 20 else (td.heading_deg,)):
            rwy = runways.match(td.lat, td.lon, ref)
            if rwy:
                break
        if not rwy:
            runway_info["nearest"] = runways.nearest(td.lat, td.lon, td.heading_deg)
            log.warning("No runway matched at %.5f,%.5f track %.1f hdg %.1f; nearest %s",
                        td.lat, td.lon, td.track_deg, td.heading_deg, runway_info["nearest"])
    ref_hdg = rwy.end.heading if rwy else td.heading_deg
    head, cross = wind_components(td.wind_dir_deg, td.wind_kt, ref_hdg)

    report: dict = {
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "kind": kind,
        "aircraft": td.aircraft,
        "touchdown": {
            "vs_fpm": round(vs),
            "vs_source": vs_src,
            "vs_contact_fpm": round(vs_contact),
            "g_peak": round(g_peak, 2),
            "ias_kt": round(td.ias_kt, 1),
            "gs_kt": round(td.gs_kt, 1),
            "pitch_deg": round(td_pitch, 1),
            "bank_deg": round(td_bank, 1),
            "heading_deg": round(td.heading_deg, 1),
            "track_deg": round(td.track_deg, 1),
            "drift_deg": round(angle_diff(td.track_deg, td.heading_deg), 1) if td.gs_kt > 20 else 0.0,
            "sideslip_deg": round(td.beta_deg, 1),
            "wind_dir_deg": round(td.wind_dir_deg),
            "wind_kt": round(td.wind_kt, 1),
            "headwind_kt": round(head, 1),
            "crosswind_kt": round(cross, 1),
            "lat": td.lat, "lon": td.lon,
            "label": landing_label(vs),
            "weight_lb": round(td.weight_lb) if td.weight_lb else None,
            "fuel_lb": round(td.fuel_lb) if td.fuel_lb else None,
            "sim_t": td.t,
        },
        "bounces": _bounces(samples, contacts),
        "runway": None,
        "runway_info": runway_info,
    }

    if rwy:
        e = rwy.end
        report["runway"] = {
            "airport": e.airport, "ident": e.ident, "heading_deg": round(e.heading, 1),
            "length_ft": round(e.length_ft), "width_ft": round(e.width_ft),
            "displaced_ft": round(e.displaced_ft),
            "touchdown_distance_ft": round(rwy.along_ft),
            "centerline_offset_ft": round(rwy.cross_ft, 1),
            "on_runway": abs(rwy.cross_ft) <= e.width_ft / 2 and rwy.along_ft >= -e.displaced_ft,
            "in_tdz": 0 <= rwy.along_ft <= min(3000.0, e.landing_distance_ft / 3),
            "threshold_crossing_height_ft": None,
        }

    app = samples[:td_idx]
    td_alt = td.alt_ft
    from .glidepath import for_landing
    gp_deg, gp_src = for_landing(app, td_alt, rwy.end.airport if rwy else "", rwy.end.ident if rwy else "")
    report["approach"] = {"gates": _stability(app, td, td_alt, rwy, runways, gp_deg),
                          "glidepath_deg": gp_deg, "glidepath_source": gp_src}
    report["flare"] = _flare(app, td, vs, td_alt)
    report["rollout"] = _rollout(samples, td_idx, runways, rwy) if kind == "full_stop" else None

    # threshold crossing height
    if rwy:
        from .geo import along_cross
        tlat, tlon = rwy.end.threshold
        last: Optional[tuple[float, float]] = None      # (along, height) of the previous sample
        for s in app[-1500:]:
            al, _ = along_cross(tlat, tlon, rwy.end.heading, s.lat, s.lon)
            if last is not None and last[0] < 0 <= al:
                h0, h1 = last[1], s.alt_ft - td_alt
                f = -last[0] / (al - last[0]) if al != last[0] else 0
                report["runway"]["threshold_crossing_height_ft"] = round(h0 + f * (h1 - h0))
            last = (al, s.alt_ft - td_alt)

    try:
        from .insights import weather_at
        report["weather"] = weather_at(samples, td_idx)
    except Exception:
        report["weather"] = None
    report["profile"] = _profile(samples, td_idx, rwy)
    report["score"] = score(report)
    return report


def _profile(samples: Sequence[Sample], td_idx: int, rwy: Optional[RunwayMatch],
             max_points: int = 500) -> dict:
    """Downsampled time series for charts: last ~3 minutes before TD up to the end."""
    td = samples[td_idx]
    start = _idx_at_or_after(samples, td.t - 180)
    seg = samples[start:]
    # Coarse for the long approach / rollout, but every frame (up to 30 Hz) from
    # 25 s before to 10 s after touchdown so short sink-rate and G spikes show.
    step = max(1, len(seg) // max_points)
    pts, last_t = [], None
    for i, s in enumerate(seg):
        dense = td.t - 25 <= s.t <= td.t + 10
        if s is td or i == len(seg) - 1 or \
                (dense and (last_t is None or s.t - last_t >= 1 / 30 - 1e-6)) or (not dense and i % step == 0):
            pts.append(s)
            last_t = s.t
    out: dict = {"t": [], "hat": [], "vs": [], "ias": [], "gs": [], "pitch": [], "bank": [], "g": [],
           "along": [], "cross": []}
    if rwy:
        from .geo import along_cross
        tlat, tlon = rwy.end.threshold
    for s in pts:
        out["t"].append(round(s.t - td.t, 2))
        out["hat"].append(round(s.alt_ft - td.alt_ft, 1))
        out["vs"].append(round(s.vs_fpm))
        out["ias"].append(round(s.ias_kt, 1))
        out["gs"].append(round(s.gs_kt, 1))
        out["pitch"].append(round(s.pitch_deg, 1))
        out["bank"].append(round(s.bank_deg, 1))
        out["g"].append(round(s.g_force, 2))
        if rwy:
            al, cr = along_cross(tlat, tlon, rwy.end.heading, s.lat, s.lon)
            out["along"].append(round(al))
            out["cross"].append(round(cr, 1))
    if not rwy:
        out["along"] = out["cross"] = None
    return out
