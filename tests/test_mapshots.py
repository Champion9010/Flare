"""Screenshots on the map: posted from the map into your gallery, pinned where your aircraft is, liked by others."""
import base64
import json
import random
import threading
import time
import urllib.error
import urllib.request

import pytest

from flare.app import AppContext, Settings
from flare.detector import LandingDetector
from flare.gallery import Gallery
from flare.hangar import Hangar
from flare.mapshots import MapShots
from flare.runways import BUNDLED_DEMO, RunwayDB
from flare.server import Engine, Hub, serve
from flare.sources.demo import Scenario, fly
from flare.storage import Logbook
from flare.updater import Updater

JPG = b"\xff\xd8\xff\xe0" + b"\0" * 64
B64 = base64.b64encode(JPG).decode()


class FakeService:
    """Just enough of the Flare live service's /v1/shots/* for the app's side."""

    def __init__(self):
        self.shots, self.calls, self.down = {}, [], False

    def __call__(self, url, body, method="POST", timeout=10):
        if self.down:
            raise OSError("offline")
        path = url.split("/v1/shots/", 1)[1]
        self.calls.append((path, body))
        if path == "post":
            sid = f"{len(self.shots) + 1:012x}"
            self.shots[sid] = {**body, "id": sid, "likes": 0, "created": int(time.time() * 1000), "mine": True}
            return {"ok": True, "id": sid, "shot": {k: v for k, v in self.shots[sid].items() if k not in ("thumb", "data", "key")}}
        if path == "list":
            return {"shots": [{k: v for k, v in s.items() if k not in ("thumb", "data", "key")} for s in self.shots.values()]}
        if path == "img":
            s = self.shots.get(body["id"])
            return {"data": s["thumb" if body["size"] == "thumb" else "data"]} if s else {"error": "not found"}
        if path == "like":
            s = self.shots[body["id"]]
            s["likes"] += 1 if body["like"] else -1
            return {"ok": True, "likes": s["likes"], "liked": body["like"]}
        if path == "mine":
            return {"shots": [{"id": k, "likes": s["likes"]} for k, s in self.shots.items()]}
        if path == "end":
            n = len(self.shots)
            self.ended = getattr(self, "ended", 0) + 1
            self.shots.clear()
            return {"ok": True, "ended": n}
        if path == "delete":
            return {"ok": True} if self.shots.pop(body["id"], None) else {"error": "not found"}
        return {"error": "not found"}


@pytest.fixture
def api(tmp_path, monkeypatch):
    monkeypatch.setenv("FLARE_HOME", str(tmp_path))
    monkeypatch.setenv("FLARE_SERVER", "http://flare.test")
    db = RunwayDB.load(BUNDLED_DEMO)
    lb = Logbook(tmp_path / "logbook.db")
    hub = Hub()
    det = LandingDetector(runways=db)
    eng = Engine(iter(()), det, lb, hub)
    eng.hangar = Hangar(lb)
    for s in fly(db.ends[0], Scenario(), rng=random.Random(2)):
        eng.last_sample = s
    eng.last_sample_wall = time.time()
    app = AppContext(tmp_path, Updater("0.0.0", tmp_path), Settings(tmp_path / "settings.json"), detector=det)
    app._community_override = []
    app.flight = {"origin": "EGLL", "destination": "LEZL", "aircraft": "A320", "flight": "VLG4CB"}
    service = FakeService()
    eng.mapshots = MapShots(app.settings, eng, key=lambda: "ab" * 16, flight=lambda: app.flight, post=service)
    srv = serve(eng, lb, hub, "127.0.0.1", 0, app=app)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"

    def call(path, method="GET", body=None):
        req = urllib.request.Request(base + path, method=method, data=None if body is None else json.dumps(body).encode(),
                                     headers={"X-Flare": "1"})
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                raw = r.read()
                return r.status, json.loads(raw) if r.headers.get("Content-Type", "").startswith("application/json") else raw
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    yield call, eng, service, tmp_path
    srv.shutdown()


def connected(eng, monkeypatch, on=True):
    monkeypatch.setattr(Engine, "status", property(lambda self: "Connected to MSFS" if on else "Waiting for simulator"))


def test_a_screenshot_goes_on_the_map_where_your_aircraft_is_and_into_your_gallery(api, monkeypatch):
    call, eng, service, home = api
    connected(eng, monkeypatch)
    code, here = call("/api/map/here")
    assert code == 200 and here["available"] and here["pos"]["dep"] == "EGLL" and here["pos"]["callsign"] == "VLG4CB"
    code, r = call("/api/map/shot", "POST", {"data": "data:image/jpeg;base64," + B64, "web": B64, "thumb": B64,
                                             "caption": "Gate 12", "share": True})
    assert code == 200 and r["on_map"]["id"] and "map_error" not in r
    posted = service.calls[-1][1]
    s = eng.last_sample
    assert (posted["lat"], posted["lon"], posted["caption"]) == (round(s.lat, 5), round(s.lon, 5), "Gate 12")
    assert posted["meta"]["arr"] == "LEZL" and posted["meta"]["type"] == "A320"
    shot = Gallery(home).get(r["shot"]["id"])
    assert shot["map_id"] == r["on_map"]["id"] and shot["pos"]["dep"] == "EGLL" and shot["caption"] == "Gate 12"
    # on the map, with its preview and picture
    assert [x["id"] for x in call("/api/map/shots")[1]["shots"]] == [r["on_map"]["id"]]
    code, raw = call(f"/api/map/shot/{r['on_map']['id']}/thumb")
    assert code == 200 and raw == JPG
    assert call("/api/map/shot/000000000099/full")[0] == 404


