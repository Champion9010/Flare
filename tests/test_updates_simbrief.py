import hashlib
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from flare import simbrief
from flare.app import AppContext, Settings
from flare.updater import Updater, is_newer, parse_version

NEW_EXE = b"MZ" + b"new flare build " * 5000


class FakeGitHub:
    """Serves /repos/<repo>/releases/latest and the asset, like api.github.com."""

    def __init__(self, tag="v0.2.0", digest=None, body=NEW_EXE, simbrief_payload=None):
        outer = self
        self.tag, self.body = tag, body
        self.digest = digest if digest is not None else "sha256:" + hashlib.sha256(body).hexdigest()
        self.simbrief_payload = simbrief_payload
        self.repo, self.limited, self.api_calls, self.not_modified = "Champion9010/Flare", False, 0, 0

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def site(self):                           # github.com/<repo>/releases/latest -> the release page
                if self.path == f"/{outer.repo}/releases/latest":
                    self.send_response(302)
                    self.send_header("Location", f"/{outer.repo}/releases/tag/{outer.tag}")
                    self.end_headers()
                elif "/releases/tag/" in self.path:
                    self.send_response(200)
                    self.end_headers()
                else:
                    self.send_response(404)
                    self.end_headers()

            def do_GET(self):
                if self.path == f"/{outer.repo}/releases/latest" or "/releases/tag/" in self.path:
                    return self.site()
                outer.api_calls += self.path.startswith("/repos/")
                if self.path.startswith("/repos/") and outer.limited:
                    data = b'{"message": "API rate limit exceeded"}'
                    self.send_response(403)
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                    return
                if self.path.startswith("/repos/") and self.headers.get("If-None-Match") == f'"{outer.tag}"':
                    outer.not_modified += 1
                    self.send_response(304)
                    self.end_headers()
                    return
                if self.path.endswith(f"/releases/download/{outer.tag}/Flare.exe"):
                    data = outer.body
                    self.send_response(200)
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                    return
                if self.path.startswith("/repos/"):
                    base = f"http://127.0.0.1:{self.server.server_address[1]}"
                    data = json.dumps({"tag_name": outer.tag, "html_url": base + "/rel", "assets": [
                        {"name": "Flare.exe", "size": len(outer.body), "digest": outer.digest,
                         "browser_download_url": base + "/dl/Flare.exe"}]}).encode()
                elif self.path.startswith("/dl/"):
                    data = outer.body
                elif self.path.startswith("/simbrief"):
                    code, payload = outer.simbrief_payload
                    data = json.dumps(payload).encode()
                    self.send_response(code)
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                    return
                else:
                    self.send_response(404)
                    self.end_headers()
                    return
                self.send_response(200)
                self.send_header("Content-Length", str(len(data)))
                if self.path.startswith("/repos/"):
                    self.send_header("ETag", f'"{outer.tag}"')
                self.end_headers()
                self.wfile.write(data)

        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}"

    def close(self):
        self.srv.shutdown()


@pytest.fixture
def gh():
    servers = []

    def make(**kw):
        s = FakeGitHub(**kw)
        servers.append(s)
        return s
    yield make
    for s in servers:
        s.close()


def make_updater(tmp_path, api, current="0.1.0"):
    exe = tmp_path / "app" / "Flare.exe"
    exe.parent.mkdir()
    exe.write_bytes(b"MZ old build")
    launched = []
    up = Updater(current, tmp_path / "home", exe_path=exe, api=api, relaunch=launched.append, site=api)
    return up, exe, launched


def test_version_compare():
    assert parse_version("v1.2.0") == (1, 2) == parse_version("1.2")
    assert is_newer("v0.2.0", "0.1.0")
    assert is_newer("v0.10.0", "0.9.5")
    assert not is_newer("v0.1.0", "0.1.0")
    assert not is_newer("v0.1.0", "0.2.0")


