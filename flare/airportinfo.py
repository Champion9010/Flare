"""Everything the map's airport panel shows when you click an airport.

  header      ICAO and IATA codes, name, METAR (QNH, temperature, wind, flight category)
  statistics  local time zone and country, your own flights there and your rank at the airport,
              the Flare pilots who flew there most this month, and Flare flights there this week and today
  atc         who's controlling it on VATSIM and IVAO: centre and approach sectors that cover it, its
              tower, ground and delivery, and its ATIS
  traffic     arrivals and departures on Flare, VATSIM and IVAO
"""
from __future__ import annotations

import logging
import re
from typing import Any, Optional

from .countries import country
from .networks import NEAR_NM, VatSpy, airport_traffic
from .routeatc import Sector
from .timezones import zone_for

log = logging.getLogger(__name__)

ICAO = re.compile(r"^[A-Z0-9]{3,4}$")

# your rank at an airport, by the flights you've logged there (to or from it)
RANKS = [(1, "Visitor"), (5, "Familiar"), (25, "Regular"), (75, "Local"), (200, "Home base")]

ATC_GROUPS = [("enroute", ("CTR", "FSS")), ("approach", ("APP",)), ("tower", ("TWR", "GND", "DEL")), ("atis", ("ATIS",))]
TOWER_ORDER = {"TWR": 0, "GND": 1, "DEL": 2}
NETWORKS = ("vatsim", "ivao")


def rank(flights: int) -> dict:
    """{name, at, next: {name, at} | None, progress 0..1} for this many flights at an airport."""
    cur: Optional[dict] = None
    nxt: Optional[dict] = None
    for at, name in RANKS:
        if flights >= at:
            cur = {"name": name, "at": at}
        elif nxt is None:
            nxt = {"name": name, "at": at}
    lo: int = cur["at"] if cur else 0
    progress = 1.0 if nxt is None else (flights - lo) / (nxt["at"] - lo)
    return {"name": cur["name"] if cur else None, "at": lo, "next": nxt, "progress": round(max(0.0, min(1.0, progress)), 3)}


def your_flights(logbook, icao: str) -> dict:
    """How often you've flown to or from the airport, and when you were last there."""
    r = logbook.query_one("""SELECT COUNT(*) AS n, SUM(origin = ?) AS dep, SUM(destination = ?) AS arr, MAX(created_at) AS last
        FROM flights WHERE origin = ? OR destination = ?""", (icao, icao, icao, icao))
    n = int(r["n"] or 0) if r else 0
    return {"flights": n, "departures": int(r["dep"] or 0) if r else 0, "arrivals": int(r["arr"] or 0) if r else 0,
            "last": r["last"] if r and n else None, "rank": rank(n)}


def _prefix(callsign: str) -> str:
    return (callsign or "").upper().split("_")[0]


def atc_at(online: dict, icao: str, codes: set, lat: Optional[float], lon: Optional[float]) -> dict:
    """The controllers working the airport, by group: {enroute, approach, tower, atis} -> [controller]."""
    out: dict[str, list] = {g: [] for g, _ in ATC_GROUPS}
    sectors = online.get("sectors") or {}
    shapes: dict[str, Sector] = {}
    for a in online.get("atc") or []:
        kind = a.get("kind")
        group = next((g for g, kinds in ATC_GROUPS if kind in kinds), None)
        if group is None:
            continue
        mine = _prefix(a.get("callsign")) in codes
        if not mine and kind in ("CTR", "FSS", "APP") and a.get("fir") and lat is not None and lon is not None:
            sh = shapes.get(a["fir"]) or shapes.setdefault(a["fir"], Sector(sectors.get(a["fir"])))
            mine = sh.contains([lat, lon])
        if not mine:
            continue
        out[group].append({k: a.get(k) for k in ("callsign", "kind", "freq", "name", "facility", "controller", "rating",
                                                  "since", "info", "code")})
    out["tower"].sort(key=lambda a: (TOWER_ORDER.get(a["kind"], 9), a["callsign"]))
    for g in ("enroute", "approach", "atis"):
        out[g].sort(key=lambda a: a["callsign"])
    return out


def _row(net: str, r: dict, kind: str, other: str) -> dict:
    return {"net": net, "cs": r.get("cs") or "", "name": r.get("name") or "", "cid": r.get("cid"), "ac": r.get("ac") or "",
            "other": r.get(other) or "", "status": kind, "nm": r.get("nm")}