def test_without_the_simulator_it_only_goes_into_the_gallery(api, monkeypatch):
    call, eng, service, home = api
    connected(eng, monkeypatch, False)
    assert call("/api/map/here")[1]["pos"] is None
    code, r = call("/api/map/shot", "POST", {"data": "data:image/jpeg;base64," + B64, "web": B64, "thumb": B64, "share": True})
    assert code == 200 and r["on_map"] is None and "position" in r["map_error"]
    assert not service.calls and "pos" not in Gallery(home).get(r["shot"]["id"])
    assert call("/api/map/shot", "POST", {"data": "nope"})[0] == 400


def test_the_service_being_down_still_keeps_the_screenshot(api, monkeypatch):
    call, eng, service, home = api
    connected(eng, monkeypatch)
    service.down = True
    code, r = call("/api/map/shot", "POST", {"data": "data:image/jpeg;base64," + B64, "web": B64, "thumb": B64, "share": True})
    assert code == 200 and r["on_map"] is None and r["map_error"] == "Flare service unreachable"
    assert Gallery(home).get(r["shot"]["id"])["pos"]["lat"]


def test_likes_reach_your_gallery_and_deleting_takes_it_off_the_map(api, monkeypatch):
    call, eng, service, home = api
    connected(eng, monkeypatch)
    r = call("/api/map/shot", "POST", {"data": "data:image/jpeg;base64," + B64, "web": B64, "thumb": B64, "share": True})[1]
    mid = r["on_map"]["id"]
    code, liked = call(f"/api/map/shot/{mid}/like", "POST", {"like": True})
    assert code == 200 and liked["likes"] == 1
    assert call("/api/map/shots")[1]["shots"][0]["likes"] == 1           # the cached list follows
    Gallery(home).set_likes(eng.mapshots.likes(force=True))
    assert call("/api/gallery")[1]["shots"][0]["likes"] == 1
    # off the map, but kept in the gallery
    assert call(f"/api/map/shot/{mid}", "DELETE")[0] == 200
    assert "map_id" not in Gallery(home).get(r["shot"]["id"]) and not service.shots
    # deleting a screenshot from the gallery takes it off the map too
    r2 = call("/api/map/shot", "POST", {"data": "data:image/jpeg;base64," + B64, "web": B64, "thumb": B64, "share": True})[1]
    assert call(f"/api/gallery/{r2['shot']['id']}", "DELETE")[0] == 200
    for _ in range(50):
        if not service.shots:
            break
        time.sleep(0.05)
    assert not service.shots


def test_when_the_flight_is_logged_its_screenshots_come_off_the_map_but_stay_in_the_gallery(api, monkeypatch):
    call, eng, service, _ = api
    connected(eng, monkeypatch)
    st, r = call("/api/map/shot", "POST", {"data": "data:image/jpeg;base64," + B64, "web": B64, "thumb": B64, "share": True})
    assert st == 200 and r["on_map"]
    assert len(call("/api/map/shots")[1]["shots"]) == 1
    assert eng.mapshots.flight_ended(wait_s=0)
    assert ("end", {"key": "ab" * 16}) in service.calls
    assert call("/api/map/shots")[1]["shots"] == []
    gallery = call("/api/gallery")[1]
    assert len(gallery["shots"] if isinstance(gallery, dict) else gallery) == 1


def test_logging_a_flight_takes_its_screenshots_off_the_map(tmp_path, monkeypatch):
    from tests.test_flights import gate_to_gate, run_engine

    class Shots:
        ended = threading.Event()
        def flight_ended(self):
            self.ended.set()
    shots = Shots()
    orig = Engine.__init__

    def init(self, *a, **k):
        orig(self, *a, **k)
        self.mapshots = shots
    monkeypatch.setattr(Engine, "__init__", init)
    run_engine(gate_to_gate(), Logbook(tmp_path / "l.db"))
    assert shots.ended.wait(5)


def test_ending_keeps_trying_while_the_service_is_down(api):
    _, eng, service, _ = api
    service.down = True
    assert eng.mapshots.flight_ended(tries=2, wait_s=0) is False


def test_gallery_keeps_position_and_likes(tmp_path):
    g = Gallery(tmp_path)
    s = g.add("data:image/jpeg;base64," + B64, pos={"lat": 51.47, "lon": -0.45, "alt": 0, "callsign": "", "x": 1})["shot"]
    assert s["pos"] == {"lat": 51.47, "lon": -0.45, "alt": 0}
    g.set_map(s["id"], "abcdefabcdef")
    g.set_likes({"abcdefabcdef": 4, "other": 9})
    assert g.get(s["id"])["likes"] == 4 and g.get(s["id"])["map_id"] == "abcdefabcdef"
    g.set_map(s["id"], None)
    assert "map_id" not in g.get(s["id"]) and g.get(s["id"])["likes"] == 4
