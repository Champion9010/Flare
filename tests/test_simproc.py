import json
import os
import subprocess
import sys
import threading
import time
from ctypes import addressof, c_uint32

import pytest

from flare import simproc
from flare.sources import simconnect


def test_started_by_sim():
    procs = {10: (1, "explorer.exe"), 20: (10, "flightsimulator2024.exe"), 30: (20, "flare.exe"), 31: (30, "flare.exe"),
             40: (10, "flare.exe"), 50: (51, "a.exe"), 51: (50, "b.exe")}
    assert simproc.started_by_sim(procs, 31)              # the unpacked copy, its launcher, then the sim
    assert not simproc.started_by_sim(procs, 40)          # double-clicked
    assert not simproc.started_by_sim(procs, 50)          # reused ids can loop
    assert not simproc.started_by_sim({}, 31)
    procs[1] = (0, "flightsimulator.exe")                 # Explorer's parent is gone and its id was reused by the sim
    assert not simproc.started_by_sim(procs, 40)


@pytest.mark.skipif(sys.platform != "win32", reason="Windows only")
def test_processes_lists_this_one():
    procs = simproc.processes()
    assert procs[os.getpid()] == (os.getppid(), os.path.basename(sys.executable).lower())
    child = subprocess.Popen([sys.executable, "-c", "input()"], stdin=subprocess.PIPE)
    try:
        assert child.pid in simproc.processes()
    finally:
        child.communicate(b"\n")
    assert child.pid not in simproc.processes()


def test_hand_off(tmp_path):
    got = []
    copy = threading.Thread(target=lambda: (time.sleep(0.2), got.append(simproc.take_handoff(tmp_path))))

    def launch(exe):
        copy.start()
    assert simproc.hand_off(tmp_path, tmp_path / "Flare.exe", ["--minimized"], wait_s=5, launch=launch) is True
    copy.join()
    assert got == [["--minimized"]]
    assert simproc.take_handoff(tmp_path) is None         # only once


def test_hand_off_carries_on_when_nothing_opens(tmp_path):
    def broken(exe):
        raise OSError("no explorer")
    for launch in (lambda exe: None, broken):
        assert simproc.hand_off(tmp_path, tmp_path / "Flare.exe", [], wait_s=0.2, launch=launch) is False
        assert simproc.take_handoff(tmp_path) is None     # a late copy doesn't take over as well


def test_old_hand_off_is_ignored(tmp_path):
    (tmp_path / simproc.HANDOFF).write_text(json.dumps({"args": ["--minimized"], "at": time.time() - 3600}))
    assert simproc.take_handoff(tmp_path) is None


class FakeDll:
    def __init__(self, msgs=()):
        self.msgs = [(c_uint32 * 3)(12, 0, m) for m in msgs]

    def SimConnect_GetNextDispatch(self, h, p, n):
        if not self.msgs:
            return -1
        self.buf = self.msgs.pop(0)
        p._obj.value = addressof(self.buf)
        return 0


def source(dll, sim):
    s = object.__new__(simconnect.SimConnectSource)
    s.dll, s.h, s._sim, s._quitting, s._fac = dll, None, sim, False, {}
    s.run_commands = lambda: None
    return s


def test_waits_for_a_quitting_sim_to_close(monkeypatch):
    running = {100}
    monkeypatch.setattr(simconnect, "sim_pids", lambda: set(running))
    s = source(FakeDll([simconnect.RECV_ID_QUIT]), {100})
    assert s._ready_to_connect()
    assert list(s._pump()) == [] and s._quitting
    assert not s._ready_to_connect()                      # still closing
    running.add(200)
    assert s._ready_to_connect()                          # a new one started
    s._quitting = True
    running.clear()
    assert s._ready_to_connect() and not s._quitting      # closed


def test_notices_a_sim_that_went_without_quitting(monkeypatch):
    clock = [0.0]
    monkeypatch.setattr(simconnect.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(simconnect.time, "sleep", lambda t: clock.__setitem__(0, clock[0] + 0.5))
    for sim, now, took in (({100}, set(), 5), ({100}, {100}, 31), (set(), set(), 31)):   # gone, just quiet, on another PC
        monkeypatch.setattr(simconnect, "sim_pids", lambda now=now: now)
        clock[0] = 0.0
        assert list(source(FakeDll(), sim)._pump()) == []
        assert took - 2 < clock[0] <= took
