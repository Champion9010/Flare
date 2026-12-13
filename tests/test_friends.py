import json

import pytest

from flare.app import Settings
from flare.friends import Friends, shared_entry, summary
from flare.storage import Logbook


@pytest.fixture(autouse=True)
def live_server(monkeypatch):
    monkeypatch.setenv("FLARE_SERVER", "https://live.example")


def landing():
    return {"created_at": "2026-12-01T11:10:00", "kind": "landing", "aircraft": "A20N",
            "touchdown": {"vs_fpm": -140, "g_peak": 1.1}, "score": {"total": 92, "grade": "A"},
            "runway": {"airport": "LFPG", "ident": "27R"}, "notes": "private", "profile": {"t": [0, 1], "hat": [0, 0]},
            "online": {"network": "vatsim", "callsign": "BAW1", "cid": "1234567"}}


def flight(lid, **kw):
    r = {"created_at": "2026-12-01T10:00:00", "type": "flight", "aircraft": "Airbus A320neo", "origin": "EGLL",
         "destination": "LFPG", "landing_id": lid, "departure_id": None, "landing_score": 92, "landing_vs_fpm": -140,
         "times": {"block_min": 75, "air_min": 60}, "distance": {"flown_nm": 210.4}, "fuel": {"block_lb": 4000},
         "score": {"total": 90, "grade": "A"}, "flight": {"flight": "BAW304"}, "notes": "my notes",
         "track": [[i, 51.0, 0.0, 1000, 200, 5000] for i in range(5000)]}
    r.update(kw)
    return r


def test_shared_entry_keeps_reports_and_drops_private_bits(tmp_path):
    lb = Logbook(tmp_path / "l.db")
    lid = lb.add(landing())
    fid = lb.add_flight(flight(lid))
    e = shared_entry(fid, json.loads(lb.query_one("SELECT report FROM flights WHERE id = ?", (fid,))["report"]), lb)
    doc = json.loads(e["data"])
    assert e["uid"] == f"{fid}:2026-12-01T10:00:00"
    assert "notes" not in doc["flight"] and "notes" not in doc["landing"]
    assert doc["landing"]["online"] == {"network": "vatsim", "callsign": "BAW1"}       # no network ID
    assert doc["landing"]["touchdown"]["vs_fpm"] == -140 and doc["landing"]["profile"]
    assert len(doc["flight"]["track"]) == 600
    assert doc["departure"] is None
    s = json.loads(e["summary"])
    assert s["origin"] == "EGLL" and s["fpm"] == -140 and s["flight_no"] == "BAW304" and s["grade"] == "A"
    # a flight restored from the cloud: its landing id belongs to another PC, so no landing report is attached
    restored = shared_entry(9, flight(lid, cloud_uid="x"), lb)
    assert json.loads(restored["data"])["landing"] is None and restored["uid"] == "x"
    assert shared_entry(1, flight(None), lb) is None
    assert summary({})["aircraft"] == ""


def make(tmp_path, answer=None):
    lb = Logbook(tmp_path / "l.db")
    calls = []

    def post(url, body, method="POST"):
        calls.append((url.split("/v1/", 1)[1], body))
        return (answer or {}).get(url.split("/v1/", 1)[1], {"ok": True, "stored": len(body.get("flights", []))})
    s = Settings(tmp_path / "s.json")
    return Friends(s, lb, key=lambda: "a" * 32, post=post), s, lb, calls


def test_share_sync_needs_friends_and_respects_opt_out(tmp_path):
    fr, s, lb, calls = make(tmp_path)
    for _ in range(3):
        lb.add_flight(flight(lb.add(landing())))
    assert fr.share_sync() == 0 and not calls                  # no friends yet: nothing to share
    s.update({"friends": "12345678,1234567"})                  # a Flare ID and a VATSIM CID
    assert fr.ids() == [12345678]
    assert fr.share_sync() == 3
    assert calls[-1][0] == "friends/share" and len(calls[-1][1]["flights"]) == 3
    assert fr.share_sync() == 0                                # already shared
    lb.add_flight(flight(lb.add(landing())))
    assert fr.share_sync() == 1
    fr.set_sharing(False)
    assert calls[-1][0] == "friends" and calls[-1][1]["share"] is False and calls[-1][1]["friends"] == [12345678]
    lb.add_flight(flight(lb.add(landing())))
    n = len(calls)
    assert fr.share_sync() == 0 and len(calls) == n


