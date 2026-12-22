"""Online-network traffic and ATC (VATSIM, IVAO) for the map.

Everything is normalised to:
  pilots: [{callsign, lat, lon, alt, hdg, gs, type, dep, arr}]
  atc:    [{callsign, freq, kind, name, lat, lon, fir}]   kind: DEL GND TWR APP CTR FSS ATIS
plus the outlines of online CTR/FSS sectors, taken from the VATSpy data project
(the same data VATSIM's own maps use), downloaded once and cached.
"""
from __future__ import annotations

import json
import logging
import re
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable, Optional

log = logging.getLogger(__name__)

FEEDS = {
    "vatsim": "https://data.vatsim.net/v3/vatsim-data.json",
    "ivao": "https://api.ivao.aero/v2/tracker/whazzup",
}
VATSPY_DAT = "https://raw.githubusercontent.com/vatsimnetwork/vatspy-data-project/master/VATSpy.dat"
VATSPY_GEOJSON = "https://raw.githubusercontent.com/vatsimnetwork/vatspy-data-project/master/Boundaries.geojson"
# Approach/terminal areas (and small control areas such as Jersey) from the SimAware TRACON project
TRACON_GEOJSON = "https://github.com/vatsimnetwork/simaware-tracon-project/releases/latest/download/TRACONBoundaries.geojson"
FEED_TTL_S = 15
# Booked ATC positions (VATSIM's public bookings feed): shown, greyed out, from shortly before they're due on
BOOKINGS_URL = "https://atc-bookings.vatsim.net/api/booking"
BOOKINGS_TTL_S = 300
BOOKED_AHEAD_S = 2 * 3600       # like VATSIM Radar, which shows them well before they start
VATSIM_RATING = {1: "OBS", 2: "S1", 3: "S2", 4: "S3", 5: "C1", 6: "C2", 7: "C3", 8: "I1", 9: "I2", 10: "I3",
                 11: "SUP", 12: "ADM"}
VATSPY_TTL_S = 7 * 24 * 3600
VATSIM_FACILITY = {1: "FSS", 2: "DEL", 3: "GND", 4: "TWR", 5: "APP", 6: "CTR"}


def _get(url: str, timeout: float = 20) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "Flare-landing-analyzer", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def _num(v: Any) -> Optional[float]:
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def kind_from_callsign(cs: str) -> Optional[str]:
    suffix = (cs or "").upper().rsplit("_", 1)[-1]
    if suffix in ("DEL", "GND", "TWR", "APP", "DEP", "CTR", "FSS", "ATIS"):
        return "APP" if suffix == "DEP" else suffix
    return None


