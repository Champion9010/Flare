"""Profile-aware scoring and plain-English coaching tips for landings and departures."""
from __future__ import annotations

from typing import Optional

from .analysis import _lerp
from .profiles import Profile, profile_for


def _tip(level: str, text: str, tid: str = "", **params) -> dict:
    """level: good | tip | warn. `id` + `p` let the dashboard show the tip in other languages."""
    return {"level": level, "text": text, "id": tid, "p": params}


def _grade(total: int) -> str:
    return ("A+" if total >= 95 else "A" if total >= 88 else "B" if total >= 78 else
            "C" if total >= 65 else "D" if total >= 50 else "F")


def _rescore(score: dict, key: str, points: float) -> None:
    if key in score["breakdown"]:
        score["breakdown"][key]["points"] = round(points, 1)
    got = sum(v["points"] for v in score["breakdown"].values())
    tot = sum(v["max"] for v in score["breakdown"].values())
    score["total"] = round(100 * got / tot) if tot else 0
    score["grade"] = _grade(score["total"])


def landing_rate_points(vs: float, p: Profile) -> float:
    if vs < p.ideal_min:
        return 30.0
    if vs <= p.ideal_max:
        return 35.0
    if vs <= p.firm:
        return _lerp(vs, p.ideal_max, p.firm, 35, 22)
    if vs <= p.hard:
        return _lerp(vs, p.firm, p.hard, 22, 3)
    return 0.0


def label_for(vs: float, p: Profile) -> str:
    if vs <= min(100, p.ideal_max):
        return "Butter"
    if vs <= p.ideal_max:
        return "Smooth"
    if vs <= (p.ideal_max + p.firm) / 2:
        return "Acceptable"
    if vs <= p.firm:
        return "Firm"
    if vs <= p.hard:
        return "Hard"
    return "Inspection required"


def _profile(rep: dict, override: Optional[str]) -> Profile:
    f = rep.get("flight") or {}
    weight = (rep.get("touchdown") or {}).get("weight_lb") or rep.get("weight_lb")
    return profile_for(rep.get("aircraft") or "", f.get("aircraft") or "", weight, override)


# ---------------------------------------------------------------------------- landings
def apply_landing(rep: dict, override: Optional[str] = None) -> None:
    p = _profile(rep, override)
    rep["aircraft_class"] = {"key": p.key, "label": p.label, "pitch_limit": p.pitch_limit,
                      "ideal": [p.ideal_min, p.ideal_max], "firm": p.firm, "auto": override in (None, "auto")}
    t = rep["touchdown"]
    vs = abs(t["vs_fpm"])
    t["label"] = label_for(vs, p)
    from .limits import landing_limits
    rep["limits"] = landing_limits(rep, p.key)
    from .overweight import explain
    why = explain(rep)
    if why:
        rep["overweight_why"] = why
    else:
        rep.pop("overweight_why", None)
    if rep["limits"] and rep["limits"]["hard_landing"]:
        t["label"] = "Inspection required"
    sc = rep.get("score")
    if sc:
        _rescore(sc, "landing_rate", landing_rate_points(vs, p))
        rw = rep.get("runway")
        if rw and "touchdown_zone" in sc["breakdown"]:
            d = rw["touchdown_distance_ft"]
            pts = 0.0 if d < 0 else 15.0 if p.tdz_min <= d <= p.tdz_max else \
                _lerp(d, 0, p.tdz_min, 3, 15) if d < p.tdz_min else _lerp(d, p.tdz_max, p.tdz_max + 1500, 15, 2)
            _rescore(sc, "touchdown_zone", pts)
    rep["coaching"] = landing_tips(rep, p)


