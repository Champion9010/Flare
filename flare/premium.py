"""Flare Premium in the app (free): status, licence keys from when it was sold, and the premium features that live on
the Flare service (profile style, cloud logbook, flight parties).

Premium is switched on per account on the Flare service, never by this app alone, so the features that need the
service are enforced there. The app only caches the last answer for offline use.
"""
from __future__ import annotations

import json
import logging
import threading
import time
from typing import Any, Callable, Optional

from .leaderboard import flight_uid
from .presence import _get, _post, server_url

log = logging.getLogger(__name__)

REFRESH_S = 6 * 3600
CLOUD_EVERY_S = 900
TRACK_POINTS = 3600            # a 1-second path for flights up to an hour; longer ones are thinned
FEATURES = [
    ("badge", "Premium badge and your own colour on the map and leaderboard"),
    ("profile", "Public pilot profile with live flight tracking to share with anyone"),
    ("cloud", "Cloud logbook: every flight backed up and restored on any PC"),
    ("party", "Flight parties: fly together and see your group highlighted on the map"),
    ("overlay", "Stream overlay for OBS with live data and your landing results"),
    ("early", "Early access to new Flare versions"),
]


def _thin(track, n=TRACK_POINTS):
    if not isinstance(track, list) or len(track) <= n:
        return track
    step = len(track) / n
    out = [track[int(i * step)] for i in range(n)]
    out[-1] = track[-1]
    return out


