"""Application-level state shared by the web server and the desktop window:
settings, the updater, runway database management and window hooks."""
from __future__ import annotations

import json
import logging
import os
import sys
import threading
import time
from pathlib import Path
from typing import Any, Callable, Optional

from . import __version__
from .runways import RunwayDB
from .updater import Updater

log = logging.getLogger(__name__)

DEFAULT_SETTINGS = {"auto_update": True, "simbrief_user": "", "aircraft_profile": "auto", "tour_done": False, "log_compact": False,
                    "language": "auto", "simulator": "auto", "xplane_host": "127.0.0.1", "last_seen_version": "",
                    "theme": "auto", "map_style": "auto", "map_layers": "flare:pilots", "map_options": "", "mapbox_token": "", "route_style": "detailed", "route_custom": "curves,icons",
                    "share_position": True, "callsign": "", "presence_key": "", "friends": "", "share_friends": True, "share_profile": True, "share_notes": False, "friends_synced": 0, "in_team": False,
                    "friend_requests_seen": [], "friend_requests_notified": [], "friend_requests_ignored": [], "friends_mutual_known": [], "friends_mutual_learned": False,
                    "leaderboard": True, "pilot_name": "", "bio": "", "profile_tab": "stats", "lb_synced": 0, "lb_profile_sent": "",
                    "premium_cache": {}, "account_fid": 0, "licence_key": "", "licence_instance": "", "cloud_synced": 0,
                    "early_access": False, "autosave": True, "autosave_every": 5, "autosave_keep": 6,
                    "pause_tod": False, "hold_to_end": True, "discord": True, "flight_notes": "", "network": "", "vatsim_cid": "", "window_frame": "custom", "weight_units": "", "bookmarks":
                    "SimBrief|https://dispatch.simbrief.com/\nNavigraph Charts|https://charts.navigraph.com/\nVATSIM Radar|https://vatsim-radar.com/\nSkyVector|https://skyvector.com/"}


# kept out of the UI and never settable through /api/settings
INTERNAL_SETTINGS = ("presence_key", "lb_synced", "lb_profile_sent", "premium_cache", "licence_key", "licence_instance", "cloud_synced",
                     "friends_synced", "friend_requests_seen", "friend_requests_notified", "friends_mutual_known",
                     "friends_mutual_learned")


class Settings:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.data = dict(DEFAULT_SETTINGS)
        try:
            saved = json.loads(self.path.read_text(encoding="utf-8"))
            if "share_position" not in saved:          # from before Flare live traffic: show Flare pilots
                layers = [x for x in (saved.get("map_layers") or "").split(",") if x]
                saved["map_layers"] = ",".join(["flare:pilots"] + layers)
            self.data.update(saved)
        except Exception:
            pass

    def get(self, k):
        return self.data.get(k, DEFAULT_SETTINGS.get(k))

    def update(self, changes: dict) -> dict:
        for k, v in changes.items():
            if k in DEFAULT_SETTINGS and isinstance(v, type(DEFAULT_SETTINGS[k])):
                self.data[k] = v
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.data, indent=2), encoding="utf-8")
        return dict(self.data)