def test_only_the_newest_flights_are_shared_the_first_time(tmp_path, monkeypatch):
    import flare.friends as friends
    monkeypatch.setattr(friends, "KEEP", 2)
    fr, s, lb, calls = make(tmp_path)
    for _ in range(5):
        lb.add_flight(flight(lb.add(landing()), track=[]))
    s.update({"friends": "12345678"})
    assert fr.share_sync() == 2


def test_status_and_errors(tmp_path):
    fr, s, lb, calls = make(tmp_path, {"friends": {"error": "not found"}})
    s.update({"friends": "12345678"})
    assert "doesn't support friends" in fr.status()["error"]

    def down(url, body, method="POST"):
        raise OSError("offline")
    fr.post = down
    d = fr.status()
    assert d["error"] == "Flare service unreachable" and d["friends"] == [{"fid": 12345678, "mutual": None}]
    assert fr.flights(12345678)["error"] == "Flare service unreachable"


def test_friend_flight_is_unpacked(tmp_path):
    data = json.dumps({"flight": {"origin": "EGLL"}, "landing": {"kind": "landing"}, "departure": None})
    fr, s, lb, calls = make(tmp_path, {"friends/flight": {"fid": 12345678, "name": "Ace", "uid": "u", "data": data},
                                       "friends/flights": {"error": "You can only see the flights of friends who have added you back"}})
    d = fr.flight(12345678, "u")
    assert d["name"] == "Ace" and d["flight"]["origin"] == "EGLL" and d["landing"]["kind"] == "landing"
    assert "added you back" in fr.flights(12345678)["error"]


def test_notes_are_shared_as_remarks_only_when_opted_in(tmp_path):
    lb = Logbook(tmp_path / "l.db")
    lid = lb.add(landing())
    rep = flight(lid, notes="  Late runway change, gusty  ")
    off = shared_entry(1, rep, lb)
    assert "remarks" not in json.loads(off["data"])["flight"] and json.loads(off["summary"])["remarks"] == ""
    on = shared_entry(1, rep, lb, remarks=True)
    assert json.loads(on["data"])["flight"]["remarks"] == "Late runway change, gusty"
    assert "notes" not in json.loads(on["data"])["flight"]
    assert json.loads(on["summary"])["remarks"] == "Late runway change, gusty"
    long = shared_entry(1, flight(lid, notes="x" * 5000), lb, remarks=True)
    assert len(json.loads(long["data"])["flight"]["remarks"]) == 2000 and len(json.loads(long["summary"])["remarks"]) == 140


def test_turning_remarks_on_or_off_shares_flights_again(tmp_path):
    fr, s, lb, calls = make(tmp_path)
    s.update({"friends": "12345678"})
    lb.add_flight(flight(lb.add(landing()), notes="hello"))
    assert fr.share_sync() == 1
    assert "remarks" not in json.loads(calls[-1][1]["flights"][0]["data"])["flight"]
    assert fr.status()["share_notes"] is False
    fr.set_sharing(True, notes=True)
    assert s.get("share_notes") is True and fr.share_sync() == 1           # sent again, now with remarks
    assert json.loads(calls[-1][1]["flights"][0]["data"])["flight"]["remarks"] == "hello"
    fr.set_sharing(True, notes=True)                                        # unchanged: nothing to resend
    assert fr.share_sync() == 0
    fr.set_sharing(True, notes=False)
    assert fr.share_sync() == 1 and "remarks" not in json.loads(calls[-1][1]["flights"][0]["data"])["flight"]


def test_notifications_for_new_requests_and_accepted_friends(tmp_path):
    answer = {"friends": {"fid": 11111111, "share": True, "friends": [{"fid": 22222222, "mutual": False}],
                          "requests": [{"fid": 33333333, "name": "Charlie"}]}}
    fr, s, lb, calls = make(tmp_path, answer)
    events = []
    fr.publish = lambda kind, body: events.append((kind, body))
    s.update({"friends": "22222222"})
    sent = fr.check()
    assert sent == [("friend_request", {"fid": 33333333, "name": "Charlie"})]
    assert ("friend_request", {"fid": 33333333, "name": "Charlie", "unseen": 1}) in events
    assert events[-1] == ("friends", {"unseen": 1})                  # the badge on the Friends button
    assert fr.check() == []                                           # told once
    fr.status()
    fr.mark_seen()
    assert fr.unseen() == 0 and events[-1] == ("friends", {"unseen": 0})

    # Bravo adds you back: news. You add Charlie back: not news (you accepted their request)
    answer["friends"] = {**answer["friends"], "friends": [{"fid": 22222222, "mutual": True, "name": "Bravo"},
                                                          {"fid": 33333333, "mutual": True, "name": "Charlie"}], "requests": []}
    assert fr.check() == [("friend_accepted", {"fid": 22222222, "name": "Bravo"})]
    assert fr.check() == []


