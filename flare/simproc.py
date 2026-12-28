"""The MSFS process, and keeping Flare from holding it "running".

Steam and the Xbox app count MSFS as running until every program it started has closed. MSFS starts Flare itself
when Flare is in its exe.xml, so a Flare left open after the sim quits stops the sim launching again. A copy of
Flare started by MSFS therefore has Windows Explorer open Flare again, outside the sim's process tree, and exits.
Explorer can't pass arguments along, so they're left in a small file that the new copy picks up.
"""
from __future__ import annotations

import ctypes
import json
import logging
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Callable, Optional

log = logging.getLogger(__name__)

SIM_EXES = {"flightsimulator.exe", "flightsimulator2024.exe"}
HANDOFF = "handoff.json"
HANDOFF_WAIT_S = 45.0          # Flare.exe unpacks itself first, which can be slow next to a loading sim

Procs = dict[int, tuple[int, str]]       # pid -> (parent pid, exe name in lower case)


def processes() -> Procs:
    """Every running process; empty off Windows or when Windows won't say."""
    if sys.platform != "win32":
        return {}
    from ctypes import wintypes as w

    class Entry(ctypes.Structure):       # PROCESSENTRY32W
        _fields_ = [("size", w.DWORD), ("usage", w.DWORD), ("pid", w.DWORD), ("heap", ctypes.c_size_t),
                    ("module", w.DWORD), ("threads", w.DWORD), ("parent", w.DWORD), ("pri", w.LONG),
                    ("flags", w.DWORD), ("exe", w.WCHAR * 260)]

    k = getattr(ctypes, "WinDLL")("kernel32")
    k.CreateToolhelp32Snapshot.argtypes, k.CreateToolhelp32Snapshot.restype = [w.DWORD, w.DWORD], w.HANDLE
    k.Process32FirstW.argtypes = k.Process32NextW.argtypes = [w.HANDLE, ctypes.POINTER(Entry)]
    k.CloseHandle.argtypes = [w.HANDLE]
    snap = k.CreateToolhelp32Snapshot(2, 0)                  # TH32CS_SNAPPROCESS
    if snap is None or snap == ctypes.c_void_p(-1).value:
        return {}
    out: Procs = {}
    try:
        e = Entry(size=ctypes.sizeof(Entry))
        more = k.Process32FirstW(snap, ctypes.byref(e))
        while more:
            out[e.pid] = (e.parent, e.exe.lower())
            more = k.Process32NextW(snap, ctypes.byref(e))
    finally:
        k.CloseHandle(snap)
    return out


def sim_pids() -> set[int]:
    return {pid for pid, (_, exe) in processes().items() if exe in SIM_EXES}


def started_by_sim(procs: Procs, pid: int) -> bool:
    """Whether MSFS is among the process's parents. Explorer's own parent is long gone (and its id may have been
    reused), so the search stops there."""
    seen: set[int] = set()
    while pid in procs and pid not in seen:
        seen.add(pid)
        parent, exe = procs[pid]
        if exe in SIM_EXES:
            return True
        if exe == "explorer.exe":
            return False
        pid = parent
    return False


def take_handoff(home: Path) -> Optional[list[str]]:
    """The arguments left by a copy of Flare that MSFS started, if this copy was opened to replace it."""
    f = home / HANDOFF
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
        f.unlink()                       # tells the other copy it can close; if it gave up first, this fails
        return [str(x) for x in d["args"]] if 0 <= time.time() - d["at"] < 2 * HANDOFF_WAIT_S else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _open_with_explorer(exe: Path) -> None:
    explorer = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "explorer.exe"
    subprocess.Popen([str(explorer), str(exe)], close_fds=True)


def hand_off(home: Path, exe: Path, args: list[str], wait_s: float = HANDOFF_WAIT_S,
             launch: Callable[[Path], None] = _open_with_explorer) -> bool:
    """Open Flare again outside MSFS's process tree. True once the new copy has taken over (this one should exit);
    False if it never showed up, so this one carries on."""
    f = home / HANDOFF
    try:
        tmp = f.with_suffix(".tmp")
        tmp.write_text(json.dumps({"args": args, "at": time.time()}), encoding="utf-8")
        tmp.replace(f)
        launch(exe)
        end = time.monotonic() + wait_s
        while time.monotonic() < end:
            if not f.exists():
                return True
            time.sleep(0.1)
    except OSError:
        log.exception("Couldn't open Flare outside MSFS")
    try:
        f.unlink()
    except FileNotFoundError:
        return True                      # taken at the last moment
    except OSError:
        pass
    return False