def schedule_times(out_text, in_text, now: Optional[float] = None) -> tuple:
    """Scheduled off/on blocks typed as UTC clock times ("16:30", "1630") -> (unix, unix), each None if blank.

    The departure is today, or tomorrow if that time was more than 6 hours ago; the arrival is the first
    time after the departure (so 23:10 -> 01:40 crosses midnight)."""
    import re
    from datetime import datetime, timedelta, timezone
    now = time.time() if now is None else now

    def hm(v):
        m = re.fullmatch(r"\s*(\d{1,2})[:.h]?(\d{2})\s*Z?\s*", str(v or ""), re.I)
        if not m or int(m.group(1)) > 23 or int(m.group(2)) > 59:
            return None
        return int(m.group(1)), int(m.group(2))
    day = datetime.fromtimestamp(now, timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    o, i = hm(out_text), hm(in_text)
    out_ts = in_ts = None
    if o:
        t0 = day + timedelta(hours=o[0], minutes=o[1])
        if t0.timestamp() < now - 6 * 3600:
            t0 += timedelta(days=1)
        out_ts = t0.timestamp()
    if i:
        base = datetime.fromtimestamp(out_ts, timezone.utc) if out_ts else datetime.fromtimestamp(now - 6 * 3600, timezone.utc)
        t1 = base.replace(hour=i[0], minute=i[1], second=0, microsecond=0)
        if t1 <= base:
            t1 += timedelta(days=1)
        in_ts = t1.timestamp()
    return out_ts, in_ts


class AppContext:
    def __init__(self, home: Path, updater: Updater, settings: Settings, detector=None,
                 runways_path: Optional[Path] = None, publish: Optional[Callable[[str, dict], None]] = None):
        self.home = home
        self.updater = updater
        self.settings = settings
        self.detector = detector
        self.runways_path = runways_path
        self.publish = publish or (lambda ev, data: None)
        self.runway_status = "idle"
        self.simbrief_status = "idle"
        self.flight: Optional[dict] = None
        self.diversion: Optional[dict] = None     # {icao, lat, lon}: set from the EFB, cleared when the flight is logged
        (home / "simbrief.json").unlink(missing_ok=True)   # each session starts without a plan until you pick one
        self.discord: Any = None                  # DiscordPresence, set by the app (its status shows in Settings)
        self.hangar: Any = None                   # Hangar, set by the app (manual flights pick an aircraft from it)
        self.scenery: Any = None                  # Scenery: add-on airports installed in the sims (scenery.py)
        self.open_overlay: Optional[Callable[[], None]] = None   # set by the desktop window
        self.set_titlebar: Optional[Callable[[bool, str], None]] = None   # colours the window's title bar (desktop window)
        self.browser: Any = None                  # WebPane: the Web dock's browser tabs (webpane.py, desktop window)
        self.window: Any = None                   # WinFrame: Flare's own window buttons, move and resize (winframe.py)
        self.quit_hooks: list[Callable[[], None]] = []   # run before Flare closes (e.g. save the flight in progress)
        self.quit: Callable[[], None] = self._quit
        updater.listeners.append(lambda st: self.publish("app", self.info()))

    def _quit(self) -> None:
        self.before_quit()
        os._exit(0)

    def before_quit(self) -> None:
        for hook in self.quit_hooks:
            try:
                hook()
            except Exception:
                log.exception("Quit hook failed")

    def info(self) -> dict:
        return {
            "version": __version__,
            "frozen": bool(getattr(sys, "frozen", False)),
            "update": dict(self.updater.state),
            "settings": {k: v for k, v in self.settings.data.items()
                         if k not in INTERNAL_SETTINGS},
            "runways": len(self.detector.runways or []) if self.detector else 0,
            "runway_status": self.runway_status,
            "can_overlay": self.open_overlay is not None,
            "can_update_runways": self.runways_path is not None,
            "flight": self.flight,
            "map": self.map_info(),
            "flare_id": self.flare_id(),
            "discord_available": self._discord(),
            "discord_status": getattr(self.discord, "status", "") if self._discord() else "",
            "simbrief_status": self.simbrief_status,
            "msfs_panel": self.msfs_panel_info(),
            "can_browser": self.browser is not None,
            "window_frame": "custom" if self.window is not None else "",
            "window_maximized": bool(getattr(self.window, "maximized", False)),
        }

    # ------------------------------------------------------------- in-sim panel
    port = 8765
    _community_override: Optional[list] = None   # tests

    def _communities(self) -> list[dict]:
        from . import msfs_panel
        return self._community_override if self._community_override is not None \
            else msfs_panel.find_community_folders()

    def msfs_panel_info(self) -> dict:
        from . import msfs_panel
        sims = []
        from . import autostart
        for c in self._communities():
            v = msfs_panel.installed_version(Path(c["path"]))
            auto = autostart.msfs_autostart_enabled(Path(c["cfg_dir"])) if c.get("cfg_dir") else False
            sims.append({**c, "installed": v, "up_to_date": v == __version__, "autostart": auto})
        return {"sims": sims, "version": __version__,
                "windows_autostart": autostart.windows_autostart_enabled(),
                "can_autostart": autostart.exe_path() is not None}

    def set_autostart(self, target: str, enabled: bool, path: Optional[str] = None) -> None:
        from . import autostart
        exe = autostart.exe_path()
        if exe is None:
            raise ValueError("Auto-start works with the installed Flare.exe")
        if target == "windows":
            autostart.set_windows_autostart(exe, enabled)
        elif target == "msfs":
            sims = [c for c in self._communities() if c.get("cfg_dir") and (path is None or c["path"] == path)]
            if not sims:
                raise ValueError("MSFS installation not found")
            for c in sims:
                autostart.set_msfs_autostart(Path(c["cfg_dir"]), exe, enabled)
        else:
            raise ValueError("unknown target")
        self.publish("app", self.info())

    def _known_community(self, path: Optional[str]) -> Path:
        for c in self._communities():
            if path is None or Path(c["path"]) == Path(path):
                return Path(c["path"])
        raise ValueError("MSFS Community folder not found")

    def install_msfs_panel(self, path: Optional[str] = None) -> None:
        from . import msfs_panel
        targets = [Path(c["path"]) for c in self._communities()] if path is None else [self._known_community(path)]
        if not targets:
            raise ValueError("No MSFS installation found (looked for UserCfg.opt of MSFS 2020 and 2024)")
        for t in targets:
            msfs_panel.install(t, __version__, self.port)
            log.info("Installed in-sim panel into %s", t)
        self.publish("app", self.info())

    def uninstall_msfs_panel(self, path: Optional[str] = None) -> None:
        from . import msfs_panel
        msfs_panel.uninstall(self._known_community(path))
        self.publish("app", self.info())

    def refresh_installed_panels(self) -> None:
        """After Flare updates (or the port changes), refresh panels that are already installed."""
        from . import msfs_panel
        for c in self._communities():
            p = Path(c["path"])
            try:
                man = json.loads((p / msfs_panel.PACKAGE / "manifest.json").read_text(encoding="utf-8"))
            except Exception:
                continue
            if man.get("package_version") != __version__ or man.get("flare_port") != self.port:
                try:
                    msfs_panel.install(p, __version__, self.port)
                    log.info("Updated in-sim panel in %s to %s", p, __version__)
                except OSError as e:
                    log.warning("Couldn't update in-sim panel in %s: %s", p, e)

    @staticmethod
    def _discord() -> bool:
        from .discord import client_id
        return sys.platform == "win32" and bool(client_id())

    def plan(self) -> Optional[dict]:
        """The SimBrief plan with any diversion, for the copilot and the map."""
        if not self.flight and not self.diversion:
            return None
        return {**(self.flight or {}), "diversion": self.diversion}

    def flare_id(self) -> Optional[int]:
        """This copy's Flare ID: the number friends add to see you in green."""
        from .presence import flare_id
        if self.settings.get("account_fid"):          # set by the Flare service (e.g. after moving a licence)
            return int(self.settings.get("account_fid"))
        key = self.settings.get("presence_key") or ""
        return flare_id(key) if len(key) == 32 else None

    def map_info(self) -> dict:
        """Mapbox public token: the user's own (Settings) or the one built into the release."""
        from . import _build
        own = (self.settings.get("mapbox_token") or "").strip()
        token = own or _build.MAPBOX_TOKEN
        return {"mapbox_token": token if token.startswith("pk.") else "", "own_token": bool(own),
                "built_in": bool(_build.MAPBOX_TOKEN)}

    def annotate(self, report: dict) -> None:
        """Attach the imported SimBrief flight to a landing or departure report."""
        from .simbrief import departure_context, flight_context, landing_context
        fn = {"departure": departure_context, "flight": flight_context}.get(report.get("type") or "", landing_context)
        ctx = fn(self.flight, report)
        if ctx:
            report["flight"] = ctx

    def late_ofp(self, rep: dict) -> Optional[dict]:
        """A copy of a landing with the pilot's latest SimBrief OFP attached, when that OFP is for this flight.
        The plan loaded in Flare (if any) is left alone."""
        import copy
        from .overweight import fits
        from .simbrief import fetch_latest, landing_context
        user = (self.settings.get("simbrief_user") or "").strip()
        if not user:
            return None
        try:
            flight = fetch_latest(user)
        except ValueError as e:
            log.info("No OFP to compare the landing with: %s", e)
            return None
        if not fits(flight, rep):
            log.info("The latest OFP (%s-%s) isn't for this flight", flight["origin"], flight["destination"])
            return None
        new = copy.deepcopy(rep)
        new["flight"] = landing_context(flight, new)
        return new

    # ------------------------------------------------------------- actions
    def check_update(self) -> None:
        threading.Thread(target=self.updater.check,
                         kwargs={"auto_download": self.settings.get("auto_update")}, daemon=True).start()

    def install_update(self) -> None:
        def go():
            time.sleep(0.5)                     # let the HTTP response reach the UI first
            if self.updater.state["status"] == "available":
                self.updater.download()
            if self.updater.install_and_restart():
                self.quit()
        threading.Thread(target=go, daemon=True).start()

    def fetch_simbrief(self, wait: bool = False, newer_than: Optional[float] = None) -> None:
        """Import the latest SimBrief plan. With newer_than (unix time), only a plan generated after it is taken:
        Flare is waiting for the one you're building on SimBrief now, and an older one leaves things as they are."""
        from .simbrief import fetch_latest

        def go():
            self.simbrief_status = "fetching"
            self.publish("app", self.info())
            try:
                got = fetch_latest(self.settings.get("simbrief_user"), raw_path=self.home / "simbrief_raw.json")
                if newer_than and (got.get("generated") or 0) <= newer_than:
                    self.simbrief_status = "waiting"
                    self.publish("app", self.info())
                    return
                cur = self.flight or {}
                if cur.get("aircraft_set") and got.get("id") and cur.get("id") == got["id"]:
                    # the same plan again: keep the aircraft you changed it to
                    got.update({k: cur.get(k) for k in ("registration", "aircraft", "aircraft_name", "hangar_id", "aircraft_set")})
                self.flight = got
                self._park_aircraft(self.flight)
                (self.home / "simbrief.json").write_text(json.dumps(self.flight), encoding="utf-8")
                self.simbrief_status = "done"
                log.info("SimBrief flight imported: %s %s-%s", self.flight["flight"],
                         self.flight["origin"], self.flight["destination"])
            except Exception as e:
                log.warning("SimBrief import failed: %s", e)
                self.simbrief_status = f"error: {e}"
            self.publish("app", self.info())
        if wait:
            go()
        else:
            threading.Thread(target=go, daemon=True, name="flare-simbrief").start()

    @staticmethod
    def _plan_points(ends: list, origin: str, dest: str, route: str, waypoints, routeplans) -> list:
        """[[ident, lat, lon], ...] from the departure to the destination. ends: the airports Flare knows."""
        pos = {p[0]: p for p in ends}
        wps = []
        for w in (waypoints if isinstance(waypoints, list) else [])[:400]:
            try:
                ident, la, lo = str(w[0] or "")[:12].upper(), float(w[1]), float(w[2])
            except (TypeError, ValueError, IndexError):
                continue
            if abs(la) <= 90 and abs(lo) <= 180:
                wps.append([ident, round(la, 5), round(lo, 5)])
        if len(wps) >= 2:                              # from a file: its own coordinates
            if origin in pos and wps[0][0] != origin:
                wps.insert(0, pos[origin])
            if dest in pos and wps[-1][0] != dest:
                wps.append(pos[dest])
            return wps
        if route and routeplans is not None and len(ends) == 2:
            try:
                got = routeplans.get(route, (ends[0][1], ends[0][2], origin), (ends[1][1], ends[1][2], dest))
                res = [[p[2] or "", p[0], p[1]] for p in got.get("points") or []]
                if len(res) > 2:
                    return res
            except Exception:
                log.exception("Couldn't draw the route %r", route[:80])
        return ends

    def set_manual_flight(self, data: dict, runways=None, spy=None, routeplans=None) -> dict:
        """A flight set up by hand in the EFB (no SimBrief needed), or from a flight plan file or a typed route.
        Its route is drawn from the file's own waypoints when there are some, else looked up in the navdata
        (routeplans), else it's the two airports."""
        import re
        from .efb import airport_position
        up = lambda k, n=8: re.sub(r"[^A-Z0-9]", "", str(data.get(k) or "").upper())[:n]
        hangar_id = None
        if data.get("hangar_id") and self.hangar is not None:
            try:
                ac = self.hangar.get(int(data["hangar_id"]))
            except (TypeError, ValueError):
                ac = None
            typed = re.sub(r"[^A-Z0-9]", "", str(data.get("registration") or "").upper())
            if ac and typed and typed != re.sub(r"[^A-Z0-9]", "", ac["registration"].upper()):
                ac = None                            # another registration typed over the picked aircraft: that one counts
            if ac:                                   # flying one of your own aircraft: its type and registration
                hangar_id = ac["id"]
                data = {**data, "aircraft": data.get("aircraft") or ac["type"], "registration": ac["registration"]}
                if not data.get("origin") and ac.get("location"):
                    data["origin"] = ac["location"]        # it departs from where you left it
        origin, dest = up("origin", 4), up("destination", 4)
        if len(origin) < 3 or len(dest) < 3:
            return {"error": "Enter departure and destination airports"}
        pts = []
        for icao in (origin, dest):
            pos = airport_position(runways, icao, spy)
            if pos:
                pts.append([icao, round(pos[0], 5), round(pos[1], 5)])
        route = re.sub(r"[^A-Z0-9 /.+-]", "", str(data.get("route") or "").upper())[:600]
        pts = self._plan_points(pts, origin, dest, route, data.get("waypoints"), routeplans)
        alt = re.sub(r"[^0-9]", "", str(data.get("cruise_alt") or ""))
        alt_ft = int(alt) * (100 if len(alt) <= 3 else 1) if alt else None
        callsign = up("callsign", 10)
        self.flight = {
            "source": "manual", "id": f"manual-{int(time.time())}", "generated": int(time.time()),
            "flight": callsign, "callsign": callsign, "origin": origin, "destination": dest, "alternate": up("alternate", 4),
            "aircraft": up("aircraft", 4), "registration": re.sub(r"[^A-Z0-9-]", "", str(data.get("registration") or "").upper())[:10],
            "route": route,
            "cruise_alt": str(alt_ft) if alt_ft else "", "units": "kgs", "route_points": pts if len(pts) >= 2 else [],
            "prefile": {}, "metar": {}, "fuel_plan": {}, "hangar_id": hangar_id,
        }
        so, si = schedule_times(data.get("sched_out"), data.get("sched_in"))
        if so or si:
            self.flight.update(sched_out=so, sched_in=si)
        self._park_aircraft(self.flight)
        (self.home / "simbrief.json").write_text(json.dumps(self.flight), encoding="utf-8")
        self.publish("app", self.info())
        return {"ok": True, "flight": self.flight}

    def set_schedule(self, data: dict) -> dict:
        """Scheduled off-blocks and on-blocks times (UTC) for the current plan; blank clears one."""
        if not self.flight:
            return {"error": "Plan a flight first"}
        for k in ("sched_out", "sched_in"):
            v = str(data.get(k) or "").strip()
            if v and schedule_times(v, None)[0] is None:
                return {"error": "Type times as HH:MM (UTC), e.g. 16:30"}
        so, si = schedule_times(data.get("sched_out"), data.get("sched_in"))
        self.flight = {**self.flight, "sched_out": so, "sched_in": si}
        (self.home / "simbrief.json").write_text(json.dumps(self.flight), encoding="utf-8")
        self.publish("app", self.info())
        return {"ok": True}

    def set_aircraft(self, data: dict) -> dict:
        """Another aircraft for the current plan, also while flying it: its registration, and its type when given (else
        the hangar's for that aircraft, else the plan's). The rest of the plan stays as it is."""
        import re
        if not self.flight:
            return {"error": "Plan a flight first"}
        reg = re.sub(r"[^A-Z0-9-]", "", str(data.get("registration") or "").upper())[:10]
        if len(reg.replace("-", "")) < 2:
            return {"error": "Enter a registration"}
        own = self.hangar.find(reg) if self.hangar is not None else None
        kind = re.sub(r"[^A-Z0-9]", "", str(data.get("aircraft") or "").upper())[:4] or \
            (own or {}).get("type") or self.flight.get("aircraft") or ""
        flight = {**self.flight, "registration": reg, "aircraft": kind, "aircraft_set": True,
                  "hangar_id": own["id"] if own else None}
        if kind != self.flight.get("aircraft"):
            flight["aircraft_name"] = ""                    # SimBrief's name was for the other type
        self._park_aircraft(flight)
        log.info("Aircraft changed: %s %s -> %s %s", self.flight.get("aircraft") or "?",
                 self.flight.get("registration") or "?", kind or "?", reg)
        self.flight = flight
        (self.home / "simbrief.json").write_text(json.dumps(self.flight), encoding="utf-8")
        self.publish("app", self.info())
        return {"ok": True}

    def _park_aircraft(self, flight: Optional[dict]) -> None:
        """A planned flight in an aircraft that isn't in the hangar yet adds it there, parked at the departure airport."""
        if not flight or flight.get("hangar_id") or not flight.get("registration") or self.hangar is None:
            return
        from .airlines import airline_name
        # SimBrief gives the airline's code; for a hand-planned flight, a known airline callsign (BAW123) names it
        airline = airline_name(flight["airline"]) if flight.get("airline") else \
            airline_name(flight.get("callsign") or flight.get("flight") or "", known_only=True)
        try:
            ac = self.hangar.find(flight["registration"])
            if ac is None:
                ac = self.hangar.save({"registration": flight["registration"], "type": flight.get("aircraft") or "",
                                       "airline": airline, "home_base": flight.get("origin") or ""}).get("aircraft")
                if ac:
                    log.info("%s added to the hangar at %s", ac["registration"], ac["location"] or "?")
            elif airline and not ac.get("airline"):     # fill in a missing airline, never replace one you typed
                ac = self.hangar.save({"id": ac["id"], "airline": airline}).get("aircraft")
            if ac:
                flight["hangar_id"] = ac["id"]
        except Exception:
            log.exception("Couldn't add the aircraft to the hangar")

    def set_procedures(self, data: dict, runways=None, airac=None) -> dict:
        """Pick the departure runway and SID, and the arrival runway and STAR, for the current plan (when SimBrief
        didn't give them, or to change them). Only the fields sent are changed. With the AIRAC (procedures.py), the
        STAR, its TRANS and the approach with its VIA are drawn from the navdata."""
        import re
        if not self.flight:
            return {"error": "Plan a flight first"}
        flight = dict(self.flight)
        procs = list(flight.get("procedures") or [])
        sides = (("origin_rwy", "sid", "origin", "SID", "MAXI1F"), ("destination_rwy", "star", "destination", "STAR", "NISA8R"))
        for rwy_key, kind, apt_key, label, example in sides:
            if rwy_key in data:
                rwy = re.sub(r"[^0-9LRC]", "", str(data.get(rwy_key) or "").upper())[:3]
                if rwy and not re.fullmatch(r"(0[1-9]|[12][0-9]|3[0-6])[LRC]?", rwy):
                    return {"error": "That isn't a runway (e.g. 27L)"}
                apt = flight.get(apt_key) or ""
                known = sorted({e.ident for e in (runways.ends if runways is not None else []) if e.airport == apt})
                if rwy and known and rwy not in known:
                    return {"error": f"Runway {rwy} isn't at {apt} ({', '.join(known)})"}
                flight[rwy_key] = rwy
            if kind in data:
                name = re.sub(r"[^A-Z0-9]", "", str(data.get(kind) or "").upper())[:8]
                if name and not re.fullmatch(r"[A-Z]{2,6}[0-9][A-Z]?", name):
                    return {"error": f"That doesn't look like a {label} (e.g. {example})"}
                same = next((p for p in procs if p.get("kind") == kind and p.get("name") == name), None)
                procs = [p for p in procs if p.get("kind") != kind]
                if name:   # keep SimBrief's drawn legs when it's the same procedure; SID first, STAR last
                    entry = same or {"kind": kind, "name": name, "points": [], "manual": True}
                    procs = [entry] + procs if kind == "sid" else procs + [entry]
        # the rest of the MCDU arrival page: VIA (the approach transition, e.g. BIG) and TRANS (the STAR's transition)
        for key, label, example in (("via", "VIA", "BIG"), ("trans", "TRANS", "ALESO")):
            if key in data:
                val = re.sub(r"[^A-Z0-9]", "", str(data.get(key) or "").upper())[:7]
                if val and not re.fullmatch(r"[A-Z0-9]{2,7}", val):
                    return {"error": f"That doesn't look like a {label} (e.g. {example})"}
                flight["destination_" + key] = val
        if airac is not None and flight.get("destination") and \
                any(k in data for k in ("destination_rwy", "star", "via", "trans")):
            procs = self._airac_arrival(flight, procs, airac)
        flight["procedures"] = procs
        self.flight = flight
        (self.home / "simbrief.json").write_text(json.dumps(self.flight), encoding="utf-8")
        log.info("Procedures set: %s %s %s → %s %s %s", flight.get("origin"), flight.get("origin_rwy") or "—",
                 next((p["name"] for p in procs if p["kind"] == "sid"), "—"), flight.get("destination"),
                 flight.get("destination_rwy") or "—", next((p["name"] for p in procs if p["kind"] == "star"), "—"))
        self.publish("app", self.info())
        return {"ok": True, "flight": self.flight}

    @staticmethod
    def _airac_arrival(flight: dict, procs: list, airac) -> list:
        """The STAR (from its TRANS to the runway) and the approach (from the VIA) from the AIRAC, in place of
        typed or SimBrief legs; left as they were when the navdata hasn't got them."""
        from .procedures import build
        star = next((p for p in procs if p.get("kind") == "star"), None)
        try:
            built = build(airac.get(flight["destination"]), (star or {}).get("name") or "",
                          flight.get("destination_trans") or "", flight.get("destination_rwy") or "",
                          flight.get("destination_via") or "")
        except Exception:
            log.exception("Couldn't build the arrival from the AIRAC")
            return procs
        new_star = next((p for p in built if p["kind"] == "star"), None)
        out = [p for p in procs if p.get("kind") != "app"]
        if new_star:
            out = [new_star if p.get("kind") == "star" else p for p in out]
        elif star and star.get("src") == "airac":     # a STAR the navdata drew for another runway or TRANS
            out = [{**p, "points": [], "src": None, "manual": True} if p.get("kind") == "star" else p for p in out]
        return out + [p for p in built if p["kind"] == "app"]

    def set_departure(self, data: dict, runways=None) -> dict:
        """Older name: the departure side only."""
        return self.set_procedures({k: data.get(k) for k in ("origin_rwy", "sid") if k in data}, runways)

    def flight_finished(self, rep: dict) -> None:
        """A flight was logged: its plan is done, so the next flight starts clean."""
        if self.flight is not None or self.diversion is not None:
            log.info("Flight finished: clearing the plan")
            self.diversion = None
            self.clear_flight()

    def ofp(self) -> Optional[dict]:
        """The current SimBrief plan's full OFP for the map's drawer, or None when the plan didn't come from SimBrief."""
        from .simbrief import ofp_view
        fid = str((self.flight or {}).get("id") or "")
        raw = self.home / "simbrief_raw.json"
        if not fid or not raw.exists():
            return None
        try:
            key = (fid, raw.stat().st_mtime_ns)
            cached = getattr(self, "_ofp_cache", None)
            if cached and cached[0] == key:
                return cached[1]
            view = ofp_view(json.loads(raw.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            return None
        if not view or view.get("id") != fid:
            return None
        self._ofp_cache = (key, view)
        return view

    def clear_flight(self) -> None:
        self.flight = None
        (self.home / "simbrief.json").unlink(missing_ok=True)
        self.simbrief_status = "idle"
        self.publish("app", self.info())

    def update_runways(self) -> None:
        if not self.runways_path or self.runway_status == "downloading":
            return

        def go():
            self.runway_status = "downloading"
            self.publish("app", self.info())
            try:
                RunwayDB.download(self.runways_path)
                db = RunwayDB.load(self.runways_path)
                if self.detector is not None:
                    self.detector.runways = db
                if self.scenery is not None:      # encrypted scenery is matched by the airport codes it names
                    self.scenery.scan_async()
                self.runway_status = "done"
            except Exception as e:
                log.warning("Runway download failed: %s", e)
                self.runway_status = f"error: {e}"
            self.publish("app", self.info())
        threading.Thread(target=go, daemon=True, name="flare-runways").start()
