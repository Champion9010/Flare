"""The local web API the Flare window talks to: every read endpoint answers, and the main writes work."""
import json
import random
import threading
import urllib.error
import urllib.request

import pytest

from flare.app import AppContext, Settings
from flare.detector import LandingDetector
from flare.hangar import Hangar
from flare.runways import BUNDLED_DEMO, RunwayDB
from flare.server import Engine, Hub, serve
from flare.sources.demo import Scenario, fly
from flare.storage import Logbook
from flare.updater import Updater

READS = ["/api/ping", "/api/panel", "/api/startup", "/api/status", "/api/landings", "/api/achievements", "/api/app",
         "/api/changelog", "/api/departures", "/api/departures/stats", "/api/flights", "/api/flights/stats",
         "/api/flights/routes", "/api/logbook", "/api/bests", "/api/trends", "/api/hangar", "/api/landings/1", "/api/friends", "/api/trash", "/api/tags", "/api/scenery", "/api/missed?icao=EGLL", "/api/procedures?icao=KMIA", "/api/teams",
         "/api/flights/route-history?from=EGLL&to=LFPG"]
PAGES = ["/", "/panel", "/overlay", "/splash", "/stream", "/i18n.js"]


@pytest.fixture
def api(tmp_path, monkeypatch):
    monkeypatch.setenv("FLARE_HOME", str(tmp_path))
    db = RunwayDB.load(BUNDLED_DEMO)
    lb = Logbook(tmp_path / "logbook.db")
    hub = Hub()
    det = LandingDetector(runways=db)
    eng = Engine(iter(()), det, lb, hub)
    eng.hangar = Hangar(lb)
    for s in fly(db.ends[0], Scenario(), rng=random.Random(2)):
        eng.last_sample = s
        for ev, rep in det.feed(s):
            if ev == "landing":
                lb.add(rep)
    app = AppContext(tmp_path, Updater("0.0.0", tmp_path), Settings(tmp_path / "settings.json"), detector=det)
    app._community_override = []
    srv = serve(eng, lb, hub, "127.0.0.1", 0, app=app)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"

    def call(path, method="GET", body=None, flare=True):
        req = urllib.request.Request(base + path, method=method, data=None if body is None else body if isinstance(body, bytes)
                                     else json.dumps(body).encode(),
                                     headers={"X-Flare": "1"} if flare else {})
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, r.headers.get("Content-Type", ""), r.read()
        except urllib.error.HTTPError as e:
            return e.code, e.headers.get("Content-Type", ""), e.read()

    call.base = base
    yield call, app, lb
    srv.shutdown()


@pytest.mark.parametrize("path", READS)
def test_read_endpoints_answer_json(api, path):
    call, _, _ = api
    code, ctype, body = call(path)
    assert code == 200, body[:300]
    assert ctype.startswith("application/json")
    json.loads(body)


@pytest.mark.parametrize("path", PAGES)
def test_pages_served(api, path):
    code, ctype, body = api[0](path)
    assert code == 200 and ("html" in ctype or "javascript" in ctype) and body


def test_unknown_paths_and_traversal(api):
    call = api[0]
    assert call("/api/nope")[0] == 404
    assert call("/assets/..%2f..%2fflare%2fapp.py")[0] == 404
    assert call("/assets/.hidden")[0] == 404
    assert call("/api/landings/999")[0] == 404


def test_settings_round_trip_but_internal_keys_are_protected(api):
    call, app, _ = api
    code, _, body = call("/api/settings", "POST", {"callsign": "FLR42", "presence_key": "stolen", "licence_key": "x"})
    assert code == 200
    info = json.loads(body)
    assert info["settings"]["callsign"] == "FLR42"
    assert "presence_key" not in info["settings"]
    assert app.settings.get("presence_key") != "stolen" and app.settings.get("licence_key") != "x"
    assert call("/api/settings", "POST", {"callsign": "X"}, flare=False)[0] == 403
    assert call("/api/settings", "POST", "not an object")[0] == 200     # ignored, not a crash


def test_bad_json_is_a_400(api):
    call = api[0]
    code, _, body = call("/api/settings", "POST", b"{not json")
    assert code == 400 and json.loads(body)["error"] == "bad json"
    assert call("/api/settings", "POST", b"")[0] == 200                  # empty body = no changes


def test_delete_landing(api):
    call, _, lb = api
    lid = lb.list()[0]["id"]
    assert call(f"/api/landings/{lid}", "DELETE", flare=False)[0] == 403
    code, _, body = call(f"/api/landings/{lid}", "DELETE")
    assert code == 200 and json.loads(body) == {"deleted": True}
    assert call(f"/api/landings/{lid}", "DELETE")[0] == 404
    assert lb.list() == []


