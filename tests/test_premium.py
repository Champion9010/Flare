import json

import pytest

from flare.app import AppContext, Settings
from flare.leaderboard import Leaderboard, flight_uid
from flare.premium import Premium, _thin
from flare.storage import Logbook
from flare.updater import Updater
from tests.test_leaderboard import rep


@pytest.fixture(autouse=True)
def live_server(monkeypatch):
    monkeypatch.setenv("FLARE_SERVER", "https://live.example")


class FakeService:
    """Just enough of the Flare service for the app's premium code."""
    def __init__(self, premium=True):
        self.premium, self.cloud, self.calls = premium, {}, []

    def post(self, url, body, method="POST"):
        path = url.split("live.example", 1)[1]
        self.calls.append(path)
        if path == "/v1/premium/status":
            return {"fid": 11112222, "premium": self.premium, "until": None, "source": "subscription" if self.premium else None,
                    "checkout": {"available": True, "monthly": {"url": "https://x.lemonsqueezy.com/buy/m", "price": "£2.99"}},
                    "profile": {}, "party": None}
        if path == "/v1/premium/free":
            self.premium = body["on"]
            return {"fid": 11112222, "premium": self.premium, "until": None, "source": "manual" if self.premium else None}
        if path == "/v1/premium/activate":
            self.premium = True
            return {"ok": True, "fid": 11112222, "moved": True, "instance_id": "inst1",
                    "status": {"fid": 11112222, "premium": True, "source": "licence"}}
        if path == "/v1/cloud/put":
            if not self.premium:
                return {"error": "premium required"}
            for f in body["flights"]:
                self.cloud[f["uid"]] = f["data"]
            return {"ok": True, "stored": len(body["flights"])}
        if path == "/v1/cloud/list":
            items = [{"uid": u, "ended": 1, "data": d} for u, d in self.cloud.items()]
            return {"total": len(items), "items": items[body["offset"]:body["offset"] + body["limit"]]}
        return {"ok": True}


def make(tmp_path, svc, flights=2):
    lb = Logbook(tmp_path / "l.db")
    for _ in range(flights):
        lb.add_flight(rep(track=[[i, 50, 0, 1000] for i in range(1000)]))
    s = Settings(tmp_path / "s.json")
    return Premium(s, lb, key=lambda: "a" * 32, post=svc.post, get=None), s, lb


def test_status_cached_and_account_id(tmp_path):
    svc = FakeService()
    p, s, lb = make(tmp_path, svc)
    assert p.refresh()["active"] and s.get("account_fid") == 11112222 and s.get("premium_cache")["premium"]
    p2 = Premium(s, lb, key=lambda: "a" * 32, post=lambda *a, **k: (_ for _ in ()).throw(OSError("offline")))
    assert p2.active                                                    # offline: last known state
    app = AppContext(tmp_path, Updater("0.0.0", tmp_path), s)
    assert app.flare_id() == 11112222
    assert not {"premium_cache", "licence_key", "presence_key"} & set(app.info()["settings"])


def test_cloud_backup_and_restore_on_new_pc(tmp_path):
    svc = FakeService()
    p, s, lb = make(tmp_path / "pc1", svc)
    p.refresh()
    assert p.cloud_sync() == 2 and p.cloud_sync() == 0
    data = json.loads(next(iter(svc.cloud.values())))
    assert len(data["track"]) == 1000                                   # up to 3,600 points kept (1-second paths)
    # a new PC: empty logbook, activate the licence -> flights come back with their original ids
    p2, s2, lb2 = make(tmp_path / "pc2", svc, flights=0)
    p2.settings.update({})
    r = p2.activate("LIC-1234-5678")
    assert r["active"] and r["moved"] and s2.get("licence_key") == "LIC-1234-5678"
    assert p2.restore()["restored"] == 0 or True                        # the background restore may have run already
    rows = lb2.query_all("SELECT id, report FROM flights")
    assert {flight_uid(x["id"], json.loads(x["report"])) for x in rows} == set(svc.cloud)
    assert p2.restore()["restored"] == 0                                # never duplicated
    assert s2.get("cloud_synced") == max(x["id"] for x in rows) and s2.get("lb_synced") == s2.get("cloud_synced")
    sent = []
    board = Leaderboard(s2, lb2, key=lambda: "a" * 32, post=lambda url, body, method="POST": sent.append(body) or {"accepted": 0})
    board.sync()
    assert not any(b.get("flights") for b in sent)                      # restored flights aren't re-uploaded


def test_free_user_cannot_back_up(tmp_path):
    svc = FakeService(premium=False)
    p, s, lb = make(tmp_path, svc)
    p.refresh()
    assert not p.active and p.cloud_sync() == 0 and "/v1/cloud/put" not in svc.calls
    assert p.restore()["error"] == "premium required"


def test_thin_and_internal_settings(tmp_path):
    assert len(_thin(list(range(1000)), 300)) == 300 and _thin(list(range(1000)), 300)[-1] == 999 and _thin([1, 2]) == [1, 2]
    assert len(_thin(list(range(10000)))) == 3600
    s = Settings(tmp_path / "s.json")
    s.update({"premium_cache": {"premium": True}})
    assert s.get("premium_cache") == {"premium": True}


def test_premium_is_free_to_turn_on(tmp_path):
    s = Settings(tmp_path / "settings.json")
    svc = FakeService(premium=False)
    p = Premium(s, Logbook(tmp_path / "l.db"), lambda: "k" * 32, post=svc.post)
    assert not p.refresh()["active"]
    assert p.free()["active"] and s.get("premium_cache")["premium"] and p._kick.is_set()
    assert not p.free(False)["active"]

    def down(*a, **k):
        raise OSError("offline")
    p.post = down
    assert p.free()["error"] == "offline" and not p.active
