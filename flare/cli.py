"""Command line / launcher entry point.

`flare` (or double-clicking Flare.exe) opens the desktop app. Sub-commands:
run, update-runways, export, selftest.
"""
from __future__ import annotations

import argparse
import logging
import logging.handlers
import os
import sys
import threading
import webbrowser
from pathlib import Path

from . import __version__, simproc
from .detector import LandingDetector
from .runways import BUNDLED_DEMO, DEFAULT_PATH, RunwayDB
from .server import Engine, Hub, serve
from .storage import Logbook

HOME = Path(os.environ.get("FLARE_HOME", Path.home() / ".flare"))
FROZEN = bool(getattr(sys, "frozen", False))


def _setup_logging(verbose: bool) -> None:
    HOME.mkdir(parents=True, exist_ok=True)
    handlers: list[logging.Handler] = [logging.handlers.RotatingFileHandler(
        HOME / "flare.log", maxBytes=2_000_000, backupCount=2, encoding="utf-8")]
    if sys.stderr is not None:
        handlers.append(logging.StreamHandler())
    logging.basicConfig(level=logging.DEBUG if verbose else logging.INFO, handlers=handlers, force=True,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def _error_box(msg: str) -> None:
    """Show an error even when there's no console (windowed exe)."""
    logging.getLogger("flare").error(msg)
    if sys.platform == "win32" and FROZEN:
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, msg, "Flare", 0x10)
    else:
        print(f"error: {msg}", file=sys.stderr)


