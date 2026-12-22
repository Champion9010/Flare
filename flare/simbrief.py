"""Import the user's latest SimBrief flight plan (OFP)."""
from __future__ import annotations

import json
import logging
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Optional

log = logging.getLogger(__name__)

FETCH_URL = "https://www.simbrief.com/api/xml.fetcher.php"


def _s(d: Any, *path: str) -> str:
    for p in path:
        if not isinstance(d, dict):
            return ""
        d = d.get(p)
    if d is None or isinstance(d, (dict, list)):
        return ""
    return str(d).strip()


def _num(v: Any) -> Optional[float]:
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _when(v: Any) -> Optional[float]:
    """A SimBrief time as a Unix timestamp: Unix seconds ("1733155200") or ISO 8601 ("2026-12-02T15:40:00Z")."""
    n = _num(v)
    if n is not None:
        return n if n > 1e8 else None
    from datetime import datetime, timezone
    t = str(v or "").strip()
    if not t:
        return None
    try:
        d = datetime.fromisoformat(t.replace("Z", "+00:00").replace(" ", "T"))
    except ValueError:
        return None
    return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).timestamp()


def _secs(v: Any) -> Optional[float]:
    """A SimBrief duration in seconds: "300" or "00:05:00"."""
    n = _num(v)
    if n is not None:
        return n
    parts = str(v or "").strip().split(":")
    if 2 <= len(parts) <= 3 and all(p.isdigit() for p in parts):
        h, m, sec = (int(x) for x in (parts + ["0"])[:3])
        return h * 3600 + m * 60 + sec
    return None


def _schedule(ofp: dict) -> dict:
    """Scheduled off/on blocks (SimBrief's estimated ones when the schedule is missing) and planned taxi-in."""
    raw = ofp.get("times")
    times: dict = raw if isinstance(raw, dict) else {}
    out = _when(times.get("sched_out")) or _when(times.get("est_out"))
    inn = _when(times.get("sched_in")) or _when(times.get("est_in"))
    taxi_in = _secs(times.get("taxi_in"))
    if not out or not inn:
        log.info("SimBrief plan has no schedule times: %s",
                 {k: times.get(k) for k in ("sched_out", "sched_in", "est_out", "est_in") if k in times} or sorted(times)[:20])
    return {"sched_out": out, "sched_in": inn, "taxi_in_min": round(taxi_in / 60) if taxi_in else None}


def parse_ofp(ofp: dict) -> dict:
    """Reduce SimBrief's large OFP JSON to the fields Flare uses."""
    if not isinstance(ofp, dict):
        raise ValueError("SimBrief sent an unexpected response")
    status = _s(ofp, "fetch", "status")
    if status and status.lower() != "success":
        raise ValueError(status)
    airline = _s(ofp, "general", "icao_airline")
    number = _s(ofp, "general", "flight_number")
    units = _s(ofp, "params", "units") or "kgs"
    block_s = _num(_s(ofp, "times", "est_block"))
    ete = next((v for v in (_num(_s(ofp, "times", k)) for k in
                            ("est_time_enroute", "sched_time_enroute", "est_block")) if v), None)
    gen = _s(ofp, "params", "time_generated")
    gen_unix = _num(gen)
    if gen_unix is None and gen:
        from datetime import datetime
        try:
            gen_unix = datetime.fromisoformat(gen.replace("Z", "+00:00")).timestamp()
        except ValueError:
            gen_unix = None
    flight = {
        "id": _s(ofp, "params", "request_id"),
        "generated": int(gen_unix) if gen_unix else None,
        "flight": f"{airline}{number}" if (airline or number) else "",
        "callsign": _s(ofp, "atc", "callsign"),
        "origin": _s(ofp, "origin", "icao_code"),
        "origin_name": _s(ofp, "origin", "name"),
        "origin_rwy": _s(ofp, "origin", "plan_rwy"),
        "destination": _s(ofp, "destination", "icao_code"),
        "destination_name": _s(ofp, "destination", "name"),
        "destination_rwy": _s(ofp, "destination", "plan_rwy"),
        "alternate": _s(ofp, "alternate", "icao_code"),
        "airline": airline,
        "aircraft": _s(ofp, "aircraft", "icaocode"),
        "aircraft_name": _s(ofp, "aircraft", "name"),
        "registration": _s(ofp, "aircraft", "reg"),
        "route": _s(ofp, "general", "route"),
        "cruise_alt": _s(ofp, "general", "initial_altitude"),
        "units": units,
        "planned_ldw": _num(_s(ofp, "weights", "est_ldw")),
        "max_ldw": _num(_s(ofp, "weights", "max_ldw")),
        "planned_tow": _num(_s(ofp, "weights", "est_tow")),
        "max_tow": _num(_s(ofp, "weights", "max_tow")),
        "plan_burn": _num(_s(ofp, "fuel", "enroute_burn")),
        "plan_ramp": _num(_s(ofp, "fuel", "plan_ramp")),
        "block_min": round(block_s / 60) if block_s else None,
        "distance_nm": _num(_s(ofp, "general", "route_distance")) or _num(_s(ofp, "general", "air_distance")),
        "ete_min": round(ete / 60) if ete else None,
        "route_points": _route_points(ofp),
        "procedures": _procedures(ofp),
        # EFB details
        "alternate_name": _s(ofp, "alternate", "name"),
        **_schedule(ofp),
        "cost_index": _s(ofp, "general", "costindex"), "step_climbs": _s(ofp, "general", "stepclimb_string"),
        "avg_wind": _s(ofp, "general", "avg_wind_comp"), "air_distance": _num(_s(ofp, "general", "air_distance")),
        "fuel_plan": {k: _num(_s(ofp, "fuel", k)) for k in ("taxi", "enroute_burn", "contingency", "alternate_burn", "reserve",
                                                             "extra", "min_takeoff", "plan_takeoff", "plan_ramp", "plan_landing")},
        "zfw": _num(_s(ofp, "weights", "est_zfw")), "pax": _num(_s(ofp, "weights", "pax_count")),
        "payload": _num(_s(ofp, "weights", "payload")),
        "metar": {k: _s(ofp, k, "metar") for k in ("origin", "destination", "alternate")},
        "prefile": _prefile(ofp),
    }
    if not flight["origin"] or not flight["destination"]:
        raise ValueError("No flight plan found in the SimBrief response")
    return flight


