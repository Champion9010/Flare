"""You on VATSIM, and the ATIS at your airports.

* find_me():      your own connection (or prefile) in the VATSIM data feed: by CID, by callsign, or by
                  where your aircraft is.
* plan_checks():  your filed flight plan against the plan in Flare (airports, aircraft, level, route).
* squawk_check(): the code your pilot client reports against the code ATC assigned.
* parse_atis():   the information letter, runways in use, approach type and QNH from an ATIS text.
* OnlineWatch:    looks every 30 s while you fly, tags logged flights "flown on VATSIM", and posts a
                  notice when your destination's ATIS letter changes.
"""
from __future__ import annotations

import logging
import math
import re
import threading
import time
from typing import Callable, Optional

log = logging.getLogger(__name__)

TICK_S = 30
SESSION_KEEP_S = 15 * 60          # a flight logged within 15 min of being seen online counts as flown online


def _nm(lat1, lon1, lat2, lon2) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    return 2 * 3440.065 * math.asin(math.sqrt(min(1.0, a)))


def _f(v) -> Optional[float]:
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


# ----------------------------------------------------------------------------- finding you
def find_me(feed: dict, cid: str = "", callsign: str = "", pos=None, plan: Optional[dict] = None) -> Optional[dict]:
    """Your connection in the raw VATSIM feed ({pilots, prefiles}), or None.

    pos: (lat, lon, alt_ft[, heading, gs_kt, on_ground]) of your aircraft. With a CID, only that CID is you: not
    finding it means you're not online. Without one, a callsign match must be within 50 nm of you (someone else may
    use the same callsign), and a position match must be the only aircraft that close, in the air, on your heading
    and speed, and not filed to a different airport from your plan (on the ground at a busy airport, or parked
    next to someone, the nearest aircraft is often someone else)."""
    pilots = feed.get("pilots") or []
    prefiles = feed.get("prefiles") or []
    cid = str(cid or "").strip()
    cs = (callsign or "").strip().upper()
    if cid.isdigit():
        for p in pilots:
            if str(p.get("cid")) == cid:
                return _me(p, "connected", "cid")
        for p in prefiles:
            if str(p.get("cid")) == cid:
                return _me(p, "prefiled", "cid")
        return None                                   # your CID isn't online: whoever else is nearby, it isn't you
    near = lambda p, nm: pos is None or (_f(p.get("latitude")) is not None and _f(p.get("longitude")) is not None and
                                         _nm(pos[0], pos[1], _f(p["latitude"]), _f(p["longitude"])) <= nm)
    if cs:
        for p in pilots:
            if (p.get("callsign") or "").upper() == cs and near(p, 50):
                return _me(p, "connected", "callsign")
    if pos is not None:
        hdg, gs, on_ground = (tuple(pos[3:6]) + (None, None, None))[:3]
        if on_ground or (gs is not None and gs < 60):
            return None                               # on the ground: too easily someone else at the same airport
        close = [p for p in pilots if near(p, 3) and abs((_f(p.get("altitude")) or 0) - (pos[2] if len(pos) > 2 else 0)) < 1000]
        if len(close) == 1 and _same_flight(close[0], hdg, gs, plan):
            return _me(close[0], "connected", "position")
    return None


def _same_flight(p: dict, hdg, gs, plan: Optional[dict]) -> bool:
    """Whether an aircraft at your position flies like you: heading, speed and, if both are known, its destination."""
    ph, pg = _f(p.get("heading")), _f(p.get("groundspeed"))
    if hdg is not None and ph is not None and abs((ph - hdg + 180) % 360 - 180) > 30:
        return False
    if gs is not None and pg is not None and abs(pg - gs) > 60:
        return False
    fp = p.get("flight_plan") or {}
    for fk, pk in (("arrival", "destination"), ("departure", "origin")):
        a, b = (fp.get(fk) or "").upper(), ((plan or {}).get(pk) or "").upper()
        if a and b and a != b:
            return False
    return True