def test_check_download_and_install(tmp_path, gh):
    srv = gh()
    up, exe, launched = make_updater(tmp_path, srv.url)
    st = up.check(auto_download=True)
    assert st["status"] == "ready" and st["latest"] == "0.2.0"
    assert up.pending_file.exists()
    assert up.install_and_restart()
    assert exe.read_bytes() == NEW_EXE
    assert exe.with_name("Flare.exe.old").read_bytes() == b"MZ old build"
    assert launched == [exe]
    up.cleanup()
    assert not exe.with_name("Flare.exe.old").exists()


def test_cleanup_retries_until_old_exe_is_released(tmp_path, monkeypatch):
    exe = tmp_path / "Flare.exe"
    exe.write_bytes(b"MZ")
    old = tmp_path / "Flare.exe.old"
    old.write_bytes(b"MZ old build")
    up = Updater("0.1.0", tmp_path / "home", exe_path=exe, relaunch=lambda e: None)
    real_unlink = Path.unlink
    locked = {"n": 2}                     # the exiting instance holds the file for two attempts

    def unlink(self, missing_ok=False):
        if self == old and locked["n"] > 0:
            locked["n"] -= 1
            raise PermissionError("in use")
        return real_unlink(self, missing_ok=missing_ok)
    monkeypatch.setattr(Path, "unlink", unlink)
    assert up.cleanup(retry_s=5, interval_s=0.01) is False
    for _ in range(200):
        if not old.exists():
            break
        threading.Event().wait(0.01)
    assert not old.exists()


def test_up_to_date(tmp_path, gh):
    srv = gh(tag="v0.1.0")
    up, exe, _ = make_updater(tmp_path, srv.url)
    assert up.check(auto_download=True)["status"] == "up_to_date"
    assert not up.pending_file.exists()


def test_tampered_download_rejected(tmp_path, gh):
    srv = gh(digest="sha256:" + "0" * 64)
    up, exe, launched = make_updater(tmp_path, srv.url)
    st = up.check(auto_download=True)
    assert st["status"] == "error" and "SHA-256" in st["error"]
    assert not up.install_and_restart()
    assert exe.read_bytes() == b"MZ old build" and launched == []


def test_pending_update_applied_at_startup(tmp_path, gh):
    srv = gh()
    up, exe, _ = make_updater(tmp_path, srv.url)
    up.check(auto_download=True)
    # next launch of the old version
    launched = []
    up2 = Updater("0.1.0", tmp_path / "home", exe_path=exe, api=srv.url, relaunch=launched.append)
    assert up2.apply_pending() is True
    assert exe.read_bytes() == NEW_EXE and launched == [exe]
    # the new version starting up has nothing pending
    up3 = Updater("0.2.0", tmp_path / "home", exe_path=exe, api=srv.url, relaunch=launched.append)
    assert up3.apply_pending() is False


def test_failed_swap_rolls_back(tmp_path, gh, monkeypatch):
    srv = gh()
    up, exe, launched = make_updater(tmp_path, srv.url)
    up.check(auto_download=True)
    import flare.updater as u
    monkeypatch.setattr(u.shutil, "copy2", lambda *a, **k: (_ for _ in ()).throw(OSError("disk full")))
    assert not up.install_and_restart()
    assert exe.read_bytes() == b"MZ old build" and launched == []
    assert "disk full" in up.state["error"]


def test_source_install_cannot_self_update(tmp_path, gh):
    srv = gh()
    up = Updater("0.1.0", tmp_path / "home", exe_path=None, api=srv.url)
    st = up.check(auto_download=True)
    assert st["status"] == "available" and st["can_install"] is False


# ----------------------------------------------------------------- SimBrief
OFP = {
    "fetch": {"status": "Success"},
    "params": {"request_id": "123", "time_generated": "1764350000", "units": "kgs"},
    "general": {"icao_airline": "BAW", "flight_number": "117", "route": "DET L6 DVR UL9 KONAN",
                "initial_altitude": "36000"},
    "atc": {"callsign": "BAW117"},
    "origin": {"icao_code": "KJFK", "name": "John F Kennedy Intl", "plan_rwy": "31L"},
    "destination": {"icao_code": "EGLL", "name": "London Heathrow", "plan_rwy": "27L"},
    "alternate": {"icao_code": "EGKK"},
    "aircraft": {"icaocode": "B77W", "name": "Boeing 777-300ER", "reg": "G-STBA"},
    "weights": {"est_ldw": "237000", "max_ldw": "251290", "est_tow": "320000"},
    "times": {"est_time_enroute": "24600"},
}


