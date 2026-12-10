import itertools
import random
import socket
import struct
import threading
import time

import pytest

from flare.detector import LandingDetector
from flare.runways import BUNDLED_DEMO, RunwayDB
from flare.sources.auto import AutoSource
from flare.sources.demo import Scenario, fly
from flare.sources.xplane import (DATAREFS, KG_TO_LB, M_TO_FT, MS_TO_KT, XPlaneSource, parse_rref, rref_request)

DB = RunwayDB.load(BUNDLED_DEMO)


def test_packet_formats():
    req = rref_request(7, "sim/flightmodel/position/latitude", 30)
    assert len(req) == 413 and req[:5] == b"RREF\x00"
    assert struct.unpack_from("<ii", req, 5) == (30, 7)
    assert req[13:].rstrip(b"\x00") == b"sim/flightmodel/position/latitude"
    pkt = b"RREF," + struct.pack("<if", 0, 12.5) + struct.pack("<if", 3, -2.0) + b"\x01\x02"
    assert parse_rref(pkt) == {0: 12.5, 3: -2.0}
    assert parse_rref(b"DATA*....") == {}


class FakeXPlane:
    """Answers RREF subscriptions with a demo approach, in X-Plane's units."""

    def __init__(self, samples, icao="B738"):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind(("127.0.0.1", 0))
        self.port = self.sock.getsockname()[1]
        self.subs: dict[int, str] = {}
        self.client = None
        self.samples = samples
        self.icao = icao
        self.unsubscribed = False
        threading.Thread(target=self._listen, daemon=True).start()

    def _listen(self):
        while True:
            try:
                data, addr = self.sock.recvfrom(1024)
            except OSError:
                return
            if data[:5] == b"RREF\x00":
                freq, idx = struct.unpack_from("<ii", data, 5)
                if freq == 0:
                    self.unsubscribed = True
                self.subs[idx] = data[13:].rstrip(b"\x00").decode()
                self.client = addr

    def _value(self, ref, s):
        icao = {f"sim/aircraft/view/acf_ICAO[{i}]": float(ord(c)) for i, c in enumerate(self.icao)}
        return {
            "sim/time/total_flight_time_sec": s.t, "sim/flightmodel/position/latitude": s.lat,
            "sim/flightmodel/position/longitude": s.lon, "sim/flightmodel/position/elevation": s.alt_ft / M_TO_FT,
            "sim/flightmodel/position/y_agl": s.agl_ft / M_TO_FT, "sim/flightmodel/failures/onground_any": float(s.on_ground),
            "sim/flightmodel/position/vh_ind_fpm": s.vs_fpm, "sim/flightmodel/position/indicated_airspeed": s.ias_kt,
            "sim/flightmodel/position/groundspeed": s.gs_kt / MS_TO_KT, "sim/flightmodel/position/theta": s.pitch_deg,
            "sim/flightmodel/position/phi": s.bank_deg, "sim/flightmodel/position/true_psi": s.heading_deg,
            "sim/flightmodel/position/hpath": s.track_deg, "sim/flightmodel/forces/g_nrml": s.g_force,
            "sim/weather/aircraft/wind_now_direction_degt": s.wind_dir_deg,
            "sim/weather/aircraft/wind_now_speed_msc": s.wind_kt / MS_TO_KT,
            "sim/cockpit2/controls/gear_handle_down": 1.0, "sim/cockpit2/controls/flap_ratio": 1.0,
            "sim/flightmodel/weight/m_total": 60000.0, "sim/flightmodel/weight/m_fuel_total": 5000.0,
            "sim/weather/aircraft/visibility_reported_sm": 6.2, "sim/weather/aircraft/temperature_ambient_deg_c": 15.0,
            "sim/weather/aircraft/barometer_current_pas": 101325.0, **icao,
        }.get(ref, 0.0)

    def stream(self, hz_sleep=0.0):
        while self.client is None or len(self.subs) < len(DATAREFS):
            time.sleep(0.01)
        for s in self.samples:
            pkt = b"RREF," + b"".join(struct.pack("<if", i, self._value(ref, s)) for i, ref in self.subs.items())
            try:
                self.sock.sendto(pkt, self.client)
            except OSError:
                return                                       # test finished and closed the socket
            if hz_sleep:
                time.sleep(hz_sleep)

    def close(self):
        self.sock.close()