def cmd_run(a: argparse.Namespace) -> int:
    from .app import AppContext, Settings
    from .updater import Updater

    log = logging.getLogger("flare")
    log.info("Flare %s starting", __version__)
    if FROZEN and not a.handed_off and simproc.started_by_sim(simproc.processes(), os.getpid()):
        log.info("Started by MSFS; opening Flare again outside it, so the sim can close fully")
        if simproc.hand_off(HOME, Path(sys.executable), sys.argv[1:]):
            return 0
        log.warning("Flare didn't open outside MSFS; carrying on as part of it")
    settings = Settings(HOME / "settings.json")
    updater = Updater(__version__, HOME)
    if not a.no_update and updater.apply_pending():
        return 0                                   # new version launched; this one exits
    updater.cleanup(retry_s=300)                 # old instance may still hold Flare.exe.old

    runways_path = None
    if a.demo:
        from .sources.demo import DemoSource
        runways = RunwayDB.load(a.runways or BUNDLED_DEMO)
        source = DemoSource(speed=a.speed, runways=RunwayDB.load(BUNDLED_DEMO))
        db_path = a.db or HOME / "demo_logbook.db"
    else:
        runways_path = a.runways or DEFAULT_PATH
        runways = RunwayDB.load(runways_path)
        try:
            source = make_source(a.sim or settings.get("simulator"), a.xplane or settings.get("xplane_host"))
        except RuntimeError as e:
            _error_box(str(e))
            return 2
        db_path = a.db or HOME / "logbook.db"

    from .insights import apply_pending_restore
    apply_pending_restore(HOME, Path(db_path))
    logbook = Logbook(db_path)
    hub = Hub()
    detector = LandingDetector(runways=runways)
    engine = Engine(source, detector, logbook, hub)
    app = AppContext(HOME, updater, settings, detector=detector, runways_path=runways_path,
                     publish=hub.publish)
    engine.annotate = app.annotate
    app.hangar = engine.hangar
    engine.flight_done = app.flight_finished
    if not a.demo:
        engine.late_ofp = app.late_ofp
    if not a.demo:
        engine.hangar.start_photos()          # photos of your aircraft from Planespotters.net
    from .networks import Networks
    engine.networks = Networks(HOME, runways=lambda: detector.runways)
    from .scenery import Scenery, known_from
    app.scenery = Scenery(HOME, communities=(lambda: []) if a.demo else app._communities,
                          known=known_from(lambda: detector.runways, lambda: engine.networks.vatspy()),
                          xplane=(lambda: []) if a.demo else None, publish=hub.publish)
    from .vatsim import OnlineWatch
    engine.online = OnlineWatch(settings, engine, flight=lambda: app.flight, diversion=lambda: app.diversion,
                                publish=hub.publish)

    def annotate(rep):                     # the SimBrief plan, and "flown on VATSIM"
        app.annotate(rep)
        engine.online.tag(rep)
    engine.annotate = annotate
    from .ground import Ground
    from .missed import MissedApproach
    engine.missed = MissedApproach(engine.sim_command, lambda: engine.sim_name,
                                   xplane_roots=(lambda: []) if a.demo else None)
    from .procedures import Procedures
    engine.procedures = Procedures(engine.sim_command, lambda: engine.sim_name,
                                   xplane_roots=(lambda: []) if a.demo else None)
    from .routeplan import RoutePlans
    engine.routeplans = RoutePlans(xplane_roots=(lambda: []) if a.demo else None)
    engine.ground = Ground(HOME, runways=lambda: detector.runways,
                           airports=lambda: engine.networks.vatspy().airports if engine.networks is not None else None)
    def preload_layouts():                 # your departure and destination's taxiways and stands, ready before you zoom in
        import time
        while True:
            try:
                f = app.flight or {}
                engine.ground.prefetch([f.get("origin"), f.get("destination"), (app.diversion or {}).get("icao")
                                        if isinstance(app.diversion, dict) else None])
                s = engine.last_sample               # and wherever you're parked, before you open the map
                if s is not None and s.on_ground and s.lat is not None and s.lon is not None:
                    x, y = engine.ground.tile_xy(s.lat, s.lon)
                    if not engine.ground.is_cached(x, y):
                        engine.ground.tile(x, y)
            except Exception:
                log.exception("Preloading airport layouts failed")
            time.sleep(30)
    if not a.demo:
        threading.Thread(target=preload_layouts, daemon=True, name="flare-ground-preload").start()
    from .presence import Presence
    engine.presence = Presence(settings, engine, flight=lambda: app.flight, enabled=not a.demo)
    engine.profile_override = lambda: settings.get("aircraft_profile")
    try:
        from .achievements import Achievements
        engine.achievements = Achievements(logbook, publish=hub.publish)
    except Exception:
        log.exception("Achievements unavailable")
    app.port = a.port
    try:
        srv = serve(engine, logbook, hub, a.host, a.port, app=app, retry_s=15)
    except OSError:
        if _flare_running(a.port):
            log.info("Flare is already running on port %d; this copy exits", a.port)
            if not a.minimized and a.ui in ("auto", "window", "browser"):
                webbrowser.open(f"http://localhost:{a.port}/")
            return 0
        _error_box(f"Port {a.port} is in use by another program.")
        return 3
    from .resume import Resume
    resume = Resume((HOME / "demo" if a.demo else HOME) / "inflight.json", engine, app)
    resume.path.parent.mkdir(parents=True, exist_ok=True)
    engine.resume = resume
    if resume.restore():                       # Flare was closed mid-flight (e.g. to update): carry on
        engine.on_first_sample = resume.check
    resume.start()
    app.quit_hooks.append(resume.save)
    engine.start()
    engine.presence.start()
    app.scenery.scan_async()                  # which airports you have add-on scenery for (quick after the first time)
    if not a.demo:
        engine.online.start()
    from .leaderboard import Leaderboard
    engine.leaderboard = Leaderboard(settings, logbook, key=engine.presence.key, enabled=not a.demo)
    engine.leaderboard.start()
    from .premium import Premium
    engine.premium = Premium(settings, logbook, key=engine.presence.key, enabled=not a.demo)
    engine.premium.start()
    from .friends import Friends
    engine.friends = Friends(settings, logbook, key=engine.presence.key, enabled=not a.demo, publish=hub.publish)
    engine.friends.start()
    from .mapshots import MapShots
    engine.mapshots = MapShots(settings, engine, key=engine.presence.key, flight=lambda: app.flight, enabled=not a.demo)
    from .teams import Teams
    engine.teams = Teams(settings, key=engine.presence.key, enabled=not a.demo,
                         on_joined=lambda: engine.leaderboard.kick() if engine.leaderboard is not None else None)
    updater.beta = lambda: bool(settings.get("early_access")) and engine.premium.active
    from .autosave import AutoSaver
    engine.autosaver = AutoSaver(HOME if not a.demo else HOME / "demo", settings, engine, engine.premium,
                                 flight=lambda: app.flight)
    engine.autosaver.start()
    from .copilot import Copilot
    copilot = Copilot(settings, engine, flight=app.plan, premium=engine.premium, publish=hub.publish)
    copilot.logbook = logbook
    copilot.start()
    from .discord import DiscordPresence
    app.discord = DiscordPresence(settings, engine, flight=lambda: app.flight)
    app.discord.start()

    def take_notes():                      # called when a flight is logged
        app.diversion = None
        notes = (settings.get("flight_notes") or "").strip()
        if notes:
            settings.update({"flight_notes": ""})
        return notes
    engine.take_notes = take_notes
    threading.Thread(target=srv.serve_forever, daemon=True, name="flare-http").start()

    if runways_path is not None and not len(runways):
        log.info("No runway database yet; downloading it in the background")
        app.update_runways()
    if not a.demo:
        app.refresh_installed_panels()
    # no plan is loaded at startup: the flight card waits for you to choose SimBrief, plan it here, etc.
    if not a.no_update:
        updater.start_background(auto_download=lambda: bool(settings.get("auto_update")))

    host = "localhost" if a.host in ("0.0.0.0", "127.0.0.1", "::") else a.host
    url = f"http://{host}:{a.port}/"
    ui = a.ui
    if ui == "auto":
        from . import gui
        ui = "window" if gui.available() else "browser"
    log.info("Dashboard at %s (ui=%s)", url, ui)

    if ui == "window":
        from . import gui
        try:
            gui.run_window(url, app, title=f"Flare {__version__}", minimized=a.minimized)
            app.before_quit()
            return 0
        except Exception as e:  # e.g. WebView2 runtime missing
            log.exception("Desktop window failed; falling back to the browser")
            _error_box(f"Couldn't open the Flare window ({e}).\nOpening the dashboard in your browser instead.")
            ui = "browser"
    if ui == "browser":
        webbrowser.open(url)
    print(f"Flare {__version__} running at {url}  (Ctrl+C to quit)")
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        pass
    app.before_quit()
    return 0


