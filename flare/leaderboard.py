"""Leaderboard: upload completed flights to the Flare live service and fetch the rankings.

Only finished flights count (a landing, no slew/teleport). Each flight is uploaded once, with its
block time, distance flown, landing score and touchdown rate, bounces and approach stability, aircraft type and airports. Pilots can
opt out (they're then hidden from every board) and choose the name shown. Pilots in a team upload their
flights even when they've opted out, so their teams see them; they stay hidden from the public boards.
"""
from __future__ import annotations

import json
import logging
import threading
import time
import urllib.parse
from datetime import datetime
from typing import Callable, Optional

from .flights import landing_details
from .presence import _get, _post, server_url

log = logging.getLogger(__name__)

SYNC_EVERY_S = 600
BATCH = 50
CACHE_S = 60


def flight_uid(row_id: int, rep: dict) -> str:
    """Stable id for a logged flight, kept when it's restored from the cloud onto another PC."""
    return rep.get("cloud_uid") or f"{row_id}:{rep.get('created_at', '')}"


def flight_entry(row_id: int, rep: dict, landing: Optional[dict] = None) -> Optional[dict]:
    """What gets uploaded for one logged flight, or None if it doesn't count. `landing` is the flight's landing
    report, for flights logged before the flight summary kept its bounces and approach stability."""
    if rep.get("slewed") or not rep.get("landing_id"):
        return None
    times, dist = rep.get("times") or {}, rep.get("distance") or {}
    block = times.get("block_min")
    if not block:
        return None
    try:
        start = datetime.strptime(rep.get("created_at") or "", "%Y-%m-%dT%H:%M:%S").timestamp()
        ended = int((start + block * 60) * 1000)
    except ValueError:
        ended = None
    plan = rep.get("flight") or {}
    rough = ({"bounces": rep.get("landing_bounces"), "unstable": rep.get("landing_unstable")}
             if "landing_bounces" in rep else landing_details(landing))
    return {**rough, "uid": flight_uid(row_id, rep), "ended": ended, "block_min": block,
            "distance_nm": dist.get("flown_nm") or dist.get("great_circle_nm") or 0,
            "score": rep.get("landing_score"), "fpm": rep.get("landing_vs_fpm"),
            "type": (plan.get("aircraft") if plan.get("route_matches", True) else "") or rep.get("aircraft") or "",
            "dep": rep.get("origin") or "", "arr": rep.get("destination") or ""}


class Leaderboard:
    def __init__(self, settings, logbook, key: Callable[[], str], enabled: bool = True,
                 post: Callable = _post, get: Callable = _get):
        self.settings, self.logbook, self.key = settings, logbook, key
        self.enabled, self.post, self.get = enabled, post, get
        self.error: Optional[str] = None
        self._kick = threading.Event()
        self._cache: dict[str, tuple[float, dict]] = {}
        self._lock = threading.Lock()

    def profile(self) -> dict:
        return {"name": (self.settings.get("pilot_name") or "").strip()[:20],
                "hidden": not self.settings.get("leaderboard")}

    # ------------------------------------------------------------------ upload
    def sync(self) -> int:
        """Send the profile if it changed and any flights not uploaded yet. Returns flights sent."""
        base = server_url()
        if not self.enabled or not base:
            return 0
        with self._lock:
            prof = self.profile()
            sig = json.dumps(prof, sort_keys=True)
            if sig != self.settings.get("lb_profile_sent"):
                d = self.post(base + "/v1/profile", {"key": self.key(), **prof})
                if d.get("error"):
                    raise OSError(d["error"])
                self.settings.update({"lb_profile_sent": sig})
                self._cache.clear()
            if prof["hidden"] and not self.settings.get("in_team"):
                return 0                     # off the leaderboard and in no team: nothing to upload
            sent = 0
            while True:
                done = int(self.settings.get("lb_synced") or 0)
                rows = self.logbook.query_all("SELECT id, report FROM flights WHERE id > ? ORDER BY id LIMIT ?",
                                              (done, BATCH))
                if not rows:
                    return sent
                batch = []
                for r in rows:
                    try:
                        rep = json.loads(r["report"])
                        land = (self.logbook.get(rep["landing_id"])
                                if rep.get("landing_id") and "landing_bounces" not in rep else None)
                        e = flight_entry(r["id"], rep, land)
                    except (ValueError, TypeError):
                        e = None
                    if e:
                        batch.append(e)
                if batch:
                    d = self.post(base + "/v1/flights", {"key": self.key(), **prof, "flights": batch})
                    if d.get("error"):
                        raise OSError(d["error"])
                    sent += len(batch)
                    self._cache.clear()
                self.settings.update({"lb_synced": int(rows[-1]["id"])})

    def kick(self) -> None:
        """A flight was just logged: upload it soon."""
        self._kick.set()

    def run(self) -> None:
        while True:
            try:
                n = self.sync()
                self.error = None
                if n:
                    log.info("Leaderboard: uploaded %d flight(s)", n)
            except Exception as e:                      # offline, service down: try again later
                self.error = "Leaderboard unreachable"
                log.debug("Leaderboard sync failed: %s", e)
            self._kick.wait(SYNC_EVERY_S)
            self._kick.clear()
            time.sleep(2)

    def start(self) -> None:
        threading.Thread(target=self.run, daemon=True, name="flare-leaderboard").start()

    # ------------------------------------------------------------------ read
    def board(self, board: str = "users", period: str = "month", sort: str = "time",
              limit: int = 25, offset: int = 0) -> dict:
        base = server_url()
        if not base:
            return {"error": "The leaderboard isn't available in this build", "rows": []}
        q = urllib.parse.urlencode({"board": board, "period": period, "sort": sort, "limit": limit, "offset": offset})
        hit = self._cache.get(q)
        if hit and time.time() - hit[0] < CACHE_S:
            return hit[1]
        try:
            d = self.get(base + "/v1/leaderboard?" + q)
        except (OSError, ValueError):
            return {"error": "Leaderboard unreachable", "rows": []}
        self._cache[q] = (time.time(), d)
        return d

    def airport(self, icao: str) -> dict:
        """Flare flights at one airport: {top: this month's pilots there, month, week, today}."""
        base = server_url()
        if not base:
            return {"error": "The leaderboard isn't available in this build", "top": []}
        q = "airport:" + icao
        hit = self._cache.get(q)
        if hit and time.time() - hit[0] < CACHE_S:
            return hit[1]
        try:
            d = self.get(base + "/v1/airport?" + urllib.parse.urlencode({"icao": icao}))
        except (OSError, ValueError):
            return {"error": "Leaderboard unreachable", "top": []}
        self._cache[q] = (time.time(), d)
        return d

    def me(self, period: str = "month", sort: str = "time") -> dict:
        base = server_url()
        if not base or not self.enabled:
            return {"error": "not available"}
        try:
            d = self.post(base + "/v1/me", {"key": self.key(), "period": period, "sort": sort})
        except (OSError, ValueError):
            return {"error": "Leaderboard unreachable"}
        d["opted_out"] = not self.settings.get("leaderboard")
        return d
