import pytest
import json
import random
import time
from dataclasses import replace

from flare.app import Settings
from flare.autosave import AutoSaver
from flare.copilot import Copilot, dist_nm, tod_distance_nm
from flare.discord import phase_text
from flare.ground import Ground
from flare.runways import BUNDLED_DEMO, RunwayDB
from flare.sources.demo import DemoSource, Scenario, fly


class FakePremium:
    def __init__(self, active=True):
        self.active = active
        self.calls = []

    def _call(self, path, body=None):
        self.calls.append((path, body))
        if path == "/v1/saves/list":
            return {"saves": []}
        return {"ok": True}


class FakeEngine:
    def __init__(self, source=None):
        self.source = source or DemoSource(realtime=False, seed=1)
        self.commands = []
        self.last_sample = None
        self.last_sample_wall = time.time()
        self.sim_name = "demo"
        self.detector = type("D", (), {"runways": RunwayDB.load(BUNDLED_DEMO)})()
        self.flights = type("F", (), {"flight": {"started": 1}, "track_every_s": 5.0})()
        self.ground = None

    def sim_command(self, kind, timeout=10, **args):
        self.commands.append((kind, args))
        if kind == "save":
            return self._demo(kind, args)
        return {"ok": True}

    def _demo(self, kind, args):
        from flare.sources.control import Command
        c = Command(kind, **args)
        self.source.do_command(c)
        return c.result


def sample():
    db = RunwayDB.load(BUNDLED_DEMO)
    return list(fly(db.ends[0], Scenario(), rng=random.Random(1)))[100]


def test_tod_pause_once_per_flight(tmp_path):
    s = Settings(tmp_path / "s.json")
    eng = FakeEngine()
    notices = []
    plan = {"destination": "EGLL", "route_points": [["EGJJ", 49.2, -2.2], ["EGLL", 51.4775, -0.4614]]}
    cp = Copilot(s, eng, flight=lambda: plan, publish=lambda e, d: notices.append(d))
    cruise = replace(sample(), on_ground=False, alt_ft=36000, vs_fpm=0, lat=48.0, lon=-3.5)
    far = dist_nm(cruise.lat, cruise.lon, 51.4775, -0.4614)
    assert cp.check_tod(cruise) is None                      # off by default
    s.update({"pause_tod": True})
    assert far > tod_distance_nm(36000, 83) and cp.check_tod(cruise) is None     # still far away
    near = replace(cruise, lat=51.0, lon=-0.9)
    r = cp.check_tod(near)
    assert r and r["ok"] and ("pause", {}) in eng.commands and notices[0]["kind"] == "tod"
    assert cp.check_tod(near) is None                         # only once
    cp.check_tod(replace(near, on_ground=True))               # landed: armed again for the next flight
    assert cp.tod_done is False
    assert cp.check_tod(replace(near, vs_fpm=-1800)) is None  # already descending: no surprise pause


def test_premium_one_second_path(tmp_path):
    eng = FakeEngine()
    Copilot(Settings(tmp_path / "s.json"), eng, premium=FakePremium(True)).track_rate()
    assert eng.flights.track_every_s == 1.0
    Copilot(Settings(tmp_path / "s.json"), eng, premium=FakePremium(False)).track_rate()
    assert eng.flights.track_every_s == 5.0


def test_autosave_rotation_and_resume(tmp_path):
    s = Settings(tmp_path / "s.json")
    s.update({"autosave_keep": 3})
    eng = FakeEngine()
    eng.last_sample = sample()
    prem = FakePremium(True)
    sv = AutoSaver(tmp_path, s, eng, prem, flight=lambda: {"origin": "EGJJ", "destination": "EGLL", "callsign": "FLR1"})
    assert sv.due()
    sids = []
    for i in range(5):
        r = sv.save("auto")
        assert r["ok"], r
        sids.append(r["save"]["sid"])
        time.sleep(1.05)                                     # save ids are per second
    local = sv.local()
    assert [m["sid"] for m in local] == sids[::-1][:3]       # newest three kept
    assert len(list((tmp_path / "saves").glob("flare-*.FLT"))) == 3
    assert local[0]["dep"] == "EGJJ" and local[0]["files"] == [f"flare-{sids[-1]}.FLT"]
    assert sv.load(sids[-1])["ok"] and eng.commands[-1] == ("load", {"path": str(tmp_path / "saves" / f"flare-{sids[-1]}"), })
    assert sv.load("../../etc")["error"]
    sv.delete(sids[-1])
    assert len(sv.local()) == 2
    prem.active = False
    assert not sv.due() and sv.load(sids[-2])["error"] == "premium required"


