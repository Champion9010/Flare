"""Why a landing was overweight: the aircraft's real weights and fuel against the plan's (the SimBrief OFP).

A landing weight is the zero fuel weight (aircraft, passengers, cargo) plus the fuel left, and the fuel left is what
you took off with less what you burned. Each of those is compared with the OFP, and the ones that made the aircraft
heavier are named, largest first. A plan that was already close to the maximum is named too: then a small difference
is enough.
"""
from __future__ import annotations

import time
from typing import Optional

from .coaching import _tip
from .limits import LB_PER_KG, typical_mlw

TIGHT = 0.01            # planned within 1% of the maximum landing weight: no room for a heavier flight
SHARE = 0.2             # a difference explains something when it's at least this share of the biggest one
OTHER_TYPE = 0.15       # typical maximums this far apart: not the aircraft the OFP was made for
OFP_MAX_AGE_S = 36 * 3600


def _is_kg(units) -> bool:
    return (units or "kgs").lower().startswith("kg")


def ofp_weights(flight: dict) -> dict:
    """The plan's weights and fuel that the comparison needs, in the plan's units."""
    fp = flight.get("fuel_plan") or {}
    burn = fp.get("enroute_burn") or flight.get("plan_burn")
    left = fp.get("plan_landing")
    if left is None and fp.get("plan_takeoff") and burn:
        left = fp["plan_takeoff"] - burn
    got = {"zfw": flight.get("zfw"), "tow": flight.get("planned_tow"), "takeoff_fuel": fp.get("plan_takeoff"),
           "burn": burn, "landing_fuel": left}
    return {k: round(v) for k, v in got.items() if v}


def takeoff_facts(dep: Optional[dict]) -> Optional[dict]:
    """What a landing needs to know about its take-off."""
    if not dep:
        return None
    return {"airport": (dep.get("runway") or {}).get("airport"), "weight_lb": dep.get("weight_lb"),
            "fuel_lb": (dep.get("liftoff") or {}).get("fuel_lb")}


def _belongs(f: dict, off: dict) -> bool:
    """Whether the plan is for the flight that was flown, not one left over from another."""
    if off.get("airport"):
        return off["airport"] == f.get("origin")
    return not f.get("landed_at") or f["landed_at"] in (f.get("origin"), f.get("destination"), f.get("alternate"))


