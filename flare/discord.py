"""Discord Rich Presence: shows what you're flying on your Discord profile.

Talks to the Discord desktop app over its local IPC pipe (Windows only). Needs a Discord
application ID, built into release builds from the DISCORD_CLIENT_ID repository secret.
"""
from __future__ import annotations

import json
import logging
import os
import struct
import sys
import threading
import time
import uuid
from typing import Any, Callable, Optional

log = logging.getLogger(__name__)

UPDATE_S = 15


def client_id() -> str:
    from . import _build
    v = os.environ.get("FLARE_DISCORD_ID") or getattr(_build, "DISCORD_CLIENT_ID", "") or ""
    return v if v.isdigit() else ""


def phase_text(s, last_landing: Optional[dict] = None) -> str:
    """Short status line for the current moment of the flight."""
    if s is None:
        return "Getting ready"
    if last_landing and time.time() - last_landing.get("at", 0) < 600 and s.on_ground:
        return f"Landed {last_landing.get('fpm')} fpm · {last_landing.get('grade', '')}".strip(" ·")
    if s.on_ground:
        return "At the gate" if s.gs_kt < 3 else "Taxiing" if s.gs_kt < 45 else "Taking off"
    fl = f"FL{round(s.alt_ft / 100):03d}" if s.alt_ft >= 18000 else f"{round(s.alt_ft / 100) * 100:,} ft"
    if s.agl_ft < 3000 and s.vs_fpm < -200:
        return f"On approach · {round(s.ias_kt)} kt"
    if s.vs_fpm > 500:
        return f"Climbing · {fl}"
    if s.vs_fpm < -500:
        return f"Descending · {fl}"
    return f"Cruising · {fl} · {round(s.gs_kt)} kt"


class DiscordPresence:
    def __init__(self, settings, engine, flight: Callable[[], Optional[dict]] = lambda: None):
        self.settings, self.engine, self.flight = settings, engine, flight
        self.pipe: Any = None                     # the IPC pipe (a file) while connected
        self.started = int(time.time())
        self.last_landing: Optional[dict] = None
        self.flying_since: Optional[int] = None   # the elapsed-time clock restarts with each flight
        self.connected = False
        self.status = "Starting…"

    # ------------------------------------------------------------------ IPC
    def _read(self, n: int) -> bytes:
        buf = b""
        while len(buf) < n:                          # a pipe read can return less than asked for
            chunk = self.pipe.read(n - len(buf))
            if not chunk:
                raise OSError("Discord closed the connection")
            buf += chunk
        return buf

    def _send(self, op: int, payload: dict) -> dict:
        data = json.dumps(payload).encode()
        self.pipe.write(struct.pack("<II", op, len(data)) + data)
        self.pipe.flush()
        op_in, n = struct.unpack("<II", self._read(8))
        reply = json.loads(self._read(n) or b"{}") if n else {}
        if op_in == 2:                               # CLOSE: Discord refused us (e.g. unknown application ID)
            raise OSError(f"Discord closed the connection: {reply.get('message') or reply.get('code')}")
        if reply.get("evt") == "ERROR":
            raise ValueError(f"Discord rejected the status: {(reply.get('data') or {}).get('message', 'unknown error')}")
        return reply

    def _connect(self, cid: str) -> bool:
        found = False
        for i in range(10):
            try:
                self.pipe = open(rf"\\?\pipe\discord-ipc-{i}", "r+b", buffering=0)
            except OSError:
                continue
            found = True
            try:
                ready = self._send(0, {"v": 1, "client_id": cid})
                self.connected = True
                user = ((ready.get("data") or {}).get("user") or {}).get("username") or ""
                self._status(f"Connected to Discord{' as ' + user if user else ''}", logging.INFO)
                return True
            except (OSError, ValueError) as e:
                self._status(str(e), logging.WARNING)
                self._close()
        if not found:
            self._status("Discord isn't running (open the Discord desktop app)", logging.INFO)
        return False

    def _status(self, text: str, level: int = logging.DEBUG) -> None:
        """Shown in Settings; logged once each time it changes."""
        if text != self.status:
            log.log(level, "Discord: %s", text)
        self.status = text

    def _close(self) -> None:
        try:
            if self.pipe:
                self.pipe.close()
        except OSError:
            pass
        self.pipe, self.connected = None, False

    # ------------------------------------------------------------------ activity
    def activity(self) -> Optional[dict]:
        """What Discord shows under "Playing Flare": your flight while you fly, a resting status otherwise."""
        assets = {"large_image": "flare", "large_text": "Flare: landing analysis & flight tracking"}
        s = self.engine.last_sample
        plan = self.flight() or {}
        sim_on = s is not None and time.time() - getattr(self.engine, "last_sample_wall", 0) <= 30
        rep = getattr(self.engine, "last_report", None) or {}
        td = rep.get("touchdown") or {}
        if rep.get("kind") == "full_stop" and td.get("vs_fpm") is not None:      # a landing report (not a takeoff)
            tid = rep.get("id")
            if not self.last_landing or self.last_landing.get("id") != tid:
                self.last_landing = {"id": tid, "fpm": td.get("vs_fpm"), "grade": (rep.get("score") or {}).get("grade", ""),
                                     "at": time.time()}
        recent_landing = self.last_landing and time.time() - self.last_landing.get("at", 0) < 600
        parked = sim_on and s.on_ground and s.gs_kt < 3 and s.engines_running is not True
        if not sim_on or (parked and not plan and not recent_landing):
            self.flying_since = None
            return {"details": "Idle", "state": "Parked at the gate" if sim_on else "Between flights",
                    "timestamps": {"start": self.started}, "assets": assets}
        if self.flying_since is None:
            self.flying_since = int(time.time())
        call = plan.get("callsign") or plan.get("flight") or ""
        route = f"{plan.get('origin')} → {plan.get('destination')}" if plan.get("origin") and plan.get("destination") else ""
        craft = plan.get("aircraft") or (s.aircraft or "")[:40]
        details = " · ".join(x for x in (call, route) if x) or (f"Flying the {craft}" if craft else "Free flight")
        if craft and (call or route):
            assets["large_text"] = f"{craft} · Flare"
        return {"details": details[:120], "state": phase_text(s, self.last_landing)[:120],
                "timestamps": {"start": self.flying_since}, "assets": assets}

    def update(self, cid: str) -> None:
        act = self.activity() if self.settings.get("discord") else None
        if not self.connected and not self._connect(cid):
            return
        self._send(1, {"cmd": "SET_ACTIVITY", "args": {"pid": os.getpid(), "activity": act}, "nonce": str(uuid.uuid4())})
        self._status(("Showing on Discord: " + " · ".join(x for x in (act.get("details"), act.get("state")) if x))
                     if act else "Connected to Discord (status hidden)")

    def run(self) -> None:
        cid = client_id()
        while True:
            try:
                self.update(cid)
            except (OSError, ValueError) as e:
                self._status(str(e), logging.WARNING)
                self._close()
            time.sleep(UPDATE_S)

    def start(self) -> None:
        if sys.platform == "win32" and client_id():
            threading.Thread(target=self.run, daemon=True, name="flare-discord").start()