def test_xplane_landing_end_to_end():
    samples = list(fly(next(e for e in DB.ends if e.ident == "27L"), Scenario(td_vs_fpm=-200), rng=random.Random(1)))
    fake = FakeXPlane(samples[::2])                      # 15 Hz is plenty
    src = XPlaneSource("127.0.0.1", fake.port, timeout_s=1.0)
    threading.Thread(target=fake.stream, args=(0.0005,), daemon=True).start()
    det = LandingDetector(runways=DB)
    events, got = [], []
    deadline = time.time() + 20
    for s in src:
        got.append(s)
        events += det.feed(s)
        if any(e == "landing" for e, _ in events) or time.time() > deadline:
            break
    src.close()
    stop = time.time() + 2                                    # let the fake read the "stop streaming" requests
    while not fake.unsubscribed and time.time() < stop:       # before it shuts down (a busy machine can be slow)
        time.sleep(0.02)
    fake.close()
    assert src.status == "Connected to X-Plane"
    first = got[0]
    assert first.aircraft == "B738"
    assert first.alt_ft == pytest.approx(samples[0].alt_ft, abs=0.5)
    assert first.gs_kt == pytest.approx(samples[0].gs_kt, abs=0.1)
    assert first.weight_lb == pytest.approx(60000 * KG_TO_LB, rel=1e-4)
    assert first.visibility_m == pytest.approx(9977.9, abs=1) or first.visibility_m == 9999.0
    assert first.qnh_hpa == pytest.approx(1013.25, abs=0.01)
    landing = [r for e, r in events if e == "landing"]
    assert landing, "no landing detected from X-Plane data"
    r = landing[0]
    assert r["runway"]["airport"] == "EGLL" and r["runway"]["ident"] == "27L"
    assert r["touchdown"]["vs_source"] == "vertical-speed"
    assert r["touchdown"]["vs_fpm"] == pytest.approx(-200, abs=40)
    assert fake.unsubscribed                                  # streaming stopped on close


def test_auto_source_uses_whichever_sim_is_flying():
    class Quiet:
        name = "msfs"
        status = "Waiting for simulator"

        def __iter__(self):
            while True:
                time.sleep(1)
                yield from ()

    class Talking:
        name = "xplane"
        status = "Connected to X-Plane"

        def __iter__(self):
            for s in fly(DB.ends[0], Scenario(), rng=random.Random(2)):
                yield s

    auto = AutoSource([Quiet(), Talking()])
    got = list(itertools.islice(iter(auto), 50))
    assert len(got) == 50 and auto.active.name == "xplane" and auto.status == "Connected to X-Plane"


def test_make_source_choices(monkeypatch):
    from flare import cli
    xp = cli.make_source("xplane", "10.0.0.5:49001")
    assert xp.name == "xplane" and xp.addr == ("10.0.0.5", 49001)
    # off Windows SimConnect isn't available: auto falls back to X-Plane, msfs is an error
    import sys
    if sys.platform != "win32":
        assert cli.make_source("auto", "").name == "xplane"
        with pytest.raises(RuntimeError):
            cli.make_source("msfs", "")


def test_engines_running():
    from flare.sources.xplane import XPlaneSource
    e = XPlaneSource._engines
    assert e({"engines": 2, "eng0": 0.0, "eng1": 1.0}) is True
    assert e({"engines": 2, "eng0": 0.0, "eng1": 0.0, "eng2": 1.0}) is False   # only the aircraft's own engines count
    assert e({"engines": 0}) is None and e({"engines": 1}) is None
