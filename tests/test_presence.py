import json
import random
import time

import pytest

from flare.app import Settings
from flare.presence import Presence, public_id
from flare.runways import BUNDLED_DEMO, RunwayDB
from flare.sources.demo import Scenario, fly


@pytest.fixture(autouse=True)
def live_server(monkeypatch):
    monkeypatch.setenv("FLARE_SERVER", "https://live.example")


class FakeEngine:
    status = "Connected to MSFS"
    last_sample = None
    last_sample_wall = 0.0


def sample():
    db = RunwayDB.load(BUNDLED_DEMO)
    return list(fly(db.ends[0], Scenario(), rng=random.Random(1)))[100]


def make(tmp_path, **kw):
    calls = []
    others = [{"id": "other1", "callsign": "EZY1", "lat": 51.0, "lon": 0.0, "alt": 9000, "hdg": 90, "gs": 300, "sim": "xplane"}]

    def post(url, body, method="POST"):
        calls.append((method, url, body))
        if method == "DELETE":
            return {"ok": True}
        return {"id": public_id(body["key"]), "pilots": others + [{"id": public_id(body["key"]), "lat": body["lat"], "lon": body["lon"]}]}

    def get(url):
        calls.append(("GET", url, None))
        return {"pilots": others}
    eng = FakeEngine()
    settings = Settings(tmp_path / "s.json")
    p = Presence(settings, eng, flight=lambda: {"callsign": "BAW 12", "aircraft": "A20N", "origin": "EGLL",
                                                 "destination": "LFPG"}, post=post, get=get, **kw)
    return p, eng, settings, calls


def test_shares_only_when_connected_and_fresh(tmp_path):
    p, eng, settings, calls = make(tmp_path)
    p.cycle()
    assert calls == []                                   # no sim yet, map not open: nothing sent at all
    eng.last_sample, eng.last_sample_wall = sample(), time.time()
    p.cycle()
    method, url, body = calls[-1]
    assert method == "POST" and url.endswith("/v1/position")
    assert body["callsign"] == "BAW12" and body["type"] == "A20N" and body["dep"] == "EGLL" and body["sim"] == "msfs"
    assert len(body["key"]) == 32 and set(body) == {"key", "lat", "lon", "alt", "hdg", "gs", "on_ground", "callsign",
                                                    "type", "dep", "arr", "sim", "version"}
    d = p.online()
    assert [x["callsign"] for x in d["pilots"]] == ["EZY1"] and d["sharing"]     # ourselves filtered out
    assert settings.get("presence_key") == body["key"]                            # stable identity
    eng.last_sample_wall = time.time() - 60                                       # sim paused or in a menu:
    p.cycle()
    assert calls[-1][0] == "POST"                                                 # still on the map (no flicker)
    eng.last_sample_wall = time.time() - 400                                      # sim went quiet for good
    p.cycle()
    assert calls[-2][0] == "DELETE" and calls[-1][0] == "GET"                     # leave, keep showing traffic
    eng.last_sample_wall, eng.status = time.time(), "Simulator disconnected"      # the sim closed: off at once
    p.cycle()
    assert calls[-1][0] != "POST"


def test_opt_out_demo_and_own_callsign(tmp_path):
    p, eng, settings, calls = make(tmp_path)
    eng.last_sample, eng.last_sample_wall = sample(), time.time()
    settings.update({"callsign": "flr42"})
    assert p.report()["callsign"] == "FLR42"
    settings.update({"share_position": False})
    assert p.report() is None
    p.online()                                           # map open: traffic still shown
    assert calls[-1][0] == "GET" and not p.sharing
    demo, eng2, _, _ = make(tmp_path / "d", enabled=False)
    eng2.last_sample, eng2.last_sample_wall = sample(), time.time()
    assert demo.report() is None


def test_unreachable_service(tmp_path):
    p, eng, settings, calls = make(tmp_path)
    p.get = lambda url: (_ for _ in ()).throw(OSError("down"))
    d = p.online()
    assert d["error"] == "Flare live service unreachable" and d["pilots"] == []


