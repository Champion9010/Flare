"""The local server refuses requests aimed at it through someone else's domain (DNS rebinding)
and keeps mutating calls to this PC with the X-Flare header."""
import http.client
import json
import threading

import pytest

from flare.detector import LandingDetector
from flare.server import Engine, Hub, host_allowed, serve
from flare.storage import Logbook


@pytest.mark.parametrize("host", [None, "", "localhost", "localhost:8765", "127.0.0.1:8765", "[::1]:8765",
                                  "192.168.1.20:8765", "MYPC:8765", "mypc.local:8765", "app.localhost"])
def test_hosts_allowed(host):
    assert host_allowed(host)


@pytest.mark.parametrize("host", ["evil.example.com", "evil.example.com:8765", "127.0.0.1.nip.io:8765",
                                  "localhost.evil.com", ":8765"])
def test_hosts_refused(host):
    assert not host_allowed(host)


def test_bound_name_allowed():
    assert host_allowed("flare.myhouse.lan:8765", "flare.myhouse.lan")
    assert not host_allowed("flare.myhouse.lan:8765", "0.0.0.0")


@pytest.fixture
def server(tmp_path):
    lb = Logbook(tmp_path / "l.db")
    hub = Hub()
    eng = Engine(iter(()), LandingDetector(), lb, hub)
    srv = serve(eng, lb, hub, "127.0.0.1", 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv.server_address[1]
    srv.shutdown()


def _req(port, method, path, host=None, headers=None, body=None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    h = dict(headers or {})
    if host is not None:
        c.putrequest(method, path, skip_host=True)
        c.putheader("Host", host)
        for k, v in h.items():
            c.putheader(k, v)
        data = body or b""
        c.putheader("Content-Length", str(len(data)))
        c.endheaders(data)
    else:
        c.request(method, path, body=body, headers=h)
    r = c.getresponse()
    out = r.status, r.read()
    c.close()
    return out


def test_rebound_domain_refused(server):
    assert _req(server, "GET", "/api/status")[0] == 200
    assert _req(server, "GET", "/api/status", host=f"localhost:{server}")[0] == 200
    code, body = _req(server, "GET", "/api/status", host=f"attacker.example:{server}")
    assert code == 403 and json.loads(body)["error"] == "forbidden host"
    assert _req(server, "GET", "/", host="attacker.example")[0] == 403
    assert _req(server, "DELETE", "/api/landings/1", host="attacker.example", headers={"X-Flare": "1"})[0] == 403


def test_mutations_need_header(server):
    # plain cross-site form/fetch posts can't add X-Flare without a preflight we never grant
    assert _req(server, "POST", "/api/settings", body=b'{"callsign":"X"}')[0] == 403
    assert _req(server, "DELETE", "/api/landings/1")[0] == 403
    assert _req(server, "OPTIONS", "/api/settings")[0] != 200
