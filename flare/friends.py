"""Friends: see the flights, landings and departures of pilots you're friends with.

Your friend list (Flare IDs, set in the map's Layers panel or Settings) is sent to the Flare live service. A
friendship counts once both pilots have added each other; then each can see the other's flight history, with the
full flight report and its departure and landing reports. Your own flights are shared with friends unless you turn
that off ("share_friends"), which also removes what was shared. Only your newest flights are kept there.

Each shared flight is the logged flight report (its track thinned) with its departure and landing reports. Your
network ID is always left out, and your flight notes too unless you opt in ("share_notes"): then they're shared as
the flight's remarks.
"""
from __future__ import annotations

import json
import logging
import threading
import time
from datetime import datetime
from typing import Callable, Optional

from .leaderboard import flight_uid
from .presence import _post, server_url

log = logging.getLogger(__name__)

SYNC_EVERY_S = 900
KEEP = 300                      # the service keeps this many of your newest flights
TRACK_POINTS = 600
MAX_DATA = 190 * 1024
MAX_REMARKS = 2000
REMARKS_PREVIEW = 140
BATCH_BYTES = 600 * 1024        # the service takes requests up to 1 MB
CACHE_S = 30


def _thin(seq, n):
    if not isinstance(seq, list) or len(seq) <= n:
        return seq
    step = len(seq) / n
    out = [seq[int(i * step)] for i in range(n)]
    out[-1] = seq[-1]
    return out


def _private(rep: Optional[dict]) -> Optional[dict]:
    """A copy of a report without what stays on this PC: notes and your network ID."""
    if not rep:
        return None
    rep = {k: v for k, v in rep.items() if k not in ("notes", "badges_earned")}
    if isinstance(rep.get("online"), dict):
        rep["online"] = {k: v for k, v in rep["online"].items() if k != "cid"}
    return rep


def remarks_of(rep: dict) -> str:
    return str(rep.get("notes") or "").strip()[:MAX_REMARKS]


def summary(rep: dict, remarks: bool = False) -> dict:
    """The line shown in a friend's flight list."""
    times, dist, sc, plan = rep.get("times") or {}, rep.get("distance") or {}, rep.get("score") or {}, rep.get("flight") or {}
    return {"created_at": rep.get("created_at"), "origin": rep.get("origin"), "destination": rep.get("destination"),
            "origin_rwy": rep.get("origin_rwy"), "destination_rwy": rep.get("destination_rwy"),
            "aircraft": rep.get("aircraft") or "", "flight_no": plan.get("flight") or "",
            "block_min": times.get("block_min"), "air_min": times.get("air_min"),
            "distance_nm": dist.get("flown_nm") or dist.get("great_circle_nm"),
            "score": sc.get("total"), "grade": sc.get("grade"),
            "landing_score": rep.get("landing_score"), "departure_score": rep.get("departure_score"),
            "fpm": rep.get("landing_vs_fpm"), "air_start": bool(rep.get("air_start")), "slewed": bool(rep.get("slewed")),
            "remarks": remarks_of(rep)[:REMARKS_PREVIEW] if remarks else ""}


def ended_ms(rep: dict) -> Optional[int]:
    try:
        start = datetime.strptime(rep.get("created_at") or "", "%Y-%m-%dT%H:%M:%S").timestamp()
    except ValueError:
        return None
    return int((start + ((rep.get("times") or {}).get("block_min") or 0) * 60) * 1000)


def shared_entry(row_id: int, rep: dict, logbook, remarks: bool = False) -> Optional[dict]:
    """What's uploaded for one logged flight, or None if it can't be shared. remarks: include your notes."""
    if not rep.get("landing_id") or not rep.get("times"):
        return None
    flight = _private(rep) or {}
    flight["track"] = _thin(flight.get("track"), TRACK_POINTS)
    flight.pop("id", None)
    if remarks and remarks_of(rep):
        flight["remarks"] = remarks_of(rep)
    landing = departure = None
    if not rep.get("cloud_uid"):          # a flight restored from the cloud: its report ids belong to another PC
        landing = _private(logbook.get(rep["landing_id"]))
        if rep.get("departure_id"):
            departure = _private(logbook.get_departure(rep["departure_id"]))
    doc = {"flight": flight, "landing": landing, "departure": departure}
    data = json.dumps(doc, separators=(",", ":"))
    for slim in ("departure_profile", "landing_profile", "track"):          # too big: drop chart data first
        if len(data) <= MAX_DATA:
            break
        if slim == "track":
            flight["track"] = _thin(flight.get("track"), 150)
        else:
            part = doc[slim.split("_")[0]]
            if part:
                part.pop("profile", None)
        data = json.dumps(doc, separators=(",", ":"))
    if len(data) > MAX_DATA:
        return None
    return {"uid": flight_uid(row_id, rep), "ended": ended_ms(rep), "summary": json.dumps(summary(rep, remarks)), "data": data}


