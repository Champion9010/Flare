"""Screenshots on the map: post a screenshot from your flight and it shows as a camera on every Flare pilot's map,
where your aircraft was when you posted it. Anyone can open it and like it with a heart.

The screenshot itself always goes into your profile's gallery on this PC (gallery.py). Putting it on the map sends the
Flare live service a smaller copy (and a preview), your aircraft's position, altitude, callsign, type and planned
airports, and the name you fly under. It shows on the map until the flight is over: when Flare logs the flight it tells
the service, and the cameras from that flight come off the map (at most a day if it never hears). The service keeps the
pictures for a month; your gallery keeps them and their like count, so the most liked ones can lead your profile.
"""
from __future__ import annotations

import base64
import logging
import threading
import time
from collections import OrderedDict
from typing import Callable, Optional

from .presence import FRESH_S, _post, server_url

log = logging.getLogger(__name__)

LIST_CACHE_S = 20
LIKES_EVERY_S = 120
THUMBS_KEPT, FULL_KEPT = 300, 24


class MapShots:
    def __init__(self, settings, engine, key: Callable[[], str], flight: Callable[[], Optional[dict]] = lambda: None,
                 enabled: bool = True, post: Callable = _post):
        self.settings, self.engine, self.key, self.flight = settings, engine, key, flight
        self.enabled, self.post = enabled, post
        self._list: tuple[float, dict] = (0.0, {})
        self._images: "OrderedDict[tuple, bytes]" = OrderedDict()
        self._likes_at = 0.0
        self._lock = threading.Lock()

    def _call(self, path: str, body: Optional[dict] = None, timeout: float = 15) -> dict:
        base = server_url()
        if not base or not self.enabled:
            raise OSError("Screenshots on the map aren't available in this build")
        d = self.post(base + path, {"key": self.key(), **(body or {})}, timeout=timeout)
        if not isinstance(d, dict):
            raise ValueError("bad answer")
        return d

    @staticmethod
    def _err(e: Exception) -> dict:
        return {"error": str(e) if "available" in str(e) else "Flare service unreachable"}

    # ------------------------------------------------------------------ where you are
    def position(self) -> Optional[dict]:
        """Your aircraft now: {lat, lon, alt, on_ground, callsign, type, dep, arr}, or None (no simulator)."""
        s = getattr(self.engine, "last_sample", None)
        status = str(getattr(self.engine, "status", "") or "")
        if s is None or not status.startswith("Connected") or time.time() - getattr(self.engine, "last_sample_wall", 0) > FRESH_S:
            return None
        plan = self.flight() or {}
        sess = getattr(getattr(self.engine, "online", None), "session", None)
        net_cs = str((sess or {}).get("callsign") or "") if isinstance(sess, dict) else ""
        callsign = (self.settings.get("callsign") or net_cs or plan.get("callsign") or plan.get("flight") or "").strip()
        return {"lat": round(s.lat, 5), "lon": round(s.lon, 5), "alt": round(s.alt_ft), "on_ground": bool(s.on_ground),
                "callsign": callsign.upper().replace(" ", "")[:10], "type": plan.get("aircraft") or "",
                "dep": plan.get("origin") or "", "arr": plan.get("destination") or ""}

    # ------------------------------------------------------------------ post, list, like
    def share(self, pos: dict, thumb: str, data: str, caption: str = "") -> dict:
        """Put a screenshot on the map at pos. thumb and data are base64 JPEGs the page made smaller."""
        meta = {k: pos.get(k) for k in ("callsign", "type", "dep", "arr", "on_ground")}
        try:
            d = self._call("/v1/shots/post", {"name": self.settings.get("pilot_name") or "", "lat": pos["lat"], "lon": pos["lon"],
                                              "alt": pos.get("alt"), "caption": caption, "meta": meta, "thumb": thumb, "data": data},
                           timeout=40)
        except (OSError, ValueError) as e:
            return self._err(e)
        if d.get("ok"):
            self._list = (0.0, {})                       # show it straight away
        return d

    def list(self) -> dict:
        """The screenshots on the map (cached for a few seconds)."""
        at, d = self._list
        if d and time.time() - at < LIST_CACHE_S:
            return d
        try:
            d = self._call("/v1/shots/list")
        except (OSError, ValueError) as e:
            return {**self._err(e), "shots": (self._list[1] or {}).get("shots", [])}
        if d.get("error") == "not found":                # a service from before screenshots
            d = {"shots": []}
        if not d.get("error"):
            self._list = (time.time(), d)
        return d

    def image(self, sid: str, size: str) -> Optional[bytes]:
        """One screenshot's preview ("thumb") or picture ("full"), kept in memory."""
        k = (sid, size)
        with self._lock:
            if k in self._images:
                self._images.move_to_end(k)
                return self._images[k]
        try:
            d = self._call("/v1/shots/img", {"id": sid, "size": size})
            raw = base64.b64decode(str(d.get("data") or ""), validate=False) if not d.get("error") else b""
        except (OSError, ValueError) as e:
            log.debug("Couldn't fetch a map screenshot: %s", e)
            return None
        if not raw:
            return None
        with self._lock:
            self._images[k] = raw
            keep = {"thumb": THUMBS_KEPT, "full": FULL_KEPT}
            for kind in keep:
                ks = [x for x in self._images if x[1] == kind]
                for old in ks[:max(0, len(ks) - keep[kind])]:
                    self._images.pop(old, None)
        return raw

    def like(self, sid: str, on: bool) -> dict:
        try:
            d = self._call("/v1/shots/like", {"id": sid, "like": bool(on)})
        except (OSError, ValueError) as e:
            return self._err(e)
        if d.get("ok"):                                  # keep the cached list in step
            for s in (self._list[1] or {}).get("shots", []):
                if s.get("id") == sid:
                    s["likes"], s["liked"] = d.get("likes", s.get("likes")), bool(on)
        return d

    def remove(self, sid: str) -> dict:
        try:
            d = self._call("/v1/shots/delete", {"id": sid})
        except (OSError, ValueError) as e:
            return self._err(e)
        self._list = (0.0, {})
        return d

    def flight_ended(self, tries: int = 3, wait_s: float = 20) -> bool:
        """The flight is over: take its screenshots off everyone's map (they stay in your gallery and on your profile)."""
        for i in range(tries):
            try:
                d = self._call("/v1/shots/end")
                if not d.get("error") or d.get("error") == "not found":     # not found: a service from before this
                    self._list = (0.0, {})
                    return True
            except (OSError, ValueError) as e:
                if "available" in str(e):
                    return False
                log.debug("Couldn't take this flight's screenshots off the map: %s", e)
            if i < tries - 1:
                time.sleep(wait_s)
        return False

    def likes(self, force: bool = False) -> Optional[dict]:
        """{map id: likes} for your own screenshots, at most every couple of minutes (None: not asked this time)."""
        if not force and time.time() - self._likes_at < LIKES_EVERY_S:
            return None
        self._likes_at = time.time()
        try:
            d = self._call("/v1/shots/mine")
        except (OSError, ValueError) as e:
            log.debug("Couldn't fetch your screenshots' likes: %s", e)
            return None
        return {str(s.get("id")): int(s.get("likes") or 0) for s in d.get("shots", []) if isinstance(s, dict)}