def make_source(sim: str, xplane: str):
    """MSFS (SimConnect), X-Plane (UDP), or both at once ("auto")."""
    from .sources.xplane import XPlaneSource
    host, _, port = (xplane or "127.0.0.1").partition(":")
    xp = XPlaneSource(host or "127.0.0.1", int(port or 49000))
    if sim == "xplane":
        return xp
    try:
        from .sources.simconnect import SimConnectSource
        msfs = SimConnectSource()
    except RuntimeError as e:
        if sim == "msfs":
            raise
        logging.getLogger("flare").info("MSFS not available (%s); listening for X-Plane only", e)
        return xp
    if sim == "msfs":
        return msfs
    from .sources.auto import AutoSource
    return AutoSource([msfs, xp])


def _flare_running(port: int) -> bool:
    import urllib.request
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/ping", timeout=2) as r:
            return r.status == 200
    except Exception:
        return False


def cmd_update_runways(a: argparse.Namespace) -> int:
    print("Downloading OurAirports runway data...")
    p = RunwayDB.download(a.runways or DEFAULT_PATH)
    print(f"Saved {len(RunwayDB.load(p))} runway ends to {p}")
    return 0


def cmd_export(a: argparse.Namespace) -> int:
    data = Logbook(a.db or HOME / "logbook.db").export_csv()
    if a.out == "-":
        sys.stdout.write(data)
    else:
        Path(a.out).write_text(data, encoding="utf-8")
        print(f"Wrote {a.out}")
    return 0


def cmd_selftest(a: argparse.Namespace) -> int:
    """Used by CI on the built exe: verifies bundled modules and data load."""
    from . import gui
    from .sources import simconnect
    lines = [f"version={__version__}", f"frozen={FROZEN}", f"webview={gui.available()}",
             f"simconnect_dll={simconnect.find_dll()}", f"demo_runways={len(RunwayDB.load(BUNDLED_DEMO))}",
             f"web={(Path(__file__).parent / 'web' / 'index.html').is_file()}",
             f"assets={(Path(__file__).parent / 'web' / 'assets' / 'wordmark.png').is_file()}"]
    out = "\n".join(lines) + "\n"
    if a.out:
        Path(a.out).write_text(out, encoding="utf-8")
    else:
        print(out, end="")
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    handed = simproc.take_handoff(HOME) if FROZEN and not argv else None
    if handed is not None:                         # this copy replaces one that MSFS started
        argv = handed
        sys.argv[1:] = handed                      # kept when Flare restarts itself to update
    ap = argparse.ArgumentParser(prog="flare", description="Landing analysis for Microsoft Flight Simulator")
    ap.add_argument("-v", "--verbose", action="store_true")
    ap.add_argument("--version", action="version", version=f"Flare {__version__}")
    sub = ap.add_subparsers(dest="cmd")

    r = sub.add_parser("run", help="connect to MSFS and open the app (default)")
    r.add_argument("--demo", action="store_true", help="synthetic flights, no simulator needed")
    r.add_argument("--sim", choices=["auto", "msfs", "xplane"], help="which simulator to read (default: auto)")
    r.add_argument("--xplane", metavar="HOST[:PORT]", help="X-Plane address (default 127.0.0.1:49000)")
    r.add_argument("--speed", type=float, default=1.0, help="demo playback speed")
    r.add_argument("--ui", choices=["auto", "window", "browser", "none"], default="auto",
                   help="desktop window (default), browser tab, or no UI")
    r.add_argument("--no-browser", dest="ui", action="store_const", const="none", help="same as --ui none")
    r.add_argument("--no-update", action="store_true", help="don't check for updates")
    r.add_argument("--minimized", action="store_true", help="start with the window minimised (used by auto-start)")
    r.add_argument("--host", default="127.0.0.1", help="use 0.0.0.0 to view from a tablet/phone")
    r.add_argument("--port", type=int, default=8765)
    r.add_argument("--db", type=Path)
    r.add_argument("--runways", type=Path)
    r.set_defaults(fn=cmd_run)

    u = sub.add_parser("update-runways", help="download the worldwide runway database")
    u.add_argument("--runways", type=Path)
    u.set_defaults(fn=cmd_update_runways)

    e = sub.add_parser("export", help="export the logbook as CSV")
    e.add_argument("out", nargs="?", default="-")
    e.add_argument("--db", type=Path)
    e.set_defaults(fn=cmd_export)

    t = sub.add_parser("selftest", help=argparse.SUPPRESS)
    t.add_argument("--out")
    t.set_defaults(fn=cmd_selftest)

    if not any(x in sub.choices for x in argv) and not any(x in ("-h", "--help", "--version") for x in argv):
        argv = ["run", *argv]
    a = ap.parse_args(argv)
    a.handed_off = handed is not None
    _setup_logging(a.verbose)
    return a.fn(a)


if __name__ == "__main__":
    raise SystemExit(main())
