"""MSFS in-sim toolbar panel: package generation and installation.

The toolbar panel is a small MSFS package in the Community folder. Its
InGamePanels/*.spb file (normally compiled by the MSFS SDK) is generated here
directly, so no SDK is needed. The panel itself is a thin shell: an iframe that
shows http://localhost:<port>/panel, served by Flare, so the panel's content
updates whenever Flare updates.

SPB layout for an InGamePanels document (little endian):
  fixed header (property-definition GUIDs)                  -> _HEADER
  u32 1, u32 <bytes to end>                                  document
    u32 2, u32 len, str  "InGamePanels"                      type
    u32 3, u32 1, u32 0                                      version 1,0
    u32 4, u32 len, str  <package spb file name>
    u32 5, u32 <bytes to end>                                InGamePanelDefinition
      u32 6, str id | u32 7, str Name | u32 8, str url
      u32 9, u32 resizeDirections (3 = Both)
      u32 10..15, f32 minWidth, minHeight, defaultWidth, defaultHeight, defaultTop, defaultRight
      u32 16, str icon | u32 17, u32 buttonVisible
      u32 0                                                  end of definition
    u32 0                                                    end of document
Strings are NUL-terminated, length-prefixed (length includes the NUL) and
XOR-ed with a fixed key stream (_KEY).
"""
from __future__ import annotations

import json
import logging
import os
import re
import shutil
import struct
import time
from pathlib import Path
from typing import Optional

log = logging.getLogger(__name__)

PACKAGE = "flare-ingamepanel"
PANEL_ID = "PANEL_FLARE"
PANEL_NAME = "FlarePanel"
ICON = "ICON_TOOLBAR_FLARE"
HTML_DIR = "html_ui/InGamePanels/FlarePanel"

_HEADER = bytes.fromhex(
    "aceb140000000100000000000000000200000100000000000000120000000000"
    "0000000000000000000000000000000000007bd76feebb147c49ae590ccdd90e"
    "aa68ffffffff5e89acbdd05e0d488d09c4085785c2ffffffffff209482e0a24f"
    "b54c82b2f18b6d0f925608000000bafe14e7cabd184d865fee991266d625ffff"
    "ffff29cef350adaba54f83a2e6f24df78991ffffffffc57fa5d3ffdec94eb84f"
    "dc9b29018ab4ffffffffa222fa5a9abede4b886da1a072879fdaffffffff5f7d"
    "b56813f5d14bb321615d0acf8d47ffffffff547fce57e6bb6f44bff865ce02b5"
    "300904000000bcb73abae28f6b4d972931831d4252df040000003e4dcef03682"
    "b248a5b7559bec77810a04000000d8b042325ba6b1469fcf9f4bdf367da60400"
    "0000317ea32f663dee44a95efcacc9aa93e504000000e5e1e4e6551b8348b1ff"
    "14895c73c2ee040000001f7f83448e01e04bb4167aa70d2cfb4b04000000d93b"
    "c7fbc791e84594443bc75da6651dfffffffffe209e9d40ee8144b975076f58e8"
    "e14c04000000")

_KEY = bytes.fromhex(
    "2a072b31325c638ebff152b5480c02540e566264b8c62183e7a46f901804a81c"
    "acc4c87591420bd34dde25300855385d8d95")


def _str(field: int, s: str) -> bytes:
    raw = s.encode("ascii") + b"\0"
    if len(raw) > len(_KEY):
        raise ValueError(f"SPB string too long ({len(raw)} > {len(_KEY)}): {s!r}")
    enc = bytes(a ^ b for a, b in zip(raw, _KEY))
    return struct.pack("<II", field, len(raw)) + enc


def build_spb(spb_name: str, panel_id: str, name: str, url: str, icon: str,
              min_size: tuple[float, float], default_size: tuple[float, float],
              top: float, right: float, resize: int = 3, button_visible: bool = True) -> bytes:
    end = b"\0" * 4        # end-of-record marker
    definition = (
        _str(6, panel_id) + _str(7, name) + _str(8, url)
        + struct.pack("<II", 9, resize)
        + b"".join(struct.pack("<If", f, v) for f, v in zip(
            range(10, 16), (min_size[0], min_size[1], default_size[0], default_size[1], top, right)))
        + _str(16, icon) + struct.pack("<II", 17, 1 if button_visible else 0)
    ) + end
    body = (_str(2, "InGamePanels") + struct.pack("<III", 3, 1, 0) + _str(4, spb_name)
            + struct.pack("<II", 5, len(definition)) + definition + end)
    return _HEADER + struct.pack("<II", 1, len(body)) + body


