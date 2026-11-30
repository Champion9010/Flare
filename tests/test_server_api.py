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
         "/api/flights/routes", "/api/logbook", "/api/bests", "/api/trends", "/api/hangar", "/api/landings/1"]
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
