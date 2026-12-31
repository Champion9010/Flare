"""Engine thread (source -> detector -> logbook) plus a small local web server."""
from __future__ import annotations

import base64
import ipaddress
import json
import urllib.parse
import logging
import os
import re
import queue
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Iterable, Optional

from . import __version__
from .detector import LandingDetector
from .models import Sample
from .storage import Logbook

log = logging.getLogger(__name__)
WEB = Path(__file__).parent / "web"


class _Server(ThreadingHTTPServer):
    # On Windows SO_REUSEADDR lets a second process bind a port that is already in
    # use, which would let two Flare instances silently share one port.
    allow_reuse_address = sys.platform != "win32"
    daemon_threads = True


class Hub:
    """Fan-out of server-sent events to every connected browser."""

    def __init__(self):
        self._subs: list[queue.Queue] = []
        self._lock = threading.Lock()

    def subscribe(self) -> queue.Queue:
        q: queue.Queue = queue.Queue(maxsize=200)
        with self._lock:
            self._subs.append(q)
        return q

    def unsubscribe(self, q: queue.Queue) -> None:
        with self._lock:
            if q in self._subs:
                self._subs.remove(q)

    def publish(self, event: str, data: dict) -> None:
        msg = f"event: {event}\ndata: {json.dumps(data)}\n\n".encode()
        with self._lock:
            subs = list(self._subs)
        for q in subs:
            try:
                q.put_nowait(msg)
            except queue.Full:
                pass


class Engine:
    def __init__(self, source: Iterable[Sample], detector: LandingDetector, logbook: Logbook,
                 hub: Hub, telemetry_hz: float = 5.0):
        self.source, self.detector, self.logbook, self.hub = source, detector, logbook, hub
        self.period = 1.0 / telemetry_hz
        self.last_sample: Optional[Sample] = None
        self.last_touchdown: Optional[dict] = None
        self.last_report: Optional[dict] = None   # newest touchdown/landing, for the in-sim panel
        self.achievements: Any = None        # optional Achievements tracker
        self.profile_override = lambda: None   # aircraft class chosen in Settings ("auto" = detect)
        from .flights import FlightBuilder
        self.flights = FlightBuilder()
        self.on_first_sample: Any = None     # set when a flight in progress was restored at startup
        self.resume: Any = None              # Resume (saves the flight in progress), set by the app
        self.end_requested = False      # "End flight" pressed: finish it on the engine thread
        self.flight_done: Any = None         # called after a flight is logged (the app clears the finished plan)
        from .livetrack import LiveTrack
        self.live = LiveTrack()
        self.networks: Any = None            # Networks service (online traffic/ATC), set by the app
        self.online: Any = None              # OnlineWatch: you on VATSIM and your airports' ATIS (vatsim.py)
        self.ground: Any = None              # airport ground layout (OpenStreetMap), set by the app
        self.missed: Any = None              # published missed-approach altitudes (missed.py), set by the app
        self.routeplans: Any = None          # other pilots' filed routes as points (routeplan.py), set by the app
        self.procedures: Any = None          # STARs and approach transitions from the AIRAC (procedures.py), set by the app
        self.presence: Any = None
        self.leaderboard: Any = None
        self.premium: Any = None             # Flare Premium (status, cloud logbook, parties), set by the app
        self.friends: Any = None             # friends' flights (friends.py), set by the app
        self.teams: Any = None               # teams you're in (teams.py), set by the app
        self.mapshots: Any = None            # screenshots on the map (mapshots.py), set by the app
        self.autosaver: Any = None           # flight autosave / crash recovery, set by the app
        self.take_notes: Any = None          # returns (and clears) the pilot's notes for the flight just finished
        self.metars: Any = None              # live METAR cache for the EFB
        self.last_sample_wall = 0.0     # wall-clock time of the newest sample
        self.annotate: Any = None            # optional callback that enriches reports (e.g. SimBrief flight)
        self.late_ofp: Any = None            # a copy of a landing with its OFP fetched from SimBrief, set by the app
        from .hangar import Hangar
        self.hangar = Hangar(logbook)   # the pilot's aircraft: location, hours and flights
        self.paused = False             # "Pause tracking": samples still reach the map, nothing is logged
        self._thread = threading.Thread(target=self._run, daemon=True, name="flare-engine")

    @property
    def status(self) -> str:
        return getattr(self.source, "status", "")

    @property
    def sim_name(self) -> str:
        st = self.status
        return "msfs" if "MSFS" in st else "xplane" if "X-Plane" in st else "demo" if "Demo" in st else ""

    def sim_command(self, kind: str, timeout: float = 10.0, **args) -> dict:
        """Save/load a flight or pause the sim (see sources/control.py)."""
        if not hasattr(self.source, "command"):
            return {"error": "No simulator is connected"}
        return self.source.command(kind, timeout=timeout, **args)

    def start(self) -> None:
        self._thread.start()

    def _run(self) -> None:
        next_pub = 0.0
        while True:
            try:
                for s in self.source:
                    if self.on_first_sample is not None:      # a resumed flight: is it the same one?
                        check, self.on_first_sample = self.on_first_sample, None
                        try:
                            check(s)
                        except Exception:
                            log.exception("Resume check failed")
                    self.last_sample = s
                    self.last_sample_wall = time.time()
                    if self.paused:
                        self.live.feed(s)
                        continue
                    for ev, rep in self.detector.feed(s):
                        self._on_event(ev, rep)
                    for fl in self.flights.feed(s):
                        self._on_flight(fl)
                    if self.end_requested:
                        self.end_flight_now()
                    self.live.feed(s)
                    now = time.monotonic()
                    if now >= next_pub:
                        next_pub = now + self.period
                        self.hub.publish("telemetry", {**s.to_dict(), "state": self.detector.state,
                                                       "status": self.status})
            except Exception:
                log.exception("Data source failed; restarting in 5 s")
                time.sleep(5)

    def end_flight_now(self) -> None:
        """Finish the flight in progress: logged if it has a landing, dropped otherwise."""
        self.end_requested = False
        for ev, rep in self.detector.flush():           # a landing still rolling to the turn-off
            self._on_event(ev, rep)
        for fl in self.flights.flush():
            self._on_flight(fl)

    def aircraft_changed(self, plan: Optional[dict]) -> None:
        """The aircraft was changed during the flight: its take-off (and landing) already in the logbook name it too."""
        cur = self.flights.flight or {}
        lb = self.logbook
        for kind, get, save in (("departure", lb.get_departure, lb.update_departure), ("landing", lb.get, lb.update_landing)):
            rid = (cur.get(kind) or {}).get("id")
            if not rid:
                continue
            try:
                rep = get(rid)
                if rep and isinstance(rep.get("flight"), dict):
                    rep["flight"].update({k: (plan or {}).get(k) for k in ("registration", "aircraft")})
                    save(rid, rep)
            except Exception:
                log.exception("Couldn't change the aircraft of %s #%s", kind, rid)

    def _on_flight(self, rep: dict) -> None:
        rep["type"] = "flight"
        trk = rep.get("track") or []
        if self.ground is not None and trk:
            try:
                rep["stand_out"] = self.ground.nearest_stand(trk[0][1], trk[0][2]) if rep.get("departure_id") else None
                rep["stand_in"] = self.ground.nearest_stand(trk[-1][1], trk[-1][2]) if rep.get("landing_id") else None
            except Exception:
                log.exception("Stand lookup failed")
        if self.take_notes is not None:
            notes = self.take_notes()
            if notes:
                rep["notes"] = notes
        if self.annotate:
            try:
                self.annotate(rep)
            except Exception:
                log.exception("annotate failed")
        try:
            self.logbook.add_flight(rep)
        except Exception:
            log.exception("Couldn't save flight")
            return
        try:
            ac = self.hangar.credit(rep)
            if ac:
                log.info("Flight credited to %s, now at %s", ac["registration"], ac["location"] or "?")
        except Exception:
            log.exception("Hangar update failed")
        self.hub.publish("flight", {k: v for k, v in rep.items() if k != "track"})
        if self.leaderboard is not None:
            self.leaderboard.kick()
        if self.premium is not None:
            self.premium.kick()
        if self.friends is not None:
            self.friends.kick()
        log.info("Flight #%s logged: %s -> %s, %s min block, grade %s", rep["id"], rep.get("origin"),
                 rep.get("destination"), rep["times"]["block_min"], rep["score"]["grade"])
        self.live.flight_ended()
        if self.mapshots is not None:                   # the flight's screenshots come off the map (kept on the profile)
            threading.Thread(target=self.mapshots.flight_ended, daemon=True, name="flare-shots-end").start()
        if self.flight_done is not None:
            try:
                self.flight_done(rep)
            except Exception:
                log.exception("Couldn't close the finished flight's plan")

    def _bests(self, kind: str, rep: dict) -> None:
        try:
            from .insights import personal_bests
            rep["personal_bests"] = personal_bests(self.logbook, kind, rep)
            if rep["personal_bests"]:
                log.info("Personal best: %s", "; ".join(b["what"] for b in rep["personal_bests"]))
        except Exception:
            log.exception("Personal-best check failed")

    def _badges(self, kind: str, rep: dict) -> None:
        if self.achievements is None:
            return
        try:
            new = self.achievements.record(kind, rep)
            rep["badges_earned"] = new
        except Exception:
            log.exception("Achievement update failed")

    def _pull_ofp(self, rep: dict, override: Optional[str]) -> None:
        """An overweight landing flown without a plan loaded: get the pilot's OFP from SimBrief and compare with it."""
        try:
            new = self.late_ofp(rep) if self.late_ofp is not None else None
            if not new:
                return
            from . import coaching
            # scored as it was logged: the OFP only changes the weights and what's said about them
            coaching.apply_landing(new, override or (rep.get("aircraft_class") or {}).get("key"))
            if rep.get("aircraft_class"):
                new["aircraft_class"] = rep["aircraft_class"]
            if not self.logbook.update_landing(new["id"], new):
                return                                   # deleted meanwhile
            rep.update(new)
            self.hub.publish("landing_update", new)
            log.info("Landing #%s compared with the OFP %s", new["id"], (new.get("flight") or {}).get("flight"))
        except Exception:
            log.exception("Couldn't compare the landing with the OFP")

    def _on_event(self, ev: str, rep: dict) -> None:
        ov: Optional[str] = None
        if ev in ("touchdown", "landing"):
            from .overweight import takeoff_facts
            cur = self.flights.flight or {}
            off = takeoff_facts(cur.get("departure")) if not cur.get("landing") else None
            if off:
                rep["takeoff"] = off                     # for the plan-vs-actual weights
        if self.annotate:
            try:
                self.annotate(rep)
            except Exception:
                log.exception("annotate failed")
        try:
            from . import coaching
            ov = self.profile_override()
            ov = None if ov in (None, "", "auto") else ov
            (coaching.apply_departure if ev == "departure" else coaching.apply_landing)(rep, ov)
        except Exception:
            log.exception("coaching failed")
        if ev == "touchdown":
            self.last_touchdown = rep
            self.last_report = rep
            self.hub.publish("touchdown", rep)
            log.info("Touchdown: %d fpm, %.2f G (%s)", rep["touchdown"]["vs_fpm"],
                     rep["touchdown"]["g_peak"], rep["touchdown"]["label"])
        elif ev == "departure":
            try:
                self.logbook.add_departure(rep)
            except Exception:
                log.exception("Couldn't save departure")
                return
            self.last_report = rep
            self._bests("departure", rep)
            self._badges("departure", rep)
            for fl in self.flights.on_departure(rep):
                self._on_flight(fl)
            self.hub.publish("departure", rep)
            log.info("Departure #%s logged: score %s (%s)", rep["id"], rep["score"]["total"],
                     rep["score"]["grade"])
        elif ev == "landing":
            try:
                self.logbook.add(rep)
            except Exception:
                log.exception("Couldn't save landing")
                return
            self.last_report = rep
            self._bests("landing", rep)
            self._badges("landing", rep)
            for fl in self.flights.on_landing(rep):
                self._on_flight(fl)
            self.live.add_landing(rep)
            self.hub.publish("landing", rep)
            if (rep.get("limits") or {}).get("overweight") and not (rep.get("flight") or {}).get("max_ldw"):
                threading.Thread(target=self._pull_ofp, args=(rep, ov), daemon=True, name="flare-late-ofp").start()
            log.info("Landing #%s logged: score %s (%s)", rep["id"], rep["score"]["total"],
                     rep["score"]["grade"])