def test_backup_download_is_a_zip(api):
    code, ctype, body = api[0]("/api/backup")
    assert code == 200 and ctype == "application/zip" and body[:2] == b"PK"


def test_page_scripts_and_styles_exist_and_are_served(api):
    import re
    from flare.server import WEB
    html = (WEB / "index.html").read_text(encoding="utf-8")
    scripts = re.findall(r'<script src="/js/([\w.-]+)"></script>', html)
    assert sorted(scripts) == sorted(p.name for p in (WEB / "js").glob("*.js"))   # none missing, none forgotten
    assert scripts[-1] == "start.js"                                             # start-up runs once everything is defined
    for name in scripts:
        code, ctype, body = api[0](f"/js/{name}")
        assert code == 200 and "javascript" in ctype and body
    code, ctype, _ = api[0]("/css/flare.css")
    assert code == 200 and "text/css" in ctype
    for bad in ("/js/missing.js", "/js/.x.js", "/css/flare.js", "/js/..%2f..%2fserver.py", "/js/sub/x.js"):
        assert api[0](bad)[0] == 404, bad


def test_window_titlebar_follows_the_theme(api):
    call, app, _ = api
    got = []
    assert json.loads(call("/api/window/titlebar", "POST", {"dark": True, "color": "#141416"})[2]) == {"ok": True, "window": False}
    app.set_titlebar = lambda dark, color: got.append((dark, color))
    assert call("/api/window/titlebar", "POST", {"dark": False, "color": "#ffffff"})[0] == 200
    assert call("/api/window/titlebar", "POST", {"dark": True, "color": "red"})[0] == 400
    assert call("/api/window/titlebar", "POST", {"dark": True, "color": "#141416"}, flare=False)[0] == 403
    assert got == [(False, "#ffffff")]


def test_titlebar_colours():
    from flare.gui import DWMWA_CAPTION_COLOR, DWMWA_USE_IMMERSIVE_DARK_MODE, colorref, titlebar_attributes
    assert colorref("#141416") == 0x161414 and colorref("#ff8000") == 0x0080ff
    attrs = dict(titlebar_attributes(True, "#141416"))
    assert attrs[DWMWA_USE_IMMERSIVE_DARK_MODE] == 1 and attrs[DWMWA_CAPTION_COLOR] == 0x161414
    assert dict(titlebar_attributes(False, "#ffffff"))[DWMWA_USE_IMMERSIVE_DARK_MODE] == 0


def test_window_buttons(api):
    call, app, _ = api
    assert call("/api/window/minimize", "POST", {})[0] == 404           # a browser tab has no window to move
    done = []

    class Frame:
        maximized = False

        def minimize(self): done.append("min")

        def toggle_maximize(self): self.maximized = not self.maximized; done.append("max")

        def close(self): done.append("close")

        def start(self, kind, edge=""): done.append((kind, edge))
    app.window = Frame()
    assert json.loads(call("/api/window/maximize", "POST", {})[2])["maximized"] is True
    call("/api/window/minimize", "POST", {})
    call("/api/window/resize", "POST", {"edge": "se"})
    call("/api/window/move", "POST", {})
    assert call("/api/window/move", "POST", {}, flare=False)[0] == 403
    assert done == ["max", "min", ("resize", "se"), ("move", "")]
    assert json.loads(call("/api/app")[2])["window_frame"] == "custom"


def _api_flight(lb, reg="G-EZAA"):
    return lb.add_flight({"created_at": "2026-11-01T10:00:00", "origin": "EGJJ", "destination": "EGLL", "aircraft": "A320",
                          "times": {"block_min": 60, "air_min": 50}, "distance": {"flown_nm": 200}, "fuel": {"block_lb": 3000},
                          "score": {"total": 80, "grade": "B"}, "flight": {"registration": reg}})


def test_flight_tags_endpoint(api):
    call, _, lb = api
    fid = _api_flight(lb)
    code, _, body = call(f"/api/flights/{fid}/tags", "POST", {"tags": ["cargo", "Cargo", "night/ops"]})
    assert code == 200 and json.loads(body)["tags"] == ["cargo", "night/ops"]
    assert call(f"/api/flights/{fid}/tags", "POST", {"tags": ["x"]}, flare=False)[0] == 403
    assert call("/api/flights/999/tags", "POST", {"tags": ["x"]})[0] == 404
    assert json.loads(call("/api/tags")[2])["tags"][0]["tag"] == "cargo"


