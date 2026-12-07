import pytest

from flare.account import delete_account, reset_account
from flare.app import Settings
from flare.hangar import Hangar
from flare.storage import Logbook


def setup(tmp_path):
    s = Settings(tmp_path / "s.json")
    s.update({"presence_key": "a" * 32, "account_fid": 12345678, "pilot_name": "Champ", "friends": "1,2",
              "licence_key": "LIC", "premium_cache": {"premium": True}})
    lb = Logbook(":memory:")
    lb.add_flight({"created_at": "2026-11-01T10:00:00", "origin": "EGJJ", "destination": "EGLL", "aircraft": "A320",
                   "times": {"block_min": 60, "air_min": 50}, "distance": {"flown_nm": 200.0}, "fuel": {"block_lb": 1},
                   "score": {"total": 80, "grade": "B"}, "flight": {"registration": "G-EZAB"}})
    Hangar(lb)
    return s, lb


def test_delete_online_resets_identity_and_keeps_logbook(tmp_path):
    s, lb = setup(tmp_path)
    calls = []
    r = delete_account(s, lb, lambda path, body: calls.append((path, body)) or {"ok": True})
    assert r == {"ok": True, "online": True, "wiped": False, "backup": None}
    assert calls == [("/v1/account/delete", {"confirm": "DELETE"})]
    assert s.get("presence_key") == "" and s.get("account_fid") == 0 and s.get("pilot_name") == "" and s.get("friends") == ""
    assert s.get("licence_key") == "" and s.get("premium_cache") == {}
    assert s.get("lb_synced") == 1                       # old flights aren't re-uploaded under the new identity
    assert len(lb.list_flights()) == 1


@pytest.mark.parametrize("call", [lambda p, b: {"error": "Cancel your Premium subscription first"},
                                  lambda p, b: (_ for _ in ()).throw(OSError("offline"))])
def test_refused_or_offline_changes_nothing(tmp_path, call):
    s, lb = setup(tmp_path)
    backups = []
    r = delete_account(s, lb, call, wipe_local=True, backup=lambda: backups.append(1) or "b.zip")
    assert r["error"] and s.get("presence_key") == "a" * 32 and len(lb.list_flights()) == 1


def test_wipe_local_backs_up_first(tmp_path):
    s, lb = setup(tmp_path)
    r = delete_account(s, lb, None, wipe_local=True, backup=lambda: "b.zip")
    assert r == {"ok": True, "online": False, "wiped": True, "backup": "b.zip"}
    assert lb.list_flights() == [] and Hangar(lb).list() == [] and s.get("lb_synced") == 0

    s, lb = setup(tmp_path)
    def broken():
        raise OSError("disk full")
    with pytest.raises(OSError):
        delete_account(s, lb, lambda p, b: {"ok": True}, wipe_local=True, backup=broken)
    assert len(lb.list_flights()) == 1 and s.get("presence_key") == "a" * 32


def test_reset_empties_the_logbook_but_keeps_the_account(tmp_path):
    s, lb = setup(tmp_path)
    calls = []
    r = reset_account(s, lb, lambda path, body: calls.append((path, body)) or {"ok": True, "flights": 1}, backup=lambda: "b.zip")
    assert r == {"ok": True, "online": True, "backup": "b.zip", "note": None}
    assert calls == [("/v1/account/reset", {"confirm": "RESET"})]
    assert lb.list_flights() == [] and Hangar(lb).list() == [] and lb.list_achievements() == []
    assert s.get("presence_key") == "a" * 32 and s.get("account_fid") == 12345678 and s.get("friends") == "1,2"
    assert s.get("licence_key") == "LIC" and s.get("pilot_name") == "Champ"
    # flight numbers carry on, so the next flight isn't mistaken for one already uploaded
    nid = lb.add_flight({"created_at": "2026-12-01T10:00:00", "origin": "EGJJ", "destination": "EGKK",
                        "times": {"block_min": 60, "air_min": 50}, "distance": {"flown_nm": 200.0}, "fuel": {"block_lb": 1},
                        "score": {"total": 80, "grade": "B"}})
    assert nid == 2


@pytest.mark.parametrize("call", [lambda p, b: {"error": "nope"}, lambda p, b: (_ for _ in ()).throw(OSError("offline"))])
def test_reset_refused_or_offline_changes_nothing(tmp_path, call):
    s, lb = setup(tmp_path)
    r = reset_account(s, lb, call, backup=lambda: "b.zip")
    assert r["error"] and len(lb.list_flights()) == 1


def test_reset_with_an_older_service_still_resets_this_pc(tmp_path):
    s, lb = setup(tmp_path)
    r = reset_account(s, lb, lambda p, b: {"error": "not found"})
    assert r["ok"] and not r["online"] and r["note"] and lb.list_flights() == []


def test_reset_stops_if_the_backup_fails(tmp_path):
    s, lb = setup(tmp_path)

    def broken():
        raise OSError("disk full")
    with pytest.raises(OSError):
        reset_account(s, lb, None, backup=broken)
    assert len(lb.list_flights()) == 1