def _me(p: dict, state: str, how: str) -> dict:
    fp = p.get("flight_plan") or {}
    return {"state": state, "matched_by": how, "cid": p.get("cid"), "name": p.get("name"), "callsign": p.get("callsign"),
            "server": p.get("server"), "since": p.get("logon_time"), "transponder": p.get("transponder"),
            "lat": _f(p.get("latitude")), "lon": _f(p.get("longitude")),
            "plan": {"rules": fp.get("flight_rules"), "aircraft": (fp.get("aircraft_short") or fp.get("aircraft") or "").split("/")[0],
                     "dep": fp.get("departure"), "arr": fp.get("arrival"), "alt": fp.get("alternate"),
                     "level": fp.get("altitude"), "route": fp.get("route") or "", "revision": fp.get("revision_id"),
                     "assigned_squawk": fp.get("assigned_transponder"), "remarks": fp.get("remarks") or ""} if fp else None}


# ----------------------------------------------------------------------------- plan checks
_SPEED_LEVEL = re.compile(r"^[NKM]\d{3,4}[FASM]\d{3,4}$")
_PROC = re.compile(r"^[A-Z]{2,6}\d[A-Z]?$")


def route_words(route: str, dep: str = "", arr: str = "") -> list:
    """A route as its waypoints and airways: without DCT, speed/level groups, the airports, SID and STAR."""
    out = []
    for w in (route or "").upper().split():
        w = w.split("/")[0]
        if not w or w in ("DCT", "SID", "STAR", "IFR", "VFR") or _SPEED_LEVEL.match(w):
            continue
        out.append(w)
    while out and out[0] in (dep.upper(), dep.upper()[-3:]) and dep:
        out.pop(0)
    while out and out[-1] in (arr.upper(), arr.upper()[-3:]) and arr:
        out.pop()
    if out and _PROC.match(out[0]):
        out.pop(0)
    if out and _PROC.match(out[-1]):
        out.pop()
    return out


def _level_ft(v) -> Optional[int]:
    s = str(v or "").strip().upper()
    m = re.match(r"^(FL|F|A)?(\d{2,5})$", s)
    if not m:
        return None
    n = int(m.group(2))
    return n * 100 if n < 1000 else n                 # FL360 / 360 are flight levels; 36000 is feet


def plan_checks(filed: Optional[dict], plan: Optional[dict]) -> list:
    """What differs between the plan you filed on VATSIM and the one in Flare: [{what, filed, planned}]."""
    if not filed or not plan:
        return []
    out = []
    for what, fk, pk in (("Departure", "dep", "origin"), ("Destination", "arr", "destination"), ("Aircraft", "aircraft", "aircraft")):
        a, b = (filed.get(fk) or "").upper(), (plan.get(pk) or "").upper()
        if a and b and a != b:
            out.append({"what": what, "filed": a, "planned": b})
    fl, pl = _level_ft(filed.get("level")), _level_ft(plan.get("cruise_alt"))
    if fl and pl and abs(fl - pl) >= 1000:
        out.append({"what": "Cruise level", "filed": f"FL{round(fl / 100):03d}", "planned": f"FL{round(pl / 100):03d}"})
    fw = route_words(filed.get("route") or "", filed.get("dep") or "", filed.get("arr") or "")
    pw = route_words(plan.get("route") or "", plan.get("origin") or "", plan.get("destination") or "")
    if fw and pw and fw != pw:
        missing = [w for w in pw if w not in fw]
        extra = [w for w in fw if w not in pw]
        out.append({"what": "Route", "filed": " ".join(fw), "planned": " ".join(pw),
                    "missing": missing[:8], "extra": extra[:8]})
    return out


def squawk_check(me: Optional[dict]) -> Optional[dict]:
    """{assigned, set, ok}: ok is None until ATC has assigned a code."""
    if not me:
        return None
    assigned = str(((me.get("plan") or {}).get("assigned_squawk")) or "").strip()
    if not re.fullmatch(r"[0-7]{4}", assigned) or assigned == "0000":
        assigned = ""
    cur = str(me.get("transponder") or "").strip() if me.get("state") == "connected" else ""
    return {"assigned": assigned or None, "set": cur or None,
            "ok": (cur == assigned) if assigned and cur else None}


