"""Import flights from a CSV file: another logbook's export, a spreadsheet, or Flare's own flights.csv.

Columns are recognised by their headings ("Departure", "From", "Dep ICAO" are all the origin), units by what the
heading says ("Fuel (kg)", "Distance km") or, for durations, by what the values look like ("1:35", "95", "1.6").
Each row becomes a flight report marked as imported: no track and no grade, but its route, aircraft,
registration, times, distance, fuel and landing rate. Rows already in the logbook (same day and route) are skipped.
"""
from __future__ import annotations

import csv
import io
import re
from datetime import datetime, timezone
from typing import Callable, Optional

from .geo import haversine_ft
from .storage import clean_tags

MAX_ROWS = 20000
MAX_BYTES = 20_000_000

# heading (lower case, letters and digits only) -> field
ALIASES: dict[str, tuple[str, ...]] = {
    "date": ("date", "flightdate", "day", "departuredate", "createdat", "created", "start", "startdate", "datetime",
             "starttime", "flightstart", "begin"),
    "origin": ("origin", "from", "dep", "depicao", "departure", "departureairport", "departureicao", "originicao",
               "fromicao", "orig", "adep", "departureairporticao", "fromairport", "originairport", "depairport"),
    "destination": ("destination", "to", "arr", "arricao", "arrival", "arrivalairport", "arrivalicao", "dest",
                    "destinationicao", "toicao", "ades", "arrivalairporticao", "toairport", "destairport",
                    "destinationairport", "arrairport"),
    "aircraft": ("aircraft", "aircrafttype", "type", "actype", "icaotype", "aircrafticao", "model", "aircraftmodel",
                 "equipment", "typecode", "aircraftname", "plane", "airframe"),
    "registration": ("registration", "reg", "tail", "tailnumber", "aircraftregistration", "aircraftreg", "tailno"),
    "flight_no": ("flightno", "flightnumber", "flight", "callsign", "flightid", "flightcode"),
    "block": ("blocktime", "block", "blockmin", "duration", "flighttime", "totaltime", "totalduration", "blockhours",
              "totalflighttime", "blockduration", "time", "elapsed"),
    "air": ("airtime", "airbornetime", "timeairborne", "airduration", "airmin", "airhours"),
    "distance": ("distance", "distanceflown", "flowndistance", "dist", "routedistance", "distancenm", "flownnm"),
    "fuel": ("fuel", "fuelused", "fuelburn", "fuelburned", "blockfuel", "fuelconsumed", "burn", "fuellb", "fuelusage"),
    "landing_rate": ("landingrate", "landingvs", "vs", "touchdownrate", "touchdownvs", "landingfpm", "fpm",
                     "verticalspeed", "touchdownfpm", "landingvsfpm", "vsfpm"),
    "off_blocks": ("offblocks", "out", "outtime", "blockoff", "departuretime", "deptime", "offblocktime",
                   "blockofftime", "offblock", "blockouttime"),
    "on_blocks": ("onblocks", "in", "intime", "blockon", "arrivaltime", "arrtime", "onblocktime", "blockontime",
                  "onblock", "blockintime"),
    "notes": ("notes", "remarks", "comment", "comments", "note", "remark"),
    "tags": ("tags", "tag", "labels", "label"),
}
_LOOKUP = {a: f for f, names in ALIASES.items() for a in names}
_UNIT_SUFFIX = ("hhmmss", "hhmm", "minutes", "minute", "mins", "min", "hours", "hour", "hrs", "hr", "h", "nm", "km",
                "mi", "kgs", "kg", "lbs", "lb", "fpm", "ftmin", "utc", "z", "local", "lt")
FIELDS = tuple(ALIASES)

# A file to start from: Flare's own column names, with two example flights.
TEMPLATE = (
    "Date,From,To,Flight number,Aircraft,Registration,Off blocks,On blocks,Block time,Air time,Distance nm,Fuel kg,"
    "Landing rate fpm,Notes,Tags\r\n"
    "2026-03-14,EGLL,LFPG,BAW304,A320,G-EUUA,08:05,09:20,1:15,0:58,201,2450,-142,Smooth day,\"short-haul, europe\"\r\n"
    "2026-03-15,LFPG,EGLL,BAW305,A320,G-EUUA,10:40,11:50,1:10,0:55,201,2380,-188,,short-haul\r\n"
)