def test_first_check_does_not_announce_existing_friends_and_ignore_hides_requests(tmp_path):
    answer = {"friends": {"friends": [{"fid": 22222222, "mutual": True}],
                          "requests": [{"fid": 33333333, "name": ""}, {"fid": 44444444, "name": "Delta"}]}}
    fr, s, lb, calls = make(tmp_path, answer)
    assert [k for k, _ in fr.check()] == ["friend_request", "friend_request"]   # no "accepted" for an old friend
    fr.ignore(33333333)
    assert [r["fid"] for r in fr.status()["requests"]] == [44444444]
    assert fr.pending()["unseen"] == 1
    # someone removes you and adds you again: a new notification
    answer["friends"] = {**answer["friends"], "requests": []}
    fr.check()
    answer["friends"] = {**answer["friends"], "requests": [{"fid": 44444444, "name": "Delta"}]}
    assert [b["fid"] for _, b in fr.check()] == [44444444]


def test_check_is_quiet_when_offline(tmp_path):
    fr, s, lb, calls = make(tmp_path)

    def down(url, body, method="POST"):
        raise OSError("offline")
    fr.post = down
    fr.publish = lambda *a: (_ for _ in ()).throw(AssertionError("nothing to announce"))
    assert fr.check() == []


def test_edited_flight_is_shared_again_with_its_new_times(tmp_path):
    from flare.flights import edit_times
    fr, s, lb, calls = make(tmp_path)
    s.update({"friends": "12345678"})
    fid = lb.add_flight(flight(lb.add(landing()), track=[]))
    fr.reshare(fid)
    assert not calls                                           # not shared yet: it goes with the next sync instead
    assert fr.share_sync() == 1
    rep = lb.get_flight(fid)
    assert edit_times(rep, {"off_blocks": "17:59", "airborne": "18:04", "touchdown": "19:40", "on_blocks": "19:46",
                            "fuel_used_lb": 3500})["ok"]
    lb.update_flight(fid, rep)
    fr.reshare(fid)
    url, body = calls[-1]
    sent = body["flights"][0]
    assert url == "friends/share" and sent["uid"] == f"{fid}:2026-12-01T10:00:00"      # same flight, replaced
    doc = json.loads(sent["data"])["flight"]
    assert doc["times"]["block_min"] == 107 and doc["times_edited"] and doc["clock"]["off_blocks"] == "17:59"
    assert doc["fuel"]["block_lb"] == 3500 and json.loads(sent["summary"])["block_min"] == 107
    fr.set_sharing(False)
    n = len(calls)
    fr.reshare(fid)                                            # not sharing: nothing sent
    assert len(calls) == n


def test_profile_is_relayed_and_cleared_when_not_shared(tmp_path):
    import base64
    jpg = b"\xff\xd8\xff\xe0" + b"x" * 20
    fr, s, _, calls = make(tmp_path, {"friends/profile/put": {"ok": True, "missing": ["avatar"]},
                                   "friends/profile/get": {"fid": 22222222, "shared": True, "bio": "Hi", "images": []},
                                   "friends/profile/img": {"ver": "a1", "data": base64.b64encode(jpg).decode()}})
    assert fr.profile_put({"bio": "Hi", "meta": {"streak": 2}, "images": [{"slot": "avatar", "ver": "a1"}], "extra": 1})["missing"] == ["avatar"]
    assert calls[-1][1]["bio"] == "Hi" and "extra" not in calls[-1][1]
    fr.profile_image({"slot": "avatar", "ver": "a1", "data": "abc"})
    assert calls[-1][0] == "friends/profile/image" and calls[-1][1]["slot"] == "avatar"
    assert fr.friend_profile(22222222)["bio"] == "Hi"
    n = len(calls)
    fr.friend_profile(22222222)
    assert len(calls) == n                                        # cached for a little while
    assert fr.friend_image(22222222, "avatar", "a1") == jpg
    fr.friend_image(22222222, "avatar", "a1")
    assert len(calls) == n + 1                                    # each picture version is fetched once
    s.update({"share_profile": False})
    fr.profile_put({"bio": "Hi", "images": [{"slot": "avatar", "ver": "a1"}]})
    assert calls[-1][1] == {"key": calls[-1][1]["key"], "clear": True}          # turned off: what was shared goes
    assert "error" in fr.profile_image({"slot": "avatar", "ver": "a1", "data": "abc"})