# ----------------------------------------------------------------------------------- ATIS
PHONETIC = {w: w[0] for w in ("ALFA", "ALPHA", "BRAVO", "CHARLIE", "DELTA", "ECHO", "FOXTROT", "GOLF", "HOTEL", "INDIA",
                              "JULIET", "JULIETT", "KILO", "LIMA", "MIKE", "NOVEMBER", "OSCAR", "PAPA", "QUEBEC", "ROMEO",
                              "SIERRA", "TANGO", "UNIFORM", "VICTOR", "WHISKEY", "XRAY", "X-RAY", "YANKEE", "ZULU")}
_ARR = re.compile(r"\b(ARR|ARRS|ARRIVAL|ARRIVALS|ARRIVING|LANDING|LANDINGS|LDG|LND|APCH|APCHS|APPROACH|APPROACHES|APP|ILS|RNAV|RNP|LOC|VISUAL|VIS)\b")
_DEP = re.compile(r"\b(DEP|DEPS|DEPARTURE|DEPARTURES|DEPARTING|DEPG|TAKEOFF|TAKE-OFF|TAKEOFFS|TKOF|TKOFS|T/O)\b")
_USE = re.compile(r"\bIN USE\b|\bACTIVE\b")
_IDENT = r"(?:[12]\d|3[0-6]|0?[1-9])[LRC]?(?![A-Z0-9])"
_GROUP = re.compile(r"\bRWYS?\b((?:\s+(?:IN USE|FOR|ARE|IS|ARR|DEP|ARRIVAL|DEPARTURE|LANDING|TAKEOFF|AND))*)\s+(" + _IDENT +
                    r"(?:\s*(?:,|/|AND|&|PLUS)?\s*" + _IDENT + r")*)\b")
_BAD = re.compile(r"\b(CLOSED|CLSD|CLOSURE|HOLD|HOLDING|CROSS|CROSSING|NOTAM|TWY|TAXIWAY|WIP|WORK)\b")


def _norm_atis(lines) -> str:
    t = " ".join(str(x) for x in (lines or [])).upper()
    t = re.sub(r"\bRUNWAYS?\b", lambda m: "RWYS" if m.group(0).endswith("S") else "RWY", t)
    t = re.sub(r"\b(\d{1,2})\s+(LEFT|RIGHT|CENTER|CENTRE)\b", lambda m: m.group(1) + m.group(2)[0], t)
    t = re.sub(r"\b(\d{1,2})(LEFT|RIGHT|CENTER|CENTRE)\b", lambda m: m.group(1) + m.group(2)[0], t)
    return re.sub(r"\s+", " ", t)


def _rwy(x: str) -> str:
    m = re.match(r"(\d{1,2})([LRC]?)", x)
    return f"{int(m.group(1)):02d}{m.group(2)}" if m else x