class Friends:
    def __init__(self, settings, logbook, key: Callable[[], str], enabled: bool = True, post: Callable = _post):
        self.settings, self.logbook, self.key, self.enabled, self.post = settings, logbook, key, enabled, post
        self.error: Optional[str] = None
        self._lock = threading.Lock()
        self._kick = threading.Event()
        self._cache: dict = {}

    def ids(self) -> list[int]:
        """Flare IDs on your friend list (the list also holds VATSIM/IVAO CIDs, which are shorter)."""
        out = []
        for part in str(self.settings.get("friends") or "").replace(" ", ",").split(","):
            if part.isdigit() and len(part) == 8:
                out.append(int(part))
        return out

    @property
    def sharing(self) -> bool:
        return self.settings.get("share_friends") is not False

    @property
    def sharing_notes(self) -> bool:
        return self.settings.get("share_notes") is True

    def _call(self, path: str, body: Optional[dict] = None) -> dict:
        base = server_url()
        if not base or not self.enabled:
            raise OSError("Friends aren't available in this build")
        d = self.post(base + path, {"key": self.key(), **(body or {})})
        if not isinstance(d, dict):
            raise ValueError("bad answer")
        return d

    # ------------------------------------------------------------------ list
    def status(self) -> dict:
        """Your friends as the service sees them (mutual or waiting), and who added you."""
        try:
            d = self._call("/v1/friends", {"friends": self.ids(), "share": self.sharing})
        except (OSError, ValueError) as e:
            msg = str(e) if "available" in str(e) else "Flare service unreachable"
            return {"error": msg, "share": self.sharing, "friends": [{"fid": f, "mutual": None} for f in self.ids()], "requests": []}
        if d.get("error") == "not found":
            return {"error": "The Flare service doesn't support friends yet. Try again after the next Flare update.",
                    "share": self.sharing, "friends": [], "requests": []}
        d.setdefault("share", self.sharing)
        d["share_notes"] = self.sharing_notes
        return d

    def set_sharing(self, on: bool, notes: Optional[bool] = None) -> dict:
        changes: dict = {"share_friends": bool(on)}
        if not on:
            changes["friends_synced"] = 0               # turned back on later: share the newest flights again
        if notes is not None and bool(notes) != self.sharing_notes:
            # flights already shared are sent again, with their remarks added or taken out
            changes.update({"share_notes": bool(notes), "friends_synced": 0})
        self.settings.update(changes)
        d = self.status()
        if on:
            self.kick()
        return d

    # ------------------------------------------------------------------ your flights
    def _start_id(self) -> int:
        """Where uploading starts: only the newest flights are kept, so older ones aren't sent."""
        row = self.logbook.query_one("SELECT id FROM flights ORDER BY id DESC LIMIT 1 OFFSET ?", (KEEP,))
        return int(row["id"]) if row else 0

    def share_sync(self) -> int:
        """Upload flights not shared yet. Returns how many were sent."""
        if not self.enabled or not server_url() or not self.sharing or not self.ids():
            return 0
        sent = 0
        with self._lock:
            if not self.settings.get("friends_synced"):
                self.settings.update({"friends_synced": max(self._start_id(), 0) or -1})
            while True:
                done = max(int(self.settings.get("friends_synced") or 0), 0)
                rows = self.logbook.query_all("SELECT id, report FROM flights WHERE id > ? ORDER BY id LIMIT 25", (done,))
                if not rows:
                    return sent
                batch: list[dict] = []
                size, last = 0, done
                for r in rows:
                    try:
                        e = shared_entry(r["id"], json.loads(r["report"]), self.logbook, self.sharing_notes)
                    except (ValueError, TypeError):
                        e = None
                    if e and batch and size + len(e["data"]) > BATCH_BYTES:
                        break
                    if e:
                        batch.append(e)
                        size += len(e["data"])
                    last = int(r["id"])
                if batch:
                    d = self._call("/v1/friends/share", {"flights": batch})
                    if d.get("error"):
                        raise OSError(d["error"])
                    if d.get("sharing") is False:
                        return sent
                    sent += len(batch)
                self.settings.update({"friends_synced": last})

    def unshare(self, row_id: int, rep: dict) -> None:
        """A flight was deleted from the logbook: take it off what friends see."""
        if not self.enabled or not server_url():
            return
        try:
            self._call("/v1/friends/unshare", {"uid": flight_uid(row_id, rep)})
        except (OSError, ValueError) as e:
            log.debug("Couldn't unshare a deleted flight: %s", e)

    # ------------------------------------------------------------------ a friend's flights
    def flights(self, fid: int, offset: int = 0, limit: int = 50) -> dict:
        k = ("list", fid, offset, limit)
        hit = self._cache.get(k)
        if hit and time.time() - hit[0] < CACHE_S:
            return hit[1]
        try:
            d = self._call("/v1/friends/flights", {"fid": int(fid), "offset": int(offset), "limit": int(limit)})
        except (OSError, ValueError) as e:
            return {"error": str(e) if "available" in str(e) else "Flare service unreachable", "items": []}
        if not d.get("error"):
            if len(self._cache) > 100:
                self._cache.clear()
            self._cache[k] = (time.time(), d)
        return d

    def flight(self, fid: int, uid: str) -> dict:
        try:
            d = self._call("/v1/friends/flight", {"fid": int(fid), "uid": str(uid)})
        except (OSError, ValueError) as e:
            return {"error": str(e) if "available" in str(e) else "Flare service unreachable"}
        if d.get("error"):
            return d
        try:
            doc = json.loads(d.get("data") or "{}")
        except ValueError:
            return {"error": "That flight couldn't be read"}
        return {"fid": d.get("fid"), "name": d.get("name") or "", "uid": d.get("uid"), **doc}

    # ------------------------------------------------------------------ background
    def kick(self) -> None:
        self._kick.set()

    def run(self) -> None:
        while True:
            try:
                n = self.share_sync()
                self.error = None
                if n:
                    log.info("Friends: shared %d flight(s)", n)
            except Exception as e:                       # offline, service down: try again later
                self.error = "Flare service unreachable"
                log.debug("Friends sync failed: %s", e)
            self._kick.wait(SYNC_EVERY_S)
            self._kick.clear()
            time.sleep(2)

    def start(self) -> None:
        if self.enabled:
            threading.Thread(target=self.run, daemon=True, name="flare-friends").start()