def decode_spb_strings(data: bytes) -> dict[int, str]:
    """Read back the string fields (used by tests / diagnostics)."""
    out, i = {}, len(_HEADER) + 8
    while i + 8 <= len(data):
        field, n = struct.unpack_from("<II", data, i)
        if field in (2, 4, 6, 7, 8, 16):
            raw = bytes(a ^ b for a, b in zip(data[i + 8:i + 8 + n], _KEY))
            out[field] = raw.rstrip(b"\0").decode("ascii", "replace")
            i += 8 + n
        elif field == 3:
            i += 12
        elif field in (1, 5, 9, 17) or 10 <= field <= 15:
            i += 8
        else:
            break
    return out


# --------------------------------------------------------------------- package files
_PANEL_HTML = """<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8" />
    <link rel="stylesheet" href="/SCSS/common.css" />
    <link rel="stylesheet" href="FlarePanel.css" />
    <script type="text/javascript" src="/JS/coherent.js"></script>
    <script type="text/javascript" src="/JS/common.js"></script>
    <script type="text/javascript" src="/JS/dataStorage.js"></script>
    <script type="text/javascript" src="/JS/buttons.js"></script>
    <script type="text/javascript" src="/JS/Services/ToolBarPanels.js"></script>
    <link rel="import" href="/templates/NewPushButton/NewPushButton.html" />
    <link rel="import" href="/templates/ingameUi/ingameUi.html" />
    <link rel="import" href="/templates/ingameUiHeader/ingameUiHeader.html" />
    <script type="text/javascript" src="FlarePanel.js"></script>
</head>
<body class="border-box">
    <flare-panel>
        <ingame-ui id="FlarePanel" panel-id="PANEL_FLARE" title="Flare" class="ingameUiFrame panelInvisible"
                   content-fit="true" min-width="120" min-height="80">
            <div id="FlareWrap">
                <iframe id="FlareFrame" src=""></iframe>
                <div id="FlareOffline">
                    <div class="t">Flare isn't running</div>
                    <div class="s">Start Flare.exe on this PC &mdash; this panel connects automatically.</div>
                </div>
            </div>
        </ingame-ui>
    </flare-panel>
</body>
</html>
"""

_PANEL_CSS = """ingame-ui#FlarePanel { display: flex; flex-direction: column; width: 100% !important; height: 100% !important; }
ingame-ui#FlarePanel .ingameUiWrapper, ingame-ui#FlarePanel .ingameUiContent {
  display: flex !important; flex-direction: column !important; width: 100% !important; height: 100% !important;
  min-width: 0 !important; min-height: 0 !important; overflow: hidden !important; flex: 1 1 auto !important; }
#FlareWrap { position: relative; display: flex; flex: 1 1 auto; width: 100%; height: 100%; overflow: hidden; background: #0f0f10; }
#FlareFrame { flex: 1 1 auto; border: 0; width: 100%; height: 100%; }
#FlareOffline { position: absolute; left: 0; right: 0; top: 0; bottom: 0; display: none; flex-direction: column;
  align-items: center; justify-content: center; text-align: center; padding: 16px; color: #e6edf3; background: #0f0f10; }
#FlareOffline.show { display: flex; }
#FlareOffline .t { font-size: 18px; font-weight: bold; margin-bottom: 6px; }
#FlareOffline .s { font-size: 13px; color: #8b98a8; }
"""

# Deliberately ES5-style: the sim's UI engine (Coherent GT) is not a modern browser.
# Same structure as MSFS's own toolbar panels (ES6 class + TemplateElement).
_PANEL_JS = """var FLARE_URL = "__URL__";

class FlarePanel extends TemplateElement {
    constructor() {
        super(...arguments);
        this.online = false;
        this.timer = null;
    }
    connectedCallback() {
        super.connectedCallback();
        var self = this;
        this.ui = this.querySelector("ingame-ui");
        this.frame = document.getElementById("FlareFrame");
        this.offline = document.getElementById("FlareOffline");
        if (!this.ui) { return; }
        this.ui.addEventListener("panelActive", function () { self.start(); });
        this.ui.addEventListener("panelInactive", function () { self.stop(); });
        this.ui.addEventListener("dblclick", function () { self.online = false; self.check(); });
    }
    start() {
        var self = this;
        this.stop();
        this.check();
        this.timer = setInterval(function () { self.check(); }, 3000);
    }
    stop() {
        if (this.timer) { clearInterval(this.timer); this.timer = null; }
        this.online = false;
        if (this.frame) { this.frame.src = ""; }
    }
    check() {
        var self = this;
        var xhr = new XMLHttpRequest();
        xhr.timeout = 2000;
        xhr.onload = function () {
            if (xhr.status === 200) {
                if (!self.online) {
                    self.online = true;
                    self.offline.className = "";
                    self.frame.src = FLARE_URL + "panel?t=" + Date.now();
                }
            } else { self.setOffline(); }
        };
        xhr.onerror = function () { self.setOffline(); };
        xhr.ontimeout = function () { self.setOffline(); };
        xhr.open("GET", FLARE_URL + "api/ping", true);
        xhr.send();
    }
    setOffline() {
        this.online = false;
        if (this.frame && this.frame.src) { this.frame.src = ""; }
        if (this.offline) { this.offline.className = "show"; }
    }
}
window.customElements.define("flare-panel", FlarePanel);
checkAutoload();
"""

