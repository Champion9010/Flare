"""Live X-Plane 12 (and 11) data over X-Plane's UDP "RREF" protocol.

Flare asks X-Plane to stream ~30 datarefs at 30 Hz to a local UDP port:
  request:  b"RREF\\0" + int32 frequency + int32 index + 400-byte dataref name
  response: b"RREF" + 1 byte + repeated (int32 index, float32 value)
No plugin is needed: X-Plane listens on UDP port 49000 by default.
"""
from __future__ import annotations

import logging
import socket
import struct
import time
from typing import Iterator, Optional

from ..models import Sample
from .control import Command, Controllable

log = logging.getLogger(__name__)

M_TO_FT = 3.28084
MS_TO_KT = 1.943844
KG_TO_LB = 2.20462

# (field, dataref, scale). Order = index used in the subscription.
DATAREFS: list[tuple[str, str, float]] = [
    ("t", "sim/time/total_flight_time_sec", 1.0),
    ("lat", "sim/flightmodel/position/latitude", 1.0),
    ("lon", "sim/flightmodel/position/longitude", 1.0),
    ("alt_ft", "sim/flightmodel/position/elevation", M_TO_FT),
    ("agl_ft", "sim/flightmodel/position/y_agl", M_TO_FT),
    ("on_ground", "sim/flightmodel/failures/onground_any", 1.0),
    ("vs_fpm", "sim/flightmodel/position/vh_ind_fpm", 1.0),
    ("ias_kt", "sim/flightmodel/position/indicated_airspeed", 1.0),
    ("gs_kt", "sim/flightmodel/position/groundspeed", MS_TO_KT),
    ("pitch_deg", "sim/flightmodel/position/theta", 1.0),
    ("bank_deg", "sim/flightmodel/position/phi", 1.0),
    ("heading_deg", "sim/flightmodel/position/true_psi", 1.0),
    ("track_deg", "sim/flightmodel/position/hpath", 1.0),
    ("g_force", "sim/flightmodel/forces/g_nrml", 1.0),
    ("wind_dir_deg", "sim/weather/aircraft/wind_now_direction_degt", 1.0),     # X-Plane 12
    ("wind_ms", "sim/weather/aircraft/wind_now_speed_msc", 1.0),
    ("wind_dir_11", "sim/weather/wind_direction_degt", 1.0),                    # X-Plane 11 fallback
    ("wind_kt_11", "sim/weather/wind_speed_kt", 1.0),
    ("gear", "sim/cockpit2/controls/gear_handle_down", 1.0),
    ("flaps", "sim/cockpit2/controls/flap_ratio", 100.0),
    ("beta_deg", "sim/flightmodel/position/beta", 1.0),
    ("weight_lb", "sim/flightmodel/weight/m_total", KG_TO_LB),
    ("fuel_lb", "sim/flightmodel/weight/m_fuel_total", KG_TO_LB),
    ("visibility_m", "sim/weather/aircraft/visibility_reported_sm", 1609.34),
    ("temp_c", "sim/weather/aircraft/temperature_ambient_deg_c", 1.0),
    ("qnh_pa", "sim/weather/aircraft/barometer_current_pas", 0.01),
    ("engines", "sim/aircraft/engine/acf_num_engines", 1.0),
] + [(f"icao{i}", f"sim/aircraft/view/acf_ICAO[{i}]", 1.0) for i in range(6)] \
  + [(f"eng{i}", f"sim/flightmodel/engine/ENGN_running[{i}]", 1.0) for i in range(4)]

INDEX = {i: d for i, d in enumerate(DATAREFS)}


def rref_request(index: int, dataref: str, freq: int) -> bytes:
    return b"RREF\x00" + struct.pack("<ii", freq, index) + dataref.encode("ascii").ljust(400, b"\x00")


def parse_rref(packet: bytes) -> dict[int, float]:
    if len(packet) < 5 or not packet.startswith(b"RREF"):
        return {}
    body = packet[5:]
    out = {}
    for off in range(0, len(body) - len(body) % 8, 8):
        idx, val = struct.unpack_from("<if", body, off)
        out[idx] = val
    return out