def test_key_hidden_and_layer_migration(tmp_path):
    from flare.app import AppContext
    from flare.updater import Updater
    (tmp_path / "s.json").write_text(json.dumps({"map_layers": "vatsim:atc", "presence_key": "f" * 32}), encoding="utf-8")
    s = Settings(tmp_path / "s.json")
    assert s.get("map_layers") == "flare:pilots,vatsim:atc"      # existing users see Flare pilots
    app = AppContext(tmp_path, Updater("0.0.0", tmp_path), s)
    assert "presence_key" not in app.info()["settings"]
    assert Settings(tmp_path / "new.json").get("map_layers") == "flare:pilots"


def test_no_server_in_build(tmp_path, monkeypatch):
    monkeypatch.delenv("FLARE_SERVER")
    p, eng, settings, calls = make(tmp_path)
    eng.last_sample, eng.last_sample_wall = sample(), time.time()
    d = p.online()
    assert calls == [] and d["error"] and d["pilots"] == []


def test_flare_id_and_friends_setting(tmp_path):
    from flare.app import AppContext
    from flare.presence import flare_id
    from flare.updater import Updater
    assert flare_id("a" * 32) == 52131986                      # same number the live service computes
    p, eng, settings, calls = make(tmp_path)                    # creating Presence creates the identity
    app = AppContext(tmp_path, Updater("0.0.0", tmp_path), settings)
    assert app.info()["flare_id"] == flare_id(settings.get("presence_key"))
    settings.update({"friends": "12345678,1234567"})
    assert app.info()["settings"]["friends"] == "12345678,1234567"


def test_private_mode_leaves_at_once(tmp_path):
    import threading
    p, eng, settings, calls = make(tmp_path)
    eng.last_sample, eng.last_sample_wall = sample(), time.time()
    p.cycle()
    assert calls[-1][0] == "POST"
    settings.update({"share_position": False})              # private mode
    t = threading.Thread(target=p.run, daemon=True)
    p.kick()
    t.start()
    for _ in range(50):
        if any(c[0] == "DELETE" for c in calls):
            break
        time.sleep(0.02)
    assert any(c[0] == "DELETE" for c in calls)               # removed from the map without waiting 15 s
    assert p.report() is None


def test_map_layer_boxes_are_kept_in_settings(tmp_path):
    from flare.app import Settings
    s = Settings(tmp_path / "s.json")
    s.update({"map_options": "trails:1,radar:0,busy:0", "map_layers": "flare:pilots,vatsim:pilots"})
    again = Settings(tmp_path / "s.json")                     # Flare restarted
    assert again.get("map_options") == "trails:1,radar:0,busy:0" and again.get("map_layers") == "flare:pilots,vatsim:pilots"


def test_clicked_flare_pilot_gets_the_whole_flight_from_the_service(monkeypatch):
    from flare.presence import Presence
    monkeypatch.setenv("FLARE_SERVER", "https://live.example")
    asked = []

    def get(url, timeout=10):
        asked.append(url)
        return {"track": [[49.4, -2.6, 0], [49.5, -2.5, 3000], [49.6, -2.4, 9000]]}
    settings = type("S", (), {"get": lambda self, k: {"share_position": True, "presence_key": "a" * 32}.get(k),
                              "update": lambda self, d: None})()
    pr = Presence(settings, engine=None, get=get, enabled=False)
    pr.trails.add("flare:0123456789abcdef", 49.61, -2.39, 9500)          # all we've seen ourselves
    tr = pr.trail("0123456789abcdef")
    assert asked == ["https://live.example/v1/track?net=flare&id=0123456789abcdef"]
    assert len(tr) == 4 and tr[0] == [49.4, -2.6, 0] and tr[-1] == [49.61, -2.39, 9500]
    assert pr.trail("not-an-id") is None and len(asked) == 1           # nothing odd is sent to the service


def test_network_callsign_used_when_none_is_set(tmp_path):
    """Flying on VATSIM without a callsign in Flare: the live map shows the network one, not FLARE."""
    p, eng, settings, calls = make(tmp_path)
    p.flight = lambda: {"aircraft": "A320"}
    eng.online = type("O", (), {"session": {"network": "vatsim", "callsign": "ANZ1DC"}})()
    eng.last_sample, eng.last_sample_wall = sample(), time.time()
    assert p.report()["callsign"] == "ANZ1DC"
    settings.update({"callsign": "DAVE1"})
    assert p.report()["callsign"] == "DAVE1"                # your own choice wins