def parse_atis(lines, code: Optional[str] = None) -> dict:
    """{letter, arr, dep, approach, qnh} from an ATIS. arr/dep are runway idents like "27R"."""
    text = _norm_atis(lines)
    letter = (str(code).strip().upper()[:1] if code and str(code).strip().isalpha() else None)
    if not letter:
        m = re.search(r"\b(?:INFORMATION|INFO|ATIS)\s+([A-Z][A-Z-]*)\b", text)
        if m:
            w = m.group(1)
            letter = PHONETIC.get(w) or (w if len(w) == 1 else None)
    arr: list = []
    dep: list = []
    for clause in re.split(r"[.;,]\s+|\.$|\s{2,}", text):
        groups = list(_GROUP.finditer(clause))
        prev_end = 0
        for i, g in enumerate(groups):
            idents = [_rwy(x) for x in re.findall(r"(?<![A-Z0-9])" + _IDENT, g.group(2))]
            before = clause[prev_end:g.start()] + " " + (g.group(1) or "")
            after = clause[g.end(): groups[i + 1].start() if i + 1 < len(groups) else len(clause)]
            prev_end = g.end()
            if _BAD.search(before[-30:] + " " + after[:20]):
                continue
            a, d = bool(_ARR.search(before)), bool(_DEP.search(before))
            if not a and not d and (_USE.search(g.group(1) or "") or _USE.search(after[:10])):
                a = d = True                          # "RWY IN USE 27R", "RWY 26L IN USE"
            if not a and not d:                       # "27L FOR LANDING"
                a, d = bool(_ARR.search(after[:25])), bool(_DEP.search(after[:25]))
            if not a and not d and _USE.search(before):
                a = d = True
            for want, out in ((a, arr), (d, dep)):
                if want:
                    out.extend(x for x in idents if x not in out)
    appr = None
    m = re.search(r"\b(ILS|RNP|RNAV|GLS|VOR|LOC|NDB|VISUAL)\b(?:\s+[XYZ])?(?:\s+(?:RWY\s+)?" + _IDENT + r")?\s+(?:APCH|APCHS|APPROACH|APPROACHES|APP)\b", text) \
        or re.search(r"\b(?:EXPECT|EXP)\s+(ILS|RNP|RNAV|GLS|VOR|LOC|NDB|VISUAL)\b", text)
    if m:
        appr = m.group(1)
    q = re.search(r"\bQNH\s*(\d{3,4})\b", text) or re.search(r"\b(?:ALTIMETER|ALSTG)\s*(\d{4})\b", text) or re.search(r"\bA(\d{4})\b", text)
    return {"letter": letter, "arr": arr, "dep": dep, "approach": appr, "qnh": q.group(1) if q else None}


def airport_atis(atc: list, icao: str) -> Optional[dict]:
    """The ATIS for one airport from a network's controllers (normalised, see networks.py).

    Big airports run separate arrival and departure ATIS (KJFK_A_ATIS, KJFK_D_ATIS); each side takes its own."""
    icao = (icao or "").upper()
    if not icao:
        return None
    found = [a for a in atc or [] if a.get("kind") == "ATIS" and (a.get("callsign") or "").upper().split("_")[0] in (icao, icao[1:] if len(icao) == 4 and icao[0] == "K" else icao)]
    if not found:
        return None
    out: dict = {"icao": icao, "arr": None, "dep": None, "qnh": None}
    for a in sorted(found, key=lambda a: (a.get("callsign") or "").count("_")):    # the plain ICAO_ATIS first
        p = parse_atis(a.get("info"), a.get("code"))
        mid = (a.get("callsign") or "").upper().split("_")[1:-1]
        role = "arr" if mid in (["A"], ["ARR"]) else "dep" if mid in (["D"], ["DEP"]) else ""
        out["qnh"] = out["qnh"] or p["qnh"]
        for side in ("arr", "dep"):
            if role and role != side:
                continue
            if out[side] and not role:
                continue
            rw = p[side] or (p["arr"] + [x for x in p["dep"] if x not in p["arr"]] if role and not p[side] else [])
            out[side] = {"letter": p["letter"], "runways": rw, "approach": p["approach"] if side == "arr" else None,
                         "callsign": a.get("callsign"), "freq": a.get("freq"), "lines": a.get("info") or []}
    return out