# ------------------------------------------------------------------------ VATSpy data
class VatSpy:
    """Airports (ICAO -> lat/lon) and FIR outlines keyed by callsign prefix."""

    def __init__(self, dat_text: str = "", geojson: Optional[dict] = None, tracon: Optional[dict] = None):
        self.airports: dict[str, tuple[float, float, str]] = {}
        self.iata: dict[str, str] = {}                 # ICAO -> IATA (or FAA) code, where VATSpy gives one
        self._grid: Optional[dict] = None              # airports by 1-degree square (airport_traffic)
        self.fir_prefix: dict[str, str] = {}          # callsign prefix -> boundary id
        self.fir_name: dict[str, str] = {}
        self.boundaries: dict[str, dict] = {}
        if dat_text:
            self._parse_dat(dat_text)
        if geojson:
            for f in geojson.get("features", []):
                fid = (f.get("properties") or {}).get("id")
                if fid and f.get("geometry"):
                    self.boundaries.setdefault(fid, f["geometry"])
        self.tracon_prefix: dict[str, list[tuple[str, str]]] = {}   # prefix -> [(suffix, boundary id)]
        self.towers: dict[str, tuple[str, str]] = {}   # prefix -> (airport, boundary id) of the tower areas in there
        for f in (tracon or {}).get("features", []):
            p = f.get("properties") or {}
            tid, geom = p.get("id"), f.get("geometry")
            if not tid or not geom:
                continue
            suffix = str(p.get("suffix") or "").upper()
            bid = f"T:{tid}" + (f":{suffix}" if suffix else "")
            self.boundaries.setdefault(bid, geom)
            self.fir_name.setdefault(bid, p.get("name") or tid)
            prefixes = p.get("prefix") or [tid]
            for pre in ([prefixes] if isinstance(prefixes, str) else prefixes):
                self.tracon_prefix.setdefault(str(pre).upper(), []).append((suffix, bid))
                if suffix == "TWR":
                    self.towers.setdefault(str(pre).upper(), (str(tid).upper().split("_")[0], bid))

    def _parse_dat(self, text: str) -> None:
        section = None
        for raw in text.splitlines():
            line = raw.split(";", 1)[0].strip()
            if not line:
                continue
            if line.startswith("[") and line.endswith("]"):
                section = line[1:-1].lower()
                continue
            parts = line.split("|")
            if section == "airports" and len(parts) >= 4:
                lat, lon = _num(parts[2]), _num(parts[3])
                if lat is not None and lon is not None:
                    self.airports[parts[0].upper()] = (lat, lon, parts[1])
                    if len(parts) >= 5 and re.fullmatch(r"[A-Z0-9]{3}", parts[4].strip().upper()):
                        self.iata[parts[0].upper()] = parts[4].strip().upper()
            elif section == "firs" and len(parts) >= 4:
                icao, name, prefix, boundary = (p.strip().upper() if i != 1 else p.strip() for i, p in enumerate(parts[:4]))
                bid = boundary or icao
                self.fir_name[bid] = name
                for key in filter(None, (prefix, icao)):
                    self.fir_prefix.setdefault(key, bid)
            elif section == "uirs" and len(parts) >= 3:
                uir, name, firs = parts[0].strip().upper(), parts[1].strip(), parts[2].strip().upper()
                self.fir_prefix.setdefault(uir, "UIR:" + uir)
                self.fir_name["UIR:" + uir] = name
                self.boundaries.setdefault("UIR:" + uir, {"_firs": [x for x in firs.split(",") if x]})

    def fir_for(self, callsign: str) -> Optional[str]:
        """Boundary id for a CTR/FSS callsign like EGTT_CTR, EGTT_N_CTR, LON_S_CTR, EDGG_B_CTR."""
        parts = (callsign or "").upper().split("_")[:-1]
        for n in range(len(parts), 0, -1):
            bid = self.fir_prefix.get("_".join(parts[:n]))
            if bid:
                return bid
        return None

    def tracon_for(self, callsign: str) -> Optional[str]:
        """Approach-area boundary for callsigns like EGJJ_C_CTR, KNY_APP, EGLL_N_APP (longest prefix wins)."""
        parts = (callsign or "").upper().split("_")
        suffix, parts = parts[-1], parts[:-1]
        for n in range(len(parts), 0, -1):
            cands = self.tracon_prefix.get("_".join(parts[:n]))
            if cands:
                exact = [b for s, b in cands if s == suffix]
                plain = [b for s, b in cands if not s]
                return (exact or plain or [cands[0][1]])[0]
        return None

    def tower_for(self, callsign: str) -> Optional[tuple[str, str]]:
        """(airport, boundary id) of a tower's published area: EPLB_TWR, EFOU_R_TWR, AS_TWR (Alice Springs, YBAS)."""
        parts = (callsign or "").upper().split("_")[:-1]
        for n in range(len(parts), 0, -1):
            hit = self.towers.get("_".join(parts[:n]))
            if hit:
                return hit
        return None

    def geometry(self, bid: str) -> Optional[dict]:
        g = self.boundaries.get(bid)
        if g and "_firs" in g:                         # a UIR is the union of its FIRs
            polys = []
            for fir in g["_firs"]:
                sub = self.boundaries.get(self.fir_prefix.get(fir, fir))
                if sub and sub.get("type") == "MultiPolygon":
                    polys.extend(sub["coordinates"])
                elif sub and sub.get("type") == "Polygon":
                    polys.append(sub["coordinates"])
            return {"type": "MultiPolygon", "coordinates": polys} if polys else None
        return g