def _prefile(ofp: dict) -> dict:
    """Online-network prefile links SimBrief provides (VATSIM, IVAO, PilotEdge)."""
    pf = ofp.get("prefile")
    out = {}
    if isinstance(pf, dict):
        for net in ("vatsim", "ivao", "pilotedge"):
            link = _s(pf, net, "link")
            if link.startswith("https://"):
                out[net] = link
    return out


FIX_TYPES = {"vor": "vor", "vordme": "vor", "vortac": "vor", "dme": "vor", "tacan": "vor", "ndb": "ndb", "ndbdme": "ndb",
             "wpt": "wpt", "int": "wpt", "apt": "apt", "ltlg": "ll", "latlon": "ll"}


def _fix_meta(f: dict) -> dict:
    """What the map can show about a navlog fix: its type (vor, ndb, wpt, apt, ll), a navaid's frequency and the
    planned altitude there. Empty when SimBrief sent none of them."""
    out: dict = {}
    kind = FIX_TYPES.get(str(f.get("type") or "").strip().lower())
    if kind:
        out["t"] = kind
    freq = str(f.get("frequency") or "").strip()
    if kind in ("vor", "ndb") and freq and _num(freq):
        v = float(freq)
        out["f"] = f"{v:.2f}" if kind == "vor" else f"{v:g}"
    alt = _num(f.get("altitude_feet"))
    if alt is not None and alt > 0:
        out["a"] = int(round(alt))
    if str(f.get("is_fly_over") or f.get("fly_over") or "0") == "1":
        out["fo"] = 1
    return out


def _pt(ident, la, lo, f: Optional[dict] = None) -> list:
    meta = _fix_meta(f) if f else {}
    return [ident or "", la, lo, meta] if meta else [ident or "", la, lo]


def _route_points(ofp: dict) -> list:
    """[[ident, lat, lon(, meta)], ...] from the OFP navlog, plus origin/destination airports. meta (only when
    SimBrief gave any) is {t: fix type, f: navaid frequency, a: planned altitude ft, fo: fly-over}."""
    pts: list = []

    def add(ident, lat, lon, f=None):
        la, lo = _num(lat), _num(lon)
        if la is not None and lo is not None and (not pts or pts[-1][1:3] != [la, lo]):
            pts.append(_pt(ident, la, lo, f))
    def dct(v):                # SimBrief sends [] (not {}) for empty sections
        return v if isinstance(v, dict) else {}
    o, d = dct(ofp.get("origin")), dct(ofp.get("destination"))
    add(o.get("icao_code"), o.get("pos_lat"), o.get("pos_long"))
    navlog = ofp.get("navlog")
    fixes = navlog.get("fix") if isinstance(navlog, dict) else navlog if isinstance(navlog, list) else []
    if isinstance(fixes, dict):
        fixes = [fixes]
    if not isinstance(fixes, list):
        fixes = []
    for f in fixes[:400]:
        if isinstance(f, dict):
            add(f.get("ident"), f.get("pos_lat"), f.get("pos_long"), f)
    add(d.get("icao_code"), d.get("pos_lat"), d.get("pos_long"))
    return pts