def landing_tips(r: dict, p: Profile) -> list[dict]:
    tips: list[dict] = []
    t, rw, fl = r["touchdown"], r.get("runway") or {}, r.get("flare") or {}
    vs = abs(t["vs_fpm"])
    kind = p.label.lower()
    float_ft = fl.get("dist_from_50ft_ft")
    flare_h = fl.get("flare_height_ft")
    bounces = r.get("bounces") or []

    if vs > p.firm:
        tips.append(_tip("warn", f"Firm touchdown at {vs:.0f} fpm. For a {kind} aim for {p.ideal_min}–{p.ideal_max} fpm: "
                                 f"hold a steady descent to 50 ft, then flare smoothly at {p.flare_min_ft}–{p.flare_max_ft} ft.", "firm", vs=round(vs), kind=p.key, lo=p.ideal_min, hi=p.ideal_max, f1=p.flare_min_ft, f2=p.flare_max_ft))
    elif vs > p.ideal_max:
        tips.append(_tip("tip", f"A little firm at {vs:.0f} fpm; {p.ideal_min}–{p.ideal_max} fpm is ideal for a {kind}. "
                                f"Keep the flare going gently from {p.flare_min_ft}–{p.flare_max_ft} ft until the mains touch.", "little_firm", vs=round(vs), kind=p.key, lo=p.ideal_min, hi=p.ideal_max, f1=p.flare_min_ft, f2=p.flare_max_ft))
    elif vs <= p.ideal_max and vs >= p.ideal_min:
        tips.append(_tip("good", f"{vs:.0f} fpm is right in the ideal range for a {kind}.", "ideal", vs=round(vs), kind=p.key))
    if vs < p.ideal_min and float_ft and float_ft > 2200:
        tips.append(_tip("tip", f"Very soft, but you floated {float_ft:,.0f} ft from 50 ft. A firm, positive touchdown in the "
                                f"zone is better than a long greaser: close the thrust at {p.flare_min_ft} ft and let it settle.", "float", ft=round(float_ft), f1=p.flare_min_ft))
    if flare_h is not None:
        if flare_h > p.flare_max_ft + 10:
            tips.append(_tip("tip", f"You started the flare at {flare_h:.0f} ft; {p.flare_min_ft}–{p.flare_max_ft} ft is typical "
                                    f"for this class. Flaring early makes the aircraft float.", "early_flare", h=round(flare_h), f1=p.flare_min_ft, f2=p.flare_max_ft))
        elif flare_h < max(3, p.flare_min_ft - 10) and vs > p.ideal_max:
            tips.append(_tip("tip", f"The flare started late ({flare_h:.0f} ft), so there wasn't time to break the descent. "
                                    f"Begin it at {p.flare_min_ft}–{p.flare_max_ft} ft.", "late_flare", h=round(flare_h), f1=p.flare_min_ft, f2=p.flare_max_ft))
    red = fl.get("vs_reduction_pct")
    if red is not None and red < 40 and vs > p.ideal_max:
        tips.append(_tip("tip", f"The flare only reduced your sink rate by {red}%. Raise the nose a little more, "
                                "about 2–3°, as you approach the runway.", "weak_flare", pct=red))
    if bounces:
        tips.append(_tip("warn", f"{len(bounces)} bounce{'s' if len(bounces) > 1 else ''}. After a bounce, hold the landing "
                                 "attitude (don't push forward) and let it settle; check spoilers/speedbrakes are armed.", "bounce", n=len(bounces)))
    drift = abs(t.get("drift_deg") or 0)
    if drift > 4:
        tips.append(_tip("tip", f"You touched down with {drift:.0f}° of crab. In a crosswind, use rudder just before touchdown "
                                "to line the nose up with the runway, with a little aileron into wind.", "crab", deg=round(drift)))
    if abs(t.get("bank_deg") or 0) > 3 and p.key in ("narrowbody", "widebody", "bizjet"):
        tips.append(_tip("warn", f"{abs(t['bank_deg']):.1f}° of bank at touchdown risks a wingtip or engine strike; "
                                 "keep the wings level in the flare.", "bank_td", deg=round(abs(t["bank_deg"]), 1)))
    if t.get("pitch_deg") is not None and t["pitch_deg"] > p.pitch_limit - 1:
        tips.append(_tip("warn", f"{t['pitch_deg']:.1f}° of pitch at touchdown is close to this type's tail-strike "
                                 f"attitude (about {p.pitch_limit:.1f}°).", "pitch_td", pitch=round(t["pitch_deg"], 1), lim=p.pitch_limit))
    if rw:
        d, cl = rw["touchdown_distance_ft"], abs(rw["centerline_offset_ft"])
        if d < 0:
            tips.append(_tip("warn", f"You touched down {abs(d):,.0f} ft before the runway threshold.", "before_thr", ft=round(abs(d))))
        elif d < p.tdz_min * 0.5:
            tips.append(_tip("tip", f"Touchdown was short ({d:,.0f} ft past the threshold). Aim for the {p.tdz_min:,}–{p.tdz_max:,} ft zone.", "short", ft=round(d), lo=p.tdz_min, hi=p.tdz_max))
        elif d > p.tdz_max:
            tips.append(_tip("tip", f"Touchdown was long ({d:,.0f} ft past the threshold). Aim for {p.tdz_min:,}–{p.tdz_max:,} ft; "
                                    "cross the threshold at about 50 ft and don't hold off too long.", "long", ft=round(d), lo=p.tdz_min, hi=p.tdz_max))
        elif cl <= 5:
            tips.append(_tip("good", f"Great touchdown point and only {cl:.0f} ft off the centerline.", "good_point", cl=round(cl)))
        if cl > 15:
            tips.append(_tip("tip", f"You were {cl:.0f} ft off the centerline. Fix lateral drift by 200 ft and keep "
                                    "small rudder corrections going into the flare.", "off_cl", cl=round(cl)))
        tch = rw.get("threshold_crossing_height_ft")
        if tch is not None and tch > 75:
            tips.append(_tip("tip", f"You crossed the threshold at {tch:.0f} ft (about 50 ft is normal), which makes for a long landing.", "high_thr", tch=round(tch)))
    for g in (r.get("approach") or {}).get("gates") or []:
        if g.get("reached") and g.get("stable") is False:
            tips.append(_tip("warn", f"Unstable at {g['gate_ft']} ft: {'; '.join(g['violations']).lower()}. Be configured, "
                                     "on speed and on path by 1,000 ft, and go around if you're not stable by 500 ft.", "unstable", gate=g['gate_ft'], why='; '.join(g['violations'])))
            break
    wx = r.get("weather") or {}
    if wx.get("gust_kt"):
        tips.append(_tip("tip", f"Gusty: wind {wx['wind_kt']} kt gusting {wx['gust_kt']} kt. Add half the gust factor "
                                f"(about {max(0, (wx['gust_kt'] - wx['wind_kt']) // 2)} kt) to your approach speed and keep "
                                "small, quick corrections going.", "gust", w=wx["wind_kt"], g=wx["gust_kt"], add=max(0, (wx["gust_kt"] - wx["wind_kt"]) // 2)))
    if (t.get("headwind_kt") or 0) <= -10:
        tips.append(_tip("tip", f"You landed with a {abs(t['headwind_kt']):.0f} kt tailwind, which adds speed and float; "
                                "the opposite runway may have been better.", "tailwind_ldg", kt=round(abs(t["headwind_kt"]))))
    f = r.get("flight") or {}
    lim = r.get("limits") or {}
    if lim.get("overweight") and lim.get("mlw_source") == "simbrief":
        tips.append(_tip("warn", "Overweight landing: above the maximum landing weight in your SimBrief plan.", "overweight_ldg"))
    elif lim.get("overweight"):
        kg, over = round(lim["mlw_lb"] / 2.20462), round(lim["over_by_lb"] / 2.20462)
        tips.append(_tip("warn", f"Overweight landing: about {over:,} kg ({lim['over_by_lb']:,} lb) above the typical maximum "
                                 f"landing weight of the {lim['mlw_type']} ({kg:,} kg, {lim['mlw_lb']:,} lb). Burn off fuel "
                                 "before landing, or land very gently.", "overweight_type", over_kg=over,
                         over_lb=lim["over_by_lb"], type=lim["mlw_type"], kg=kg, lb=lim["mlw_lb"]))
    if lim.get("hard_landing"):
        if lim.get("overweight"):
            tips.append(_tip("warn", f"Hard landing: {vs:.0f} fpm while overweight is past the {lim['hard_limit_fpm']} fpm (6 ft/s) "
                                     "the aircraft is built for above its maximum landing weight. A real one would need a "
                                     "hard-landing inspection before its next flight.", "hard_overweight", vs=round(vs),
                             lim=lim["hard_limit_fpm"]))
        else:
            tips.append(_tip("warn", f"Hard landing: {vs:.0f} fpm is past the {lim['hard_limit_fpm']} fpm (10 ft/s) the aircraft is "
                                     "built for. A real one would need a hard-landing inspection before its next flight.",
                             "hard_ldg", vs=round(vs), lim=lim["hard_limit_fpm"]))
    if f.get("below_reserve"):
        u = f.get("fuel_unit") or "kg"
        tips.append(_tip("warn", f"You landed with {f['fuel_at_landing']:,} {u} of fuel, less than your final reserve of "
                                 f"{f['final_reserve']:,} {u}. A real crew would have declared MAYDAY FUEL before getting this low.",
                         "below_reserve", fuel=f["fuel_at_landing"], res=f["final_reserve"], u=u))
    elif f.get("below_divert_fuel"):
        u = f.get("fuel_unit") or "kg"
        tips.append(_tip("tip", f"You landed with {f['fuel_at_landing']:,} {u} of fuel, less than the {f['divert_fuel']:,} {u} you'd "
                                "need to reach your alternate with your final reserve left. When you're committed to one "
                                "airport with little to spare, tell ATC \"minimum fuel\".", "below_divert",
                         fuel=f["fuel_at_landing"], need=f["divert_fuel"], u=u))
    return tips


# --------------------------------------------------------------------------- departures
def apply_departure(rep: dict, override: Optional[str] = None) -> None:
    p = _profile(rep, override)
    rep["aircraft_class"] = {"key": p.key, "label": p.label, "pitch_limit": p.pitch_limit,
                      "rotation": [p.rot_min, p.rot_max], "auto": override in (None, "auto")}
    sc = rep.get("score")
    rot = rep["rotation"]
    rate, pitch = rot.get("rotation_rate_dps"), rot.get("pitch_at_liftoff_deg", 0)
    if sc and rate is not None and "rotation" in sc["breakdown"]:
        pts = 25.0 if p.rot_min <= rate <= p.rot_max else _lerp(rate, p.rot_min / 3, p.rot_min, 5, 25) \
            if rate < p.rot_min else _lerp(rate, p.rot_max, p.rot_max * 1.8, 25, 3)
        _rescore(sc, "rotation", pts)
    if sc and "liftoff_attitude" in sc["breakdown"]:
        lim = p.pitch_limit
        _rescore(sc, "liftoff_attitude", 15.0 if pitch <= lim - 1.5 else _lerp(pitch, lim - 1.5, lim + 1, 15, 0))
    rep["coaching"] = departure_tips(rep, p)


def departure_tips(r: dict, p: Profile) -> list[dict]:
    tips: list[dict] = []
    rot, rw, cl, lo = r["rotation"], r.get("runway") or {}, r["climb"], r["liftoff"]
    rate, pitch = rot.get("rotation_rate_dps"), rot.get("pitch_at_liftoff_deg", 0)
    if rate is not None:
        if rate > p.rot_max:
            tips.append(_tip("tip", f"Rotation at {rate:.1f}°/s was quick; aim for {p.rot_min:.1f}–{p.rot_max:.1f}°/s, a smooth "
                                    "steady pull, to keep the tail clear.", "rot_fast", rate=round(rate, 1), lo=p.rot_min, hi=p.rot_max))
        elif rate < p.rot_min:
            tips.append(_tip("tip", f"Rotation at {rate:.1f}°/s was slow, which uses extra runway; aim for "
                                    f"{p.rot_min:.1f}–{p.rot_max:.1f}°/s.", "rot_slow", rate=round(rate, 1), lo=p.rot_min, hi=p.rot_max))
        else:
            tips.append(_tip("good", f"Textbook rotation rate ({rate:.1f}°/s).", "rot_good", rate=round(rate, 1)))
    if pitch > p.pitch_limit - 1:
        tips.append(_tip("warn", f"{pitch:.1f}° of pitch at liftoff is close to this type's tail-strike attitude "
                                 f"(about {p.pitch_limit:.1f}°). Rotate more gently.", "pitch_lo", pitch=round(pitch, 1), lim=p.pitch_limit))
    if rw:
        dev = rw.get("max_centerline_dev_ft") or 0
        if dev > 15:
            tips.append(_tip("tip", f"You drifted up to {dev:.0f} ft off the centerline on the roll; small, early rudder inputs "
                                    "keep it straight, especially with a crosswind.", "drift_roll", ft=round(dev)))
        elif dev <= 5:
            tips.append(_tip("good", f"Very straight takeoff roll (within {dev:.0f} ft of the centerline).", "straight_roll", ft=round(dev)))
        if rw.get("remaining_at_liftoff_ft") is not None and rw["remaining_at_liftoff_ft"] < 1500:
            tips.append(_tip("warn", f"Only {rw['remaining_at_liftoff_ft']:,} ft of runway was left at liftoff. "
                                     "Check takeoff performance (flaps, thrust, weight)"
                                     + (", and consider the full length instead of an intersection." if rw.get("intersection_departure") else "."), "short_rwy", ft=rw["remaining_at_liftoff_ft"],
                             inter=bool(rw.get("intersection_departure"))))
    if p.retractable and cl.get("retractable_gear"):
        if cl.get("gear_up_s") is not None and cl["gear_up_s"] > 12:
            tips.append(_tip("tip", f"Gear came up {cl['gear_up_s']:.0f} s after liftoff; retract it once you have a positive "
                                    "rate of climb to cut drag.", "gear_late", s=round(cl["gear_up_s"])))
    if cl.get("max_bank_below_1000_deg", 0) > 15:
        tips.append(_tip("tip", f"{cl['max_bank_below_1000_deg']:.0f}° of bank below 1,000 ft; keep turns gentle (15° max) "
                                "close to the ground.", "bank_low", deg=round(cl["max_bank_below_1000_deg"])))
    if cl.get("min_vs_after_35ft_fpm") is not None and cl["min_vs_after_35ft_fpm"] < 0:
        tips.append(_tip("warn", "The aircraft sank after liftoff. Hold the climb attitude and don't retract flaps too early.", "sink_lo"))
    if (lo.get("headwind_kt") or 0) <= -5:
        tips.append(_tip("tip", f"You took off with a {abs(lo['headwind_kt']):.0f} kt tailwind, which lengthens the takeoff "
                                "roll; the opposite runway may have been better.", "tailwind_to", kt=round(abs(lo["headwind_kt"]))))
    f = r.get("flight") or {}
    if f.get("overweight"):
        tips.append(_tip("warn", "Takeoff weight was above the maximum in your SimBrief plan.", "overweight_to"))
    return tips