def test_stand_lookup_and_phase_text(tmp_path):
    g = Ground(tmp_path)
    x, y = g.tile_xy(49.2077, -2.1955)
    (tmp_path / "ground").mkdir()
    (tmp_path / "ground" / f"12_{x}_{y}.json").write_text(json.dumps({"stands": [["7", 49.2078, -2.1956], ["8", 49.2090, -2.1956]],
                                                                       "gates": []}), encoding="utf-8")
    assert g.nearest_stand(49.2077, -2.1955) == "7"
    assert g.nearest_stand(49.2200, -2.1955) is None          # too far from any stand
    s = sample()
    assert phase_text(replace(s, on_ground=True, gs_kt=0)) == "At the gate"
    assert phase_text(replace(s, on_ground=False, alt_ft=36000, vs_fpm=0, gs_kt=460)) == "Cruising · FL360 · 460 kt"
    assert phase_text(replace(s, on_ground=True, gs_kt=0), {"at": time.time(), "fpm": -120, "grade": "A"}) == "Landed -120 fpm · A"


def test_discord_activity_idle_and_flying():
    import time as _t
    from dataclasses import replace as _r
    from types import SimpleNamespace
    from flare.discord import DiscordPresence
    from flare.models import Sample
    s = Sample(t=1, lat=49.2, lon=-2.2, alt_ft=300, agl_ft=0, on_ground=True, vs_fpm=0, ias_kt=0, gs_kt=0, pitch_deg=0,
               bank_deg=0, heading_deg=0, track_deg=0, g_force=1, wind_dir_deg=0, wind_kt=0, aircraft="Airbus A319")
    eng = SimpleNamespace(last_sample=None, last_sample_wall=0, last_report=None)
    plan = {}
    d = DiscordPresence({}, eng, flight=lambda: plan)
    assert d.activity()["details"] == "Idle" and d.activity()["state"] == "Between flights"   # no sim
    eng.last_sample, eng.last_sample_wall = s, _t.time()
    assert d.activity()["state"] == "Parked at the gate"
    plan.update({"callsign": "BAW123", "origin": "EGJB", "destination": "EGLL", "aircraft": "A319"})
    a = d.activity()
    assert a["details"] == "BAW123 · EGJB → EGLL" and a["state"] == "At the gate" and a["assets"]["large_text"] == "A319 · Flare"
    eng.last_sample = _r(s, on_ground=False, alt_ft=24000, agl_ft=23700, gs_kt=420)
    assert d.activity()["state"].startswith("Cruising · FL240")


class _FakePipe:
    """Discord's IPC pipe: replies come back in small chunks, like a real pipe can."""
    def __init__(self, replies):
        import json as _j, struct as _s
        self.buf = b"".join(_s.pack("<II", op, len(_j.dumps(r))) + _j.dumps(r).encode() for op, r in replies)
        self.sent = []

    def write(self, b): self.sent.append(b)
    def flush(self): pass
    def close(self): pass

    def read(self, n):
        out, self.buf = self.buf[:min(n, 7)], self.buf[min(n, 7):]
        return out


def test_discord_ipc_reads_chunked_replies_and_reports_errors():
    from types import SimpleNamespace
    from flare.discord import DiscordPresence
    d = DiscordPresence({"discord": True}, SimpleNamespace(last_sample=None, last_sample_wall=0, last_report=None))
    d.pipe = _FakePipe([(1, {"cmd": "DISPATCH", "evt": "READY", "data": {"user": {"username": "champ"}}}),
                        (1, {"cmd": "SET_ACTIVITY", "evt": None, "data": {}})])
    assert d._send(0, {"v": 1})["evt"] == "READY"
    d.connected = True
    d.update("1")
    assert d.status == "Showing on Discord: Idle · Between flights"
    d.pipe = _FakePipe([(1, {"cmd": "SET_ACTIVITY", "evt": "ERROR", "data": {"code": 4000, "message": "bad asset"}})])
    with pytest.raises(ValueError, match="bad asset"):
        d.update("1")
    d.pipe = _FakePipe([(2, {"code": 4000, "message": "Invalid Client ID"})])
    with pytest.raises(OSError, match="Invalid Client ID"):
        d._send(0, {"v": 1})