def test_network_callsign_comes_before_the_plans(tmp_path):
    """On a group flight the plan's callsign can be someone else's: flying online, the network one is used."""
    p, eng, settings, calls = make(tmp_path)
    p.flight = lambda: {"aircraft": "B772", "callsign": "BAW43C"}
    eng.last_sample, eng.last_sample_wall = sample(), time.time()
    assert p.report()["callsign"] == "BAW43C"
    eng.online = type("O", (), {"session": {"network": "vatsim", "callsign": "BAW1DC"}})()
    assert p.report()["callsign"] == "BAW1DC"


def test_flight_card_extras_are_sent_when_known(tmp_path):
    """Registration, flight number, off blocks and the schedule go with your position, for other pilots' flight card."""
    p, eng, settings, calls = make(tmp_path)
    p.flight = lambda: {"callsign": "BAW9918", "flight": "BA9918", "aircraft": "A388", "registration": "G-XLEL",
                        "origin": "YSSY", "destination": "NZAA", "sched_out": 1781000000.0, "sched_in": 1781012000.0}
    eng.last_sample, eng.last_sample_wall = sample(), time.time()
    eng.flights = type("F", (), {"flight": None, "taxi_start": None, "taxi_start_wall": None})()
    r = p.report()
    assert (r["reg"], r["flight"], r["sched_out"], r["sched_in"]) == ("G-XLEL", "BA9918", 1781000000, 1781012000)
    assert "off" not in r                                          # still at the gate
    eng.flights.taxi_start, eng.flights.taxi_start_wall = 1.0, 1781000300.4
    assert p.report()["off"] == 1781000300
    eng.flights.flight = {"block_off_wall": 1781000300.0, "block_on_wall": 1781012100.0}
    assert "off" not in p.report()                                 # on blocks: the flight is over


def test_other_pilots_photo_is_looked_up_once(tmp_path):
    p, *_ = make(tmp_path)
    asked = []

    def fetch(reg):
        asked.append(reg)
        return {"photo_auto": "https://t.plnspttrs.net/1.jpg", "photo_credit": "Yihao Qin",
                "photo_link": "https://www.planespotters.net/photo/1"} if reg == "G-XLEL" else None
    assert p.photo("g-xlel", fetch) == {"src": "https://t.plnspttrs.net/1.jpg", "credit": "Yihao Qin",
                                        "link": "https://www.planespotters.net/photo/1"}
    assert p.photo("G-XLEL", fetch)["credit"] == "Yihao Qin"
    assert p.photo("N1", fetch) is None and p.photo("N1", fetch) is None
    assert asked == ["G-XLEL", "N1"]                              # cached, found or not
    assert p.photo("", fetch) is None and p.photo("<>", fetch) is None and len(asked) == 2


def test_your_hangar_photo_goes_with_your_position(tmp_path):
    """Other pilots' card shows the photo you see in your hangar for the aircraft you're flying."""
    p, eng, settings, calls = make(tmp_path)
    p.flight = lambda: {"callsign": "BAW3G", "aircraft": "A388", "registration": "G-XLEE", "hangar_id": 7}
    eng.last_sample, eng.last_sample_wall = sample(), time.time()
    planes = {7: {"photo": "https://t.plnspttrs.net/1/g-xlee_280.jpg", "photo_by": {"name": "Ann", "link": "https://www.planespotters.net/photo/1"}}}
    eng.hangar = type("H", (), {"get": lambda self, i: planes.get(i), "find": lambda self, r: None})()
    r = p.report()
    assert (r["photo"], r["photo_by"], r["photo_link"]) == ("https://t.plnspttrs.net/1/g-xlee_280.jpg", "Ann",
                                                          "https://www.planespotters.net/photo/1")
    planes[7] = {"photo": "https://me.example/my-a380.jpg", "photo_by": None}       # your own picture: no credit
    r = p.report()
    assert r["photo"] == "https://me.example/my-a380.jpg" and "photo_by" not in r
    planes[7] = {"photo": "", "photo_by": None}
    assert "photo" not in p.report()