def traffic_at(feeds: dict, spy: VatSpy, icao: str) -> dict:
    """{arrivals, departures}: everyone flying in or out, on every network. A Flare pilot who's also on VATSIM or
    IVAO (same callsign) is listed once, under the network, marked as a Flare pilot."""
    arrivals: list = []
    departures: list = []
    for net, d in feeds.items():
        if not d or d.get("error") and not d.get("pilots"):
            continue
        e = (d.get("airports") or {}).get(icao)
        if e is None and net == "flare":
            e = airport_traffic(d.get("pilots") or [], [], spy).get(icao)
        if not e:
            continue
        arrivals += [_row(net, r, k, "dep") for k in ("arr", "landed") for r in e.get(k) or []]
        departures += [_row(net, r, k, "arr") for k in ("dep", "local", "prefile") for r in e.get(k) or []]
    for rows in (arrivals, departures):
        others = {r["cs"].upper(): r for r in rows if r["net"] != "flare" and r["cs"]}
        for r in [r for r in rows if r["net"] == "flare"]:
            twin = others.get(r["cs"].upper())
            if twin:
                twin["flare"] = True
                rows.remove(r)
    order = {"landed": 0, "arr": 1, "dep": 0, "local": 1, "prefile": 2}
    arrivals.sort(key=lambda r: (order[r["status"]], r["nm"] if r["nm"] is not None else 1e9, r["cs"]))
    departures.sort(key=lambda r: (order[r["status"]], r["cs"]))
    return {"arrivals": arrivals, "departures": departures}


def brief(engine: Any, icao: str) -> dict:
    """Just the header of the panel (codes, name, position and METAR), for another pilot's flight plan on the map."""
    from .efb import Metars, airport_position
    icao = (icao or "").upper()
    if not ICAO.match(icao):
        return {"error": "unknown airport"}
    spy: Optional[VatSpy] = None
    if engine.networks is not None:
        try:
            spy = engine.networks.vatspy()
        except Exception as e:
            log.debug("VATSpy unavailable: %s", e)
    pos = airport_position(engine.detector.runways, icao, spy)
    name = spy.airports[icao][2] if spy is not None and icao in spy.airports else ""
    if engine.metars is None:
        engine.metars = Metars()
    metar = (engine.metars.get([icao]).get("metars") or {}).get(icao)
    if not name and metar and metar.get("station"):
        name = metar["station"].split(",")[0].strip()
    return {"icao": icao, "iata": spy.iata.get(icao, "") if spy is not None else "", "name": name,
            "lat": pos[0] if pos else None, "lon": pos[1] if pos else None, "metar": metar}


def details(engine: Any, icao: str) -> dict:
    """The whole panel for one airport. Each part is left empty (with an error) when its source is unavailable."""
    from .efb import Metars, airport_position
    icao = (icao or "").upper()
    if not ICAO.match(icao):
        return {"error": "unknown airport"}
    spy: Optional[VatSpy] = None
    if engine.networks is not None:
        try:
            spy = engine.networks.vatspy()
        except Exception as e:                                # offline on first start: no VATSpy data yet
            log.debug("VATSpy unavailable: %s", e)
    pos = airport_position(engine.detector.runways, icao, spy)
    lat, lon = (pos[0], pos[1]) if pos else (None, None)
    name = spy.airports[icao][2] if spy is not None and icao in spy.airports else ""
    iata = spy.iata.get(icao, "") if spy is not None else ""

    if engine.metars is None:
        engine.metars = Metars()
    wx = engine.metars.get([icao])
    metar = (wx.get("metars") or {}).get(icao)
    if not name and metar and metar.get("station"):         # "Orlando Intl, FL, US" -> "Orlando Intl"
        name = metar["station"].split(",")[0].strip()

    out: dict = {"icao": icao, "iata": iata, "name": name, "lat": lat, "lon": lon, "country": country(icao),
                 "tz": zone_for(icao, lat, lon), "metar": metar, "metar_error": wx.get("error"),
                 "you": your_flights(engine.logbook, icao), "flare": None, "atc": {}, "traffic": {"arrivals": [], "departures": []},
                 "errors": {}}

    if engine.leaderboard is not None:
        out["flare"] = engine.leaderboard.airport(icao)
    else:
        out["flare"] = {"error": "The leaderboard isn't available in this build"}

    feeds: dict = {}
    if engine.presence is not None:
        try:
            feeds["flare"] = engine.presence.online()
        except Exception as e:
            log.debug("Flare traffic unavailable: %s", e)
    if engine.networks is not None:
        for net in NETWORKS:
            try:
                d = engine.networks.online(net)
            except Exception as e:
                log.debug("%s unavailable: %s", net, e)
                continue
            feeds[net] = d
            if d.get("error"):
                out["errors"][net] = d["error"]
            codes = {icao} | ({iata} if iata else set()) | ({icao[1:]} if len(icao) == 4 and icao[0] == "K" else set())
            out["atc"][net] = atc_at(d, icao, codes, lat, lon)
    if spy is not None:
        out["traffic"] = traffic_at(feeds, spy, icao)
    out["near_nm"] = NEAR_NM
    return out