def _procedures(ofp: dict) -> list:
    """SID and STAR legs from the navlog: [{kind: "sid"|"star", name, points: [[ident, lat, lon], ...]}].

    SimBrief flags procedure fixes with is_sid_star=1 and names the procedure in via_airway.
    The SID is the run of flagged fixes at the start of the route, the STAR the run at the end;
    the airports are added so the lines join the runway ends on the map.
    """
    navlog = ofp.get("navlog")
    fixes = navlog.get("fix") if isinstance(navlog, dict) else navlog if isinstance(navlog, list) else []
    if isinstance(fixes, dict):
        fixes = [fixes]
    if not isinstance(fixes, list):
        return []
    fixes = [f for f in fixes[:400] if isinstance(f, dict) and _num(f.get("pos_lat")) is not None
             and _num(f.get("pos_long")) is not None]
    flagged = [str(f.get("is_sid_star") or "0") == "1" for f in fixes]
    if not any(flagged):
        return []

    def apt(key):
        a = ofp.get(key) if isinstance(ofp.get(key), dict) else {}
        la, lo = _num(a.get("pos_lat")), _num(a.get("pos_long"))
        return [a.get("icao_code") or "", la, lo] if la is not None and lo is not None else None

    def pt(f):
        return _pt(str(f.get("ident") or ""), _num(f.get("pos_lat")), _num(f.get("pos_long")), f)

    def name(run):
        names = [str(f.get("via_airway") or "").strip() for f in run]
        return next((n for n in names if n and n.upper() not in ("DCT", "DIRECT")), "")

    out = []
    head = 0
    while head < len(fixes) and flagged[head]:
        head += 1
    tail = len(fixes)
    while tail > head and flagged[tail - 1]:
        tail -= 1
    if head:
        run = fixes[:head]
        pts = [pt(f) for f in run]
        o = apt("origin")
        if o:
            pts.insert(0, o)
        if head < len(fixes):               # join the SID to the first en-route fix
            pts.append(pt(fixes[head]))
        out.append({"kind": "sid", "name": name(run), "points": pts})
    if tail < len(fixes) and tail >= head:
        run = fixes[tail:]
        pts = [pt(f) for f in run]
        if tail > 0:
            pts.insert(0, pt(fixes[tail - 1]))
        d = apt("destination")
        if d and pts[-1][0] != d[0]:
            pts.append(d)
        out.append({"kind": "star", "name": name(run), "points": pts})
    return out


def _plain(html_text: str) -> str:
    """SimBrief's OFP HTML as plain text: line breaks kept, tags and comments dropped, entities decoded."""
    import html
    import re
    t = re.sub(r"<!--.*?-->", "", html_text or "", flags=re.S)
    t = re.sub(r"(?i)<br\s*/?>|</(?:p|div|h\d|tr)>", "\n", t)
    t = re.sub(r"<[^>]*>", "", t)
    t = html.unescape(t).replace("\r\n", "\n").replace("\r", "\n").replace("\t", "    ")
    return re.sub(r"\n{4,}", "\n\n\n", t).strip("\n")


def _list(v: Any) -> list:
    """SimBrief sends one item as a dict and several as a list (and nothing as [] or "")."""
    if isinstance(v, list):
        return [x for x in v if isinstance(x, dict)]
    return [v] if isinstance(v, dict) else []


def _notams(ofp: dict) -> list:
    """[{icao, id, text}, ...] from the airports' notam lists (and the older top-level notams section)."""
    out, seen = [], set()

    def add(icao, n):
        text = _s(n, "notam_text") or _s(n, "notam_raw") or _s(n, "text") or _s(n, "notam")
        if not text:
            return
        nid = _s(n, "notam_id") or _s(n, "id")
        key = (icao, nid, text[:80])
        if key not in seen:
            seen.add(key)
            out.append({"icao": icao or _s(n, "icao_id") or _s(n, "location_icao"), "id": nid, "text": text})
    for k in ("origin", "destination", "alternate"):
        a = v if isinstance(v := ofp.get(k), dict) else {}
        for n in _list(a.get("notam")):
            add(_s(a, "icao_code"), n)
    nt = v if isinstance(v := ofp.get("notams"), dict) else {}
    for n in _list(nt.get("notamdrec")):
        add(_s(n, "icao_id"), n)
    return out[:300]


