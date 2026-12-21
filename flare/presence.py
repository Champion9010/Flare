"""Flare live traffic: share your position with other Flare pilots and see theirs on the map.

While a real simulator is connected, Flare reports its position to the Flare live service every
15 seconds and gets everyone else's position back in the same request. Only what's needed to
draw an aircraft on a map is sent: position, altitude, heading, speed, callsign, aircraft type
and planned airports. Each copy of Flare identifies itself by a random key that never leaves
this computer except to that service, which shows only a one-way hash of it.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import secrets
import threading
import time
import urllib.error
import urllib.request
from typing import Callable, Optional

from . import __version__

log = logging.getLogger(__name__)

INTERVAL_S = 15
FRESH_S = 300           # keep sharing the last position this long without new data (sim paused, in a menu, loading)
STALE_S = 90            # traffic older than this is dropped from the map


def server_url() -> str:
    """The Flare live service: set at build time by CI after it deploys the service (or FLARE_SERVER)."""
    from . import _build
    return (os.environ.get("FLARE_SERVER") or getattr(_build, "LIVE_SERVER", "") or "").rstrip("/")


def public_id(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()[:16]


def flare_id(key: str) -> int:
    """8-digit number to share with friends (the live service derives the same one from the key)."""
    return int(hashlib.sha256(key.encode()).hexdigest()[:12], 16) % 90_000_000 + 10_000_000


def _post(url: str, body: dict, method: str = "POST", timeout: float = 10) -> dict:
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method=method,
                                 headers={"Content-Type": "application/json", "User-Agent": f"Flare/{__version__}"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        try:
            return json.load(e)
        except Exception:
            return {"error": f"HTTP {e.code}"}


def _get(url: str, timeout: float = 10) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": f"Flare/{__version__}"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


class Presence:
    def __init__(self, settings, engine, flight: Callable[[], Optional[dict]] = lambda: None,
                 post: Callable = _post, get: Callable = _get, enabled: bool = True):
        self.settings, self.engine, self.flight = settings, engine, flight
        self.post, self.get = post, get
        self.enabled = enabled                 # False in demo mode: never share made-up flights
        self.pilots: list[dict] = []
        self.updated = 0.0                     # wall time of the last good answer
        self.error: Optional[str] = None
        self.sharing = False                   # whether the last cycle sent our position
        self.wanted_until = 0.0                # someone has the map open (traffic is fetched even if not sharing)
        self._lock = threading.Lock()
        self._kick = threading.Event()
        self._photos: dict = {}                # registration -> (when looked up, photo or None)
        self._was_sharing = False
        from .trails import TrailStore
        self.trails = TrailStore()
        if enabled:
            self.key()                         # create the identity now so Settings can show the Flare ID

    # ---------------------------------------------------------------- identity
    def key(self) -> str:
        k = self.settings.get("presence_key") or ""
        if len(k) != 32:
            k = secrets.token_hex(16)
            self.settings.update({"presence_key": k})
        return k

    @property
    def my_id(self) -> str:
        return public_id(self.key())

    # ---------------------------------------------------------------- report
    def report(self) -> Optional[dict]:
        """What we'd send right now, or None when we shouldn't share."""
        if not self.enabled or not self.settings.get("share_position"):
            return None
        s = self.engine.last_sample
        status = (self.engine.status or "")
        if s is None or not status.startswith("Connected") or \
                time.time() - getattr(self.engine, "last_sample_wall", 0) > FRESH_S:
            return None
        plan = self.flight() or {}
        # flying online, the network callsign comes before the plan's: it's the one you're flying as, and how the map
        # knows your Flare aircraft and your VATSIM/IVAO one are the same (a group flight can share one plan)
        sess = getattr(getattr(self.engine, "online", None), "session", None)
        net_cs = str((sess or {}).get("callsign") or "") if isinstance(sess, dict) else ""
        callsign = (self.settings.get("callsign") or net_cs or plan.get("callsign") or plan.get("flight") or "").strip()
        out = {
            "key": self.key(), "lat": round(s.lat, 5), "lon": round(s.lon, 5), "alt": round(s.alt_ft),
            "hdg": round(s.heading_deg) % 360, "gs": round(s.gs_kt), "on_ground": bool(s.on_ground),
            "callsign": callsign.upper().replace(" ", "")[:10], "type": plan.get("aircraft") or "",
            "dep": plan.get("origin") or "", "arr": plan.get("destination") or "",
            "sim": "xplane" if "X-Plane" in status else "msfs", "version": __version__,
        }
        # what other pilots see on your flight card when they hover or click you: registration, flight number,
        # when you left the gate and your scheduled block times (each only when known)
        extra = {"reg": str(plan.get("registration") or "").upper().replace(" ", "")[:10],
                 "flight": str(plan.get("flight") or "").upper().replace(" ", "")[:10],
                 "off": self._off_blocks(), "sched_out": plan.get("sched_out"), "sched_in": plan.get("sched_in"),
                 "route": " ".join(str(plan.get("route") or "").upper().split())[:600]}
        extra.update(self._photo_of(plan))
        for k, v in extra.items():
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                v = round(v) if v > 0 else None
            if v:
                out[k] = v
        return out

    def _photo_of(self, plan: dict) -> dict:
        """The photo of the aircraft you're flying, as your hangar shows it: your own picture, or Planespotters'
        with the photographer's name (only https addresses)."""
        hg = getattr(self.engine, "hangar", None)
        if hg is None:
            return {}
        try:
            a = hg.get(int(plan["hangar_id"])) if plan.get("hangar_id") else None
            if a is None and plan.get("registration"):
                a = hg.find(plan["registration"])
        except Exception as e:                      # the hangar is a nicety here: never stop sharing over it
            log.debug("No hangar aircraft for the live map: %s", e)
            return {}
        photo = str((a or {}).get("photo") or "")
        if not photo.startswith("https://") or len(photo) > 490:
            return {}
        by = (a or {}).get("photo_by") or {}
        return {"photo": photo, "photo_by": str(by.get("name") or "")[:60], "photo_link": str(by.get("link") or "")[:490]}

    def _off_blocks(self) -> Optional[float]:
        """When the flight in progress left the gate (Unix seconds), or None before that."""
        fb = getattr(self.engine, "flights", None)
        if fb is None:
            return None
        f = getattr(fb, "flight", None) or {}
        off = f.get("block_off_wall") if f else (getattr(fb, "taxi_start_wall", None)
                                                  if getattr(fb, "taxi_start", None) is not None else None)
        return off if isinstance(off, (int, float)) and off > 0 and not f.get("block_on_wall") else None

    def cycle(self) -> None:
        base = server_url()
        if not base:
            self.error = "The Flare live map isn't available in this build"
            return
        body = self.report()
        try:
            if body:
                d = self.post(base + "/v1/position", body)
            elif self._was_sharing:            # stopped sharing or the sim closed: leave straight away
                self.post(base + "/v1/position", {"key": self.key()}, method="DELETE")
                d = self.get(base + "/v1/traffic") if time.time() < self.wanted_until else None
            elif time.time() < self.wanted_until:
                d = self.get(base + "/v1/traffic")
            else:
                d = None
            self._was_sharing = bool(body)
            if d is None:
                return
            if d.get("error") and "pilots" not in d:
                self.error = str(d["error"])
                return
            me = self.my_id
            with self._lock:
                self.pilots = [p for p in d.get("pilots", []) if isinstance(p, dict) and p.get("id") != me]
                self.trails.feed("flare", self.pilots, key="id")
                self.updated = time.time()
                self.error = None
                self.sharing = bool(body)
        except (OSError, ValueError) as e:
            self.error = "Flare live service unreachable"
            log.debug("Presence cycle failed: %s", e)

    # ---------------------------------------------------------------- map feed
    def online(self) -> dict:
        """Same shape as the online networks: {pilots, atc, sectors, error}."""
        self.wanted_until = time.time() + 60
        if not self.updated and not self.error:
            self.cycle()
        with self._lock:
            pilots = self.pilots if time.time() - self.updated < STALE_S else []
            return {"pilots": [{"callsign": p.get("callsign") or "FLARE", "uid": p.get("id"),
                                "trail": self.trails.short(f"flare:{p.get('id')}"), "lat": p.get("lat"), "lon": p.get("lon"),
                                "alt": p.get("alt") or 0, "hdg": p.get("hdg") or 0, "gs": p.get("gs") or 0,
                                "type": p.get("type") or "", "dep": p.get("dep") or "", "arr": p.get("arr") or "",
                                "sim": p.get("sim") or "", "on_ground": bool(p.get("on_ground")),
                                "fid": p.get("fid"), "premium": bool(p.get("premium")),
                                "color": p.get("color"), "party": p.get("party"), "name": p.get("name") or "",
                                "reg": p.get("reg") or "", "flight": p.get("flight") or "", "off": p.get("off") or None,
                                "sched_out": p.get("sched_out") or None, "sched_in": p.get("sched_in") or None,
                                "photo": p.get("photo") or "", "photo_by": p.get("photo_by") or "",
                                "photo_link": p.get("photo_link") or ""}
                               for p in pilots if p.get("lat") is not None and p.get("lon") is not None],
                    "atc": [], "sectors": {}, "error": self.error, "sharing": self.sharing}

    def filed(self, uid: str) -> Optional[dict]:
        """A Flare pilot's plan, as their last report had it: {dep, arr, route}."""
        with self._lock:
            p = next((x for x in self.pilots if x.get("id") == uid), None)
        return {"dep": p.get("dep") or "", "arr": p.get("arr") or "", "route": p.get("route") or ""} if p else None

    def trail(self, uid: str) -> Optional[list]:
        """A Flare pilot's whole flight so far: from the live service, which records it, if it has more than we've seen."""
        import re
        local = self.trails.full(f"flare:{uid}") or []
        base = server_url()
        if base and re.fullmatch(r"[0-9a-f]{16}", uid or ""):
            try:
                remote = self.get(f"{base}/v1/track?net=flare&id={uid}").get("track") or []
                if len(remote) > len(local):
                    return remote + local[-1:]
            except (OSError, ValueError) as e:
                log.debug("Couldn't load %s's track from the Flare service: %s", uid, e)
        return local or None

    def photo(self, reg: str, fetch: Optional[Callable] = None) -> Optional[dict]:
        """A photo of another pilot's airframe for their flight card (Planespotters.net, with the credit), cached:
        {src, credit, link} or None. Looked up again after an hour when there was none."""
        import re
        from .hangar import fetch_photo
        reg = re.sub(r"[^A-Z0-9-]", "", str(reg or "").upper())[:10]
        if len(reg) < 2:
            return None
        hit = self._photos.get(reg)
        if hit and (hit[1] or time.time() - hit[0] < 3600):
            return hit[1]
        try:
            ph = (fetch or fetch_photo)(reg)
        except (OSError, ValueError) as e:
            log.debug("No photo for %s: %s", reg, e)
            ph = None
        out = {"src": ph["photo_auto"], "credit": ph.get("photo_credit") or "", "link": ph.get("photo_link") or ""} if ph else None
        if len(self._photos) > 500:
            self._photos.clear()
        self._photos[reg] = (time.time(), out)
        return out

    def kick(self) -> None:
        """Settings changed (e.g. private mode): report or leave the map now, not at the next cycle."""
        self._kick.set()

    def run(self) -> None:
        while True:
            try:
                self.cycle()
            except Exception:
                log.exception("Presence failed")
            self._kick.wait(INTERVAL_S)
            self._kick.clear()

    def start(self) -> None:
        threading.Thread(target=self.run, daemon=True, name="flare-presence").start()
