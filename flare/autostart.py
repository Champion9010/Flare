"""Start Flare automatically: with MSFS (via the sim's exe.xml) or with Windows (Run key)."""
from __future__ import annotations

import logging
import shutil
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Optional

log = logging.getLogger(__name__)

ADDON_NAME = "Flare"
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"

_EMPTY_EXE_XML = """<?xml version="1.0" encoding="Windows-1252"?>
<SimBase.Document Type="SimConnect" version="1,0">
  <Descr>Auto launch external applications on MSFS start</Descr>
  <Filename>exe.xml</Filename>
  <Disabled>False</Disabled>
  <Launch.ManualLoad>False</Launch.ManualLoad>
</SimBase.Document>
"""


def exe_path() -> Optional[Path]:
    return Path(sys.executable) if getattr(sys, "frozen", False) else None


# ---------------------------------------------------------------------- MSFS exe.xml
def _flare_entries(root: ET.Element) -> list[ET.Element]:
    return [e for e in root.findall("Launch.Addon") if (e.findtext("Name") or "").strip() == ADDON_NAME]


def msfs_autostart_enabled(cfg_dir: Path) -> bool:
    f = Path(cfg_dir) / "exe.xml"
    try:
        root = ET.parse(f).getroot()
    except (OSError, ET.ParseError):
        return False
    return any((e.findtext("Disabled") or "False").strip().lower() != "true" for e in _flare_entries(root))


def set_msfs_autostart(cfg_dir: Path, exe: Path, enabled: bool) -> None:
    """Add or remove Flare in MSFS's exe.xml, keeping every other add-on's entry intact."""
    f = Path(cfg_dir) / "exe.xml"
    if f.is_file():
        try:
            tree = ET.parse(f)
        except ET.ParseError:
            raise ValueError(f"{f} isn't valid XML, so Flare won't touch it. Fix or remove it first.") from None
        backup = f.with_name("exe.xml.flare-backup")
        if not backup.exists():
            shutil.copy2(f, backup)
    else:
        if not enabled:
            return
        tree = ET.ElementTree(ET.fromstring(_EMPTY_EXE_XML.split("?>", 1)[1]))
    root = tree.getroot()
    if root.tag != "SimBase.Document":
        raise ValueError(f"{f} doesn't look like an MSFS exe.xml")
    for e in _flare_entries(root):
        root.remove(e)
    if enabled:
        add = ET.SubElement(root, "Launch.Addon")
        for tag, text in (("Name", ADDON_NAME), ("Disabled", "False"), ("Path", str(exe)),
                          ("CommandLine", "--minimized")):
            ET.SubElement(add, tag).text = text
    ET.indent(tree, space="  ")
    tmp = f.with_suffix(".tmp")
    tree.write(tmp, encoding="Windows-1252", xml_declaration=True)
    tmp.replace(f)
    log.info("%s Flare in %s", "Added" if enabled else "Removed", f)


# ------------------------------------------------------------------- Windows Run key
def windows_autostart_enabled() -> bool:
    if sys.platform != "win32":
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            winreg.QueryValueEx(k, ADDON_NAME)
            return True
    except OSError:
        return False


def set_windows_autostart(exe: Path, enabled: bool) -> None:
    if sys.platform != "win32":
        raise ValueError("Starting with Windows is only available on Windows")
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
        if enabled:
            winreg.SetValueEx(k, ADDON_NAME, 0, winreg.REG_SZ, f'"{exe}" --minimized')
        else:
            try:
                winreg.DeleteValue(k, ADDON_NAME)
            except FileNotFoundError:
                pass
