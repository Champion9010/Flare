"""Engine thread (source -> detector -> logbook) plus a small local web server."""
from __future__ import annotations

import json
import logging
import queue
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Iterable, Optional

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
        self.annotate = None            # optional callback that enriches reports (e.g. SimBrief flight)
        self._thread = threading.Thread(target=self._run, daemon=True, name="flare-engine")

    @property
    def status(self) -> str:
        return getattr(self.source, "status", "")

    def start(self) -> None:
        self._thread.start()

    def _run(self) -> None:
        next_pub = 0.0
        while True:
            try:
                for s in self.source:
                    self.last_sample = s
                    for ev, rep in self.detector.feed(s):
                        self._on_event(ev, rep)
                    now = time.monotonic()
                    if now >= next_pub:
                        next_pub = now + self.period
                        self.hub.publish("telemetry", {**s.to_dict(), "state": self.detector.state,
                                                       "status": self.status})
            except Exception:
                log.exception("Data source failed; restarting in 5 s")
                time.sleep(5)

    def _on_event(self, ev: str, rep: dict) -> None:
        if self.annotate:
            try:
                self.annotate(rep)
            except Exception:
                log.exception("annotate failed")
        if ev == "touchdown":
            self.last_touchdown = rep
            self.hub.publish("touchdown", rep)
            log.info("Touchdown: %d fpm, %.2f G (%s)", rep["touchdown"]["vs_fpm"],
                     rep["touchdown"]["g_peak"], rep["touchdown"]["label"])
        elif ev == "landing":
            self.logbook.add(rep)
            self.hub.publish("landing", rep)
            log.info("Landing #%s logged: score %s (%s)", rep["id"], rep["score"]["total"],
                     rep["score"]["grade"])


def make_handler(engine: Engine, logbook: Logbook, hub: Hub, app=None):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt, *args):  # quiet
            log.debug("%s - " + fmt, self.address_string(), *args)

        def _send(self, code: int, body: bytes, ctype: str, extra: Optional[dict] = None):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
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
            if path == "/overlay":
                return self._send(200, (WEB / "overlay.html").read_bytes(), "text/html; charset=utf-8")
            if path == "/api/status":
                s = engine.last_sample
                return self._json({"status": engine.status, "state": engine.detector.state,
                                   "sample": s.to_dict() if s else None, "stats": logbook.stats(),
                                   "runways": len(engine.detector.runways or [])})
            if path == "/api/landings":
                return self._json(logbook.list())
            if path == "/api/app":
                return self._json(app.info() if app else {"version": __version__, "update": None})
            if path.startswith("/api/landings/"):
                tail = path.rsplit("/", 1)[1]
                if tail == "latest":
                    rows = logbook.list(1)
                    rep = logbook.get(rows[0]["id"]) if rows else None
                else:
                    rep = logbook.get(int(tail)) if tail.isdigit() else None
                return self._json(rep) if rep else self._json({"error": "not found"}, 404)
            if path == "/api/export.csv":
                return self._send(200, logbook.export_csv().encode(), "text/csv",
                                  {"Content-Disposition": 'attachment; filename="landings.csv"'})
            if path == "/events":
                return self._sse()
            self._json({"error": "not found"}, 404)

        def _trusted(self) -> bool:
            # Mutating calls only from this PC, and only with a custom header (which
            # browsers won't send cross-site without a CORS preflight we never grant).
            return self.client_address[0] in ("127.0.0.1", "::1") and self.headers.get("X-Flare") == "1"

        def do_POST(self):
            path = self.path.split("?", 1)[0]
            length = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(length) if length else b""
            if not self._trusted():
                return self._json({"error": "forbidden"}, 403)
            if app is None:
                return self._json({"error": "not available"}, 404)
            if path == "/api/settings":
                try:
                    changes = json.loads(body or b"{}")
                except ValueError:
                    return self._json({"error": "bad json"}, 400)
                app.settings.update(changes)
                return self._json(app.info())
            if path == "/api/update/check":
                app.check_update()
                return self._json(app.info())
            if path == "/api/update/install":
                if not app.updater.state.get("can_install"):
                    return self._json({"error": "Self-update only works in the Windows exe"}, 400)
                app.install_update()
                return self._json({"ok": True})
            if path == "/api/simbrief/fetch":
                app.fetch_simbrief()
                return self._json(app.info())
            if path == "/api/simbrief/clear":
                app.clear_flight()
                return self._json(app.info())
            if path == "/api/runways/update":
                app.update_runways()
                return self._json(app.info())
            if path == "/api/overlay":
                if app.open_overlay:
                    app.open_overlay()
                    return self._json({"ok": True})
                return self._json({"error": "no desktop window"}, 400)
            self._json({"error": "not found"}, 404)

        def do_DELETE(self):
            if not self._trusted():
                return self._json({"error": "forbidden"}, 403)
            tail = self.path.rsplit("/", 1)[1]
            if self.path.startswith("/api/landings/") and tail.isdigit():
                ok = logbook.delete(int(tail))
                return self._json({"deleted": ok}, 200 if ok else 404)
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
            srv = _Server((host, port), make_handler(engine, logbook, hub, app))
            break
        except OSError:
            if time.monotonic() >= deadline:
                raise
            time.sleep(0.5)
    srv.daemon_threads = True
    return srv
