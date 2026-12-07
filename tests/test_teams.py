"""Teams: the app's side (the service's rules are tested in server/test/teams.test.js)."""
import pytest

from flare.app import Settings
from flare.leaderboard import Leaderboard
from flare.storage import Logbook
from flare.teams import Teams


def rep():
    return {"created_at": "2026-11-29T10:00:00", "aircraft": "A320", "origin": "EGLL", "destination": "LFPG",
            "landing_id": 4, "landing_score": 91, "landing_vs_fpm": -120, "slewed": False,
            "times": {"block_min": 75, "air_min": 60}, "distance": {"flown_nm": 210.4}, "fuel": {"block_lb": 4000},
            "score": {"total": 88, "grade": "A"}}


@pytest.fixture(autouse=True)
def live_server(monkeypatch):
    monkeypatch.setenv("FLARE_SERVER", "https://live.example")


def make(tmp_path, answers):
    calls = []

    def post(url, body, method="POST"):
        path = url.split("live.example", 1)[1]
        calls.append((path, body))
        a = answers.get(path, {"error": "not found"})
        return a(body) if callable(a) else a
    s = Settings(tmp_path / "s.json")
    joined = []
    return Teams(s, key=lambda: "b" * 32, post=post, on_joined=lambda: joined.append(1)), s, calls, joined


def test_your_teams_are_cached_and_set_in_team(tmp_path):
    state = {"teams": []}
    t, s, calls, joined = make(tmp_path, {"/v1/teams": lambda b: {"teams": list(state["teams"])},
                                          "/v1/teams/join": lambda b: state["teams"].append({"id": 1, "fids": [1]}) or {"ok": True, "id": 1}})
    assert t.mine()["teams"] == [] and not s.get("in_team")
    t.mine()
    assert len(calls) == 1                                   # cached
    assert t.act("join", {"code": "ABCD2345", "key": "evil"})["ok"]
    assert calls[1] == ("/v1/teams/join", {"key": "b" * 32, "code": "ABCD2345"})   # your own key, never one passed in
    assert s.get("in_team") is True and joined == [1]          # joined: your flights are uploaded for the team
    assert t.act("hack", {}) == {"error": "not found"}


def test_old_service_and_offline(tmp_path):
    t, s, calls, _ = make(tmp_path, {})
    assert "doesn't support teams" in t.mine()["error"]

    def down(url, body, method="POST"):
        raise OSError("no")
    t.post = down
    assert t.act("get", {"team": 1})["error"] == "Flare service unreachable"


def test_in_a_team_flights_upload_even_off_the_leaderboard(tmp_path):
    lb = Logbook(tmp_path / "l.db")
    lb.add_flight(rep())
    calls = []

    def post(url, body, method="POST"):
        calls.append((url.rsplit("/", 1)[1], body))
        return {"accepted": len(body.get("flights", []))}
    s = Settings(tmp_path / "s.json")
    s.update({"leaderboard": False})
    board = Leaderboard(s, lb, key=lambda: "a" * 32, post=post)
    assert board.sync() == 0 and [c[0] for c in calls] == ["profile"]
    s.update({"in_team": True})
    assert board.sync() == 1
    assert calls[-1][0] == "flights" and calls[-1][1]["hidden"] is True     # still hidden from the public boards


def test_chat_reads_do_not_refresh_your_teams(tmp_path, live_server):
    calls = []

    def post(url, body):
        calls.append(url.rsplit("/v1", 1)[1])
        return {"ok": True, "teams": [], "messages": []}
    tm = Teams(Settings(tmp_path / "s.json"), key=lambda: "k", post=post)
    for a in ("messages", "post", "unpost"):
        assert tm.act(a, {"team": 1, "text": "hi"})["ok"]
    assert calls == ["/teams/messages", "/teams/post", "/teams/unpost"]
