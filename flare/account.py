"""Your Flare account: delete it from the Flare service and start this PC afresh, or reset it (start the logbook again).

Flare has no logins: a secret key made on first run is your identity on the live map, leaderboard, Premium and
cloud logbook. Deleting the account wipes what the service holds for it and gives this PC a new key, so nothing
links the old data to you. The logbook on this PC is kept unless you ask for it to be wiped too (a backup is saved
first).
"""
from __future__ import annotations

import logging
from typing import Callable, Optional

log = logging.getLogger(__name__)

LOCAL_TABLES = ("landings", "flights", "departures", "summaries", "achievements", "hangar", "trash")


def wipe_logbook(logbook) -> None:
    with logbook._lock:
        for t in LOCAL_TABLES:
            try:
                logbook._db.execute(f"DELETE FROM {t}")
            except Exception:                      # a table this version hasn't created yet
                pass
        logbook._db.commit()


def delete_account(settings, logbook, call: Optional[Callable[[str, dict], dict]], wipe_local: bool = False,
                   backup: Optional[Callable[[], str]] = None) -> dict:
    """call(path, body) talks to the Flare service (None in builds without it). Returns {ok, ...} or {error}."""
    online, backup_path = False, None
    if wipe_local and backup is not None:
        backup_path = backup()                        # first: if it can't be saved, nothing is deleted
    if call is not None:
        try:
            d = call("/v1/account/delete", {"confirm": "DELETE"})
        except (OSError, ValueError):
            return {"error": "Couldn't reach the Flare service, so nothing was deleted. Check your connection and try again."}
        if d.get("error") == "not found":           # the service predates account deletion
            return {"error": "The Flare service can't delete accounts yet. Try again after the next Flare update."}
        if d.get("error"):
            return {"error": d["error"]}
        online = True
    if wipe_local:
        wipe_logbook(logbook)
    newest = (logbook.query_one("SELECT MAX(id) AS m FROM flights") or {"m": 0})["m"] or 0
    settings.update({
        "presence_key": "", "account_fid": 0, "premium_cache": {}, "licence_key": "", "licence_instance": "",
        "pilot_name": "", "callsign": "", "friends": "", "lb_profile_sent": "",
        # flights already in the logbook stay private: only flights from now on are shared under the new identity
        "lb_synced": int(newest), "cloud_synced": int(newest), "friends_synced": int(newest),
        "friend_requests_seen": [], "friend_requests_notified": [], "friend_requests_ignored": [], "friends_mutual_known": [], "friends_mutual_learned": False,
    })
    log.info("Account deleted%s%s", " online" if online else "", " and logbook wiped" if wipe_local else "")
    return {"ok": True, "online": online, "wiped": wipe_local, "backup": backup_path}


def reset_account(settings, logbook, call: Optional[Callable[[str, dict], dict]],
                  backup: Optional[Callable[[], str]] = None) -> dict:
    """Start again with an empty logbook, hangar and badges, keeping the account: your Flare ID, friends, teams,
    Premium, saved flights and settings stay. A backup is saved first. Your leaderboard flights, cloud logbook and the
    flights you shared with friends are cleared from the Flare service too, so your figures start from zero there."""
    backup_path = backup() if backup is not None else None     # first: if it can't be saved, nothing is deleted
    online, note = False, None
    if call is not None:
        try:
            d = call("/v1/account/reset", {"confirm": "RESET"})
        except (OSError, ValueError):
            return {"error": "Couldn't reach the Flare service, so nothing was reset. Check your connection and try again."}
        if d.get("error") == "not found":           # the service predates resets: reset this PC, say what's left
            note = "Your flights already on the leaderboard and shared with friends stay there until the next Flare update."
        elif d.get("error"):
            return {"error": d["error"]}
        else:
            online = True
    wipe_logbook(logbook)
    logbook._routes.clear()
    # flight numbers carry on from where they were, so nothing already uploaded is sent again
    log.info("Account reset%s", " online" if online else "")
    return {"ok": True, "online": online, "backup": backup_path, "note": note}
