import json

import pytest

from flare.app import Settings
from flare.leaderboard import Leaderboard, flight_entry
from flare.storage import Logbook


@pytest.fixture(autouse=True)
def live_server(monkeypatch):
    monkeypatch.setenv("FLARE_SERVER", "https://live.example")


def rep(**kw):
    r = {"created_at": "2026-11-29T10:00:00", "aircraft": "Airbus A320neo", "origin": "EGLL", "destination": "LFPG",
         "landing_id": 4, "landing_score": 91, "landing_vs_fpm": -120, "slewed": False,
         "times": {"block_min": 75, "air_min": 60}, "distance": {"flown_nm": 210.4, "great_circle_nm": 190},
         "fuel": {"block_lb": 4000}, "score": {"total": 88, "grade": "A"}, "flight": {"aircraft": "A20N", "route_matches": True}}
    r.update(kw)
    return r


def test_flight_entry():
    e = flight_entry(7, rep())
    assert e["uid"] == "7:2026-11-29T10:00:00" and e["type"] == "A20N" and e["block_min"] == 75
    assert e["distance_nm"] == 210.4 and e["score"] == 91 and e["fpm"] == -120 and e["dep"] == "EGLL" and e["ended"]
    assert flight_entry(1, rep(slewed=True)) is None                 # teleported: doesn't count
    assert flight_entry(1, rep(landing_id=None)) is None             # never landed
    assert flight_entry(1, rep(flight={"aircraft": "B738", "route_matches": False}))["type"] == "Airbus A320neo"


def make(tmp_path):
    lb = Logbook(tmp_path / "l.db")
    for i in range(3):
        lb.add_flight(rep(slewed=(i == 1)))
    calls = []

    def post(url, body, method="POST"):
        calls.append((url.rsplit("/", 1)[1], body))
        return {"accepted": len(body.get("flights", [])), "fid": 12345678}
    s = Settings(tmp_path / "s.json")
    return Leaderboard(s, lb, key=lambda: "a" * 32, post=post, get=lambda url: {"rows": [{"rank": 1}]}), s, lb, calls


def test_sync_uploads_once_and_respects_opt_out(tmp_path):
    board, s, lb, calls = make(tmp_path)
    assert board.sync() == 2                                          # the slewed flight is skipped
    assert [c[0] for c in calls] == ["profile", "flights"]
    assert len(calls[1][1]["flights"]) == 2 and calls[1][1]["key"] == "a" * 32
    assert board.sync() == 0 and len(calls) == 2                      # nothing new: nothing sent
    lb.add_flight(rep())
    assert board.sync() == 1
    s.update({"leaderboard": False})
    lb.add_flight(rep())
    assert board.sync() == 0
    assert calls[-1][0] == "profile" and calls[-1][1]["hidden"] is True   # opting out hides you everywhere
    s.update({"leaderboard": True, "pilot_name": "Ace"})
    board.sync()
    assert calls[-2][1]["name"] == "Ace" and calls[-1][0] == "flights"


def test_board_cache_and_no_server(tmp_path, monkeypatch):
    board, s, lb, calls = make(tmp_path)
    assert board.board()["rows"][0]["rank"] == 1
    board.get = lambda url: (_ for _ in ()).throw(OSError("down"))
    assert board.board()["rows"]                                      # cached for a minute
    assert board.board(period="all")["error"]
    monkeypatch.delenv("FLARE_SERVER")
    assert board.sync() == 0 and board.board()["error"]