def backup_dir() -> Path:
    return Path(os.environ.get("FLARE_BACKUP_DIR", Path.home() / "Documents" / "Flare Backups"))


def share_dir() -> Path:
    return Path(os.environ.get("FLARE_SHARE_DIR", Path.home() / "Pictures" / "Flare"))


def save_share_image(data_url: str, name: str) -> dict:
    prefix = "data:image/png;base64,"
    if not data_url.startswith(prefix):
        raise ValueError("expected a PNG data URL")
    png = base64.b64decode(data_url[len(prefix):], validate=True)
    if not png.startswith(b"\x89PNG") or len(png) > 15_000_000:
        raise ValueError("not a PNG image")
    safe = re.sub(r"[^A-Za-z0-9._-]+", "-", name).strip("-.")[:80] or "landing"
    folder = share_dir()
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{safe}.png"
    path.write_bytes(png)
    return {"path": str(path), "folder": str(folder), "can_open": sys.platform == "win32"}


def _first_tip_obj(rep: dict) -> Optional[dict]:
    tips = rep.get("coaching") or []
    return next((t for t in tips if t["level"] != "good"), None) or (tips[0] if tips else None)


def _first_tip(rep: dict) -> Optional[str]:
    tips = rep.get("coaching") or []
    tip = next((t for t in tips if t["level"] != "good"), None) or (tips[0] if tips else None)
    return tip["text"] if tip else None


def departure_summary(rep: dict) -> dict:
    lo, rw, rot, cl, f = rep["liftoff"], rep.get("runway") or {}, rep["rotation"], rep["climb"], rep.get("flight") or {}
    return {
        "type": "departure", "id": f"d{rep.get('id')}", "kind": "departure",
        "score": rep["score"]["total"], "grade": rep["score"]["grade"],
        "runway": f"{rw['airport']} {rw['ident']}" if rw else None,
        "vr_kt": rot["vr_kt"], "vlof_kt": lo["ias_kt"], "rotation_rate_dps": rot["rotation_rate_dps"],
        "pitch_at_liftoff_deg": rot["pitch_at_liftoff_deg"], "centerline_ft": rw.get("max_centerline_dev_ft"),
        "headwind_kt": lo["headwind_kt"], "crosswind_kt": lo["crosswind_kt"], "gear_up_s": cl["gear_up_s"],
        "plan": f"<b>{f.get('flight') or f.get('callsign') or ''}</b> {f.get('origin', '')}→{f.get('destination', '')}"
        if f else None, "tip": _first_tip(rep), "tip_obj": _first_tip_obj(rep),
    }


def panel_summary(rep: Optional[dict]) -> Optional[dict]:
    if not rep:
        return None
    if rep.get("type") == "departure":
        return departure_summary(rep)
    t, rw, f = rep["touchdown"], rep.get("runway") or {}, rep.get("flight") or {}
    plan = None
    if f:
        plan = f"<b>{f.get('flight') or f.get('callsign') or ''}</b> {f.get('origin', '')}→{f.get('destination', '')}"
        if f.get("at_destination") and f.get("planned_runway_used") is False:
            plan += f" · planned rwy {f.get('destination_rwy')}"
        elif f.get("landed_at") and not f.get("at_destination"):
            plan += f" · landed at {f.get('landed_at')}"
    score = rep.get("score") or {}
    return {
        "id": rep.get("id") or rep.get("created_at"), "kind": rep["kind"],
        "vs_fpm": t["vs_fpm"], "label": t["label"], "g_peak": t["g_peak"], "ias_kt": t["ias_kt"],
        "pitch_deg": t["pitch_deg"], "headwind_kt": t["headwind_kt"], "crosswind_kt": t["crosswind_kt"],
        "bounces": len(rep.get("bounces") or []),
        "score": score.get("total") if rep["kind"] != "preliminary" else None, "grade": score.get("grade"),
        "runway": f"{rw['airport']} {rw['ident']}" if rw else None,
        "td_distance_ft": rw.get("touchdown_distance_ft"), "centerline_ft": rw.get("centerline_offset_ft"),
        "in_tdz": rw.get("in_tdz"), "plan": plan, "tip": _first_tip(rep), "tip_obj": _first_tip_obj(rep),
    }


def block_times(fb) -> dict:
    """Real (UTC) block times of the flight in progress, for the flight card: {off, on, airborne}."""
    f = fb.flight or {}
    off = f.get("block_off_wall") if f else (fb.taxi_start_wall if fb.taxi_start is not None else None)
    return {"off": off, "on": f.get("block_on_wall"), "airborne": bool(f.get("takeoff")) and not f.get("touchdown")}


def panel_state(engine: "Engine", logbook: Logbook, app=None) -> dict:
    s = engine.last_sample
    rep = engine.last_report
    if rep is None:
        rows = logbook.list(1)
        rep = engine.last_report = logbook.get(rows[0]["id"]) if rows else None
    flight = (app.flight or {}) if app else {}
    return {
        "lang": app.settings.get("language") if app else "auto",
        "status": engine.status, "state": engine.detector.state,
        "live": {"agl_ft": s.agl_ft, "vs_fpm": s.vs_fpm, "ias_kt": s.ias_kt, "g_force": s.g_force,
                 "on_ground": s.on_ground} if s else None,
        "flight": f"{flight.get('flight') or flight.get('callsign')} {flight.get('origin')}→{flight.get('destination')}"
        if flight else None,
        "last": panel_summary(rep),
    }


def host_allowed(host_header: Optional[str], bound: str = "") -> bool:
    """Is this Host header one Flare can be reached by?

    Blocks DNS rebinding: a web page on some public domain that re-points its name at
    127.0.0.1 would otherwise count as Flare's own page. Public DNS names are refused;
    localhost, IP addresses, single-label PC names (MYPC) and mDNS names (mypc.local)
    can't be served by an attacker's DNS, so they're fine (a tablet on the LAN uses those)."""
    if not host_header:
        return True                                 # HTTP/1.0 clients; nothing to rebind
    h = host_header.strip().lower()
    if h.startswith("["):                           # [::1]:8765
        h = h[1:].split("]", 1)[0]
    elif h.count(":") == 1:
        h = h.split(":", 1)[0]
    h = h.rstrip(".")
    if not h:
        return False
    if bound and h == bound.strip().lower():
        return True
    try:
        ipaddress.ip_address(h)
        return True
    except ValueError:
        pass
    return h == "localhost" or h.endswith(".localhost") or "." not in h or h.endswith(".local")