def test_trash_endpoints(api):
    call, _, lb = api
    fid = _api_flight(lb)
    assert call(f"/api/flights/{fid}", "DELETE")[0] == 200
    items = json.loads(call("/api/trash")[2])["items"]
    assert [(i["kind"], i["id"]) for i in items] == [("flight", fid)]
    code, _, body = call("/api/trash/restore", "POST", {"kind": "flight", "id": fid})
    assert code == 200 and json.loads(body)["ok"] and lb.get_flight(fid)
    assert call("/api/trash/restore", "POST", {"kind": "flight", "id": fid})[0] == 404
    assert call("/api/trash/restore", "POST", {"kind": "flight"})[0] == 400
    assert call("/api/trash/purge", "POST", {"kind": "bogus", "id": 1})[0] == 400
    call(f"/api/flights/{fid}", "DELETE")
    assert json.loads(call("/api/trash/purge", "POST", {"kind": "all"})[2])["purged"] == 1
    assert json.loads(call("/api/trash")[2])["items"] == []


def test_move_flights_endpoint(api):
    call, _, lb = api
    src = json.loads(call("/api/hangar", "POST", {"registration": "G-EZAA", "type": "A320"})[2])["aircraft"]
    dst = json.loads(call("/api/hangar", "POST", {"registration": "G-EZBB", "type": "A20N"})[2])["aircraft"]
    fid = _api_flight(lb)
    rep = lb.get_flight(fid)
    from flare.hangar import Hangar
    Hangar(lb).credit(rep)
    code, _, body = call(f"/api/hangar/{src['id']}/move", "POST", {"to": dst["id"]})
    assert code == 200 and json.loads(body)["moved"] == 1
    assert lb.get_flight(fid)["flight"]["registration"] == "G-EZBB"
    assert call(f"/api/hangar/{src['id']}/move", "POST", {"to": dst["id"]})[0] == 400          # nothing left to move
    assert call(f"/api/hangar/{src['id']}/move", "POST", {"to": "x"})[0] == 400


def test_import_flights_endpoint(api):
    call, _, lb = api
    csv = "Date,From,To,Aircraft,Block time\n2026-11-01,EGLL,LFPG,A320,1:10\nbad,EGLL,LFPG,A320,1:00\n"
    code, _, body = call("/api/import/flights", "POST", {"csv": csv})
    r = json.loads(body)
    assert code == 200 and r["ready"] == 1 and r["skipped_n"] == 1 and not lb.list_flights()
    r = json.loads(call("/api/import/flights", "POST", {"csv": csv, "commit": True})[2])
    assert r["imported"] == 1 and lb.list_flights()[0]["block_min"] == 70
    assert call("/api/import/flights", "POST", {"csv": "a,b\n1,2\n"})[0] == 400
    assert call("/api/import/flights", "POST", {"csv": csv}, flare=False)[0] == 403


def test_import_template_is_served(api):
    code, ctype, body = api[0]("/api/import/template.csv")
    assert code == 200 and ctype.startswith("text/csv") and (body.decode() if isinstance(body, bytes) else body).startswith("Date,From,To")


def test_missed_endpoint_gives_the_decision_altitude(api):
    call, _, _ = api
    code, _, body = call("/api/missed?icao=EGLL&rwy=09L")
    d = json.loads(body)
    assert code == 200 and d["runway"] == "09L" and d["thr_elev_ft"] == 79 and d["da_ft"] == 279
    d = json.loads(call("/api/missed?icao=EGLL")[2])
    assert d["da_ft"] is not None                  # no runway yet: the airport's elevation
    assert json.loads(call("/api/missed?icao=../../x")[2])["da_ft"] is None


def test_delete_with_a_body_leaves_the_connection_usable(api):
    """Removing an aircraft sent {} with its DELETE: the body was left unread, so the next request on the same
    connection (reloading the hangar) was read as "{}GET" and failed, and the hangar looked empty."""
    import http.client
    call = api[0]
    a = json.loads(call("/api/hangar", "POST", {"registration": "G-EZAA", "type": "A320"})[2])["aircraft"]
    call("/api/hangar", "POST", {"registration": "G-EZBB", "type": "A20N"})
    c = http.client.HTTPConnection(call.base.split("//")[1], timeout=10)
    c.request("DELETE", f"/api/hangar/{a['id']}", body=b"{}", headers={"X-Flare": "1", "Content-Type": "application/json"})
    r = c.getresponse()
    assert r.status == 200 and json.loads(r.read()) == {"deleted": True}
    c.request("GET", "/api/hangar")
    r = c.getresponse()
    assert r.status == 200 and [x["registration"] for x in json.loads(r.read())["aircraft"]] == ["G-EZBB"]
    c.close()


def test_change_aircraft_endpoint(api):
    call, app, _ = api
    assert call("/api/flight/aircraft", "POST", {"registration": "G-ABCD"})[0] == 400          # no plan
    app.flight = {"id": "1", "origin": "LIMF", "destination": "EGGD", "aircraft": "GLEX", "registration": "N400SB"}
    code, _, body = call("/api/flight/aircraft", "POST", {"registration": "cs-glb"})
    assert code == 200 and json.loads(body)["flight"]["registration"] == "CS-GLB"