def _norm(h: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (h or "").lower())


def match_columns(header: list[str]) -> dict[str, int]:
    """{field: column index} for the headings Flare recognises (the first column wins)."""
    out: dict[str, int] = {}
    for i, h in enumerate(header):
        n = _norm(h)
        cands = [n] + [n[: -len(s)] for s in _UNIT_SUFFIX if n.endswith(s) and len(n) > len(s)]
        for c in cands:
            f = _LOOKUP.get(c)
            if f and f not in out:
                out[f] = i
                break
    if "date" not in out and "off_blocks" not in out:
        for i, h in enumerate(header):                  # "Departure time (UTC)" and the like
            if "date" in _norm(h):
                out["date"] = i
                break
    return out


def _unit(heading: str, kind: str) -> Optional[str]:
    words = set(re.findall(r"[a-z]+", (heading or "").lower()))
    n = _norm(heading)
    if kind == "distance":
        return "km" if "km" in words or n.endswith("km") else "mi" if words & {"mi", "miles", "sm"} else None
    if kind == "fuel":
        return "kg" if words & {"kg", "kgs", "kilograms"} or n.endswith(("kg", "kgs")) else \
            "lb" if words & {"lb", "lbs", "pounds"} or n.endswith(("lb", "lbs")) else None
    if kind == "duration":
        return "h" if words & {"h", "hrs", "hr", "hours", "hour"} or n.endswith(("hours", "hrs")) else \
            "min" if words & {"min", "mins", "minutes"} or n.endswith(("min", "mins", "minutes")) else None
    return None


# ------------------------------------------------------------------ values
def _num(v) -> Optional[float]:
    s = str(v or "").strip().replace("−", "-")
    if re.fullmatch(r"-?\d{1,3}(,\d{3})+(\.\d+)?", s):
        s = s.replace(",", "")
    elif re.fullmatch(r"-?\d+,\d+", s):                 # 1234,5 (decimal comma)
        s = s.replace(",", ".")
    s = re.sub(r"[^\d.\-]", "", s)
    try:
        return float(s) if s not in ("", "-", ".") else None
    except ValueError:
        return None


def duration_min(v, unit: Optional[str]) -> Optional[float]:
    """'1:35', '01:35:20', '1h 35m', '95' (minutes), '1.6' (hours) -> minutes."""
    s = str(v or "").strip().lower()
    if not s:
        return None
    m = re.fullmatch(r"(\d+):(\d{1,2})(?::(\d{1,2}))?", s)
    if m:
        return round(int(m[1]) * 60 + int(m[2]) + int(m[3] or 0) / 60, 1)
    m = re.fullmatch(r"(?:(\d+(?:\.\d+)?)\s*h(?:rs?|ours?)?)?\s*(?:(\d+)\s*m(?:in(?:utes?)?|ins)?)?", s)
    if m and (m[1] or m[2]):
        return round(float(m[1] or 0) * 60 + int(m[2] or 0), 1)
    n = _num(s)
    if n is None or n < 0:
        return None
    return round(n * 60, 1) if unit == "h" else round(n, 1)


_DATE_FORMATS = ("%Y-%m-%d", "%Y/%m/%d", "%Y.%m.%d", "%d %b %Y", "%d %B %Y", "%b %d %Y", "%B %d %Y", "%d-%b-%Y",
                 "%Y%m%d")
_TIME_FORMATS = ("", " %H:%M", " %H:%M:%S", " %H%M", "T%H:%M", "T%H:%M:%S", " %I:%M %p", " %I:%M:%S %p")