class Premium:
    def __init__(self, settings, logbook, key: Callable[[], str], enabled: bool = True,
                 post: Callable = _post, get: Callable = _get):
        self.settings, self.logbook, self.key, self.enabled = settings, logbook, key, enabled
        self.post, self.get = post, get
        self.state: dict = settings.get("premium_cache") or {}
        self.updated = 0.0
        self.error: Optional[str] = None
        self.cloud_status = ""
        self._lock = threading.Lock()
        self._kick = threading.Event()

    # ------------------------------------------------------------------ status
    @property
    def active(self) -> bool:
        s = self.state or {}
        until = s.get("until")
        return bool(s.get("premium")) and (not until or until / 1000 > time.time())

    def _call(self, path: str, body: Optional[dict] = None) -> dict:
        base = server_url()
        if not base or not self.enabled:
            raise OSError("Flare Premium isn't available in this build")
        return self.post(base + path, {"key": self.key(), **(body or {})})

    def refresh(self) -> dict:
        try:
            d = self._call("/v1/premium/status")
        except (OSError, ValueError) as e:
            self.error = str(e) if "available" in str(e) else "Flare service unreachable"
            return self.info()
        if d.get("error"):
            self.error = d["error"]
            return self.info()
        self.error, self.updated = None, time.time()
        self._store(d)
        return self.info()

    def _store(self, d: dict) -> None:
        self.state = d
        cache = {k: d.get(k) for k in ("premium", "until", "source", "fid")}
        changes: dict[str, Any] = {"premium_cache": cache}
        if d.get("fid"):
            changes["account_fid"] = int(d["fid"])
        self.settings.update(changes)

    def info(self) -> dict:
        s = dict(self.state or {})
        s.update({"active": self.active, "error": self.error, "features": [f for _, f in FEATURES],
                  "licence": bool(self.settings.get("licence_key")), "cloud_status": self.cloud_status,
                  "early_access": bool(self.settings.get("early_access")),
                  "public_url": f"{server_url()}/p/{s.get('fid')}" if server_url() and s.get("fid") else None})
        return s

    def free(self, on: bool = True) -> dict:
        """Turn Premium on or off: it's free, but it backs your flights up to the cloud, so it's yours to choose."""
        try:
            d = self._call("/v1/premium/free", {"on": bool(on)})
        except (OSError, ValueError) as e:
            return {**self.info(), "error": str(e)}
        if d.get("error"):
            return {**self.info(), "error": d["error"]}
        self.error, self.updated = None, time.time()
        self._store(d)
        if self.active:
            self.kick()
        return self.info()

    # ------------------------------------------------------------------ licence keys
    def activate(self, licence: str) -> dict:
        try:
            d = self._call("/v1/premium/activate", {"licence": (licence or "").strip()})
        except (OSError, ValueError) as e:
            return {"error": str(e)}
        if d.get("error"):
            return {"error": d["error"]}
        self.settings.update({"licence_key": licence.strip(), "licence_instance": d.get("instance_id") or ""})
        if d.get("status"):
            self._store(d["status"])
        if d.get("moved"):
            # this PC joined an existing account: bring its cloud logbook over and don't re-upload old flights
            self.settings.update({"lb_profile_sent": ""})
            threading.Thread(target=self.restore, daemon=True).start()
        return {**self.info(), "moved": bool(d.get("moved"))}

    def deactivate(self) -> dict:
        key, inst = self.settings.get("licence_key"), self.settings.get("licence_instance")
        if key and inst:
            try:
                self._call("/v1/premium/deactivate", {"licence": key, "instance": inst})
            except (OSError, ValueError):
                pass
        self.settings.update({"licence_key": "", "licence_instance": ""})
        return self.refresh()

    # ------------------------------------------------------------------ profile style + parties
    def style(self, changes: dict) -> dict:
        try:
            d = self._call("/v1/premium/style", {k: v for k, v in changes.items() if k in ("color", "bio", "home", "public")})
        except (OSError, ValueError) as e:
            return {"error": str(e)}
        if d.get("error"):
            return d
        return self.refresh()

    def party(self, action: str, code: str = "", name: str = "") -> dict:
        try:
            d = self._call("/v1/party", {"action": action, "code": code, "name": name})
        except (OSError, ValueError) as e:
            return {"error": str(e)}
        if d.get("error"):
            return d
        self.state = {**(self.state or {}), "party": d.get("party")}
        return self.info()

    # ------------------------------------------------------------------ cloud logbook
    def cloud_sync(self) -> int:
        """Upload flights not yet in the cloud. Returns how many were sent."""
        if not self.active or not server_url():
            return 0
        sent = 0
        with self._lock:
            while True:
                done = int(self.settings.get("cloud_synced") or 0)
                rows = self.logbook.query_all("SELECT id, report FROM flights WHERE id > ? ORDER BY id LIMIT 25", (done,))
                if not rows:
                    break
                batch = []
                for r in rows:
                    try:
                        rep = json.loads(r["report"])
                    except (ValueError, TypeError):
                        continue
                    rep["track"] = _thin(rep.get("track"))
                    data = json.dumps(rep, separators=(",", ":"))
                    if len(data) > 240 * 1024:
                        rep["track"] = _thin(rep.get("track"), 1500)
                        data = json.dumps(rep, separators=(",", ":"))
                    batch.append({"uid": flight_uid(r["id"], rep), "ended": int(time.time() * 1000), "data": data})
                d = self._call("/v1/cloud/put", {"flights": batch})
                if d.get("error"):
                    raise OSError(d["error"])
                sent += d.get("stored", 0)
                self.settings.update({"cloud_synced": int(rows[-1]["id"])})
        if sent:
            self.cloud_status = f"{sent} flight(s) backed up"
        return sent

    def restore(self) -> dict:
        """Bring flights from the cloud logbook that aren't on this PC into the local logbook."""
        if not self.active:
            return {"error": "premium required"}
        with self._lock:
            have = set()
            for r in self.logbook.query_all("SELECT id, report FROM flights"):
                try:
                    have.add(flight_uid(r["id"], json.loads(r["report"])))
                except (ValueError, TypeError):
                    pass
            added, offset = 0, 0
            while True:
                try:
                    d = self._call("/v1/cloud/list", {"offset": offset, "limit": 100})
                except (OSError, ValueError) as e:
                    return {"error": str(e)}
                if d.get("error"):
                    return d
                for it in d.get("items", []):
                    if it["uid"] in have:
                        continue
                    try:
                        rep = json.loads(it["data"])
                    except ValueError:
                        continue
                    rep["cloud_uid"] = it["uid"]
                    rep.pop("id", None)
                    self.logbook.add_flight(rep)
                    have.add(it["uid"])
                    added += 1
                offset += len(d.get("items", []))
                if not d.get("items") or offset >= d.get("total", 0):
                    break
            top = self.logbook.query_one("SELECT MAX(id) AS m FROM flights")
            if added and top and top["m"]:
                # restored flights are already in the cloud and on the leaderboard
                self.settings.update({"cloud_synced": int(top["m"]), "lb_synced": int(top["m"])})
        self.cloud_status = f"{added} flight(s) restored from the cloud"
        log.info("Cloud logbook: %s", self.cloud_status)
        return {"ok": True, "restored": added}

    # ------------------------------------------------------------------ background
    def kick(self) -> None:
        self._kick.set()

    def run(self) -> None:
        last_refresh = 0.0
        while True:
            try:
                if time.time() - last_refresh > REFRESH_S or not self.updated:
                    self.refresh()
                    last_refresh = time.time()
                self.cloud_sync()
            except Exception as e:
                log.debug("Premium background task failed: %s", e)
            self._kick.wait(CLOUD_EVERY_S)
            self._kick.clear()
            time.sleep(2)

    def start(self) -> None:
        if self.enabled:
            threading.Thread(target=self.run, daemon=True, name="flare-premium").start()