class XPlaneSource(Controllable):
    name = "xplane"

    def __init__(self, host: str = "127.0.0.1", port: int = 49000, hz: int = 30, timeout_s: float = 3.0):
        self.addr = (host, port)
        self.hz = hz
        self.timeout_s = timeout_s
        self.status = "Waiting for X-Plane"
        self.values: dict[str, float] = {}
        self.sock: Optional[socket.socket] = None

    def _subscribe(self, freq: int) -> None:
        if self.sock is None:
            return
        for i, (_, ref, _) in INDEX.items():
            try:
                self.sock.sendto(rref_request(i, ref, freq), self.addr)
            except OSError:
                pass

    def do_command(self, c: Command) -> None:
        if c.kind == "pause":
            if self.sock is None:
                c.finish(error="X-Plane isn't connected")
                return
            self.sock.sendto(b"CMND\x00sim/operation/pause_on", self.addr)
            c.finish(ok=True)
        else:
            c.finish(error="This works with MSFS only (in X-Plane, turn on “Always track real date and time”)")

    def close(self) -> None:
        if self.sock:
            try:
                self._subscribe(0)        # tell X-Plane to stop streaming
            finally:
                self.sock.close()
                self.sock = None

    def _sample(self) -> Optional[Sample]:
        v = self.values
        if "t" not in v or "lat" not in v:
            return None
        icao = "".join(chr(int(v.get(f"icao{i}", 0))) for i in range(6) if 32 < int(v.get(f"icao{i}", 0)) < 127)
        wind_ms = v.get("wind_ms")
        if wind_ms is not None and (wind_ms or v.get("wind_dir_deg")):
            wdir, wkt = v.get("wind_dir_deg", 0.0), wind_ms * MS_TO_KT
        else:
            wdir, wkt = v.get("wind_dir_11", 0.0), v.get("wind_kt_11", 0.0)
        vis = v.get("visibility_m")
        return Sample(
            t=v["t"], lat=v["lat"], lon=v["lon"], alt_ft=v.get("alt_ft", 0.0), agl_ft=v.get("agl_ft", 0.0),
            on_ground=v.get("on_ground", 0.0) > 0.5, vs_fpm=v.get("vs_fpm", 0.0), ias_kt=v.get("ias_kt", 0.0),
            gs_kt=v.get("gs_kt", 0.0), pitch_deg=v.get("pitch_deg", 0.0), bank_deg=v.get("bank_deg", 0.0),
            heading_deg=v.get("heading_deg", 0.0) % 360, track_deg=v.get("track_deg", 0.0) % 360,
            g_force=v.get("g_force", 1.0), wind_dir_deg=wdir % 360, wind_kt=wkt,
            gear_down=v.get("gear", 1.0) > 0.5, flaps_pct=v.get("flaps", 0.0), beta_deg=v.get("beta_deg", 0.0),
            aircraft=icao, weight_lb=v.get("weight_lb") or None, fuel_lb=v.get("fuel_lb") or None,
            visibility_m=min(vis, 9999.0) if vis else None, temp_c=v.get("temp_c"),
            qnh_hpa=v.get("qnh_pa") or None, engines_running=self._engines(v),
        )

    @staticmethod
    def _engines(v: dict) -> Optional[bool]:
        n = int(round(v.get("engines", 0) or 0))
        if n <= 0 or "eng0" not in v:
            return None
        return any(v.get(f"eng{i}", 0.0) > 0.5 for i in range(min(n, 4)))

    def __iter__(self) -> Iterator[Sample]:
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        # X-Plane on this PC: listen on loopback only (no Windows Firewall prompt)
        local = self.addr[0] in ("127.0.0.1", "localhost", "::1")
        self.sock.bind(("127.0.0.1" if local else "0.0.0.0", 0))
        self.sock.settimeout(0.5)
        last_data = 0.0
        last_sub = -1e9
        last_t = None
        try:
            while True:
                now = time.monotonic()
                if now - last_data > self.timeout_s and now - last_sub > self.timeout_s:
                    if last_data:
                        log.info("X-Plane stopped sending; re-subscribing")
                    self.status = "Waiting for X-Plane"
                    self._subscribe(self.hz)
                    last_sub = now
                self.run_commands()
                try:
                    packet, _ = self.sock.recvfrom(4096)
                except socket.timeout:
                    continue
                except OSError:
                    time.sleep(0.5)
                    continue
                data = parse_rref(packet)
                if not data:
                    continue
                if not last_data:
                    log.info("Receiving data from X-Plane at %s:%d", *self.addr)
                last_data = time.monotonic()
                self.status = "Connected to X-Plane"
                for idx, val in data.items():
                    if idx in INDEX:
                        field, _, scale = INDEX[idx]
                        self.values[field] = val * scale
                s = self._sample()
                if s is not None and s.t != last_t:
                    last_t = s.t
                    yield s
        finally:
            self.close()