# ---------------------------------------------------------------------- normalisers
def normalise_vatsim(d: dict, spy: VatSpy) -> dict:
    pilots = []
    for p in d.get("pilots") or []:
        lat, lon = _num(p.get("latitude")), _num(p.get("longitude"))
        if lat is None or lon is None:
            continue
        fp = p.get("flight_plan") or {}
        pilots.append({"callsign": p.get("callsign"), "lat": lat, "lon": lon, "alt": _num(p.get("altitude")) or 0,
                       "hdg": _num(p.get("heading")) or 0, "gs": _num(p.get("groundspeed")) or 0,
                       "type": (fp.get("aircraft_short") or fp.get("aircraft") or "").split("/")[0],
                       "dep": fp.get("departure"), "arr": fp.get("arrival"), "name": p.get("name"), "cid": p.get("cid"),
                       "ac": fp.get("aircraft_faa") or fp.get("aircraft_short") or "", "route": fp.get("route") or ""})
    prefiles = []
    for p in d.get("prefiles") or []:
        fp = p.get("flight_plan") or {}
        if fp.get("departure"):
            prefiles.append({"callsign": p.get("callsign"), "dep": fp.get("departure"), "arr": fp.get("arrival"),
                             "ac": fp.get("aircraft_faa") or fp.get("aircraft_short") or "", "name": p.get("name"), "cid": p.get("cid")})
    atc = []
    for c in list(d.get("controllers") or []) + [dict(a, facility=-1) for a in (d.get("atis") or [])]:
        cs = c.get("callsign") or ""
        kind = "ATIS" if c.get("facility") == -1 else VATSIM_FACILITY.get(c.get("facility")) or kind_from_callsign(cs)
        if not kind:
            continue
        a = _place(cs, kind, c.get("frequency"), c.get("name"), spy)
        a["since"], a["info"] = c.get("logon_time"), _lines(c.get("text_atis"))
        a["rating"] = VATSIM_RATING.get(c.get("rating"))
        if c.get("atis_code"):
            a["code"] = str(c["atis_code"]).strip()[:1]
        atc.append(a)
    return {"pilots": pilots, "atc": atc, "prefiles": prefiles}


def _utc(v: Any) -> Optional[float]:
    """A bookings time ("2026-12-11 17:45:00", UTC, or ISO 8601) as a Unix time."""
    import datetime as dt
    try:
        t = dt.datetime.fromisoformat(str(v).strip().replace(" ", "T").replace("Z", "+00:00"))
    except ValueError:
        return None
    return (t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)).timestamp()


def _iso(ts: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts))


def normalise_bookings(data: Any, spy: VatSpy, online: set, now: float, ahead_s: float = BOOKED_AHEAD_S) -> list:
    """Booked positions that are due on within ahead_s (or should be on now) and aren't online yet."""
    out, seen = [], set()
    for b in data if isinstance(data, list) else []:
        if not isinstance(b, dict):
            continue
        cs = str(b.get("callsign") or "").upper().strip()
        start, end = _utc(b.get("start")), _utc(b.get("end"))
        kind = kind_from_callsign(cs)
        if not kind or start is None or end is None or cs in online or cs in seen:
            continue
        if end <= now or start - now > ahead_s:
            continue
        seen.add(cs)
        a = _place(cs, kind, None, None, spy)
        a.update({"booked": True, "start": _iso(start), "end": _iso(end), "type": b.get("type") or "booking"})
        out.append(a)
    out.sort(key=lambda a: (a["start"], a["callsign"]))
    return out


def normalise_ivao(d: dict, spy: VatSpy) -> dict:
    clients = d.get("clients") or {}
    pilots = []
    for p in clients.get("pilots") or []:
        tr = p.get("lastTrack") or {}
        lat, lon = _num(tr.get("latitude")), _num(tr.get("longitude"))
        if lat is None or lon is None:
            continue
        fp = p.get("flightPlan") or {}
        ac = fp.get("aircraft") or {}
        pilots.append({"callsign": p.get("callsign"), "lat": lat, "lon": lon, "alt": _num(tr.get("altitude")) or 0,
                       "hdg": _num(tr.get("heading")) or 0, "gs": _num(tr.get("groundSpeed")) or 0,
                       "type": ac.get("icaoCode") if isinstance(ac, dict) else fp.get("aircraftId"),
                       "dep": fp.get("departureId"), "arr": fp.get("arrivalId"), "cid": p.get("userId"),
                       "ac": _ivao_type(ac, fp), "route": fp.get("route") or ""})
    atc = []
    for c in (clients.get("atcs") or []) + (clients.get("atis") or []):
        cs = c.get("callsign") or ""
        sess = c.get("atcSession") or {}
        kind = kind_from_callsign(cs) or (sess.get("position") or "").upper() or None
        if kind not in ("DEL", "GND", "TWR", "APP", "CTR", "FSS", "ATIS"):
            continue
        a = _place(cs, kind, sess.get("frequency"), None, spy)
        atis = c.get("atis") or {}
        a["since"] = c.get("createdAt")
        a["info"] = _lines(atis.get("lines") if isinstance(atis, dict) else atis)
        if isinstance(atis, dict) and str(atis.get("revision") or "").isalpha():
            a["code"] = str(atis["revision"]).strip()[:1].upper()
        if c.get("userId"):
            a["controller"] = f"IVAO {c['userId']}"
        tr = c.get("lastTrack") or {}
        if a["lat"] is None and _num(tr.get("latitude")) is not None:
            a["lat"], a["lon"] = _num(tr.get("latitude")), _num(tr.get("longitude"))
        atc.append(a)
    return {"pilots": pilots, "atc": atc}


