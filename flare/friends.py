"""Friends: see the flights, landings and departures of pilots you're friends with.

Your friend list (Flare IDs, set in the map's Layers panel or Settings) is sent to the Flare live service. A
friendship counts once both pilots have added each other; then each can see the other's flight history, with the
full flight report and its departure and landing reports. Your own flights are shared with friends unless you turn
that off ("share_friends"), which also removes what was shared. Only your newest flights are kept there.

Each shared flight is the logged flight report (its track thinned) with its departure and landing reports. Your
network ID is always left out, and your flight notes too unless you opt in ("share_notes"): then they're shared as
the flight's remarks.

Every couple of minutes Flare also asks who has added you: someone new gets a notification ("friend_request"), and so
does a friend you added who has just added you back ("friend_accepted"). Requests you haven't looked at yet are
counted on the Friends button until you open the page. You can ignore a request, which hides it on this PC.
"""
from __future__ import annotations

import base64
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
CHECK_EVERY_S = 120             # who has added you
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
    def __init__(self, settings, logbook, key: Callable[[], str], enabled: bool = True, post: Callable = _post,
                 publish: Optional[Callable[[str, dict], None]] = None):
        self.settings, self.logbook, self.key, self.enabled, self.post = settings, logbook, key, enabled, post
        self.publish = publish
        self.requests: list[dict] = []          # who has added you (not ignored), from the last check
        self.error: Optional[str] = None
        self._lock = threading.Lock()
        self._kick = threading.Event()
        self._cache: dict = {}
        self._images: dict = {}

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
        ignored = self._ids("friend_requests_ignored")
        d["requests"] = [r for r in d.get("requests") or [] if r.get("fid") not in ignored]
        self.requests = d["requests"]
        return d

    # ------------------------------------------------------------------ who added you
    def _ids(self, key: str) -> set[int]:
        v = self.settings.get(key)
        return {int(x) for x in v if str(x).isdigit()} if isinstance(v, list) else set()

    def unseen(self) -> int:
        """Requests you haven't looked at yet (the badge on the Friends button)."""
        seen = self._ids("friend_requests_seen")
        return sum(1 for r in self.requests if r.get("fid") not in seen)

    def pending(self) -> dict:
        return {"unseen": self.unseen(), "requests": self.requests}

    def mark_seen(self) -> None:
        """The Friends page is open: everyone who added you has been seen."""
        self.settings.update({"friend_requests_seen": sorted(r["fid"] for r in self.requests if r.get("fid"))})
        self._badge()

    def ignore(self, fid: int) -> dict:
        ignored = self._ids("friend_requests_ignored") | {int(fid)}
        self.settings.update({"friend_requests_ignored": sorted(ignored)[-500:]})
        self.requests = [r for r in self.requests if r.get("fid") != int(fid)]
        self._badge()
        return self.status()

    def _badge(self) -> None:
        if self.publish:
            self.publish("friends", {"unseen": self.unseen()})

    def check(self) -> list[tuple[str, dict]]:
        """Ask who has added you and notify about anything new. Returns the notifications sent."""
        if not self.enabled or not server_url():
            return []
        d = self.status()
        if d.get("error"):
            return []
        out: list[tuple[str, dict]] = []
        notified = self._ids("friend_requests_notified")
        for r in self.requests:
            if r.get("fid") and r["fid"] not in notified:
                out.append(("friend_request", {"fid": r["fid"], "name": r.get("name") or ""}))
        mutual = {f["fid"] for f in d.get("friends") or [] if f.get("mutual")}
        if self.settings.get("friends_mutual_learned"):  # the first check only learns who is already a friend
            for f in d.get("friends") or []:
                # someone who had added you first became a friend because you added them back: nothing to announce
                if f.get("mutual") and f["fid"] not in self._ids("friends_mutual_known") and f["fid"] not in notified:
                    out.append(("friend_accepted", {"fid": f["fid"], "name": f.get("name") or ""}))
        # only current requests are remembered: someone who removes you and adds you again is news again
        self.settings.update({"friend_requests_notified": sorted(r["fid"] for r in self.requests if r.get("fid")),
                              "friends_mutual_known": sorted(mutual), "friends_mutual_learned": True})
        for kind, body in out:
            log.info("Friends: %s from %s", kind, body["fid"])
            if self.publish:
                self.publish(kind, {**body, "unseen": self.unseen()})
        if out and any(k == "friend_accepted" for k, _ in out):
            self.kick()                                  # a new friend: share your flights with them
        self._badge()
        return out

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

    def reshare(self, row_id: int) -> None:
        """A shared flight was edited: send it again (flights not shared yet go with the next sync)."""
        if not self.enabled or not server_url() or not self.sharing or not self.ids():
            return
        if row_id > max(int(self.settings.get("friends_synced") or 0), 0):
            return
        r = self.logbook.query_one("SELECT id, report FROM flights WHERE id = ?", (row_id,))
        try:
            e = shared_entry(r["id"], json.loads(r["report"]), self.logbook, self.sharing_notes) if r else None
            if e:
                self._call("/v1/friends/share", {"flights": [e]})
        except (OSError, ValueError, TypeError) as ex:
            log.debug("Couldn't share an edited flight again: %s", ex)

    def unshare(self, row_id: int, rep: dict) -> None:
        """A flight was deleted from the logbook: take it off what friends see."""
        if not self.enabled or not server_url():
            return
        try:
            self._call("/v1/friends/unshare", {"uid": flight_uid(row_id, rep)})
        except (OSError, ValueError) as e:
            log.debug("Couldn't unshare a deleted flight: %s", e)

    # ------------------------------------------------------------------ your profile, for friends (profile.js sends it)
    def profile_put(self, body: dict) -> dict:
        """Your bio, a few figures and which pictures to show; answers which pictures still have to be uploaded."""
        if not self.settings.get("share_profile") is not False or body.get("clear"):
            body = {"clear": True}
        else:
            body = {k: body.get(k) for k in ("bio", "meta", "images")}
        try:
            return self._call("/v1/friends/profile/put", body)
        except (OSError, ValueError) as e:
            return {"error": str(e) if "available" in str(e) else "Flare service unreachable"}

    def profile_image(self, body: dict) -> dict:
        if not self.settings.get("share_profile") is not False:
            return {"error": "Your profile isn't shared"}
        try:
            return self._call("/v1/friends/profile/image", {k: body.get(k) for k in ("slot", "ver", "caption", "data")})
        except (OSError, ValueError) as e:
            return {"error": str(e) if "available" in str(e) else "Flare service unreachable"}

    # ------------------------------------------------------------------ a friend's profile
    def friend_profile(self, fid: int) -> dict:
        k = ("profile", fid)
        hit = self._cache.get(k)
        if hit and time.time() - hit[0] < CACHE_S:
            return hit[1]
        try:
            d = self._call("/v1/friends/profile/get", {"fid": int(fid)})
        except (OSError, ValueError) as e:
            return {"error": str(e) if "available" in str(e) else "Flare service unreachable", "images": []}
        if d.get("error") == "not found":                       # a service from before profiles
            return {"fid": fid, "shared": False, "images": []}
        if not d.get("error"):
            self._cache[k] = (time.time(), d)
        return d

    def friend_image(self, fid: int, slot: str, ver: str) -> Optional[bytes]:
        """One of a friend's pictures (kept in memory by version: a new picture has a new version)."""
        k = ("img", fid, slot, ver)
        if k in self._images:
            return self._images[k]
        try:
            d = self._call("/v1/friends/profile/img", {"fid": int(fid), "slot": str(slot)})
            raw = base64.b64decode(str(d.get("data") or ""), validate=False) if not d.get("error") else b""
        except (OSError, ValueError) as e:
            log.debug("Couldn't fetch a friend's picture: %s", e)
            return None
        if not raw:
            return None
        if len(self._images) > 60:
            self._images.clear()
        self._images[("img", fid, slot, str(d.get("ver") or ver))] = raw
        return raw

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
        try:                                      # a friend on an older Flare: why their landing was overweight
            from .overweight import backfill
            backfill(doc.get("landing"), doc.get("departure"), doc.get("flight"))
        except Exception:
            log.exception("Couldn't explain a friend's overweight landing")
        return {"fid": d.get("fid"), "name": d.get("name") or "", "uid": d.get("uid"), **doc}

    # ------------------------------------------------------------------ background
    def kick(self) -> None:
        self._kick.set()

    def run(self) -> None:
        last_share = 0.0
        while True:
            try:
                self.check()
            except Exception as e:
                log.debug("Friends check failed: %s", e)
            if self._kick.is_set() or time.time() - last_share >= SYNC_EVERY_S:
                self._kick.clear()
                last_share = time.time()
                try:
                    n = self.share_sync()
                    self.error = None
                    if n:
                        log.info("Friends: shared %d flight(s)", n)
                except Exception as e:                   # offline, service down: try again later
                    self.error = "Flare service unreachable"
                    log.debug("Friends sync failed: %s", e)
            if self._kick.wait(CHECK_EVERY_S):
                time.sleep(2)

    def start(self) -> None:
        if self.enabled:
            threading.Thread(target=self.run, daemon=True, name="flare-friends").start()
