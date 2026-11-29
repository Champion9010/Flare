import json
import struct
import threading
import urllib.error
import urllib.request

import pytest

from flare import __version__, msfs_panel
from flare.app import AppContext, Settings
from flare.detector import LandingDetector
from flare.server import Engine, Hub, serve
from flare.storage import Logbook
from flare.updater import Updater

# SHA-256 of an MSFS-SDK-compiled InGamePanels .spb, and the parameters it was
# compiled from. build_spb must reproduce the SDK's output byte for byte.
SDK_SPB_SHA256 = "0a199623b495a5493cabc15cb0ea1bd708dfc068ac525a0f1581b36740dce4ad"
SDK_PARAMS = dict(spb_name="maximus-ingamepanels-custom.spb", panel_id="PANEL_CUSTOM_PANEL", name="CustomPanel",
                  url="html_UI/ingamePanels/CustomPanel/CustomPanel.html", icon="ICON_TOOLBAR_MAXIMUS_CUSTOM_PANEL",
                  min_size=(33, 35), default_size=(36, 36), top=33, right=2)


def test_spb_matches_sdk_compiler_output():
    import hashlib
    assert hashlib.sha256(msfs_panel.build_spb(**SDK_PARAMS)).hexdigest() == SDK_SPB_SHA256


def test_flare_spb_fields_and_sizes():
    data = msfs_panel.build_spb("flare-ingamepanel.spb", "PANEL_FLARE", "FlarePanel",
                                "html_ui/InGamePanels/FlarePanel/FlarePanel.html", "ICON_TOOLBAR_FLARE",
                                (14, 14), (22, 30), 25, 2)
    s = msfs_panel.decode_spb_strings(data)
    assert s == {2: "InGamePanels", 4: "flare-ingamepanel.spb", 6: "PANEL_FLARE", 7: "FlarePanel",
                 8: "html_ui/InGamePanels/FlarePanel/FlarePanel.html", 16: "ICON_TOOLBAR_FLARE"}
    h = len(msfs_panel._HEADER)
    field, doc_len = struct.unpack_from("<II", data, h)
    assert field == 1 and doc_len == len(data) - h - 8          # document size runs to end of file
    with pytest.raises(ValueError):
        msfs_panel.build_spb("x.spb", "P", "N", "u" * 60, "I", (1, 1), (1, 1), 1, 1)


def test_build_package_layout(tmp_path):
    root = msfs_panel.build_package(tmp_path, "1.2.3", port=9001)
    layout = json.loads((root / "layout.json").read_text(encoding="utf-8"))
    paths = {c["path"] for c in layout["content"]}
    assert paths == {
        "html_ui/InGamePanels/FlarePanel/FlarePanel.html", "html_ui/InGamePanels/FlarePanel/FlarePanel.css",
        "html_ui/InGamePanels/FlarePanel/FlarePanel.js", "html_ui/Textures/Menu/toolbar/ICON_TOOLBAR_FLARE.svg",
        "html_ui/icons/toolbar/ICON_TOOLBAR_FLARE.svg",
        "InGamePanels/flare-ingamepanel.spb"}
    for c in layout["content"]:
        assert (root / c["path"]).stat().st_size == c["size"]
    man = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    assert man["package_version"] == "1.2.3" and man["flare_port"] == 9001
    assert "http://localhost:9001/" in (root / "html_ui/InGamePanels/FlarePanel/FlarePanel.js").read_text(encoding="utf-8")
    html = (root / "html_ui/InGamePanels/FlarePanel/FlarePanel.html").read_text(encoding="utf-8")
    assert 'panel-id="PANEL_FLARE"' in html
    assert not (tmp_path / "flare-ingamepanel.tmp").exists()


def _fake_sim(tmp_path, name):
    packages = tmp_path / name / "Packages"
    (packages / "Community").mkdir(parents=True)
    cfg = tmp_path / name / "UserCfg.opt"
    cfg.write_text(f'Version 1\n{{Graphics\n}}\nInstalledPackagesPath "{packages}"\n', encoding="utf-8")
    return name, cfg


def test_find_community_folders(tmp_path):
    cands = [_fake_sim(tmp_path, "MSFS 2024"), ("MSFS 2020", tmp_path / "missing" / "UserCfg.opt"),
             _fake_sim(tmp_path, "MSFS 2020 (Steam)")]
    found = msfs_panel.find_community_folders(cands)
    assert [f["sim"] for f in found] == ["MSFS 2024", "MSFS 2020 (Steam)"]
    assert all(f["path"].endswith("Community") for f in found)