_ICON_SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 64 64">
<g fill="#ffffff">
<path d="M27 12 H54 L50 21 H35 L33 27 H47 L43 36 H30 L25 52 H14 Z"/>
<path d="M4 19 H25 L23 24 H8 Z" opacity="0.85"/>
<path d="M7 27 H22 L20 32 H11 Z" opacity="0.7"/>
<path d="M10 35 H19 L17 40 H13 Z" opacity="0.55"/>
</g>
</svg>
"""


def _filetime(ts: float) -> int:
    return int((ts + 11644473600) * 10_000_000)


def build_package(dest: Path, version: str, port: int = 8765) -> Path:
    """Write the complete Community package into dest/flare-ingamepanel."""
    root = Path(dest) / PACKAGE
    tmp = Path(dest) / (PACKAGE + ".tmp")
    if tmp.exists():
        shutil.rmtree(tmp)
    files = {
        f"{HTML_DIR}/FlarePanel.html": _PANEL_HTML.encode(),
        f"{HTML_DIR}/FlarePanel.css": _PANEL_CSS.encode(),
        f"{HTML_DIR}/FlarePanel.js": _PANEL_JS.replace("__URL__", f"http://localhost:{port}/").encode(),
        # Toolbar icon: MSFS 2020 looks in Textures/Menu/toolbar, MSFS 2024 in icons/toolbar.
        f"html_ui/Textures/Menu/toolbar/{ICON}.svg": _ICON_SVG.encode(),
        f"html_ui/icons/toolbar/{ICON}.svg": _ICON_SVG.encode(),
        f"InGamePanels/{PACKAGE}.spb": build_spb(
            f"{PACKAGE}.spb", PANEL_ID, PANEL_NAME, f"{HTML_DIR}/FlarePanel.html", ICON,
            min_size=(14, 14), default_size=(22, 30), top=25, right=2),
    }
    now = _filetime(time.time())
    content: list[dict] = []
    for rel, data in files.items():
        p = tmp / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        content.append({"path": rel, "size": len(data), "date": now})
    (tmp / "layout.json").write_text(json.dumps({"content": content}, indent=2), encoding="utf-8")
    total = sum(c["size"] for c in content)
    manifest = {
        "dependencies": [],
        "content_type": "MISC",
        "title": "Flare Landing Analyzer Panel",
        "manufacturer": "Flare",
        "creator": "Flare",
        "package_version": version,
        "minimum_game_version": "1.8.3",
        "release_notes": {"neutral": {"LastUpdate": "", "OlderHistory": ""}},
        "total_package_size": f"{total:020d}",
        "flare_port": port,
    }
    (tmp / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    if root.exists():
        shutil.rmtree(root)
    tmp.rename(root)
    return root


# --------------------------------------------------------------------- Community folder
def _usercfg_candidates() -> list[tuple[str, Path]]:
    local = Path(os.environ.get("LOCALAPPDATA", ""))
    roaming = Path(os.environ.get("APPDATA", ""))
    return [
        ("MSFS 2024", local / "Packages" / "Microsoft.Limitless_8wekyb3d8bbwe" / "LocalCache" / "UserCfg.opt"),
        ("MSFS 2024 (Steam)", roaming / "Microsoft Flight Simulator 2024" / "UserCfg.opt"),
        ("MSFS 2020", local / "Packages" / "Microsoft.FlightSimulator_8wekyb3d8bbwe" / "LocalCache" / "UserCfg.opt"),
        ("MSFS 2020 (Steam)", roaming / "Microsoft Flight Simulator" / "UserCfg.opt"),
    ]


def find_community_folders(candidates: Optional[list[tuple[str, Path]]] = None) -> list[dict]:
    """Community folders of every installed MSFS version, from each UserCfg.opt."""
    out, seen = [], set()
    for sim, cfg in (candidates if candidates is not None else _usercfg_candidates()):
        try:
            text = cfg.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        m = re.search(r'^\s*InstalledPackagesPath\s+"([^"]+)"', text, re.M)
        if not m:
            continue
        community = Path(m.group(1)) / "Community"
        key = str(community).lower()
        if key in seen or not community.is_dir():
            continue
        seen.add(key)
        out.append({"sim": sim, "path": str(community), "cfg_dir": str(cfg.parent)})
    return out


def installed_version(community: Path) -> Optional[str]:
    try:
        return json.loads((Path(community) / PACKAGE / "manifest.json").read_text(encoding="utf-8"))["package_version"]
    except Exception:
        return None


def install(community: Path, version: str, port: int = 8765) -> Path:
    return build_package(Path(community), version, port)


def uninstall(community: Path) -> bool:
    p = Path(community) / PACKAGE
    if p.is_dir():
        shutil.rmtree(p)
        return True
    return False