def explain(rep: dict) -> Optional[dict]:
    """{unit, max, over_by, rows: [{k, plan, actual}], reasons: [tip]} for an overweight landing flown on a plan."""
    f, lim = rep.get("flight") or {}, rep.get("limits") or {}
    td, off = rep.get("touchdown") or {}, rep.get("takeoff") or {}
    planned, ofp = f.get("planned_ldw"), f.get("ofp") or {}
    if not td.get("weight_lb") or not planned or not (f.get("overweight") or lim.get("overweight")) or not _belongs(f, off):
        return None
    kg = _is_kg(f.get("units"))
    u = "kg" if kg else "lb"

    def conv(lb):
        return None if not lb else round(lb / LB_PER_KG) if kg else round(lb)
    planned = round(planned)
    top = round(f["max_ldw"]) if f.get("max_ldw") else conv(lim.get("mlw_lb"))
    weight, fuel = conv(td["weight_lb"]), conv(td.get("fuel_lb"))
    if not top or weight <= top:
        return None
    tow, tof = conv(off.get("weight_lb")), conv(off.get("fuel_lb"))
    burn = tof - fuel if tof and fuel and tof > fuel else None
    actual = {"zfw": weight - fuel if fuel else None, "tow": tow, "takeoff_fuel": tof, "burn": burn, "landing_fuel": fuel}
    rows = [{"k": k, "plan": ofp[k], "actual": actual[k]} for k in ("zfw", "takeoff_fuel", "tow", "burn", "landing_fuel")
            if ofp.get(k) and actual[k]]
    out = {"unit": u, "max": top, "over_by": weight - top, "flight": f.get("flight") or f.get("callsign") or "",
           "rows": rows + [{"k": "ldw", "plan": planned, "actual": weight}], "reasons": []}
    reasons = out["reasons"]

    flown, made_for = typical_mlw(rep.get("aircraft") or ""), typical_mlw("", f.get("aircraft") or "")
    if flown and made_for and abs(flown[1] - made_for[1]) > OTHER_TYPE * made_for[1]:
        reasons.append(_tip("warn", f"You flew a {flown[0]}, but the OFP was made for a {made_for[0]}, so its weights and its "
                                    "maximum don't fit this aircraft. Plan the flight again with the right type.",
                            "ow_type", flown=flown[0], plan=made_for[0]))
        return out

    diff = {r["k"]: r["actual"] - r["plan"] for r in rows}
    more = weight - planned
    if planned > top:
        reasons.append(_tip("warn", f"The OFP itself was over the limit: it planned a landing at {planned:,} {u}, above the "
                                    f"{top:,} {u} maximum. Plan less payload or extra fuel.", "ow_plan", plan=planned, max=top, u=u))
    elif top - planned < TIGHT * top:
        reasons.append(_tip("tip", f"The OFP left almost no margin: it planned a landing at {planned:,} {u}, only "
                                   f"{top - planned:,} {u} under the {top:,} {u} maximum, and you landed {more:,} {u} heavier "
                                   "than planned.", "ow_tight", plan=planned, margin=top - planned, max=top, more=more, u=u))

    # what made it heavier than planned, in the finest detail the numbers allow
    parts: dict = {}
    if "zfw" in diff:
        parts["zfw"] = diff["zfw"]
        if "takeoff_fuel" in diff and "burn" in diff:
            parts.update(loaded=diff["takeoff_fuel"], burn=-diff["burn"])
        elif "landing_fuel" in diff:
            parts["left"] = diff["landing_fuel"]
    elif "tow" in diff and "burn" in diff:
        parts.update(tow=diff["tow"], burn=-diff["burn"])
    elif "landing_fuel" in diff:
        parts["left"] = diff["landing_fuel"]
    biggest = max([more, *parts.values()])
    for k, v in sorted(parts.items(), key=lambda p: -p[1]):
        if v <= 0 or v < SHARE * biggest:
            continue
        if k == "zfw":
            reasons.append(_tip("warn", f"The aircraft was loaded {v:,} {u} heavier than the OFP without its fuel (its zero fuel "
                                        f"weight was {actual['zfw']:,} {u}, planned {ofp['zfw']:,} {u}). Check that the passengers "
                                        "and cargo you load in the simulator match the OFP.",
                                "ow_zfw", more=v, act=actual["zfw"], plan=ofp["zfw"], u=u))
        elif k == "loaded":
            reasons.append(_tip("warn", f"You took off with {v:,} {u} more fuel than planned ({tof:,} {u}, planned "
                                        f"{ofp['takeoff_fuel']:,} {u}). Load the OFP's block fuel.",
                                "ow_fuel", more=v, act=tof, plan=ofp["takeoff_fuel"], u=u))
        elif k == "tow":
            reasons.append(_tip("warn", f"You took off {v:,} {u} heavier than planned ({tow:,} {u}, planned {ofp['tow']:,} {u}). "
                                        "Check that the payload and fuel you load match the OFP.",
                                "ow_tow", more=v, act=tow, plan=ofp["tow"], u=u))
        elif k == "left":
            reasons.append(_tip("warn", f"You landed with {v:,} {u} more fuel than planned ({fuel:,} {u}, planned "
                                        f"{ofp['landing_fuel']:,} {u}).",
                                "ow_left", more=v, act=fuel, plan=ofp["landing_fuel"], u=u))
        elif f.get("landed_at") and f.get("at_destination") is False:
            reasons.append(_tip("warn", f"You landed at {f['landed_at']} instead of {f.get('destination')}, so {v:,} {u} of the "
                                        f"fuel for the trip was still on board (burned {burn:,} {u}, planned {ofp['burn']:,} {u}). "
                                        "If there's no hurry, hold and burn it off first.",
                                "ow_early", at=f["landed_at"], dest=f.get("destination"), more=v, act=burn, plan=ofp["burn"], u=u))
        else:
            reasons.append(_tip("warn", f"You burned {v:,} {u} less fuel than planned ({burn:,} {u}, planned {ofp['burn']:,} {u}), "
                                        "and what you don't burn you land with. Shortcuts, tailwinds or a better level do this.",
                                "ow_burn", more=v, act=burn, plan=ofp["burn"], u=u))
    if not reasons:
        reasons.append(_tip("warn", f"You landed {more:,} {u} heavier than the OFP planned ({weight:,} {u}, planned "
                                    f"{planned:,} {u}).", "ow_more", more=more, act=weight, plan=planned, u=u)
                       if more > 0 else
                       _tip("warn", f"The OFP planned a landing at {planned:,} {u}, close to the {top:,} {u} maximum.",
                            "ow_near", plan=planned, max=top, u=u))
    return out


def backfill(land: Optional[dict], dep: Optional[dict], flight: Optional[dict]) -> None:
    """Explain a landing logged before Flare did this (or a friend's, from an older version), from what its flight's
    reports kept: the take-off weight and trip fuel, planned and flown."""
    if not land or land.get("overweight_why") or not (land.get("flight") or {}).get("overweight"):
        return
    planned_dep, planned_trip = (dep or {}).get("flight") or {}, (flight or {}).get("flight") or {}
    plan_id = land["flight"].get("id")
    ofp = {}
    if planned_dep.get("planned_tow") and planned_dep.get("id") == plan_id:
        ofp["tow"] = round(planned_dep["planned_tow"])
    if planned_trip.get("plan_burn") and planned_trip.get("id") == plan_id:
        ofp["burn"] = round(planned_trip["plan_burn"])
    why = explain({**land, "takeoff": land.get("takeoff") or takeoff_facts(dep) or {},
                   "flight": {**land["flight"], "ofp": {**ofp, **(land["flight"].get("ofp") or {})}}})
    if why:
        land["overweight_why"] = why


def fits(flight: dict, rep: dict, now: Optional[float] = None) -> bool:
    """Whether an OFP fetched after the landing is the one for this flight: SimBrief only hands out the latest."""
    off, landed = (rep.get("takeoff") or {}).get("airport"), (rep.get("runway") or {}).get("airport")
    made = flight.get("generated")
    if not made or not -300 <= (now or time.time()) - made <= OFP_MAX_AGE_S:
        return False
    if off:
        return off == flight.get("origin")
    return bool(landed) and landed == flight.get("destination")