def ofp_view(ofp: dict) -> Optional[dict]:
    """What the map's OFP drawer shows, from SimBrief's raw OFP JSON: the plan text and its sections."""
    if not isinstance(ofp, dict) or not ofp.get("general"):
        return None
    g = lambda *p: _s(ofp, *p)                       # noqa: E731
    n = lambda *p: _num(_s(ofp, *p))                  # noqa: E731
    o, d = g("origin", "icao_code"), g("destination", "icao_code")
    ow, dw = g("origin", "plan_rwy"), g("destination", "plan_rwy")
    route = " ".join(x for x in (o + ("/" + ow if ow else ""), g("general", "route"), d + ("/" + dw if dw else "")) if x)
    pdf = ""
    files = v if isinstance(v := ofp.get("files"), dict) else {}
    if _s(files, "directory") and _s(files, "pdf", "link"):
        pdf = _s(files, "directory") + _s(files, "pdf", "link")
    times = {k: _when(g("times", k)) for k in ("sched_out", "sched_off", "sched_on", "sched_in", "est_out", "est_off", "est_on", "est_in")}
    times.update({k: _secs(g("times", k)) for k in ("sched_block", "est_block", "est_time_enroute", "sched_time_enroute", "taxi_out", "taxi_in")})
    weights = {k: n("weights", k) for k in ("oew", "pax_count", "bag_count", "pax_weight", "bag_weight", "cargo", "payload",
                                           "est_zfw", "max_zfw", "est_tow", "max_tow", "est_ldw", "max_ldw", "est_ramp")}
    fuel = {k: n("fuel", k) for k in ("taxi", "enroute_burn", "contingency", "alternate_burn", "reserve", "etops", "extra",
                                      "min_takeoff", "plan_takeoff", "plan_ramp", "plan_landing")}
    log_rows, winds = [], []
    navlog = v if isinstance(v := ofp.get("navlog"), dict) else {}
    for f in _list(navlog.get("fix")):
        row = {"ident": _s(f, "ident"), "name": _s(f, "name"), "type": _s(f, "type"), "via": _s(f, "via_airway"),
               "alt": _num(_s(f, "altitude_feet")), "dist": _num(_s(f, "distance")), "track": _s(f, "track_mag"),
               "time_leg": _secs(_s(f, "time_leg")), "time_total": _secs(_s(f, "time_total")),
               "fuel_rem": _num(_s(f, "fuel_plan_onboard")), "fuel_used": _num(_s(f, "fuel_totalused")),
               "gs": _num(_s(f, "groundspeed")), "mach": _s(f, "mach"),
               "wind_dir": _num(_s(f, "wind_dir")), "wind_spd": _num(_s(f, "wind_spd")),
               "oat": _num(_s(f, "oat")), "isa": _num(_s(f, "oat_isa_dev")),
               "lat": _num(_s(f, "pos_lat")), "lon": _num(_s(f, "pos_long"))}
        log_rows.append(row)
        wd = f.get("wind_data") if isinstance(f.get("wind_data"), dict) else {}
        levels = [{"alt": _num(_s(lv, "altitude")), "dir": _num(_s(lv, "wind_dir")), "spd": _num(_s(lv, "wind_spd")),
                   "oat": _num(_s(lv, "oat"))} for lv in _list(wd.get("level"))]
        if row["ident"] and (levels or row["wind_spd"] is not None):
            winds.append({"ident": row["ident"], "alt": row["alt"], "dir": row["wind_dir"], "spd": row["wind_spd"],
                          "oat": row["oat"], "isa": row["isa"], "levels": levels})
    wx = ofp.get("weather") if isinstance(ofp.get("weather"), dict) else {}
    weather = []
    for key, pre in (("origin", "orig"), ("destination", "dest"), ("alternate", "altn")):
        icao = g(key, "icao_code")
        metar, taf = _s(wx, pre + "_metar") or g(key, "metar"), _s(wx, pre + "_taf") or g(key, "taf")
        if icao or metar or taf:
            weather.append({"role": key, "icao": icao, "name": g(key, "name"), "metar": metar, "taf": taf})
    return {
        "id": g("params", "request_id"),
        "flight": g("general", "icao_airline") + g("general", "flight_number"),
        "callsign": g("atc", "callsign"),
        "origin": o, "destination": d, "alternate": g("alternate", "icao_code"),
        "origin_name": g("origin", "name"), "destination_name": g("destination", "name"),
        "aircraft": g("aircraft", "icaocode"), "registration": g("aircraft", "reg"),
        "units": "lb" if g("params", "units").lower().startswith("lb") else "kg",
        "summary": {"zfw": n("weights", "est_zfw"), "payload": n("weights", "payload"), "fuel": n("fuel", "plan_ramp"),
                    "tow": n("weights", "est_tow"), "ete": times["est_time_enroute"] or times["est_block"],
                    "cruise_alt": n("general", "initial_altitude"), "cost_index": g("general", "costindex"),
                    "distance": n("general", "route_distance") or n("general", "air_distance")},
        "route": route,
        "text": _plain(_s(ofp, "text", "plan_html")),
        "times": times, "weights": weights, "fuel": fuel,
        "navlog": log_rows, "winds": winds,
        "icao_fpl": _s(ofp, "atc", "flightplan_text"),
        "weather": weather, "notams": _notams(ofp),
        "pdf": pdf,
    }