def test_app_install_update_and_remove(tmp_path):
    comm = tmp_path / "Community"
    comm.mkdir()
    app = AppContext(tmp_path, Updater(__version__, tmp_path), Settings(tmp_path / "s.json"))
    app._community_override = [{"sim": "MSFS 2024", "path": str(comm)}]
    assert app.info()["msfs_panel"]["sims"][0]["installed"] is None
    app.install_msfs_panel(str(comm))
    st = app.info()["msfs_panel"]["sims"][0]
    assert st["installed"] == __version__ and st["up_to_date"]
    # simulate an older panel: refresh brings it up to date
    man = comm / "flare-ingamepanel" / "manifest.json"
    m = json.loads(man.read_text(encoding="utf-8"))
    m["package_version"] = "0.0.1"
    man.write_text(json.dumps(m), encoding="utf-8")
    app.refresh_installed_panels()
    assert msfs_panel.installed_version(comm) == __version__
    with pytest.raises(ValueError):
        app.install_msfs_panel(str(tmp_path / "elsewhere"))     # only known Community folders
    app.uninstall_msfs_panel(str(comm))
    assert not (comm / "flare-ingamepanel").exists()


def test_panel_endpoints(tmp_path):
    from flare.runways import BUNDLED_DEMO, RunwayDB
    from flare.sources.demo import Scenario, fly
    import random
    db = RunwayDB.load(BUNDLED_DEMO)
    lb = Logbook(tmp_path / "l.db")
    hub = Hub()
    det = LandingDetector(runways=db)
    eng = Engine(iter(()), det, lb, hub)
    for s in fly(db.ends[0], Scenario(), rng=random.Random(1)):
        eng.last_sample = s
        for ev, rep in det.feed(s):
            eng._on_event(ev, rep)
    srv = serve(eng, lb, hub, "127.0.0.1", 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        r = urllib.request.urlopen(base + "/api/ping")
        assert r.headers["Access-Control-Allow-Origin"] == "*"
        r = urllib.request.urlopen(base + "/api/panel")
        assert r.headers["Access-Control-Allow-Origin"] == "*"
        st = json.load(r)
        assert st["last"]["kind"] == "full_stop" and st["last"]["runway"] == "EGLL 09L"
        assert st["last"]["score"] is not None and st["live"]["on_ground"] is True
        assert b"/api/panel" in urllib.request.urlopen(base + "/panel").read()
    finally:
        srv.shutdown()


def test_save_share_image(tmp_path, monkeypatch):
    import base64
    from flare.server import save_share_image
    monkeypatch.setenv("FLARE_SHARE_DIR", str(tmp_path / "pics"))
    png = b"\x89PNG\r\n\x1a\n" + b"\0" * 32
    res = save_share_image("data:image/png;base64," + base64.b64encode(png).decode(), "../../evil name:EGLL 27L")
    p = tmp_path / "pics" / "evil-name-EGLL-27L.png"
    assert res["path"] == str(p) and p.read_bytes() == png      # no path traversal, safe name
    with pytest.raises(ValueError):
        save_share_image("data:image/jpeg;base64,AAAA", "x")
    with pytest.raises(ValueError):
        save_share_image("data:image/png;base64," + base64.b64encode(b"not a png").decode(), "x")


def test_brand_assets_served(tmp_path):
    from flare.detector import LandingDetector
    lb = Logbook(tmp_path / "l.db")
    hub = Hub()
    eng = Engine(iter(()), LandingDetector(), lb, hub)
    srv = serve(eng, lb, hub, "127.0.0.1", 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        for name in ("wordmark.png", "icon.png", "favicon.png"):
            r = urllib.request.urlopen(base + "/assets/" + name)
            assert r.headers["Content-Type"] == "image/png" and r.read(4) == b"\x89PNG"
            assert r.headers.get_all("Cache-Control") == ["max-age=86400"]
        for bad in ("../server.py", "..%2fserver.py", ".hidden", "nope.png"):
            with pytest.raises(urllib.error.HTTPError):
                urllib.request.urlopen(base + "/assets/" + bad)
    finally:
        srv.shutdown()