def parse_when(v, dayfirst: bool = True) -> tuple[Optional[datetime], bool]:
    """A date (and maybe a time) -> (local naive datetime, whether a time was given). Times marked UTC (Z or an
    offset) are turned into local time; others are taken as written."""
    s = str(v or "").strip().replace(",", "")
    if not s:
        return None, False
    if re.fullmatch(r"\d{10}(\.\d+)?", s):            # unix seconds
        return datetime.fromtimestamp(float(s)), True
    iso = re.fullmatch(r"(\d{4}-\d{2}-\d{2})[T ](\d{1,2}:\d{2}(?::\d{2})?)(?:\.\d+)?\s*(Z|[+-]\d{2}:?\d{2})?", s, re.I)
    if iso:
        txt = f"{iso[1]}T{iso[2] if iso[2].count(':') == 2 else iso[2] + ':00'}"
        try:
            dt = datetime.strptime(txt, "%Y-%m-%dT%H:%M:%S")
        except ValueError:
            return None, False
        if iso[3]:
            tz = iso[3].upper()
            off = 0 if tz == "Z" else (1 if tz[0] == "+" else -1) * (int(tz[1:3]) * 60 + int(tz[-2:]))
            dt = datetime.fromtimestamp(dt.replace(tzinfo=timezone.utc).timestamp() - off * 60)
        return dt, True
    m = re.fullmatch(r"(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{2,4})(.*)", s)
    if m:
        a, b, y = int(m[1]), int(m[2]), int(m[3])
        y += 2000 if y < 100 else 0
        d, mo = (a, b) if dayfirst else (b, a)
        rest = m[4].strip()
        try:
            day = datetime(y, mo, d)
        except ValueError:
            return None, False
        if not rest:
            return day, False
        t = time_of_day(rest)
        return (day.replace(hour=t // 60, minute=t % 60), True) if t is not None else (None, False)
    for df in _DATE_FORMATS:
        for tf in _TIME_FORMATS:
            try:
                return datetime.strptime(s, df + tf), bool(tf)
            except ValueError:
                continue
    return None, False


def time_of_day(v) -> Optional[int]:
    """'16:30', '1630', '4:30 PM', '16:30Z' -> minutes after midnight."""
    s = str(v or "").strip().upper().rstrip("Z").strip()
    m = re.fullmatch(r"(\d{1,2}):?(\d{2})(?::\d{2})?\s*(AM|PM)?", s)
    if not m:
        return None
    h, mi = int(m[1]), int(m[2])
    if m[3]:
        h = h % 12 + (12 if m[3] == "PM" else 0)
    return h * 60 + mi if h < 24 and mi < 60 else None


def _at(day: datetime, v) -> Optional[datetime]:
    t = time_of_day(v)
    return None if t is None else day.replace(hour=t // 60, minute=t % 60, second=0)


def _dayfirst(values: list[str]) -> Optional[bool]:
    """Whether dates like 03/04/2026 are day-first: decided by any date that can only be read one way."""
    first = second = False
    for v in values:
        m = re.match(r"\s*(\d{1,2})[/.\-](\d{1,2})[/.\-]\d{2,4}", str(v or ""))
        if m:
            first |= int(m[1]) > 12
            second |= int(m[2]) > 12
    return True if first and not second else False if second and not first else None


def _icao(v) -> Optional[str]:
    s = re.sub(r"\s+", "", str(v or "").upper())
    s = re.split(r"[/(]", s)[0]                     # "EGLL/LHR", "EGLL (London)"
    return s if re.fullmatch(r"[A-Z0-9]{3,4}", s) else None


# ------------------------------------------------------------------ reading
def read_table(text: str) -> tuple[list[str], list[list[str]]]:
    text = (text or "").lstrip("﻿")
    sample = text[:8192]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
        delim = dialect.delimiter
    except csv.Error:
        delim = max(",;\t|", key=lambda d: sample.split("\n", 1)[0].count(d))
    rows = [r for r in csv.reader(io.StringIO(text), delimiter=delim) if any(c.strip() for c in r)]
    if not rows:
        return [], []
    return [h.strip() for h in rows[0]], rows[1:MAX_ROWS + 1]


def parse(text: str, options: Optional[dict] = None, position: Optional[Callable] = None) -> dict:
    """Read a CSV file into flight reports.

    options: dayfirst ("auto"/True/False) and fuel_unit ("auto"/"lb"/"kg").
    position(icao) -> (lat, lon) or None: used for the great-circle distance (and the distance, if the file has none).
    Returns {columns, unmapped, flights: [report], skipped: [{line, why}], dayfirst, fuel_unit, total}."""
    opts = options or {}
    header, rows = read_table(text)
    cols = match_columns(header)
    out: dict = {"columns": {f: header[i] for f, i in cols.items()}, "unmapped": [h for i, h in enumerate(header)
                 if i not in cols.values() and h], "flights": [], "skipped": [], "total": len(rows)}
    if not header:
        out["error"] = "The file is empty"
        return out
    if "origin" not in cols or "destination" not in cols or ("date" not in cols and "off_blocks" not in cols):
        missing = [n for f, n in (("date", "a date"), ("origin", "a departure airport"), ("destination", "an arrival airport"))
                   if f not in cols and not (f == "date" and "off_blocks" in cols)]
        out["error"] = "Flare couldn't find " + ", ".join(missing) + " column in this file"
        return out

    def col(r, f):
        i = cols.get(f)
        return r[i].strip() if i is not None and i < len(r) else ""

    df = opts.get("dayfirst", "auto")
    if df in (True, False):
        dayfirst = df
    else:
        guess = _dayfirst([col(r, "date") or col(r, "off_blocks") for r in rows])
        dayfirst = True if guess is None else guess
    out["dayfirst"] = dayfirst
    fu = opts.get("fuel_unit") if opts.get("fuel_unit") in ("lb", "kg") else _unit(out["columns"].get("fuel", ""), "fuel") or "lb"
    out["fuel_unit"] = fu
    dist_unit = _unit(out["columns"].get("distance", ""), "distance")
    dur_units = {}
    for f in ("block", "air"):
        u = _unit(out["columns"].get(f, ""), "duration")
        if u is None and f in cols:                    # bare numbers all under 24: hours
            nums = [_num(col(r, f)) for r in rows if re.fullmatch(r"\s*\d+(\.\d+)?\s*", col(r, f))]
            u = "h" if nums and all(n is not None and n <= 24 for n in nums) and any("." in col(r, f) for r in rows) else "min"
        dur_units[f] = u

    for n, r in enumerate(rows, start=2):
        orig, dest = _icao(col(r, "origin")), _icao(col(r, "destination"))
        when, has_time = parse_when(col(r, "date"), dayfirst) if col(r, "date") else (None, False)
        off_dt, off_has = parse_when(col(r, "off_blocks"), dayfirst) if col(r, "off_blocks") else (None, False)
        on_dt, on_has = parse_when(col(r, "on_blocks"), dayfirst) if col(r, "on_blocks") else (None, False)
        on_dt = on_dt if on_has else None
        if when is None and off_dt is not None:
            when, has_time = off_dt, off_has
        if not orig or not dest:
            out["skipped"].append({"line": n, "why": "no departure or arrival airport"})
            continue
        if when is None:
            out["skipped"].append({"line": n, "why": "no date Flare can read"})
            continue
        # off/on blocks: full date-times as written, or clock times on the flight's day
        off_at = off_dt if off_dt is not None and off_has else _at(when, col(r, "off_blocks"))
        on_at = on_dt if on_dt is not None else _at(off_at or when, col(r, "on_blocks"))
        if on_at is not None and off_at is not None and on_dt is None and on_at <= off_at:
            on_at = datetime.fromtimestamp(on_at.timestamp() + 86400)       # past midnight
        if off_at is not None and not has_time:
            when, has_time = off_at, True
        block = duration_min(col(r, "block"), dur_units.get("block"))
        if block is None and off_at is not None and on_at is not None:
            block = round((on_at.timestamp() - off_at.timestamp()) / 60, 1)
        if block is not None and not 0 < block <= 30 * 60:
            block = None
        air = duration_min(col(r, "air"), dur_units.get("air"))
        if air is not None and not 0 < air <= 30 * 60:
            air = None
        dist = _num(col(r, "distance"))
        if dist is not None:
            dist = dist / 1.852 if dist_unit == "km" else dist * 0.868976 if dist_unit == "mi" else dist
            dist = round(dist, 1) if 0 < dist < 15000 else None
        gc = None
        if position is not None:
            a, b = position(orig), position(dest)
            if a and b:
                gc = round(haversine_ft(a[0], a[1], b[0], b[1]) / 6076.12, 1)
        fuel = _num(col(r, "fuel"))
        if fuel is not None:
            fuel = round(fuel * 2.20462) if fu == "kg" else round(fuel)
            fuel = fuel if 0 < fuel < 2_000_000 else None
        vs = _num(col(r, "landing_rate"))
        vs = -abs(round(vs)) if vs is not None and 0 < abs(vs) < 3000 else None
        ac = re.sub(r"\s+", " ", col(r, "aircraft"))[:60]
        reg = re.sub(r"[^A-Z0-9\-]", "", col(r, "registration").upper())[:12]
        fno = re.sub(r"\s+", "", col(r, "flight_no").upper())[:12]
        rep: dict = {
            "type": "flight", "imported": True, "created_at": when.strftime("%Y-%m-%dT%H:%M:%S"),
            "aircraft": ac, "origin": orig, "destination": dest, "origin_rwy": None, "destination_rwy": None,
            "departure_id": None, "landing_id": None, "departure_score": None, "landing_score": None,
            "landing_vs_fpm": vs, "air_start": False, "touch_and_gos": 0, "slewed": False,
            "times": {"taxi_out_min": None, "air_min": air, "taxi_in_min": None, "block_min": block},
            "distance": {"great_circle_nm": gc, "flown_nm": dist if dist is not None else gc},
            "max_alt_ft": None, "max_gs_kt": None,
            "fuel": {"block_lb": fuel, "trip_lb": None, "remaining_lb": None},
            "track": [], "score": {"total": None, "grade": None},
            "block_off_at": round(off_at.timestamp(), 1) if off_at else None,
            "block_on_at": round(on_at.timestamp(), 1) if on_at else None,
        }
        if fno or reg:
            rep["flight"] = {"flight": fno or None, "registration": reg or None, "aircraft": ac or None,
                             "origin": orig, "destination": dest}
        if col(r, "notes"):
            rep["notes"] = col(r, "notes")[:4000]
        tags = clean_tags(re.split(r"[;,|]", col(r, "tags"))) if col(r, "tags") else []
        if tags:
            rep["tags"] = tags
        rep["_line"] = n
        out["flights"].append(rep)
    return out


def preview_row(rep: dict) -> dict:
    """What the import preview shows for a flight."""
    tm = rep.get("times") or {}
    return {"line": rep.get("_line"), "date": rep["created_at"].replace("T", " ")[:16], "origin": rep["origin"],
            "destination": rep["destination"], "aircraft": rep.get("aircraft") or "",
            "registration": (rep.get("flight") or {}).get("registration") or "",
            "flight_no": (rep.get("flight") or {}).get("flight") or "", "block_min": tm.get("block_min"),
            "distance_nm": (rep.get("distance") or {}).get("flown_nm"), "fuel_lb": (rep.get("fuel") or {}).get("block_lb"),
            "vs_fpm": rep.get("landing_vs_fpm")}


def run(logbook, text: str, options: Optional[dict] = None, commit: bool = False, hangar=None,
        position: Optional[Callable] = None) -> dict:
    """Preview (commit=False) or import a CSV file's flights. Flights already in the logbook, the same day and
    route, are left out, as are repeats within the file."""
    res = parse(text, options, position)
    if res.get("error"):
        return {k: v for k, v in res.items() if k != "flights"}
    have = {(r[0], r[1], r[2]) for r in logbook.query_all(
        "SELECT substr(created_at, 1, 10), origin, destination FROM flights")}
    fresh, dups = [], 0
    for rep in res["flights"]:
        key = (rep["created_at"][:10], rep["origin"], rep["destination"])
        if key in have:
            dups += 1
            continue
        have.add(key)
        fresh.append(rep)
    out = {k: v for k, v in res.items() if k != "flights"}
    out.update({"ready": len(fresh), "duplicates": dups, "skipped_n": len(res["skipped"]),
                "skipped": res["skipped"][:30], "sample": [preview_row(r) for r in fresh[:8]]})
    if not commit:
        return out
    ids = []
    for rep in sorted(fresh, key=lambda r: r["created_at"]):
        rep.pop("_line", None)
        fid = logbook.add_flight(rep)
        ids.append(fid)
        if hangar is not None and (rep.get("flight") or {}).get("registration"):
            try:
                hangar.credit(rep)
                logbook.update_flight(fid, rep)            # keeps the hangar_id the credit added
            except Exception:                              # a hangar problem shouldn't stop the import
                pass
    out.update({"ok": True, "imported": len(ids), "ids": ids})
    return out