def _ivao_type(ac, fp) -> str:
    """IVAO aircraft as VATSIM writes it: H/B772 for heavies, A20N otherwise."""
    if not isinstance(ac, dict):
        return str(fp.get("aircraftId") or "")
    icao = str(ac.get("icaoCode") or "")
    return f"{ac['wakeTurbulence']}/{icao}" if icao and ac.get("wakeTurbulence") in ("H", "J") else icao


# ------------------------------------------------------------------ airport traffic lists
GROUND_KT = 50          # slower than this, close to an airport: on the ground there
NEAR_NM = 6             # how close counts as "at" the airport
KINDS = ("dep", "local", "prefile", "arr", "landed")


def _nm(lat1, lon1, lat2, lon2) -> float:
    import math
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    return 2 * 3440.065 * math.asin(math.sqrt(min(1.0, a)))


def _nearest_airport(spy: "VatSpy", lat: float, lon: float, max_nm: float) -> Optional[str]:
    grid = spy._grid
    if grid is None:                                   # airports by 1-degree square, built once
        grid = {}
        for icao, (a_lat, a_lon, _) in spy.airports.items():
            grid.setdefault((int(a_lat // 1), int(a_lon // 1)), []).append(icao)
        spy._grid = grid
    best, best_d = None, max_nm
    gy, gx = int(lat // 1), int(lon // 1)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            for icao in grid.get((gy + dy, gx + dx), ()):
                a = spy.airports[icao]
                d = _nm(lat, lon, a[0], a[1])
                if d < best_d:
                    best, best_d = icao, d
    return best


def airport_traffic(pilots: list, prefiles: list, spy: "VatSpy") -> dict:
    """Each airport's traffic: {icao: {lat, lon, dep, local, prefile, arr, landed}}.

    dep:     on the ground at their departure airport (or on the ground there without a flight plan)
    local:   departing and arriving at the same airport
    prefile: filed but not connected yet (VATSIM only)
    arr:     on the way in (airborne, or anywhere but on the ground at their departure airport)
    landed:  on the ground at their destination"""
    out: dict = {}

    def add(icao, kind, row):
        icao = (icao or "").upper()
        ap = spy.airports.get(icao)
        if not ap:
            return
        e = out.get(icao)
        if e is None:
            e = out[icao] = {"lat": ap[0], "lon": ap[1], **{k: [] for k in KINDS}}
        e[kind].append(row)

    def at(p, icao) -> Optional[float]:
        ap = spy.airports.get((icao or "").upper())
        return _nm(p["lat"], p["lon"], ap[0], ap[1]) if ap else None

    for p in pilots:
        row = {"cs": p.get("callsign"), "ac": p.get("ac") or p.get("type") or "", "name": p.get("name") or "",
               "cid": p.get("cid"), "dep": p.get("dep") or "", "arr": p.get("arr") or ""}
        dep, arr = (p.get("dep") or "").upper(), (p.get("arr") or "").upper()
        slow = (p.get("gs") or 0) < GROUND_KT
        if not dep and not arr:
            if slow:
                icao = _nearest_airport(spy, p["lat"], p["lon"], 3)
                if icao:
                    add(icao, "dep", row)
            continue
        if dep and dep == arr:
            add(dep, "local", row)
            continue
        d_dep, d_arr = at(p, dep), at(p, arr)
        if slow and d_arr is not None and d_arr < NEAR_NM:
            add(arr, "landed", row)
        elif slow and d_dep is not None and d_dep < NEAR_NM:
            add(dep, "dep", row)
        elif arr:
            add(arr, "arr", {**row, "nm": round(d_arr) if d_arr is not None else None})
    for p in prefiles or []:
        add(p.get("dep"), "prefile", {"cs": p.get("callsign"), "ac": p.get("ac") or "", "name": p.get("name") or "",
                                      "cid": p.get("cid"), "dep": p.get("dep") or "", "arr": p.get("arr") or ""})
    for e in out.values():
        e["arr"].sort(key=lambda r: r["nm"] if r.get("nm") is not None else 1e9)
    return out


def busy_airports(pilots: list, spy: "VatSpy", top: int = 25) -> list:
    """The airports with the most departing and arriving traffic right now."""
    dep: dict[str, int] = {}
    arr: dict[str, int] = {}
    for p in pilots:
        for k, d in (("dep", dep), ("arr", arr)):
            icao = (p.get(k) or "").upper()
            if icao:
                d[icao] = d.get(icao, 0) + 1
    out = []
    for icao in sorted(set(dep) | set(arr), key=lambda i: -(dep.get(i, 0) + arr.get(i, 0)))[:top]:
        ap = spy.airports.get(icao)
        if ap and dep.get(icao, 0) + arr.get(icao, 0) >= 3:
            out.append({"icao": icao, "lat": ap[0], "lon": ap[1], "dep": dep.get(icao, 0), "arr": arr.get(icao, 0)})
    return out


def _lines(v) -> list:
    """Controller info / ATIS text as a short list of lines."""
    if isinstance(v, str):
        v = v.splitlines()
    return [str(x).strip()[:200] for x in (v or []) if str(x).strip()][:12] if isinstance(v, list) else []


# The last word of an approach area's radio name ("Edinburgh Radar", "Heathrow Director") is what the position is
# called on the frequency, so Flare shows it as the facility type, as VATSIM's own maps do
RADIO_WORDS = {"radar", "director", "approach", "departure", "arrival", "control", "terminal", "final", "information"}


def _radio_word(name: Optional[str]) -> Optional[str]:
    w = (name or "").split()
    return w[-1] if len(w) > 1 and w[-1].lower() in RADIO_WORDS else None


# The levels an area covers, where its name says ("London TMA (Up to FL195)", "Adria Radar (Upper FL335+)")
_CEILING = re.compile(r"(?:\bup to|\bbelow|\bsfc\s*-|\(\s*-)\s*FL\s?(\d{2,3})\b", re.I)
_FLOOR = re.compile(r"(?:\b(?:above|from)\s*FL\s?(\d{2,3})\b|\bFL\s?(\d{2,3})\s*\+)", re.I)


def levels_from_name(name: Optional[str]) -> tuple[Optional[int], Optional[int]]:
    """(floor ft, ceiling ft) from an area's name; None where it doesn't say. "(FL305-)" is read as neither."""
    n = str(name or "")
    c, f = _CEILING.search(n), _FLOOR.search(n)
    floor = int(f.group(1) or f.group(2)) * 100 if f else None
    ceil = int(c.group(1)) * 100 if c else None
    return floor, ceil


def _place(cs: str, kind: str, freq, controller, spy: VatSpy) -> dict:
    """controller: the person's name where the network gives it; name: the facility (FIR, area or airport);
    facility: the position's radio name ("Radar", "Director") when its approach area gives one."""
    a: dict = {"callsign": cs, "kind": kind, "freq": str(freq) if freq else None, "name": None, "facility": None,
         "controller": controller or None, "lat": None, "lon": None, "fir": None, "since": None, "info": []}
    if kind in ("CTR", "FSS"):
        a["fir"] = spy.fir_for(cs)
        if not a["fir"] and kind == "CTR":            # small control areas (e.g. Jersey) live in the TRACON data
            a["fir"] = spy.tracon_for(cs)
            if a["fir"]:
                a["facility"] = _radio_word(spy.fir_name.get(a["fir"]))
        if a["fir"]:
            a["name"] = a["name"] or spy.fir_name.get(a["fir"])
    else:
        if kind == "APP":
            a["fir"] = spy.tracon_for(cs)
            if a["fir"]:                              # the area's radio name ("Edinburgh Radar"), not the airport's
                a["name"] = spy.fir_name.get(a["fir"])
                a["facility"] = _radio_word(a["name"] or "")
        icao = cs.upper().split("_")[0]
        ap = spy.airports.get(icao) or (spy.airports.get("K" + icao) if len(icao) == 3 else None)
        if ap:
            a["lat"], a["lon"], a["name"] = ap[0], ap[1], a["name"] or ap[2]
        if a["fir"]:
            a["name"] = a["name"] or spy.fir_name.get(a["fir"])
    if a["fir"]:
        floor, ceil = levels_from_name(spy.fir_name.get(a["fir"]))
        if floor is not None:
            a["floor_ft"] = floor
        if ceil is not None:
            a["ceil_ft"] = ceil
    return a


NORMALISE: dict[str, Callable[[Any, VatSpy], dict]] = {
    "vatsim": normalise_vatsim, "ivao": normalise_ivao}


# --------------------------------------------------------------------------- events
EVENTS_URL = "https://my.vatsim.net/api/v2/events/latest"
EVENTS_TTL_S = 600


def _plain(md: Any, n: int) -> str:
    """Markdown/HTML from the events feed as short plain text."""
    t = re.sub(r"<[^>]+>", " ", str(md or ""))
    t = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", t)                 # images
    t = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", t)             # links -> their text
    t = re.sub(r"[*_`#>]+", "", t)
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r"\s*\n\s*", "\n", t).strip()
    return t if len(t) <= n else t[: n - 1].rstrip() + "…"


def normalise_events(data: dict) -> list:
    out = []
    for e in (data or {}).get("data") or []:
        if not isinstance(e, dict) or not e.get("name") or not e.get("start_time"):
            continue
        org = (e.get("organisers") or [{}])[0] or {}
        out.append({
            "id": e.get("id"),
            "name": str(e["name"]).strip(),
            "type": e.get("type") or "Event",
            "link": e.get("link") or "",
            "banner": e.get("banner") or "",
            "start": e["start_time"],
            "end": e.get("end_time") or e["start_time"],
            "summary": _plain(e.get("short_description") or e.get("description"), 280),
            "description": _plain(e.get("description"), 1500),
            "airports": [str(a.get("icao")).upper() for a in e.get("airports") or [] if isinstance(a, dict) and a.get("icao")],
            "routes": [{"dep": str(r.get("departure") or "").upper(), "arr": str(r.get("arrival") or "").upper(),
                        "route": str(r.get("route") or "").strip()}
                       for r in e.get("routes") or [] if isinstance(r, dict) and (r.get("departure") or r.get("arrival"))],
            "organiser": org.get("subdivision") or org.get("division") or org.get("region") or "",
            "vatsim": bool(org.get("organised_by_vatsim")),
        })
    out.sort(key=lambda x: x["start"])
    return out


# --------------------------------------------------------------------------- service
class Networks:
    def __init__(self, home: Path, fetch: Callable[[str], bytes] = _get, runways: Callable = lambda: None,
                 control_zones: Any = None, airspace: Any = None):
        self.dir = Path(home) / "networks"
        from .controlzones import ControlZones, OwnZones
        self.airspace = airspace or OwnZones()                 # Flare's own control zones
        self.control_zones = control_zones or ControlZones()   # and for the rest, the navdata's on this PC
        self.runways = runways                            # the runway database, for drawing tower areas
        (self.dir / "vatglasses-towers.json").unlink(missing_ok=True)   # 1.16.11's data, not used any more
        self._zones: dict[str, Optional[list]] = {}
        self._ends_by_apt: tuple = (None, {})
        self.fetch = fetch
        self._cache: dict[str, tuple[float, dict]] = {}
        self._spy: Optional[VatSpy] = None
        self._lock = threading.Lock()
        from .trails import TrailStore
        self.trails = TrailStore()
        self._seeded: dict[str, float] = {}
        self._routes: dict = {}                           # network -> {callsign: filed route}
        self._raw: dict = {}                              # the last VATSIM feed's pilots and prefiles, as sent
        self._bookings: tuple[float, Any] = (0.0, [])     # (read at, VATSIM's bookings feed)

    def _cached_file(self, name: str, url: str) -> Optional[bytes]:
        self.dir.mkdir(parents=True, exist_ok=True)
        p = self.dir / name
        if p.is_file() and time.time() - p.stat().st_mtime < VATSPY_TTL_S:
            return p.read_bytes()
        try:
            data = self.fetch(url)
            p.write_bytes(data)
            return data
        except Exception as e:
            log.warning("Couldn't download %s: %s", url, e)
            return p.read_bytes() if p.is_file() else None

    def vatspy(self) -> VatSpy:
        with self._lock:
            if self._spy is None or (not self._spy.airports and not self._spy.boundaries):
                dat = self._cached_file("VATSpy.dat", VATSPY_DAT)
                geo = self._cached_file("Boundaries.geojson", VATSPY_GEOJSON)
                tra = self._cached_file("TRACONBoundaries.geojson", TRACON_GEOJSON)
                try:
                    tracon = json.loads(tra) if tra else None
                except ValueError:
                    tracon = None
                self._spy = VatSpy(dat.decode("utf-8", "replace") if dat else "",
                                   json.loads(geo) if geo else None, tracon)
            return self._spy

    def online(self, network: str) -> dict:
        if network not in FEEDS:
            raise ValueError("unknown network")
        now = time.time()
        hit = self._cache.get(network)
        if hit and now - hit[0] < FEED_TTL_S:
            return hit[1]
        spy = self.vatspy()
        try:
            data = json.loads(self.fetch(FEEDS[network]))
            out = NORMALISE[network](data, spy)
            # filed routes are kept here, not sent with the traffic: the map asks for one pilot's (route())
            self._routes[network] = {p.get("callsign"): str(p.pop("route", "") or "") for p in out["pilots"]}
            if network == "vatsim":                       # kept whole for finding you (find_me in vatsim.py)
                self._raw = {"pilots": data.get("pilots") or [], "prefiles": data.get("prefiles") or []}
            out["error"] = None
            self.trails.feed(network, out["pilots"])
        except Exception as e:
            log.warning("%s feed failed: %s", network, e)
            out = {"pilots": [], "atc": [], "error": f"Couldn't load {network.upper()} data"}
            if hit:                                       # keep the last good data on a hiccup
                out = {**hit[1], "error": out["error"]}
        out["booked"] = self.booked(spy, out["atc"], now) if network == "vatsim" else []
        # outlines of online sectors only (keeps the response small); booked ones are drawn greyed out
        out["sectors"], out["booked_sectors"] = {}, {}
        for a in out["atc"]:
            if a.get("fir") and a["fir"] not in out["sectors"]:
                g = spy.geometry(a["fir"])
                if g:
                    out["sectors"][a["fir"]] = g
        for a in out["booked"]:
            fid = a.get("fir")
            if fid and fid not in out["sectors"] and fid not in out["booked_sectors"]:
                g = spy.geometry(fid)
                if g:
                    out["booked_sectors"][fid] = g
        out["zones"] = self.tower_zones(out["atc"], spy)
        out["busy"] = busy_airports(out.get("pilots") or [], spy)
        out["airports"] = airport_traffic(out.get("pilots") or [], out.get("prefiles") or [], spy)
        out["fetched"] = now
        self._cache[network] = (now, out)
        return out

    def booked(self, spy: VatSpy, atc: list, now: float) -> list:
        """VATSIM's booked positions that are due on soon and not online yet (the feed is read every 5 minutes)."""
        if now - self._bookings[0] >= BOOKINGS_TTL_S:
            try:
                self._bookings = (now, json.loads(self.fetch(BOOKINGS_URL)))
            except Exception as e:
                log.warning("VATSIM bookings failed: %s", e)
                self._bookings = (now, self._bookings[1])        # keep the last good list
        online = {str(a.get("callsign") or "").upper() for a in atc}
        return normalise_bookings(self._bookings[1], spy, online, now)

    def _seed(self, network: str) -> None:
        """Recent trails of everyone online, recorded around the clock by the Flare live service."""
        from .presence import server_url
        base = server_url()
        if not base:
            return
        try:
            d = json.loads(self.fetch(f"{base}/v1/trails?net={network}&n=24"))
        except Exception as e:
            log.debug("Couldn't load %s trails from the Flare service: %s", network, e)
            return
        for cs, pts in (d.get("trails") or {}).items():
            self.trails.seed(f"{network}:{cs}", pts)

    def tower_zones(self, atc: list, spy: VatSpy) -> dict:
        """The online towers' areas: {key: {polys, name, real, airports, by}}. The airport's control zone from Flare's own
        data, else from the navdata on this PC, else the outline VATSIM's maps have, else one drawn from its runways.
        by: whose data it is, where it has to be credited.
        airports: the callsign prefixes it belongs to, as towers inside one control zone share it.
        A few towers work their approach area too (Faro's), and have it added while no approach controller is on."""
        from .controlzones import clockwise
        out: dict = {}
        approach = {(a.get("callsign") or "").upper().split("_")[0] for a in atc if a.get("kind") == "APP"}
        done: set = set()
        for a in atc:
            cs = (a.get("callsign") or "").upper()
            pre = cs.split("_")[0]
            if a.get("kind") != "TWR" or not pre or pre in done:
                continue
            area = spy.tower_for(cs)
            icao = area[0] if area else pre if pre in spy.airports or len(pre) != 3 else "K" + pre
            pos, real = spy.airports.get(icao), None
            for zones in (self.airspace, self.control_zones):
                try:
                    real = real or zones.get(icao, pos)
                except Exception:
                    log.exception("Couldn't find %s's control zone", icao)
            key, zone = pre, None
            if real:
                key = json.dumps(real.polys[0][:3])          # the same zone for every tower in it
                zone = {"polys": real.polys, "name": real.name, "real": True, "by": real.by}
                more = self.airspace.wider(icao) if pre not in approach else None
                if more:
                    zone.update(polys=[clockwise(p) for p in real.polys + more.polys], name=f"{real.name} + {more.name}", by=more.by)
            elif area:
                g = spy.geometry(area[1]) or {}
                polys = [g["coordinates"]] if g.get("type") == "Polygon" else g.get("coordinates") or []
                zone = {"polys": [[[p[1], p[0]] for p in rings[0]] for rings in polys if rings],
                        "name": spy.fir_name.get(area[1]) or "", "real": True}
            if not zone or not zone["polys"]:
                drawn = self.tower_zone(icao)
                key, zone = pre, {"polys": [drawn], "name": "", "real": False} if drawn else None
            if zone:
                done.add(pre)
                out.setdefault(key, {**zone, "airports": []})["airports"].append(pre)
        return {z["airports"][0]: z for z in out.values()}

    def tower_zone(self, icao: str) -> Optional[list]:
        """A tower area drawn from the airport's runways, for airports with no real one to show."""
        from .towerzone import tower_zone
        db = self.runways()
        if db is None:
            return None
        if self._ends_by_apt[0] is not db:                # index the runway ends by airport once per database
            idx: dict[str, list] = {}
            for e in getattr(db, "ends", []) or []:
                idx.setdefault(e.airport, []).append(e)
            self._ends_by_apt = (db, idx)
            self._zones = {}
        if icao not in self._zones:
            ends = self._ends_by_apt[1].get(icao) or (self._ends_by_apt[1].get("K" + icao) if len(icao) == 3 else None)
            self._zones[icao] = tower_zone(ends) if ends else None
        return self._zones[icao]

    def vatsim_feed(self) -> dict:
        """The VATSIM feed's own pilots and prefiles (refreshed like online())."""
        out = self.online("vatsim")
        return {**self._raw, "error": out.get("error")}

    def route_atc(self, network: str, points: list, origin: str, dest: str, pos=None, on_ground: bool = False,
                  cruise_ft: Optional[float] = None, alt_ft: Optional[float] = None) -> dict:
        """Online (and booked) ATC along a planned route, in order, marked for where you are now (see routeatc.py)."""
        from .routeatc import plan_atc, where_now
        online = self.online(network)
        key = (network, online.get("fetched"), json.dumps(points), origin, dest, cruise_ft)
        hit = getattr(self, "_route_atc", None)
        if not hit or hit[0] != key:
            hit = (key, plan_atc(online, points, origin, dest, cruise_ft))
            self._route_atc = hit
        return {**where_now(hit[1], pos, on_ground, alt_ft), "network": network, "error": online.get("error")}

    def with_trails(self, network: str) -> dict:
        """online(), with each pilot's recent trail attached."""
        now = time.time()
        if now - self._seeded.get(network, 0) > 300:
            self._seeded[network] = now
            threading.Thread(target=self._seed, args=(network,), daemon=True).start()
        d = self.online(network)
        return {**d, "pilots": self.trails.attach(network, d.get("pilots") or [])}

    def events(self) -> dict:
        """Current and upcoming VATSIM events (cached for 10 minutes)."""
        now = time.time()
        hit = self._cache.get("events")
        if hit and now - hit[0] < EVENTS_TTL_S:
            return hit[1]
        try:
            out: dict = {"events": normalise_events(json.loads(self.fetch(EVENTS_URL))), "error": None}
        except Exception as e:
            log.warning("VATSIM events failed: %s", e)
            out = {**(hit[1] if hit else {"events": []}), "error": "Couldn't load VATSIM events"}
        self._cache["events"] = (now, out)
        return out

    def filed(self, network: str, callsign: str) -> Optional[dict]:
        """A pilot's filed plan as the last feed had it: {dep, arr, route}, or None when they aren't online."""
        d = self._cache.get(network)
        p = next((x for x in (d[1].get("pilots") or []) if x.get("callsign") == callsign), None) if d else None
        if p is None:
            return None
        return {"dep": p.get("dep") or "", "arr": p.get("arr") or "", "route": self._routes.get(network, {}).get(callsign, "")}

    def trail(self, network: str, callsign: str) -> Optional[list]:
        """The whole flight so far: from the Flare live service if it has more than we've seen."""
        local = self.trails.full(f"{network}:{callsign}") or []
        from .presence import server_url
        base = server_url()
        if base:
            try:
                remote = json.loads(self.fetch(f"{base}/v1/track?net={network}&cs={urllib.parse.quote(callsign)}")).get("track") or []
                if len(remote) > len(local):
                    return remote + local[-1:]
            except Exception as e:
                log.debug("Couldn't load the %s track from the Flare service: %s", callsign, e)
        return local or None
