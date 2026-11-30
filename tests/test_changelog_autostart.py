import json
import threading
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from flare import __version__, autostart, changelog
from flare.detector import LandingDetector
from flare.server import Engine, Hub, serve
from flare.storage import Logbook

ROOT = Path(__file__).resolve().parent.parent


def test_changelog_has_current_version_first():
    entries = changelog.load()
    assert entries, "CHANGELOG.md missing or empty"
    assert entries[0]["version"] == __version__, "add a CHANGELOG.md entry for the new version"
    for e in entries:
        assert e["date"] and e["sections"] and all(s["items"] for s in e["sections"]), e["version"]
    versions = [e["version"] for e in entries]
    assert versions == sorted(versions, key=lambda v: tuple(int(x) for x in v.split(".")), reverse=True)


def test_since_and_release_notes():
    entries = changelog.load()
    newer = [e["version"] for e in changelog.since(entries, "1.0", __version__)]
    assert newer[0] == __version__ and newer[-1] == "1.1" and "1.0" not in newer
    assert changelog.since(entries, __version__, __version__) == []
    md = changelog.section_markdown("1.0", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"))
    assert md.startswith("### Added") and "## [" not in md


def test_parse_nesting():
    e = changelog.parse("## [1.0.0] - 2026-01-01\n### Added\n- **Big** thing\n  - sub item\n  wrapped text\n- next\n")
    items = e[0]["sections"][0]["items"]
    assert items == [{"text": "**Big** thing", "level": 0}, {"text": "sub item wrapped text", "level": 1},
                     {"text": "next", "level": 0}]


def test_changelog_api(tmp_path):
    lb = Logbook(tmp_path / "l.db")
    hub = Hub()
    eng = Engine(iter(()), LandingDetector(), lb, hub)
    srv = serve(eng, lb, hub, "127.0.0.1", 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        full = json.load(urllib.request.urlopen(base + "/api/changelog"))
        assert full["current"] == __version__ and len(full["entries"]) >= 3
        some = json.load(urllib.request.urlopen(base + "/api/changelog?since=1.0"))
        assert [e["version"] for e in some["entries"]][-1] == "1.1"
    finally:
        srv.shutdown()


EXISTING = """<?xml version="1.0" encoding="Windows-1252"?>
<SimBase.Document Type="SimConnect" version="1,0">
  <Descr>Auto launch external applications on MSFS start</Descr>
  <Filename>exe.xml</Filename>
  <Disabled>False</Disabled>
  <Launch.ManualLoad>False</Launch.ManualLoad>
  <Launch.Addon>
    <Name>FSUIPC7</Name>
    <Disabled>False</Disabled>
    <Path>C:\\FSUIPC7\\FSUIPC7.exe</Path>
    <CommandLine>-auto</CommandLine>
  </Launch.Addon>
</SimBase.Document>
"""


def test_msfs_autostart_keeps_other_addons(tmp_path):
    (tmp_path / "exe.xml").write_text(EXISTING, encoding="cp1252")
    exe = Path("C:/Games/Flare/Flare.exe")
    assert autostart.msfs_autostart_enabled(tmp_path) is False
    autostart.set_msfs_autostart(tmp_path, exe, True)
    assert autostart.msfs_autostart_enabled(tmp_path) is True
    root = ET.parse(tmp_path / "exe.xml").getroot()
    names = [a.findtext("Name") for a in root.findall("Launch.Addon")]
    assert names == ["FSUIPC7", "Flare"]
    fl = root.findall("Launch.Addon")[1]
    assert fl.findtext("Path") == str(exe) and fl.findtext("CommandLine") == "--minimized"
    assert (tmp_path / "exe.xml.flare-backup").read_text(encoding="cp1252") == EXISTING
    # enabling twice doesn't duplicate; disabling removes only Flare
    autostart.set_msfs_autostart(tmp_path, exe, True)
    assert len(ET.parse(tmp_path / "exe.xml").getroot().findall("Launch.Addon")) == 2
    autostart.set_msfs_autostart(tmp_path, exe, False)
    root = ET.parse(tmp_path / "exe.xml").getroot()
    assert [a.findtext("Name") for a in root.findall("Launch.Addon")] == ["FSUIPC7"]
    assert root.findtext("Launch.ManualLoad") == "False"


def test_msfs_autostart_creates_file_and_refuses_broken_xml(tmp_path):
    autostart.set_msfs_autostart(tmp_path, Path("C:/Flare.exe"), True)
    assert autostart.msfs_autostart_enabled(tmp_path)
    assert ET.parse(tmp_path / "exe.xml").getroot().tag == "SimBase.Document"
    (tmp_path / "exe.xml").write_text("<SimBase.Document><oops>", encoding="utf-8")
    with pytest.raises(ValueError, match="isn't valid XML"):
        autostart.set_msfs_autostart(tmp_path, Path("C:/Flare.exe"), True)
    assert (tmp_path / "exe.xml").read_text(encoding="utf-8") == "<SimBase.Document><oops>"   # untouched
    autostart.set_msfs_autostart(tmp_path / "nope", Path("C:/Flare.exe"), False)              # no file, nothing to do