def test_parse_ofp():
    f = simbrief.parse_ofp(OFP)
    assert f["flight"] == "BAW117" and f["origin"] == "KJFK" and f["destination"] == "EGLL"
    assert f["destination_rwy"] == "27L" and f["planned_ldw"] == 237000 and f["ete_min"] == 410
    with pytest.raises(ValueError):
        simbrief.parse_ofp({"fetch": {"status": "Error: Unknown UserID"}})


@pytest.mark.parametrize("airport,ident,dest,rwy_ok,alt", [
    ("EGLL", "27L", True, True, False),
    ("EGLL", "27R", True, False, False),
    ("EGKK", "26L", False, None, True),
])
def test_landing_context(airport, ident, dest, rwy_ok, alt):
    f = simbrief.parse_ofp(OFP)
    ctx = simbrief.landing_context(f, {"runway": {"airport": airport, "ident": ident}})
    assert ctx["at_destination"] is dest
    assert ctx["planned_runway_used"] is rwy_ok
    assert ctx["at_alternate"] is alt
    assert simbrief.landing_context(None, {}) is None


def test_fetch_via_app_and_errors(tmp_path, gh, monkeypatch):
    srv = gh(simbrief_payload=(200, OFP))
    monkeypatch.setattr(simbrief, "FETCH_URL", srv.url + "/simbrief")
    settings = Settings(tmp_path / "settings.json")
    settings.update({"simbrief_user": "pilot42"})
    app = AppContext(tmp_path, Updater("0.1.0", tmp_path), settings)
    app.fetch_simbrief(wait=True)
    assert app.simbrief_status == "done" and app.flight["flight"] == "BAW117"
    # a new session starts without a plan until you choose one
    app2 = AppContext(tmp_path, Updater("0.1.0", tmp_path), Settings(tmp_path / "settings.json"))
    assert app2.flight is None
    rep = {"runway": {"airport": "EGLL", "ident": "27L"}}
    app.annotate(rep)
    assert rep["flight"]["planned_runway_used"] is True
    # SimBrief's 400 JSON error is surfaced
    srv.simbrief_payload = (400, {"fetch": {"status": "Error: Unknown Username"}})
    app.fetch_simbrief(wait=True)
    assert "Unknown Username" in app.simbrief_status
    assert app.flight["flight"] == "BAW117"   # previous plan kept


def test_settings_validation(tmp_path):
    s = Settings(tmp_path / "s.json")
    s.update({"auto_update": "yes", "evil": 1, "simbrief_user": "abc"})
    assert s.get("auto_update") is True and "evil" not in s.data and s.get("simbrief_user") == "abc"
    assert json.loads(Path(tmp_path / "s.json").read_text(encoding="utf-8"))["simbrief_user"] == "abc"


def test_repeat_checks_use_githubs_not_modified_reply(tmp_path, gh):
    srv = gh(tag="v0.2.0")
    up, _, _ = make_updater(tmp_path, srv.url)
    assert up.check()["status"] == "available"
    assert up.check()["status"] == "available" and srv.not_modified == 1     # answered from the saved copy


def test_rate_limited_api_falls_back_to_the_website(tmp_path, gh):
    srv = gh(tag="v0.2.0")
    srv.limited = True
    up, exe, launched = make_updater(tmp_path, srv.url)
    st = up.check()
    assert st["status"] == "available" and st["latest"] == "0.2.0"
    assert up.download()["status"] == "ready"                                  # downloaded from the release page
    up.repo = "nobody/nothing"                                                 # website can't help either
    st = up.check()
    assert st["status"] == "error" and "limiting update checks" in st["error"]
