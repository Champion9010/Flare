"""Teams: groups of pilots (a virtual airline, a squadron, friends) who see each other's flying.

Teams live on the Flare live service. Start one and share its invite code, or join one with a code. Members see
who's in the team, who's flying right now (and where, on the map, in the team's colour), the team's totals and its
latest flights. The figures come from the flights each pilot uploads for the leaderboard: while you're in a team
they're uploaded even if you're off the public leaderboard, and stay hidden from it (only your teams see them).
"""
from __future__ import annotations

import logging
import threading
import time
from typing import Callable, Optional

from .presence import _post, server_url

log = logging.getLogger(__name__)

ACTIONS = ("create", "join", "leave", "get", "update", "kick", "role", "delete", "messages", "post", "unpost")
READS = ("get", "messages", "post", "unpost")      # nothing about your teams themselves changes
CACHE_S = 60


class Teams:
    def __init__(self, settings, key: Callable[[], str], enabled: bool = True, post: Callable = _post,
                 on_joined: Optional[Callable[[], None]] = None):
        self.settings, self.key, self.enabled, self.post = settings, key, enabled, post
        self.on_joined = on_joined                 # e.g. upload your flights now, so the team sees them
        self._lock = threading.Lock()
        self._mine: Optional[dict] = None
        self._at = 0.0

    def _call(self, path: str, body: Optional[dict] = None) -> dict:
        base = server_url()
        if not base or not self.enabled:
            return {"error": "Teams aren't available in this build"}
        try:
            d = self.post(base + path, {"key": self.key(), **(body or {})})
        except OSError:
            return {"error": "Flare service unreachable"}
        if not isinstance(d, dict):
            return {"error": "Flare service unreachable"}
        if d.get("error") == "not found":
            return {"error": "The Flare service doesn't support teams yet. Try again after the next Flare update."}
        return d

    def mine(self, fresh: bool = False) -> dict:
        """Your teams: {teams: [{id, name, tag, color, role, members, fids}]}. Cached for a minute."""
        with self._lock:
            if not fresh and self._mine is not None and time.time() - self._at < CACHE_S:
                return self._mine
        d = self._call("/v1/teams")
        if d.get("error"):
            return {"teams": [], "error": d["error"]}
        d["teams"] = [t for t in d.get("teams") or [] if isinstance(t, dict)]
        with self._lock:
            self._mine, self._at = d, time.time()
        in_team = bool(d["teams"])
        if bool(self.settings.get("in_team")) != in_team:
            self.settings.update({"in_team": in_team})
            if in_team and self.on_joined:
                self.on_joined()
        return d

    def act(self, action: str, body: dict) -> dict:
        """create / join / leave / get / update / kick / role / delete, and the team chat's messages / post / unpost."""
        if action not in ACTIONS:
            return {"error": "not found"}
        body = {k: v for k, v in (body or {}).items() if k != "key"}
        d = self._call("/v1/teams/" + action, body)
        if action not in READS and d.get("ok"):
            self.mine(fresh=True)                   # membership or names changed: refresh the map's teammates
        return d