def fetch_latest(username: str, timeout: float = 20, raw_path=None) -> dict:
    """Fetch the latest OFP for a SimBrief username (or numeric pilot ID)."""
    username = (username or "").strip()
    if not username:
        raise ValueError("Enter your SimBrief username first")
    key = "userid" if username.isdigit() else "username"
    url = f"{FETCH_URL}?{urllib.parse.urlencode({key: username, 'json': 'v2'})}"
    req = urllib.request.Request(url, headers={"User-Agent": "Flare-landing-analyzer"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.load(r)
    except urllib.error.HTTPError as e:
        # SimBrief answers 400 with a JSON body explaining e.g. an unknown user
        try:
            data = json.load(e)
        except Exception:
            raise ValueError(f"SimBrief returned HTTP {e.code}") from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise ValueError("Couldn't reach SimBrief — check your internet connection or firewall.") from None
    if raw_path is not None:   # keep the raw OFP for troubleshooting field mapping
        try:
            raw_path.write_text(json.dumps(data), encoding="utf-8")
        except OSError:
            pass
    return parse_ofp(data)


def landing_context(flight: Optional[dict], report: dict) -> Optional[dict]:
    """Summary of the planned flight to store with a landing, plus plan-vs-actual checks."""
    if not flight:
        return None
    rwy = report.get("runway") or {}
    airport = rwy.get("airport", "")
    ctx = {k: flight.get(k) for k in ("flight", "callsign", "origin", "destination", "alternate",
                                       "destination_rwy", "aircraft", "registration", "planned_ldw",
                                       "max_ldw", "units", "id")}
    ctx["landed_at"] = airport or None
    ctx["at_destination"] = (airport == flight.get("destination")) if airport else None
    ctx["at_alternate"] = bool(airport) and airport == flight.get("alternate")
    planned = (flight.get("destination_rwy") or "").upper()
    ctx["planned_runway_used"] = (rwy.get("ident", "").upper() == planned) if (airport and planned and
                                                                              ctx["at_destination"]) else None
    _weights(ctx, flight, (report.get("touchdown") or {}).get("weight_lb"), "planned_ldw", "max_ldw")
    _landing_fuel(ctx, flight, (report.get("touchdown") or {}).get("fuel_lb"))
    from .overweight import ofp_weights
    ctx["ofp"] = ofp_weights(flight)               # kept with the landing, to explain an overweight one
    return ctx


def _landing_fuel(ctx: dict, flight: dict, fuel_lb) -> None:
    """Fuel at touchdown in the plan's units, against the plan's final reserve and the fuel to divert."""
    fp = flight.get("fuel_plan") or {}
    reserve = fp.get("reserve")
    if not fuel_lb or not reserve:
        return
    kg = (flight.get("units") or "kgs").lower().startswith("kg")
    ctx["fuel_unit"] = "kg" if kg else "lb"
    ctx["fuel_at_landing"] = round(fuel_lb / 2.20462) if kg else round(fuel_lb)
    ctx["final_reserve"] = round(reserve)
    ctx["below_reserve"] = ctx["fuel_at_landing"] < reserve
    alt = fp.get("alternate_burn")
    if alt and flight.get("alternate") and ctx.get("at_destination"):
        ctx["divert_fuel"] = round(alt + reserve)
        ctx["below_divert_fuel"] = ctx["fuel_at_landing"] < ctx["divert_fuel"]


def _weights(ctx: dict, flight: dict, actual_lb, planned_key: str, max_key: str) -> None:
    """Actual weight in the plan's units, and whether it exceeded the plan's maximum."""
    if not actual_lb:
        return
    factor = 1 / 2.20462 if (flight.get("units") or "kgs").lower().startswith("kg") else 1.0
    actual = round(actual_lb * factor)
    ctx["actual_weight"] = actual
    if flight.get(planned_key):
        ctx["weight_vs_plan"] = round(actual - flight[planned_key])
    if flight.get(max_key):
        ctx["overweight"] = actual > flight[max_key]


def flight_context(flight: Optional[dict], rep: dict) -> Optional[dict]:
    """Plan-vs-actual for a whole flight."""
    if not flight:
        return None
    ctx = {k: flight.get(k) for k in ("flight", "callsign", "origin", "destination", "alternate", "aircraft",
                                       "registration", "units", "id", "plan_burn", "block_min", "distance_nm",
                                       "route_points", "procedures", "hangar_id", "sched_out", "sched_in")}
    ctx["route_matches"] = (rep.get("origin") == flight.get("origin") or rep.get("origin") is None) and \
        rep.get("destination") == flight.get("destination")
    kg = (flight.get("units") or "kgs").lower().startswith("kg")
    trip = (rep.get("fuel") or {}).get("trip_lb")
    if trip:
        ctx["actual_burn"] = round(trip / 2.20462) if kg else round(trip)
        if flight.get("plan_burn"):
            ctx["burn_vs_plan"] = round(ctx["actual_burn"] - flight["plan_burn"])
    block = (rep.get("times") or {}).get("block_min")
    if block is not None and flight.get("block_min"):
        ctx["block_vs_plan_min"] = round(block - flight["block_min"])
    ctx.update(on_time(flight, rep))
    return ctx


def on_time(flight: dict, rep: dict) -> dict:
    """On-time performance against the SimBrief schedule (an arrival within 15 minutes counts as on time).

    Uses the real block-off and block-on times when Flare saw them; otherwise works them out from when the flight
    was logged (at the take-off, or at the touchdown for a flight that started in the air) and its times."""
    from datetime import datetime
    out: dict = {}
    tm = rep.get("times") or {}
    try:
        logged = datetime.strptime(rep.get("created_at") or "", "%Y-%m-%dT%H:%M:%S").timestamp()
    except ValueError:
        logged = None
    off = rep.get("block_off_at")
    if not off and logged is not None and rep.get("departure_id"):
        off = logged - (tm.get("taxi_out_min") or 0) * 60
    on = rep.get("block_on_at")
    if not on and logged is not None:
        if rep.get("departure_id") and off and tm.get("block_min") is not None:
            on = off + tm["block_min"] * 60
        elif not rep.get("departure_id"):
            on = logged + (tm.get("taxi_in_min") or 0) * 60
    if flight.get("sched_out") and off and rep.get("departure_id"):
        d = round((off - flight["sched_out"]) / 60)
        if abs(d) < 24 * 60:
            out["off_block_delay_min"] = d
    if flight.get("sched_in") and on and rep.get("landing_id"):
        delay = round((on - flight["sched_in"]) / 60)
        if abs(delay) < 24 * 60:                      # a plan from another day says nothing about punctuality
            out["arrival_delay_min"] = delay
            out["on_time"] = delay <= 15
    return out


def departure_context(flight: Optional[dict], report: dict) -> Optional[dict]:
    """Planned flight plus plan-vs-actual checks for a departure."""
    if not flight:
        return None
    rwy = report.get("runway") or {}
    airport = rwy.get("airport", "")
    ctx = {k: flight.get(k) for k in ("flight", "callsign", "origin", "destination", "origin_rwy", "aircraft",
                                       "registration", "planned_tow", "max_tow", "units", "id")}
    ctx["departed_from"] = airport or None
    ctx["at_origin"] = (airport == flight.get("origin")) if airport else None
    planned = (flight.get("origin_rwy") or "").upper()
    ctx["planned_runway_used"] = (rwy.get("ident", "").upper() == planned) if (airport and planned and
                                                                              ctx["at_origin"]) else None
    _weights(ctx, flight, report.get("weight_lb"), "planned_tow", "max_tow")
    return ctx