def make_handler(engine: Engine, logbook: Logbook, hub: Hub, app=None, bound: str = ""):
    from .gallery import Gallery
    gallery = Gallery(app.home) if app is not None and getattr(app, "home", None) else None
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def parse_request(self):
            # every method: refuse requests that name a host we can't be (DNS rebinding)
            if not super().parse_request():
                return False
            if not host_allowed(self.headers.get("Host"), bound):
                log.warning("Refused a request for host %r (not this PC)", self.headers.get("Host"))
                self.close_connection = True
                body = b'{"error":"forbidden host"}'
                self.send_response(403)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Connection", "close")
                self.end_headers()
                self.wfile.write(body)
                return False
            return True

        def log_message(self, fmt, *args):  # quiet
            log.debug("%s - " + fmt, self.address_string(), *args)

        def _send(self, code: int, body: bytes, ctype: str, extra: Optional[dict] = None):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            if "Cache-Control" not in (extra or {}):
                self.send_header("Cache-Control", "no-store")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def _json(self, obj, code: int = 200):
            self._send(code, json.dumps(obj).encode(), "application/json")

        def do_GET(self):
            path = self.path.split("?", 1)[0]
            if path in ("/", "/index.html"):
                return self._send(200, (WEB / "index.html").read_bytes(), "text/html; charset=utf-8")
            if path.startswith("/assets/"):
                name = path[len("/assets/"):]
                f = WEB / "assets" / name
                if "/" in name or "\\" in name or name.startswith(".") or not f.is_file():
                    return self._json({"error": "not found"}, 404)
                ctype = {"png": "image/png", "svg": "image/svg+xml", "ico": "image/x-icon"}.get(name.rsplit(".", 1)[-1],
                                                                                              "application/octet-stream")
                return self._send(200, f.read_bytes(), ctype, {"Cache-Control": "max-age=86400"})
            if path.startswith(("/js/", "/css/")):
                # the app page's scripts and styles (no-store, like the page, so an update is picked up at once)
                folder, name = path[1:].split("/", 1)
                f = WEB / folder / name
                ext = ".js" if folder == "js" else ".css"
                if "/" in name or "\\" in name or name.startswith(".") or not name.endswith(ext) or not f.is_file():
                    return self._json({"error": "not found"}, 404)
                ctype = "text/javascript; charset=utf-8" if folder == "js" else "text/css; charset=utf-8"
                return self._send(200, f.read_bytes(), ctype)
            if path == "/i18n.js":
                return self._send(200, (WEB / "i18n.js").read_bytes(), "text/javascript; charset=utf-8")
            if path == "/panel":
                return self._send(200, (WEB / "panel.html").read_bytes(), "text/html; charset=utf-8")
            if path == "/api/ping":
                return self._send(200, b'{"ok":true}', "application/json", {"Access-Control-Allow-Origin": "*"})
            if path == "/api/panel":
                return self._send(200, json.dumps(panel_state(engine, logbook, app)).encode(),
                                  "application/json", {"Access-Control-Allow-Origin": "*"})
            if path == "/stream":
                return self._send(200, (WEB / "stream.html").read_bytes(), "text/html; charset=utf-8")
            if path == "/splash":
                return self._send(200, (WEB / "splash.html").read_bytes(), "text/html; charset=utf-8")
            if path == "/api/startup":
                st = dict(getattr(app, "startup", None) or {}) if app else {}
                st.update({"version": __version__, "lang": app.settings.get("language") if app else "auto"})
                return self._json(st)
            if path == "/overlay":
                return self._send(200, (WEB / "overlay.html").read_bytes(), "text/html; charset=utf-8")
            if path == "/api/status":
                s = engine.last_sample
                return self._json({"status": engine.status, "state": engine.detector.state,
                                   "sample": s.to_dict() if s else None, "stats": logbook.stats(),
                                   "runways": len(engine.detector.runways or [])})
            if path == "/api/landings":
                return self._json(logbook.list())
            if path == "/api/achievements":
                if not engine.achievements:
                    return self._json({"earned": 0, "total": 0, "items": []})
                return self._json(engine.achievements.summary())
            if path == "/api/app":
                return self._json(app.info() if app else {"version": __version__, "update": None})
            if path == "/api/missed":
                q = urllib.parse.parse_qs(self.path.partition("?")[2])
                from .missed import pick
                icao = re.sub(r"[^A-Z0-9]", "", q.get("icao", [""])[0].upper())[:4]
                res = engine.missed.get(icao) if engine.missed is not None else {"icao": icao, "approaches": [], "source": None}
                rwy = q.get("rwy", [None])[0]
                p = pick(res["approaches"], rwy)
                # the decision altitude: the runway threshold's elevation + 200 ft, the standard CAT I decision height
                ident = (rwy or "").upper().removeprefix("RW") or (p or {}).get("runway")
                ends = [e for e in engine.detector.runways.ends if e.airport == res["icao"]] if res["icao"] else []
                exact = [e.elevation_ft for e in ends if e.ident == ident and e.elevation_ft is not None]
                every = [e.elevation_ft for e in ends if e.elevation_ft is not None]
                thr = round(exact[0]) if exact else round(sum(every) / len(every)) if every else None
                return self._json({k: res[k] for k in ("icao", "approaches", "source")}
                                  | {"pick": p, "runway": ident or None, "thr_elev_ft": thr,
                                     "da_ft": thr + 200 if thr is not None else None})
            if path == "/api/procedures":
                # an airport's STARs (runways, transitions) and approaches (VIAs) for the arrival form's lists
                q = urllib.parse.parse_qs(self.path.partition("?")[2])
                from .procedures import summary
                icao = re.sub(r"[^A-Z0-9]", "", q.get("icao", [""])[0].upper())[:4]
                res = engine.procedures.get(icao) if engine.procedures is not None else {"icao": icao, "stars": [], "approaches": [], "source": None}
                return self._json({"icao": res["icao"], "source": res["source"], "cycle": res.get("cycle"), "why": res.get("why") or None}
                                  | summary(res, q.get("rwy", [None])[0]))
            if path == "/api/scenery":
                sc = getattr(app, "scenery", None) if app else None
                return self._json(sc.info() if sc is not None else {"status": "off", "packages": [], "airports": {},
                                                                     "n_airports": 0, "scanned_at": None})
            if path == "/api/changelog":
                from . import changelog
                q = urllib.parse.parse_qs(self.path.partition("?")[2])
                entries = changelog.load()
                since = q.get("since", [None])[0]
                if since is not None:
                    entries = changelog.since(entries, since, __version__)
                return self._json({"current": __version__, "entries": entries})
            if path == "/api/live":
                q = urllib.parse.parse_qs(self.path.partition("?")[2])
                since = q.get("since", [None])[0]
                s = engine.last_sample
                return self._json({"sample": s.to_dict() if s else None, "status": engine.status,
                                   "state": engine.detector.state,
                                   "trail": engine.live.snapshot(float(since) if since else None),
                                   "plan": (app.flight or {}).get("route_points") if app else None,
                                   "procedures": (app.flight or {}).get("procedures") if app else None,
                                   "diversion": app.diversion if app else None, "paused": engine.paused,
                                   "landings": engine.live.landings_snapshot(), "trail_gen": engine.live.gen,
                                   "block": block_times(engine.flights)})
            if path == "/api/routes":
                from .efb import airport_position
                rows = logbook.query_all("""SELECT origin, destination, COUNT(*) AS n FROM flights
                    WHERE origin IS NOT NULL AND destination IS NOT NULL AND origin != destination GROUP BY origin, destination""")
                spy = engine.networks.vatspy() if engine.networks is not None else None
                pos, out = {}, []
                for r in rows:
                    for icao in (r["origin"], r["destination"]):
                        if icao not in pos:
                            pos[icao] = airport_position(engine.detector.runways, icao, spy)
                    a, b = pos[r["origin"]], pos[r["destination"]]
                    if a and b:
                        out.append({"from": r["origin"], "to": r["destination"], "n": r["n"], "a": a, "b": b})
                return self._json({"routes": out})
            if path == "/api/efb":
                from .efb import hangar
                return self._json({"flight": app.flight if app else None, "diversion": app.diversion if app else None,
                                   "hangar": hangar(logbook), "sim": engine.sim_name})
            if path == "/api/simbrief/ofp":
                return self._json({"ofp": app.ofp() if app else None})
            if path == "/api/efb/metar":
                q = urllib.parse.parse_qs(self.path.partition("?")[2])
                if engine.metars is None:
                    from .efb import Metars
                    engine.metars = Metars()
                return self._json(engine.metars.get((q.get("ids", [""])[0]).split(",")))
            if path == "/api/saves":
                if engine.autosaver is None:
                    return self._json({"saves": [], "error": "not available"})
                return self._json(engine.autosaver.all())
            if path == "/api/premium":
                if engine.premium is None:
                    return self._json({"error": "not available", "active": False})
                if not engine.premium.updated and not engine.premium.error:
                    engine.premium.refresh()
                return self._json(engine.premium.info())
            if path == "/api/teams":
                if engine.teams is None:
                    return self._json({"teams": [], "error": "Teams aren't available here"})
                q = urllib.parse.parse_qs(self.path.partition("?")[2])
                return self._json(engine.teams.mine(fresh="fresh" in q))
            if path == "/api/friends" or path.startswith("/api/friends/"):
                if engine.friends is None:
                    return self._json({"error": "Friends aren't available here", "friends": [], "requests": []})
                q = {k: v[0] for k, v in urllib.parse.parse_qs(self.path.partition("?")[2]).items()}
                if path == "/api/friends":
                    d = engine.friends.status()
                    if "seen" in q:                       # the Friends page is open: clear the badge
                        engine.friends.mark_seen()
                    return self._json(d)
                if path == "/api/friends/pending":
                    return self._json(engine.friends.pending())
                fid = q.get("fid", "")
                if not (fid.isdigit() and len(fid) == 8):
                    return self._json({"error": "bad Flare ID"}, 400)
                if path == "/api/friends/profile":
                    return self._json(engine.friends.friend_profile(int(fid)))
                if path == "/api/friends/profile/img":
                    slot, ver = q.get("slot", ""), q.get("v", "")
                    if slot not in ("avatar", "background", "shot1", "shot2", "shot3") or not re.fullmatch(r"[a-z0-9]{1,24}", ver):
                        return self._json({"error": "not found"}, 404)
                    raw = engine.friends.friend_image(int(fid), slot, ver)
                    from .gallery import CTYPE, MAGIC
                    ext = next((e for e, heads in MAGIC.items() if raw and any(raw.startswith(h) for h in heads)), None)
                    if not ext:
                        return self._json({"error": "not found"}, 404)
                    return self._send(200, raw, CTYPE[ext], {"Cache-Control": "private, max-age=86400"})
                if path == "/api/friends/flights":
                    try:
                        offset = max(0, int(q.get("offset", 0)))
                    except ValueError:
                        offset = 0
                    return self._json(engine.friends.flights(int(fid), offset))
                if path == "/api/friends/flight":
                    return self._json(engine.friends.flight(int(fid), q.get("uid", "")))
                return self._json({"error": "not found"}, 404)
            if path in ("/api/leaderboard", "/api/leaderboard/me"):
                if engine.leaderboard is None:
                    return self._json({"error": "not available", "rows": []}, 404)
                q = {k: v[0] for k, v in urllib.parse.parse_qs(self.path.partition("?")[2]).items()}
                period, sort = q.get("period", "month"), q.get("sort", "time")
                if path.endswith("/me"):
                    return self._json(engine.leaderboard.me(period, sort))
                try:
                    limit, offset = int(q.get("limit", 25)), int(q.get("offset", 0))
                except ValueError:
                    return self._json({"error": "bad paging"}, 400)
                return self._json(engine.leaderboard.board(q.get("board", "users"), period, sort, limit, offset))
            if path == "/api/ground/taxi":
                if engine.ground is None:
                    return self._json({"error": "not found"}, 404)
                q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
                try:
                    lat, lon = float(q.get("lat", [""])[0]), float(q.get("lon", [""])[0])
                except ValueError:
                    return self._json({"error": "bad position"}, 400)
                if not (-85 <= lat <= 85 and -180 <= lon <= 180):
                    return self._json({"error": "bad position"}, 400)
                s = engine.last_sample
                start = None
                if s is not None and s.on_ground and abs(s.lat - lat) < 0.1 and abs(s.lon - lon) < 0.15:
                    start, lat, lon = [s.lat, s.lon], s.lat, s.lon      # from where you are
                return self._json(engine.ground.taxi_route(q.get("route", [""])[0][:200], lat, lon, start))
            if path.startswith("/api/ground/"):
                parts = path.split("/")[3:]
                if engine.ground is None or len(parts) != 2 or not all(x.isdigit() for x in parts):
                    return self._json({"error": "not found"}, 404)
                try:
                    return self._json(engine.ground.tile(int(parts[0]), int(parts[1])))
                except ValueError:
                    return self._json({"error": "bad tile"}, 400)
            if path.startswith("/api/airport/") and path.endswith("/details"):
                from .airportinfo import details
                icao = re.sub(r"[^A-Z0-9]", "", urllib.parse.unquote(path.split("/")[3]).upper())[:4]
                return self._json(details(engine, icao))
            if path.startswith("/api/airport/") and path.endswith("/brief"):
                from .airportinfo import brief
                icao = re.sub(r"[^A-Z0-9]", "", urllib.parse.unquote(path.split("/")[3]).upper())[:4]
                return self._json(brief(engine, icao))
            if path.startswith("/api/airport/") and path.endswith("/runways"):
                icao = re.sub(r"[^A-Z0-9]", "", urllib.parse.unquote(path.split("/")[3]).upper())[:4]
                ends = [e for e in engine.detector.runways.ends if e.airport == icao] if icao else []
                s = engine.last_sample
                return self._json({"icao": icao, "runways": [
                    {"ident": e.ident, "length_ft": round(e.length_ft), "heading": round(e.heading),
                     "lat": round(e.lat, 6), "lon": round(e.lon, 6)} for e in sorted(ends, key=lambda e: e.ident)],
                    "wind": {"dir": round(s.wind_dir_deg), "kt": round(s.wind_kt)} if s and s.on_ground else None})
            if path.startswith("/api/airport/"):
                from .efb import airport_position
                icao = re.sub(r"[^A-Z0-9]", "", urllib.parse.unquote(path.rsplit("/", 1)[1]).upper())[:4]
                spy = engine.networks.vatspy() if engine.networks is not None else None
                pos = airport_position(engine.detector.runways, icao, spy) if icao else None
                return self._json({"icao": icao, "lat": pos[0], "lon": pos[1]} if pos else {"error": "unknown airport"})
            if path == "/api/events":
                if engine.networks is None:
                    return self._json({"events": [], "error": "not available"})
                return self._json(engine.networks.events())
            if path == "/api/net/me":
                if engine.online is None:
                    return self._json({"error": "not available"}, 404)
                return self._json(engine.online.status())
            if path == "/api/net/route":
                if engine.networks is None or app is None:
                    return self._json({"error": "not available"}, 404)
                q = urllib.parse.parse_qs(self.path.partition("?")[2])
                net = (q.get("net") or [""])[0]
                if net not in ("vatsim", "ivao"):
                    return self._json({"error": "unknown network"}, 404)
                f = app.flight or {}
                if not f.get("origin") or not f.get("destination"):
                    return self._json({"items": [], "network": net, "error": "Plan a flight to see the ATC on your route"})
                s = engine.last_sample
                pos = [s.lat, s.lon] if s is not None else None
                pts = [p for p in f.get("route_points") or [] if len(p) >= 3]
                dest = f["destination"]
                dv = app.diversion
                if dv and dv.get("lat") is not None:   # diverting: from here (or the origin) to the new airport
                    dest = dv.get("icao") or dest
                    frm = pos or (pts[0][1:3] if pts else None)
                    pts = [["", *frm], [dest, dv["lat"], dv["lon"]]] if frm else []
                if len(pts) < 2:
                    return self._json({"items": [], "network": net, "error": "Your plan has no route to follow"})
                try:
                    cruise = re.sub(r"[^0-9]", "", str(f.get("cruise_alt") or ""))
                    return self._json(engine.networks.route_atc(
                        net, pts, f["origin"], dest, pos, bool(s and s.on_ground),
                        float(cruise) if cruise else None, s.alt_ft if s is not None else None))
                except Exception:
                    log.exception("Route ATC failed")
                    return self._json({"items": [], "network": net, "error": "Couldn't work out the ATC on your route"})
            if path == "/api/net/photo":                  # another pilot's aircraft, for their flight card
                q = urllib.parse.parse_qs(self.path.partition("?")[2])
                ph = engine.presence.photo((q.get("reg") or [""])[0]) if engine.presence else None
                return self._json({"photo": ph})
            if path.startswith("/api/net/"):
                net = path.rsplit("/", 1)[1]
                parts = path.split("/")                   # /api/net/<net>[/trail|route/<callsign or id>]
                if len(parts) == 6 and parts[4] == "route":    # their filed route to the destination, as points
                    net, who = parts[3], urllib.parse.unquote(parts[5])
                    src = engine.presence if net == "flare" else engine.networks
                    filed = src.filed(who) if net == "flare" and src else src.filed(net, who) if src else None
                    if not filed or engine.routeplans is None:
                        return self._json({"points": [], "fixes": 0, "route": "", "source": None})
                    apts = engine.networks.vatspy().airports if engine.networks is not None else {}
                    end = lambda icao: (apts[icao][0], apts[icao][1], icao) if icao in apts else None  # noqa: E731
                    return self._json(engine.routeplans.get(filed["route"], end(filed["dep"]), end(filed["arr"])))
                if len(parts) == 6 and parts[4] == "trail":
                    net, who = parts[3], urllib.parse.unquote(parts[5])
                    if net == "flare":
                        tr = engine.presence.trail(who) if engine.presence else None
                    else:
                        tr = engine.networks.trail(net, who) if engine.networks else None
                    return self._json({"trail": tr or []})
                if net == "flare":
                    if engine.presence is None:
                        return self._json({"error": "not available"}, 404)
                    return self._json(engine.presence.online())
                if engine.networks is None:
                    return self._json({"error": "not available"}, 404)
                try:
                    return self._json(engine.networks.with_trails(net))
                except ValueError:
                    return self._json({"error": "unknown network"}, 404)
            if path.startswith("/vendor/leaflet/"):
                name = path.rsplit("/", 1)[1]
                f = WEB / "vendor" / "leaflet" / name
                if name not in ("leaflet.js", "leaflet.css") or not f.is_file():
                    return self._json({"error": "not found"}, 404)
                ctype = "text/javascript; charset=utf-8" if name.endswith(".js") else "text/css; charset=utf-8"
                return self._send(200, f.read_bytes(), ctype, {"Cache-Control": "max-age=86400"})
            if path == "/api/bests":
                from .insights import bests_summary
                return self._json(bests_summary(logbook))
            if path == "/api/trends":
                from .insights import weekly_trends
                return self._json(weekly_trends(logbook))
            if path == "/api/backup":
                if not self._local():
                    return self._json({"error": "forbidden"}, 403)
                from .insights import make_backup
                data = make_backup(Path(logbook.path).parent, Path(logbook.path))
                name = f"flare-backup-{time.strftime('%Y%m%d-%H%M')}.zip"
                return self._send(200, data, "application/zip", {"Content-Disposition": f'attachment; filename="{name}"'})
            if path == "/api/hangar":
                active = (app.flight or {}) if app else {}
                return self._json({"aircraft": engine.hangar.list(), "active_id": active.get("hangar_id"),
                                   "active_reg": active.get("registration") or "", "paused": engine.paused})
            if path.startswith("/api/hangar/") and path.rsplit("/", 1)[1].isdigit():
                a = engine.hangar.detail(int(path.rsplit("/", 1)[1]))
                return self._json(a) if a else self._json({"error": "not found"}, 404)
            if path == "/api/trash":
                return self._json({"items": logbook.list_trash()})
            if path == "/api/gallery":
                if gallery is None:
                    return self._json({"shots": [], "background": None, "avatar": None})
                if engine.mapshots is not None and any(x.get("map_id") for x in gallery.list()):
                    def likes():                         # your screenshots' likes on the map, for next time
                        got = engine.mapshots.likes()
                        if got:
                            gallery.set_likes(got)
                    threading.Thread(target=likes, daemon=True).start()
                return self._json(gallery.info())
            if path == "/api/map/shots":
                if engine.mapshots is None:
                    return self._json({"shots": [], "error": "not available"})
                return self._json(engine.mapshots.list())
            if path == "/api/map/here":
                pos = engine.mapshots.position() if engine.mapshots is not None else None
                return self._json({"pos": pos, "available": engine.mapshots is not None and engine.mapshots.enabled,
                                   "sharing": bool(app.settings.get("share_position")) if app is not None else False})
            m = re.fullmatch(r"/api/map/shot/([0-9a-f]{12})/(thumb|full)", path)
            if m:
                raw = engine.mapshots.image(m[1], m[2]) if engine.mapshots is not None else None
                from .gallery import CTYPE, MAGIC
                ext = next((e for e, heads in MAGIC.items() if raw and any(raw.startswith(h) for h in heads)), None)
                if not ext or raw is None:
                    return self._json({"error": "not found"}, 404)
                return self._send(200, raw, CTYPE[ext], {"Cache-Control": "private, max-age=86400"})
            m = re.fullmatch(r"/api/(gallery|profile)/([a-z0-9]{1,24})", path)
            if m and gallery is not None:
                f = gallery.shot_file(m[2]) if m[1] == "gallery" else gallery.image_file(m[2])
                if not f:
                    return self._json({"error": "not found"}, 404)
                return self._send(200, f[0].read_bytes(), f[1], {"Cache-Control": "private, max-age=31536000, immutable"})
            if path == "/api/tags":
                return self._json({"tags": logbook.all_tags()})
            if path == "/api/flights":
                return self._json(logbook.list_flights())
            if path == "/api/logbook":
                return self._json(logbook.logbook_entries())
            if path == "/api/flights/routes":
                return self._json({"routes": logbook.flight_routes()})
            if path == "/api/flights/route-history":
                q = {k: v[0] for k, v in urllib.parse.parse_qs(self.path.partition("?")[2]).items()}
                return self._json(logbook.route_history(q.get("from", ""), q.get("to", "")))
            if path == "/api/import/template.csv":
                from .importer import TEMPLATE
                return self._send(200, TEMPLATE.encode(), "text/csv",
                                  {"Content-Disposition": 'attachment; filename="flare-import-template.csv"'})
            if path == "/api/flights/stats":
                return self._json(logbook.flight_stats())
            if path == "/api/flights.csv":
                return self._send(200, logbook.export_flights_csv().encode(), "text/csv",
                                  {"Content-Disposition": 'attachment; filename="flights.csv"'})
            m = re.fullmatch(r"/api/flights/(\d+)/times", path)
            if m:
                rep = logbook.get_flight(int(m[1]))
                if not rep:
                    return self._json({"error": "not found"}, 404)
                from .flights import clock_times
                land = logbook.get(rep["landing_id"]) if rep.get("landing_id") else None
                return self._json({"clock": clock_times(rep, (land or {}).get("created_at") or rep.get("created_at")),
                                   "fuel_used_lb": (rep.get("fuel") or {}).get("block_lb"),
                                   "remaining_lb": (rep.get("fuel") or {}).get("remaining_lb")})
            if path.startswith("/api/flights/"):
                tail = path.rsplit("/", 1)[1]
                if tail == "latest":
                    rows = logbook.list_flights(1)
                    rep = logbook.get_flight(rows[0]["id"]) if rows else None
                else:
                    rep = logbook.get_flight(int(tail)) if tail.isdigit() else None
                return self._json(rep) if rep else self._json({"error": "not found"}, 404)
            if path == "/api/departures.csv":
                return self._send(200, logbook.export_departures_csv().encode(), "text/csv",
                                  {"Content-Disposition": 'attachment; filename="departures.csv"'})
            if path == "/api/departures":
                return self._json(logbook.list_departures())
            if path == "/api/departures/stats":
                return self._json(logbook.departure_stats())
            if path.startswith("/api/departures/"):
                tail = path.rsplit("/", 1)[1]
                if tail == "latest":
                    rows = logbook.list_departures(1)
                    rep = logbook.get_departure(rows[0]["id"]) if rows else None
                    if not rep:
                        return self._json({"error": "No departures logged yet"}, 404)
                else:
                    rep = logbook.get_departure(int(tail)) if tail.isdigit() else None
                if rep and engine.achievements:
                    rep["badges_earned"] = engine.achievements.for_report("departure", rep["id"])
                return self._json(rep) if rep else self._json({"error": "not found"}, 404)
            if path.startswith("/api/landings/"):
                tail = path.rsplit("/", 1)[1]
                if tail == "latest":
                    rows = logbook.list(1)
                    rep = logbook.get(rows[0]["id"]) if rows else None
                else:
                    rep = logbook.get(int(tail)) if tail.isdigit() else None
                if rep and engine.achievements:
                    rep["badges_earned"] = engine.achievements.for_report("landing", rep["id"])
                if rep and (rep.get("flight") or {}).get("overweight") and not rep.get("overweight_why"):
                    from .overweight import backfill
                    fl = logbook.flight_of_landing(rep["id"])
                    backfill(rep, logbook.get_departure(fl["departure_id"]) if fl and fl.get("departure_id") else None, fl)
                return self._json(rep) if rep else self._json({"error": "not found"}, 404)
            if path == "/api/export.csv":
                return self._send(200, logbook.export_csv().encode(), "text/csv",
                                  {"Content-Disposition": 'attachment; filename="landings.csv"'})
            if path == "/events":
                return self._sse()
            self._json({"error": "not found"}, 404)

        def _local(self) -> bool:
            return self.client_address[0] in ("127.0.0.1", "::1")

        def _trusted(self) -> bool:
            # Mutating calls only from this PC, and only with a custom header (which
            # browsers won't send cross-site without a CORS preflight we never grant).
            return self.client_address[0] in ("127.0.0.1", "::1") and self.headers.get("X-Flare") == "1"

        def _guarded(self, fn):
            # an unexpected error answers with JSON instead of dropping the connection, so the page can say what went wrong
            try:
                return fn()
            except (BrokenPipeError, ConnectionResetError):
                raise
            except Exception as e:
                log.exception("%s %s failed", self.command, self.path)
                try:
                    return self._json({"error": f"Something went wrong: {e}"}, 500)
                except Exception:
                    pass

        def do_POST(self):
            return self._guarded(self._do_post)

        def do_DELETE(self):
            return self._guarded(self._do_delete)

        def _do_post(self):
            path = self.path.split("?", 1)[0]
            length = int(self.headers.get("Content-Length") or 0)
            if length > 150_000_000:
                return self._json({"error": "too large"}, 413)
            body = self.rfile.read(length) if length else b""
            if not self._trusted():
                return self._json({"error": "forbidden"}, 403)
            if app is None:
                return self._json({"error": "not available"}, 404)
            if path == "/api/open":
                # open a web page in the user's browser (checkout, billing portal, public profile)
                try:
                    url = str(json.loads(body or b"{}").get("url") or "")
                except ValueError:
                    url = ""
                host = urllib.parse.urlparse(url).hostname or ""
                allowed = ("github.com", "www.simbrief.com", "dispatch.simbrief.com", "my.vatsim.net", "fpl.ivao.aero", "www.ivao.aero", "pilotedge.net",
                           "www.pilotedge.net", "www.planespotters.net")
                bookmarks = [b.rsplit("|", 1)[-1].strip() for b in (app.settings.get("bookmarks") or "").splitlines()]
                if not url.startswith("https://") or not (host.endswith("lemonsqueezy.com") or host.endswith("workers.dev")
                                                         or host in allowed or url in bookmarks):
                    return self._json({"error": "not allowed"}, 400)
                import webbrowser
                webbrowser.open(url)
                return self._json({"ok": True})
            if path == "/api/efb/divert":
                try:
                    icao = str(json.loads(body or b"{}").get("icao") or "").upper().strip()
                except ValueError:
                    return self._json({"error": "bad json"}, 400)
                if not icao:
                    app.diversion = None
                    return self._json({"ok": True, "diversion": None})
                from .efb import airport_position
                spy = engine.networks.vatspy() if engine.networks is not None else None
                pos = airport_position(engine.detector.runways, icao, spy)
                if not pos:
                    return self._json({"error": f"Couldn't find {icao}"})
                app.diversion = {"icao": icao, "lat": round(pos[0], 5), "lon": round(pos[1], 5)}
                log.info("Diverting to %s", icao)
                return self._json({"ok": True, "diversion": app.diversion})
            if path == "/api/flight/manual":
                try:
                    data = json.loads(body or b"{}")
                except ValueError:
                    return self._json({"error": "bad json"}, 400)
                spy = engine.networks.vatspy() if engine.networks is not None else None
                return self._json(app.set_manual_flight(data, engine.detector.runways, spy, routeplans=engine.routeplans))
            if path == "/api/plan/parse":
                # a flight plan file or a typed route, read into the Plan your flight form (nothing is set yet)
                try:
                    data = json.loads(body or b"{}")
                except ValueError:
                    return self._json({"error": "bad json"}, 400)
                from .planfile import parse_plan, parse_text_route
                if not isinstance(data, dict):
                    return self._json({"error": "bad json"}, 400)
                if data.get("name") is not None:
                    r = parse_plan(str(data.get("name") or ""), str(data.get("text") or ""))
                else:
                    r = parse_text_route(str(data.get("text") or "")[:4000])
                    if not r["origin"] and not r["destination"] and not r["route"]:
                        r = {"error": "Type a route, e.g. EGLL CPT UL9 KONAN EIDW"}
                return self._json(r, 400 if r.get("error") else 200)
            if path == "/api/flight/schedule":
                try:
                    data = json.loads(body or b"{}")
                except ValueError:
                    return self._json({"error": "bad json"}, 400)
                r = app.set_schedule(data if isinstance(data, dict) else {})
                return self._json({**r, **app.info()} if r.get("ok") else r, 200 if r.get("ok") else 400)
            if path == "/api/flight/aircraft":
                try:
                    data = json.loads(body or b"{}")
                except ValueError:
                    return self._json({"error": "bad json"}, 400)
                r = app.set_aircraft(data if isinstance(data, dict) else {})
                if not r.get("ok"):
                    return self._json(r, 400)
                engine.aircraft_changed(app.flight)
                return self._json({**r, **app.info()})
            if path in ("/api/flight/procedures", "/api/flight/departure"):
                try:
                    data = json.loads(body or b"{}")
                except ValueError:
                    return self._json({"error": "bad json"}, 400)
                r = app.set_procedures(data, engine.detector.runways, airac=engine.procedures)
                return self._json({**r, **app.info()} if r.get("ok") else r, 200 if r.get("ok") else 400)
            if path == "/api/live/clear":
                engine.live.clear()
                if engine.resume is not None:
                    engine.resume.discard()
                return self._json({"ok": True})
            if path == "/api/flight/end":
                # finish the flight now: log it if it has a landing, and clear the plan either way
                if time.time() - engine.last_sample_wall > 5:
                    engine.end_flight_now()             # no sim data coming: the engine thread won't pick it up
                else:
                    engine.end_requested = True
                app.diversion = None
                app.clear_flight()
                engine.live.clear()                     # the flight is over: its trail goes, logged or not
                if engine.resume is not None:
                    engine.resume.discard()             # and a saved one isn't put back later
                return self._json(app.info())
            m = re.fullmatch(r"/api/flights/(\d+)/times", path)
            if m:
                try:
                    data = json.loads(body or b"{}")
                except ValueError:
                    return self._json({"error": "bad json"}, 400)
                fid = int(m[1])
                rep = logbook.get_flight(fid)
                if not rep:
                    return self._json({"error": "not found"}, 404)
                from .flights import edit_times
                old_min = engine.hangar._flight_minutes(fid)
                r = edit_times(rep, data if isinstance(data, dict) else {})
                if r.get("error"):
                    return self._json(r, 400)
                logbook.update_flight(fid, rep)
                ac = engine.hangar.retime(fid, old_min)
                if engine.friends is not None:
                    threading.Thread(target=engine.friends.reshare, args=(fid,), daemon=True).start()
                log.info("Flight #%s times edited: %s min block", fid, rep["times"]["block_min"])
                return self._json({"ok": True, "flight": logbook.get_flight(fid), "aircraft": ac})
            m = re.fullmatch(r"/api/flights/(\d+)/tags", path)
            if m:
                try:
                    data = json.loads(body or b"{}")
                except ValueError:
                    return self._json({"error": "bad json"}, 400)
                tags = logbook.set_tags(int(m[1]), (data or {}).get("tags") if isinstance(data, dict) else None)
                if tags is None:
                    return self._json({"error": "not found"}, 404)
                return self._json({"ok": True, "tags": tags})
            m = re.fullmatch(r"/api/hangar/(\d+)/move", path)
            if m:
                try:
                    data = json.loads(body or b"{}")
                    to = int(data.get("to"))
                    ids = data.get("flight_ids")
                    ids = None if ids is None else [int(i) for i in ids]
                except (ValueError, TypeError, AttributeError):
                    return self._json({"error": "bad request"}, 400)
                r = engine.hangar.move_flights(int(m[1]), to, ids)
                if r.get("error"):
                    return self._json(r, 400)
                log.info("Moved %d flights from aircraft #%s to #%s", r["moved"], m[1], to)
                return self._json(r)
            if path == "/api/import/flights":
                # a CSV file of flights from another logbook: previewed first, then imported with commit
                try:
                    data = json.loads(body or b"{}")
                    text = str(data.get("csv") or "")
                except (ValueError, AttributeError):
                    return self._json({"error": "bad json"}, 400)
                from . import importer
                if len(text.encode("utf-8", "ignore")) > importer.MAX_BYTES:
                    return self._json({"error": "That file is too big (20 MB at most)"}, 413)
                opts = data.get("options") if isinstance(data.get("options"), dict) else {}
                spy = engine.networks.vatspy() if engine.networks is not None else None
                index: dict = {}
                for e in getattr(engine.detector.runways, "ends", []) or []:
                    index.setdefault(e.airport, []).append((e.lat, e.lon))

                def position(icao):
                    pts = index.get(icao)
                    if pts:
                        return sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
                    a = (getattr(spy, "airports", None) or {}).get(icao) if spy is not None else None
                    return (a[0], a[1]) if a else None
                r = importer.run(logbook, text, opts, commit=bool(data.get("commit")), hangar=engine.hangar,
                                 position=position)
                if r.get("imported"):
                    log.info("Imported %d flights from a CSV file", r["imported"])
                return self._json(r, 400 if r.get("error") else 200)
            if path in ("/api/trash/restore", "/api/trash/purge"):
                try:
                    data = json.loads(body or b"{}")
                    kind = str(data.get("kind") or "")
                    rid = None if kind == "all" else int(data.get("id"))
                except (ValueError, TypeError, AttributeError):
                    return self._json({"error": "bad request"}, 400)
                if path.endswith("/purge"):
                    if kind != "all" and kind not in ("flight", "landing", "departure"):
                        return self._json({"error": "bad request"}, 400)
                    return self._json({"ok": True, "purged": logbook.purge_trash(kind, rid)})
                if rid is None:
                    return self._json({"error": "bad request"}, 400)
                rep = logbook.restore(kind, rid)
                if rep is None:
                    return self._json({"error": "not found"}, 404)
                if kind == "flight" and engine.friends is not None:      # friends see it again
                    threading.Thread(target=engine.friends.reshare, args=(rid,), daemon=True).start()
                return self._json({"ok": True, "kind": kind, "id": rid})
            if path.startswith("/api/hangar/") and path.endswith("/photo"):
                part = path.split("/")[3]
                if not part.isdigit():
                    return self._json({"error": "not found"}, 404)
                try:
                    data = json.loads(body or b"{}")
                except ValueError:
                    return self._json({"error": "bad json"}, 400)
                if isinstance(data.get("reply"), dict):
                    # Planespotters' answer as Flare's window got it (it turns Flare's own requests away)
                    a = engine.hangar.photo_from_reply(int(part), data["reply"])
                elif data.get("browser_error"):
                    a = engine.hangar.photo_failed(int(part), str(data["browser_error"]))
                else:
                    a = engine.hangar.fill_photo(int(part), force=True)       # "Look again"
                return self._json({"ok": True, "aircraft": a} if a else {"error": "not found"}, 200 if a else 404)
            if path == "/api/hangar":
                try:
                    data = json.loads(body or b"{}")
                except ValueError:
                    return self._json({"error": "bad json"}, 400)
                return self._json(engine.hangar.save(data))
            if path == "/api/map/shot":
                # a screenshot from the map: into your gallery, tagged with where your aircraft is, and (share) onto
                # the map for other Flare pilots
                if gallery is None:
                    return self._json({"error": "not available"}, 404)
                try:
                    data = json.loads(body or b"{}")
                except ValueError:
                    return self._json({"error": "bad json"}, 400)
                if not isinstance(data, dict):
                    return self._json({"error": "bad request"}, 400)
                pos = engine.mapshots.position() if engine.mapshots is not None else None
                caption = str(data.get("caption") or "")
                r = gallery.add(data.get("data"), data.get("flight_id"), caption, pos=pos)
                if r.get("error"):
                    return self._json(r, 400)
                out = {"ok": True, "shot": r["shot"], "on_map": None}
                if data.get("share"):
                    if pos is None:
                        out["map_error"] = "Your aircraft's position isn't known (is the simulator connected?)"
                    elif engine.mapshots is None:
                        out["map_error"] = "Screenshots on the map aren't available here"
                    else:
                        m2 = engine.mapshots.share(pos, str(data.get("thumb") or ""), str(data.get("web") or ""), caption)
                        if m2.get("ok"):
                            gallery.set_map(r["shot"]["id"], m2["id"])
                            out["on_map"] = m2.get("shot") or {"id": m2["id"]}
                            out["shot"] = gallery.get(r["shot"]["id"]) or out["shot"]
                        else:
                            out["map_error"] = m2.get("error") or "Couldn't put it on the map"
                return self._json(out)
            m = re.fullmatch(r"/api/map/shot/([0-9a-f]{12})/like", path)
            if m:
                if engine.mapshots is None:
                    return self._json({"error": "not available"}, 404)
                try:
                    data = json.loads(body or b"{}")
                except ValueError:
                    return self._json({"error": "bad json"}, 400)
                r = engine.mapshots.like(m[1], bool((data or {}).get("like", True)))
                return self._json(r, 400 if r.get("error") else 200)
            m = re.fullmatch(r"/api/(gallery|profile)(?:/([a-z0-9]{1,24}))?", path)
            if m and path != "/api/profile/share":
                if gallery is None:
                    return self._json({"error": "not available"}, 404)
                try:
                    data = json.loads(body or b"{}")
                except ValueError:
                    return self._json({"error": "bad json"}, 400)
                if not isinstance(data, dict):
                    return self._json({"error": "bad request"}, 400)
                if m[1] == "gallery" and not m[2]:              # upload a screenshot
                    r = gallery.add(data.get("data"), data.get("flight_id"), data.get("caption") or "")
                elif m[1] == "gallery":                          # caption, flight, top screenshot
                    r = gallery.update(m[2], data)
                elif not m[2]:
                    return self._json({"error": "not found"}, 404)
                elif data.get("shot"):                           # background / picture from one of your screenshots
                    r = gallery.use_shot(m[2], str(data["shot"]))
                else:                                            # a new picture, or none (data: null)
                    r = gallery.set_image(m[2], data.get("data"))
                code = 404 if r.get("error") == "not found" else 400 if r.get("error") else 200
                return self._json(r, code)
            if path == "/api/tracking":
                try:
                    data = json.loads(body or b"{}")
                except ValueError:
                    return self._json({"error": "bad json"}, 400)
                engine.paused = bool(data.get("paused"))
                log.info("Tracking %s", "paused" if engine.paused else "resumed")
                return self._json({"ok": True, "paused": engine.paused})
            if path == "/api/efb/sync_time":
                return self._json(engine.sim_command("sync_time"))
            if path.startswith("/api/saves/"):
                sv = engine.autosaver
                if sv is None:
                    return self._json({"error": "not available"}, 404)
                try:
                    b = json.loads(body or b"{}")
                except ValueError:
                    return self._json({"error": "bad json"}, 400)
                action = path.rsplit("/", 1)[1]
                if action == "save":
                    if not (engine.premium and engine.premium.active):
                        return self._json({"error": "premium required"})
                    return self._json(sv.save("manual"))
                if action == "load":
                    return self._json(sv.load(str(b.get("sid") or "")))
                if action == "delete":
                    return self._json(sv.delete(str(b.get("sid") or "")))
                return self._json({"error": "not found"}, 404)
            if path.startswith("/api/teams/"):
                if engine.teams is None:
                    return self._json({"error": "Teams aren't available here"}, 404)
                try:
                    b = json.loads(body or b"{}")
                except ValueError:
                    return self._json({"error": "bad json"}, 400)
                r = engine.teams.act(path[len("/api/teams/"):], b if isinstance(b, dict) else {})
                return self._json(r, 404 if r.get("error") == "not found" else 200)
            if path == "/api/friends/ignore":
                if engine.friends is None:
                    return self._json({"error": "not available"}, 404)
                try:
                    fid = int(json.loads(body or b"{}").get("fid"))
                except (ValueError, TypeError):
                    return self._json({"error": "bad Flare ID"}, 400)
                return self._json(engine.friends.ignore(fid))
            if path in ("/api/profile/share", "/api/profile/share/image"):
                if engine.friends is None:
                    return self._json({"error": "not available"}, 404)
                try:
                    b = json.loads(body or b"{}")
                except ValueError:
                    return self._json({"error": "bad json"}, 400)
                if not isinstance(b, dict):
                    return self._json({"error": "bad request"}, 400)
                r = engine.friends.profile_put(b) if path.endswith("/share") else engine.friends.profile_image(b)
                return self._json(r, 400 if r.get("error") else 200)
            if path == "/api/friends/share":
                if engine.friends is None:
                    return self._json({"error": "not available"}, 404)
                try:
                    b = json.loads(body or b"{}")
                except ValueError:
                    return self._json({"error": "bad json"}, 400)
                return self._json(engine.friends.set_sharing(bool(b.get("share")),
                                                            None if b.get("notes") is None else bool(b.get("notes"))))
            if path.startswith("/api/premium/"):
                pr = engine.premium
                if pr is None:
                    return self._json({"error": "not available"}, 404)
                try:
                    b = json.loads(body or b"{}")
                except ValueError:
                    return self._json({"error": "bad json"}, 400)
                action = path.rsplit("/", 1)[1]
                if action == "refresh":
                    return self._json(pr.refresh())
                if action == "free":
                    return self._json(pr.free(b.get("on") is not False))
                if action == "activate":
                    return self._json(pr.activate(str(b.get("licence") or "")))
                if action == "deactivate":
                    return self._json(pr.deactivate())
                if action == "style":
                    return self._json(pr.style(b))
                if action == "party":
                    return self._json(pr.party(str(b.get("action") or ""), str(b.get("code") or ""), str(b.get("name") or "")))
                if action == "restore":
                    return self._json(pr.restore())
                if action == "sync":
                    try:
                        return self._json({"ok": True, "sent": pr.cloud_sync()})
                    except OSError as e:
                        return self._json({"error": str(e)})
                return self._json({"error": "not found"}, 404)
            if path == "/api/settings":
                try:
                    changes = json.loads(body or b"{}")
                except ValueError:
                    return self._json({"error": "bad json"}, 400)
                if isinstance(changes, dict):
                    from .app import INTERNAL_SETTINGS
                    for k in INTERNAL_SETTINGS:                 # internal: never set from outside
                        changes.pop(k, None)
                    if "bio" in changes:                               # the profile's few lines about you
                        changes["bio"] = str(changes["bio"] or "").strip()[:300]
                    if "pilot_name" in changes:
                        changes["pilot_name"] = " ".join(str(changes["pilot_name"] or "").split())[:20]
                    if isinstance(changes.get("vatsim_cid"), str):     # a VATSIM CID is a number
                        changes["vatsim_cid"] = "".join(ch for ch in changes["vatsim_cid"] if ch.isdigit())[:10]
                    app.settings.update(changes)
                    if "friends" in changes and engine.friends is not None:
                        engine.friends.kick()                   # a new friend: share your flights with them
                    if ("share_position" in changes or "callsign" in changes) and engine.presence is not None:
                        engine.presence.kick()                  # private mode: leave the map straight away
                return self._json(app.info())
            if path.startswith("/api/window/") and path.rsplit("/", 1)[1] in ("minimize", "maximize", "close", "move", "resize"):
                # Flare's own window buttons and title bar (winframe.py)
                if app.window is None:
                    return self._json({"error": "not available"}, 404)
                act = path.rsplit("/", 1)[1]
                try:
                    d = json.loads(body or b"{}")
                except ValueError:
                    d = {}
                if act == "minimize":
                    app.window.minimize()
                elif act == "maximize":
                    app.window.toggle_maximize()
                elif act == "close":
                    threading.Thread(target=app.window.close, daemon=True).start()   # answer first
                else:
                    app.window.start(act, str((d or {}).get("edge") or "") if isinstance(d, dict) else "")
                return self._json({"ok": True, "maximized": app.window.maximized})
            if path == "/api/browser":
                # the Web dock (webpane.py): open a tab, go back/forward, close it, or say where the web area is
                from .webpane import address, allowed, bounds, tab_id
                try:
                    d = json.loads(body or b"{}")
                except ValueError:
                    return self._json({"error": "bad json"}, 400)
                if not isinstance(d, dict):
                    return self._json({"error": "bad request"}, 400)
                op, tid = str(d.get("op") or ""), tab_id(d.get("id"))
                if op == "address":                              # what the address bar would open (no window needed)
                    url = address(str(d.get("text") or ""))
                    return self._json({"url": url if allowed(url) else ""})
                if op == "external":                             # ↗: the dock's page in the user's own browser
                    url = str(d.get("url") or "")
                    if not allowed(url):
                        return self._json({"error": "not allowed"}, 400)
                    import webbrowser
                    webbrowser.open(url)
                    return self._json({"ok": True})
                if app.browser is None:
                    return self._json({"error": "not available"}, 404)
                if op in ("open", "back", "forward", "reload", "stop", "close") and not tid:
                    return self._json({"error": "bad tab"}, 400)
                try:
                    if op == "open":
                        url = address(str(d.get("url") or ""))
                        if url and not allowed(url):
                            return self._json({"error": "Only web pages (http and https) open here"}, 400)
                        app.browser.open(tid, url)
                    elif op in ("back", "forward", "reload", "stop"):
                        app.browser.go(tid, op)
                    elif op == "close":
                        app.browser.close(tid)
                    elif op == "layout":
                        rect = bounds(d.get("rect"), d.get("dpr"))
                        app.browser.layout(rect, bool(d.get("visible")) and rect is not None, tid)
                    else:
                        return self._json({"error": "unknown op"}, 400)
                except Exception as e:
                    log.exception("Web dock %s failed", op)
                    return self._json({"error": str(e)}, 500)
                return self._json({"ok": True, "url": url if op == "open" else None})
            if path == "/api/window/titlebar":
                # the desktop window's title bar takes the colour of Flare's own header (light or dark theme)
                try:
                    d = json.loads(body or b"{}")
                except ValueError:
                    return self._json({"error": "bad json"}, 400)
                color = str(d.get("color") or "")
                if not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
                    return self._json({"error": "bad colour"}, 400)
                if app.set_titlebar is not None:
                    app.set_titlebar(bool(d.get("dark")), color)
                return self._json({"ok": True, "window": app.set_titlebar is not None})
            if path == "/api/update/check":
                app.check_update()
                return self._json(app.info())
            if path == "/api/update/install":
                if not app.updater.state.get("can_install"):
                    return self._json({"error": "Self-update only works in the Windows exe"}, 400)
                app.install_update()
                return self._json({"ok": True})
            if path == "/api/simbrief/fetch":
                try:
                    since = float((json.loads(body or b"{}") or {}).get("newer_than") or 0)
                except (ValueError, TypeError, AttributeError):
                    since = 0.0
                app.fetch_simbrief(newer_than=since or None)
                return self._json(app.info())
            if path == "/api/simbrief/clear":
                app.clear_flight()
                return self._json(app.info())
            if path == "/api/runways/update":
                app.update_runways()
                return self._json(app.info())
            if path == "/api/scenery/rescan":
                if getattr(app, "scenery", None) is None:
                    return self._json({"error": "not available"}, 404)
                app.scenery.scan_async()
                return self._json({"ok": True, "status": "scanning"})
            if path in ("/api/msfs-panel/install", "/api/msfs-panel/uninstall"):
                try:
                    data = json.loads(body or b"{}")
                except ValueError:
                    return self._json({"error": "bad json"}, 400)
                try:
                    if path.endswith("install") and not path.endswith("uninstall"):
                        app.install_msfs_panel(data.get("path"))
                    else:
                        app.uninstall_msfs_panel(data.get("path"))
                except (ValueError, OSError) as e:
                    return self._json({"error": str(e), **app.info()}, 400)
                return self._json(app.info())
            if path == "/api/backup/save":
                from .insights import make_backup
                folder = backup_dir()
                folder.mkdir(parents=True, exist_ok=True)
                p = folder / f"flare-backup-{time.strftime('%Y%m%d-%H%M%S')}.zip"
                p.write_bytes(make_backup(Path(logbook.path).parent, Path(logbook.path)))
                return self._json({"path": str(p), "folder": str(folder), "can_open": sys.platform == "win32"})
            if path == "/api/account/reset":
                try:
                    data = json.loads(body or b"{}")
                except ValueError:
                    return self._json({"error": "bad json"}, 400)
                if data.get("confirm") != "RESET":
                    return self._json({"error": "Type RESET to confirm"}, 400)
                from .account import reset_account
                from .insights import make_backup

                def backup() -> str:
                    folder = backup_dir()
                    folder.mkdir(parents=True, exist_ok=True)
                    p = folder / f"flare-backup-before-reset-{time.strftime('%Y%m%d-%H%M%S')}.zip"
                    p.write_bytes(make_backup(Path(logbook.path).parent, Path(logbook.path)))
                    return str(p)
                from .presence import server_url
                prem = engine.premium
                call = prem._call if prem is not None and prem.enabled and server_url() else None
                r = reset_account(app.settings, logbook, call, backup)
                if r.get("error"):
                    return self._json(r, 409)
                if engine.leaderboard is not None:
                    engine.leaderboard._cache.clear()
                if engine.achievements is not None:
                    from .achievements import Tracker
                    engine.achievements.unlocked, engine.achievements.tracker = {}, Tracker()
                app.publish("app", app.info())
                return self._json({**r, **app.info()})
            if path == "/api/account/delete":
                try:
                    data = json.loads(body or b"{}")
                except ValueError:
                    return self._json({"error": "bad json"}, 400)
                if data.get("confirm") != "DELETE":
                    return self._json({"error": "Type DELETE to confirm"}, 400)
                from .account import delete_account
                from .insights import make_backup

                def backup() -> str:
                    folder = backup_dir()
                    folder.mkdir(parents=True, exist_ok=True)
                    p = folder / f"flare-backup-before-delete-{time.strftime('%Y%m%d-%H%M%S')}.zip"
                    p.write_bytes(make_backup(Path(logbook.path).parent, Path(logbook.path)))
                    return str(p)
                prem = engine.premium
                from .presence import server_url
                call = prem._call if prem is not None and prem.enabled and server_url() else None
                r = delete_account(app.settings, logbook, call, bool(data.get("wipe_local")), backup)
                if r.get("error"):
                    return self._json(r, 409)
                if prem is not None:
                    prem.state, prem.updated, prem.error = {}, 0.0, None
                if engine.leaderboard is not None:
                    engine.leaderboard._cache.clear()
                if r["wiped"] and engine.achievements is not None:
                    from .achievements import Tracker
                    engine.achievements.unlocked, engine.achievements.tracker = {}, Tracker()
                if engine.presence is not None:
                    engine.presence.key()             # the new identity, so Settings shows the new Flare ID
                app.publish("app", app.info())
                return self._json({**r, **app.info()})
            if path == "/api/backup/open-folder":
                folder = backup_dir()
                folder.mkdir(parents=True, exist_ok=True)
                if sys.platform == "win32":
                    os.startfile(str(folder))  # type: ignore[attr-defined]
                return self._json({"ok": True})
            if path == "/api/restore":
                from .insights import stage_restore
                try:
                    data = json.loads(body or b"{}")
                    raw = base64.b64decode(data.get("zip_b64", ""), validate=True)
                    counts = stage_restore(Path(logbook.path).parent, raw)
                except (ValueError, OSError) as e:
                    return self._json({"error": str(e)}, 400)
                return self._json({"staged": True, "counts": counts, "can_restart": bool(app.updater.exe_path)})
            if path == "/api/restart":
                if not app.updater.exe_path:
                    return self._json({"error": "Close and reopen Flare to finish."}, 400)
                def go():
                    time.sleep(0.5)
                    app.updater._relaunch(app.updater.exe_path)
                    app.quit()
                threading.Thread(target=go, daemon=True).start()
                return self._json({"ok": True})
            if path == "/api/share/save":
                try:
                    data = json.loads(body or b"{}")
                    return self._json(save_share_image(data.get("png", ""), data.get("name", "landing")))
                except (ValueError, OSError) as e:
                    return self._json({"error": f"Couldn't save image: {e}"}, 400)
            if path == "/api/share/open-folder":
                folder = share_dir()
                folder.mkdir(parents=True, exist_ok=True)
                if sys.platform == "win32":
                    os.startfile(str(folder))  # type: ignore[attr-defined]
                return self._json({"ok": True})
            if path == "/api/autostart":
                try:
                    data = json.loads(body or b"{}")
                    app.set_autostart(data.get("target"), bool(data.get("enabled")), data.get("path"))
                except (ValueError, OSError) as e:
                    return self._json({"error": str(e), **app.info()}, 400)
                return self._json(app.info())
            if path == "/api/overlay":
                if app.open_overlay:
                    app.open_overlay()
                    return self._json({"ok": True})
                return self._json({"error": "no desktop window"}, 400)
            self._json({"error": "not found"}, 404)

        def _do_delete(self):
            # a DELETE can carry a body: read it, or it stays on the kept-alive connection and spoils the next request
            length = int(self.headers.get("Content-Length") or 0)
            if 0 < length <= 1_000_000:
                self.rfile.read(length)
            elif length:
                self.close_connection = True
            if not self._trusted():
                return self._json({"error": "forbidden"}, 403)
            tail = self.path.rsplit("/", 1)[1]
            if self.path.startswith("/api/landings/") and tail.isdigit():
                ok = logbook.delete(int(tail))
                return self._json({"deleted": ok}, 200 if ok else 404)
            if self.path.startswith("/api/flights/") and tail.isdigit():
                gone = logbook.get_flight(int(tail))
                ok = logbook.delete_flight(int(tail))
                if ok and gallery is not None:
                    gallery.forget_flight(int(tail))
                if ok and gone and engine.friends is not None:
                    threading.Thread(target=engine.friends.unshare, args=(int(tail), gone), daemon=True).start()
                return self._json({"deleted": ok}, 200 if ok else 404)
            if self.path.startswith("/api/departures/") and tail.isdigit():
                ok = logbook.delete_departure(int(tail))
                return self._json({"deleted": ok}, 200 if ok else 404)
            if self.path.startswith("/api/hangar/") and tail.isdigit():
                ok = engine.hangar.delete(int(tail))
                return self._json({"deleted": ok}, 200 if ok else 404)
            if self.path.startswith("/api/gallery/") and gallery is not None and re.fullmatch(r"[a-z0-9]{1,24}", tail):
                shot = gallery.get(tail) or {}
                ok = gallery.delete(tail)
                if ok and shot.get("map_id") and engine.mapshots is not None:      # off the map too
                    threading.Thread(target=engine.mapshots.remove, args=(shot["map_id"],), daemon=True).start()
                return self._json({"deleted": ok}, 200 if ok else 404)
            if self.path.startswith("/api/map/shot/") and re.fullmatch(r"[0-9a-f]{12}", tail):
                # take your screenshot off the map; it stays in your gallery
                if engine.mapshots is None:
                    return self._json({"error": "not available"}, 404)
                r = engine.mapshots.remove(tail)
                if r.get("ok") and gallery is not None:
                    for x in gallery.list():
                        if x.get("map_id") == tail:
                            gallery.set_map(x["id"], None)
                return self._json(r, 400 if r.get("error") else 200)
            self._json({"error": "not found"}, 404)

        def _sse(self):
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Connection", "keep-alive")
            self.end_headers()
            q = hub.subscribe()
            try:
                self.wfile.write(b": hello\n\n")
                self.wfile.flush()
                while True:
                    try:
                        msg = q.get(timeout=15)
                    except queue.Empty:
                        msg = b": ping\n\n"
                    self.wfile.write(msg)
                    self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError, OSError):
                pass
            finally:
                hub.unsubscribe(q)
                self.close_connection = True

    return Handler


def serve(engine: Engine, logbook: Logbook, hub: Hub, host: str, port: int, app=None,
          retry_s: float = 0.0) -> ThreadingHTTPServer:
    """Bind the server, retrying for up to retry_s seconds (e.g. while a previous
    instance that just installed an update is still shutting down)."""
    deadline = time.monotonic() + retry_s
    while True:
        try:
            srv = _Server((host, port), make_handler(engine, logbook, hub, app, host))
            break
        except OSError:
            if time.monotonic() >= deadline:
                raise
            time.sleep(0.5)
    srv.daemon_threads = True
    return srv