# ------------------------------------------------------------------------------ the watcher
class OnlineWatch:
    """Keeps an eye on your VATSIM connection and your airports' ATIS while you fly."""

    def __init__(self, settings, engine, flight: Callable[[], Optional[dict]], diversion: Callable[[], Optional[dict]] = lambda: None,
                 publish: Callable[[str, dict], None] = lambda e, d: None):
        self.settings, self.engine, self.flight, self.diversion, self.publish = settings, engine, flight, diversion, publish
        self.session: Optional[dict] = None       # {network, callsign, cid, first, last}
        self._letters: dict[str, str] = {}        # icao -> last ATIS letter seen
        self._lock = threading.Lock()

    @property
    def networks(self):
        return self.engine.networks

    def net(self) -> str:
        n = self.settings.get("network") or ""
        return n if n in ("vatsim", "ivao") else ""

    def _pos(self, full: bool = False):
        s = self.engine.last_sample
        if s is None or time.time() - getattr(self.engine, "last_sample_wall", 0) > 60:
            return None
        if full:                                      # heading, speed and on-ground too, to tell you from your neighbours
            return (s.lat, s.lon, s.alt_ft, getattr(s, "heading_deg", None), getattr(s, "gs_kt", None), getattr(s, "on_ground", None))
        return (s.lat, s.lon, s.alt_ft)

    def callsign(self) -> str:
        f = self.flight() or {}
        return (self.settings.get("callsign") or f.get("callsign") or "").strip().upper()

    def status(self) -> dict:
        """Everything the EFB and the flight card show: your connection, plan checks, squawk, and ATIS."""
        f = self.flight() or {}
        net = self.net()
        out: dict = {"network": net, "cid": self.settings.get("vatsim_cid") or "", "me": None, "checks": [], "squawk": None,
                     "atis": {"dep": None, "arr": None}, "error": None}
        if self.networks is None:
            return {**out, "error": "not available"}
        if net == "vatsim":
            try:
                feed = self.networks.vatsim_feed()
                me = find_me(feed, out["cid"], self.callsign(), self._pos(full=True), f or None)
            except Exception as e:
                log.debug("VATSIM lookup failed: %s", e)
                feed, me = {}, None
            if feed.get("error"):
                out["error"] = feed["error"]
            out["me"] = me
            if me:
                out["checks"] = plan_checks(me.get("plan"), f) if f else []
                out["squawk"] = squawk_check(me)
                if me["state"] == "connected":
                    self._seen(me)
        if net and f:
            try:
                atc = self.networks.online(net).get("atc") or []
            except Exception:
                atc = []
            dv = self.diversion() or {}
            out["atis"]["dep"] = airport_atis(atc, f.get("origin") or "")
            out["atis"]["arr"] = airport_atis(atc, dv.get("icao") or f.get("destination") or "")
        return out

    def _seen(self, me: dict) -> None:
        now = time.time()
        with self._lock:
            if self.session and self.session["callsign"] == me["callsign"] and now - self.session["last"] < SESSION_KEEP_S:
                self.session["last"] = now
            else:
                self.session = {"network": "vatsim", "callsign": me["callsign"], "cid": me.get("cid"), "first": now, "last": now}
                log.info("Found you on VATSIM as %s (matched by %s)", me["callsign"], me.get("matched_by"))

    def tag(self, rep: dict) -> None:
        """Mark a report "flown on VATSIM" when you were connected during the last 15 minutes."""
        with self._lock:
            s = self.session
        if s and time.time() - s["last"] < SESSION_KEEP_S:
            rep["online"] = {"network": s["network"], "callsign": s["callsign"], "cid": s.get("cid")}

    def check_atis(self, st: dict) -> None:
        """Post a notice when the destination's ATIS letter changes while you're airborne."""
        s = self.engine.last_sample
        arr = (st.get("atis") or {}).get("arr") or {}
        side = arr.get("arr")
        if not side or not side.get("letter"):
            return
        icao, letter = arr["icao"], side["letter"]
        old = self._letters.get(icao)
        self._letters[icao] = letter
        if old and old != letter and s is not None and not s.on_ground:
            rw = ", ".join(side.get("runways") or [])
            text = f"{icao} information {letter} is current (was {old})" + (f": landing {rw}" if rw else "") + \
                   (f", {side['approach']} approach" if side.get("approach") else "") + "."
            self.publish("notice", {"kind": "atis", "text": text, "icao": icao, "letter": letter, "was": old,
                                    "runways": side.get("runways") or [], "approach": side.get("approach")})
            log.info("ATIS change: %s", text)

    def tick(self) -> None:
        if not self.net() or (self._pos() is None and not self.flight()):
            return
        st = self.status()
        self.check_atis(st)

    def start(self) -> None:
        def loop():
            while True:
                try:
                    self.tick()
                except Exception:
                    log.exception("Online watch failed")
                time.sleep(TICK_S)
        threading.Thread(target=loop, daemon=True, name="flare-online").start()
