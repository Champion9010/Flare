"""Command line entry point: `flare run`, `flare update-runways`, `flare export`."""
from __future__ import annotations

import argparse
import logging
import os
import sys
import webbrowser
from pathlib import Path

from .detector import LandingDetector
from .runways import BUNDLED_DEMO, DEFAULT_PATH, RunwayDB
from .server import Engine, Hub, serve
from .storage import Logbook

HOME = Path(os.environ.get("FLARE_HOME", Path.home() / ".flare"))


def cmd_run(a: argparse.Namespace) -> int:
    if a.demo:
        from .sources.demo import DemoSource
        runways = RunwayDB.load(a.runways or BUNDLED_DEMO)
        source = DemoSource(speed=a.speed, runways=RunwayDB.load(BUNDLED_DEMO))
        db_path = a.db or HOME / "demo_logbook.db"
    else:
        from .sources.simconnect import SimConnectSource
        runways = RunwayDB.load(a.runways or DEFAULT_PATH)
        if not len(runways):
            print("Tip: run `flare update-runways` once to enable runway / touchdown-zone analysis.")
        try:
            source = SimConnectSource()
        except RuntimeError as e:
            print(f"error: {e}", file=sys.stderr)
            return 2
        db_path = a.db or HOME / "logbook.db"

    logbook = Logbook(db_path)
    hub = Hub()
    engine = Engine(source, LandingDetector(runways=runways), logbook, hub)
    engine.start()
    srv = serve(engine, logbook, hub, a.host, a.port)
    url = f"http://{'localhost' if a.host in ('0.0.0.0', '127.0.0.1') else a.host}:{a.port}/"
    print(f"Flare running — dashboard {url}  overlay {url}overlay  (Ctrl+C to quit)")
    if not a.no_browser:
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


def cmd_update_runways(a: argparse.Namespace) -> int:
    print("Downloading OurAirports runway data…")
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


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="flare", description="Landing analysis for Microsoft Flight Simulator")
    ap.add_argument("-v", "--verbose", action="store_true")
    sub = ap.add_subparsers(dest="cmd")

    r = sub.add_parser("run", help="connect to MSFS and serve the dashboard")
    r.add_argument("--demo", action="store_true", help="synthetic flights, no simulator needed")
    r.add_argument("--speed", type=float, default=1.0, help="demo playback speed")
    r.add_argument("--host", default="127.0.0.1", help="use 0.0.0.0 to view from a tablet/phone")
    r.add_argument("--port", type=int, default=8765)
    r.add_argument("--db", type=Path)
    r.add_argument("--runways", type=Path)
    r.add_argument("--no-browser", action="store_true")
    r.set_defaults(fn=cmd_run)

    u = sub.add_parser("update-runways", help="download the worldwide runway database")
    u.add_argument("--runways", type=Path)
    u.set_defaults(fn=cmd_update_runways)

    e = sub.add_parser("export", help="export the logbook as CSV")
    e.add_argument("out", nargs="?", default="-")
    e.add_argument("--db", type=Path)
    e.set_defaults(fn=cmd_export)

    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.DEBUG if a.verbose else logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    if not getattr(a, "fn", None):
        a = ap.parse_args(["run", *(argv or sys.argv[1:])])
    return a.fn(a)


if __name__ == "__main__":
    raise SystemExit(main())
