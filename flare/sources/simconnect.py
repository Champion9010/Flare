"""Live MSFS 2020/2024 data via SimConnect.dll (ctypes, no third-party wrapper).

Data is requested every *simulation frame* (SIMCONNECT_PERIOD_SIM_FRAME), so
touchdown capture does not depend on a polling interval. The simulator's own
latched touchdown values (PLANE TOUCHDOWN NORMAL VELOCITY / PITCH / BANK) are
read as well and preferred by the analysis.
"""
from __future__ import annotations

import ctypes
import logging
import os
import sys
import time
from ctypes import POINTER, byref, c_char_p, c_double, c_float, c_uint32, c_void_p
from pathlib import Path
from typing import Any, Iterator, Optional

from ..models import Sample
from ..simproc import sim_pids
from .control import Command, Controllable

log = logging.getLogger(__name__)

# (field, simvar, units). Order defines the struct layout (all FLOAT64).
SIMVARS: list[tuple[str, str, str]] = [
    ("sim_time", "SIMULATION TIME", "seconds"),
    ("lat", "PLANE LATITUDE", "degrees"),
    ("lon", "PLANE LONGITUDE", "degrees"),
    ("alt_ft", "PLANE ALTITUDE", "feet"),
    ("agl_ft", "PLANE ALT ABOVE GROUND MINUS CG", "feet"),
    ("on_ground", "SIM ON GROUND", "bool"),
    ("vs_fpm", "VERTICAL SPEED", "feet per minute"),
    ("ias_kt", "AIRSPEED INDICATED", "knots"),
    ("gs_kt", "GROUND VELOCITY", "knots"),
    ("pitch_deg", "PLANE PITCH DEGREES", "degrees"),
    ("bank_deg", "PLANE BANK DEGREES", "degrees"),
    ("heading_deg", "PLANE HEADING DEGREES TRUE", "degrees"),
    ("track_deg", "GPS GROUND TRUE TRACK", "degrees"),
    ("g_force", "G FORCE", "gforce"),
    ("wind_dir_deg", "AMBIENT WIND DIRECTION", "degrees"),
    ("wind_kt", "AMBIENT WIND VELOCITY", "knots"),
    ("gear", "GEAR HANDLE POSITION", "bool"),
    ("flaps_pct", "FLAPS HANDLE PERCENT", "percent"),
    ("beta_deg", "INCIDENCE BETA", "degrees"),
    ("td_normal_fps", "PLANE TOUCHDOWN NORMAL VELOCITY", "feet per second"),
    ("td_pitch_deg", "PLANE TOUCHDOWN PITCH DEGREES", "degrees"),
    ("td_bank_deg", "PLANE TOUCHDOWN BANK DEGREES", "degrees"),
    ("weight_lb", "TOTAL WEIGHT", "pounds"),
    ("fuel_lb", "FUEL TOTAL QUANTITY WEIGHT", "pounds"),
    ("visibility_m", "AMBIENT VISIBILITY", "meters"),
    ("temp_c", "AMBIENT TEMPERATURE", "celsius"),
    ("qnh_hpa", "SEA LEVEL PRESSURE", "millibars"),
    ("precip", "AMBIENT PRECIP STATE", "mask"),
    ("in_cloud", "AMBIENT IN CLOUD", "bool"),
    ("engines", "NUMBER OF ENGINES", "number"),
    ("eng1", "GENERAL ENG COMBUSTION:1", "bool"),
    ("eng2", "GENERAL ENG COMBUSTION:2", "bool"),
    ("eng3", "GENERAL ENG COMBUSTION:3", "bool"),
    ("eng4", "GENERAL ENG COMBUSTION:4", "bool"),
    ("nav_has_loc", "NAV HAS LOCALIZER:1", "bool"),
    ("nav_has_gs", "NAV HAS GLIDE SLOPE:1", "bool"),
    ("nav_gs_deg", "NAV RAW GLIDE SLOPE:1", "degrees"),
    ("nav_cdi", "NAV CDI:1", "number"),
]
TITLE_LEN = 256

# SimConnect constants
DATATYPE_FLOAT64 = 4
DATATYPE_STRING256 = 10
PERIOD_ONCE = 1
PERIOD_SIM_FRAME = 3
OBJECT_ID_USER = 0
UNUSED = 0xFFFFFFFF
RECV_ID_EXCEPTION = 1
RECV_ID_OPEN = 2
RECV_ID_QUIT = 3
RECV_ID_SIMOBJECT_DATA = 8
RECV_ID_FACILITY_DATA = 28
RECV_ID_FACILITY_DATA_END = 29
DEF_FACILITY = 50
REQ_FACILITY_BASE = 1000
# an airport's approaches and the altitudes of their missed-approach legs (in this order in each message)
FACILITY_FIELDS = ["OPEN AIRPORT", "LATITUDE",
                   "OPEN APPROACH", "TYPE", "SUFFIX", "RUNWAY_NUMBER", "RUNWAY_DESIGNATOR",
                   "OPEN MISSED_APPROACH_LEG", "ALTITUDE1", "ALTITUDE2", "CLOSE MISSED_APPROACH_LEG",
                   "CLOSE APPROACH", "CLOSE AIRPORT"]
# an airport's STARs (with their runway and en-route transitions) and approaches (with their transitions and final
# legs), every leg with its fix's position: the 8-byte fields come first so the layout is the same packed or aligned
DEF_PROCS = 51
LEG_FIELDS = ["FIX_LATITUDE", "FIX_LONGITUDE", "FIX_ICAO", "TYPE", "IS_MAP"]


def _legs(kind: str) -> list[str]:
    return [f"OPEN {kind}", *LEG_FIELDS, f"CLOSE {kind}"]


PROC_FIELDS = ["OPEN AIRPORT", "LATITUDE",
               "OPEN ARRIVAL", "NAME", *_legs("APPROACH_LEG"),
               "OPEN RUNWAY_TRANSITION", "RUNWAY_NUMBER", "RUNWAY_DESIGNATOR", *_legs("APPROACH_LEG"), "CLOSE RUNWAY_TRANSITION",
               "OPEN ENROUTE_TRANSITION", "NAME", *_legs("APPROACH_LEG"), "CLOSE ENROUTE_TRANSITION",
               "CLOSE ARRIVAL",
               "OPEN APPROACH", "TYPE", "SUFFIX", "RUNWAY_NUMBER", "RUNWAY_DESIGNATOR",
               "OPEN APPROACH_TRANSITION", "NAME", *_legs("APPROACH_LEG"), "CLOSE APPROACH_TRANSITION",
               *_legs("FINAL_APPROACH_LEG"),
               "CLOSE APPROACH", "CLOSE AIRPORT"]
# SIMCONNECT_FACILITY_DATA_TYPE: what each facility data message holds
FAC_AIRPORT, FAC_APPROACH, FAC_APPROACH_TRANSITION, FAC_APPROACH_LEG, FAC_FINAL_LEG = 0, 5, 6, 7, 8
FAC_ARRIVAL, FAC_RUNWAY_TRANSITION, FAC_ENROUTE_TRANSITION = 11, 12, 13
DEF_TELEMETRY, DEF_TITLE = 1, 2
REQ_TELEMETRY, REQ_TITLE = 1, 2
# SIMCONNECT_RECV (3 DWORD) + SIMOBJECT_DATA header (7 DWORD) -> payload offset
DATA_OFFSET = 40


class Telemetry(ctypes.Structure):
    _pack_ = 1
    _fields_ = [(name, c_double) for name, _, _ in SIMVARS]


def engines_running(d) -> Optional[bool]:
    """Any engine burning fuel; None for aircraft without engines (gliders)."""
    n = int(round(d.engines or 0))
    if n <= 0:
        return None
    return any(getattr(d, f"eng{i}") > 0.5 for i in range(1, min(n, 4) + 1))


def _name(addr: int, n: int = 8) -> str:
    return ctypes.string_at(addr, n).split(b"\0")[0].decode("ascii", "replace").strip()


def _proc_payload(kind: int, data: int) -> dict:
    """The fields of one procedures message (see PROC_FIELDS)."""
    if kind in (FAC_ARRIVAL, FAC_ENROUTE_TRANSITION, FAC_APPROACH_TRANSITION):
        return {"name": _name(data)}
    if kind == FAC_RUNWAY_TRANSITION:
        num, des = (ctypes.c_int32 * 2).from_address(data)
        return {"number": num, "designator": des}
    if kind == FAC_APPROACH:
        t, suffix, num, des = (ctypes.c_int32 * 4).from_address(data)
        return {"type": t, "suffix": suffix, "runway": num, "designator": des}
    if kind in (FAC_APPROACH_LEG, FAC_FINAL_LEG):
        lat, lon = (c_double * 2).from_address(data)
        t, is_map = (ctypes.c_int32 * 2).from_address(data + 24)
        return {"lat": lat, "lon": lon, "ident": _name(data + 16), "type": t, "map": bool(is_map)}
    return {}


def procedure_tree(nodes: dict) -> dict:
    """The procedures messages of one airport, put back together: {arrivals: [...], approaches: [...]}."""
    kids: dict = {}
    for uid, n in nodes.items():
        kids.setdefault(n["parent"], []).append((n["index"], uid, n))

    def children(uid, *kinds) -> list:
        return [n for _, _, n in sorted(kids.get(uid, []), key=lambda x: (x[0], x[1])) if n["kind"] in kinds]

    def ids(uid, *kinds) -> list:
        return [(u, n) for _, u, n in sorted(kids.get(uid, []), key=lambda x: (x[0], x[1])) if n["kind"] in kinds]

    def legs(uid, kind=FAC_APPROACH_LEG) -> list:
        return [{k: n[k] for k in ("ident", "lat", "lon", "type", "map")} for n in children(uid, kind)]

    arrivals, approaches = [], []
    for apt, _ in [(u, n) for u, n in nodes.items() if n["kind"] == FAC_AIRPORT]:
        for aid, a in ids(apt, FAC_ARRIVAL):
            arrivals.append({"name": a.get("name", ""), "legs": legs(aid),
                             "runways": [{"number": t["number"], "designator": t["designator"], "legs": legs(tid)}
                                         for tid, t in ids(aid, FAC_RUNWAY_TRANSITION)],
                             "trans": [{"name": t.get("name", ""), "legs": legs(tid)} for tid, t in ids(aid, FAC_ENROUTE_TRANSITION)]})
        for pid, p in ids(apt, FAC_APPROACH):
            approaches.append({**{k: p[k] for k in ("type", "suffix", "runway", "designator")},
                               "final": legs(pid, FAC_FINAL_LEG),
                               "transitions": [{"name": t.get("name", ""), "legs": legs(tid)}
                                               for tid, t in ids(pid, FAC_APPROACH_TRANSITION)]})
    return {"arrivals": arrivals, "approaches": approaches}


def find_dll() -> Optional[Path]:
    cands = []
    if os.environ.get("FLARE_SIMCONNECT_DLL"):
        cands.append(Path(os.environ["FLARE_SIMCONNECT_DLL"]))
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    cands += [base / "SimConnect.dll", Path.cwd() / "SimConnect.dll"]
    for sdk in (os.environ.get("MSFS_SDK"), os.environ.get("MSFS2024_SDK"),
                r"C:\MSFS SDK", r"C:\MSFS 2024 SDK"):
        if sdk:
            cands.append(Path(sdk) / "SimConnect SDK" / "lib" / "SimConnect.dll")
    try:  # the `SimConnect` PyPI package bundles the DLL
        import SimConnect as _sc  # type: ignore
        cands.append(Path(_sc.__file__).parent / "SimConnect.dll")
    except Exception:
        pass
    return next((p for p in cands if p.is_file()), None)


EVT_PAUSE_ON = 1
EVT_ZULU = {"ZULU_YEAR_SET": 2, "ZULU_DAY_SET": 3, "ZULU_HOURS_SET": 4, "ZULU_MINUTES_SET": 5}
GROUP_PRIORITY_HIGHEST = 1
EVENT_FLAG_GROUPID_IS_PRIORITY = 0x10


class SimConnectSource(Controllable):
    name = "simconnect"

    def __init__(self, dll_path: Optional[Path] = None, retry_s: float = 5.0):
        if sys.platform != "win32":
            raise RuntimeError("SimConnect is only available on Windows (use --demo elsewhere)")
        found = dll_path or find_dll()
        if not found:
            raise RuntimeError("SimConnect.dll not found. Install the MSFS SDK, `pip install SimConnect`, "
                               "or set FLARE_SIMCONNECT_DLL to its path.")
        self.dll_path: Path = Path(found)
        self.dll: Any = getattr(ctypes, "WinDLL")(str(self.dll_path))   # Windows only (checked above)
        self._proto()
        self.retry_s: float = retry_s
        self.h: Any = c_void_p()
        self.status: str = "Waiting for simulator"
        self.title: str = ""
        self._sim: set[int] = set()               # the MSFS process(es) running when Flare connected
        self._quitting: bool = False              # MSFS said it's closing
        self._fac_defined: bool = False
        self._procs_defined: bool = False
        self._fac: dict = {}                      # request id -> {"cmd", "approaches": {unique id: row}, "legs": [...]}
        self._fac_req: int = REQ_FACILITY_BASE

    def _proto(self) -> None:
        d = self.dll
        d.SimConnect_Open.argtypes = [POINTER(c_void_p), c_char_p, c_void_p, c_uint32, c_void_p, c_uint32]
        d.SimConnect_Close.argtypes = [c_void_p]
        d.SimConnect_AddToDataDefinition.argtypes = [c_void_p, c_uint32, c_char_p, c_char_p,
                                                     c_uint32, c_float, c_uint32]
        d.SimConnect_RequestDataOnSimObject.argtypes = [c_void_p, c_uint32, c_uint32, c_uint32, c_uint32,
                                                        c_uint32, c_uint32, c_uint32, c_uint32]
        d.SimConnect_GetNextDispatch.argtypes = [c_void_p, POINTER(c_void_p), POINTER(c_uint32)]
        d.SimConnect_FlightSave.argtypes = [c_void_p, c_char_p, c_char_p, c_char_p, c_uint32]
        d.SimConnect_FlightLoad.argtypes = [c_void_p, c_char_p]
        d.SimConnect_MapClientEventToSimEvent.argtypes = [c_void_p, c_uint32, c_char_p]
        d.SimConnect_TransmitClientEvent.argtypes = [c_void_p, c_uint32, c_uint32, c_uint32, c_uint32, c_uint32]
        try:                                   # facility data: MSFS 2020 (since 2021) and MSFS 2024
            d.SimConnect_AddToFacilityDefinition.argtypes = [c_void_p, c_uint32, c_char_p]
            d.SimConnect_RequestFacilityData.argtypes = [c_void_p, c_uint32, c_uint32, c_char_p, c_char_p]
            d.SimConnect_AddToFacilityDefinition.restype = d.SimConnect_RequestFacilityData.restype = ctypes.c_long
        except AttributeError:
            pass
        for f in ("SimConnect_Open", "SimConnect_Close", "SimConnect_AddToDataDefinition",
                  "SimConnect_RequestDataOnSimObject", "SimConnect_GetNextDispatch", "SimConnect_FlightSave",
                  "SimConnect_FlightLoad", "SimConnect_MapClientEventToSimEvent", "SimConnect_TransmitClientEvent"):
            getattr(d, f).restype = ctypes.c_long  # HRESULT

    def _connect(self) -> bool:
        hr = self.dll.SimConnect_Open(byref(self.h), b"Flare Landing Analyzer", None, 0, None, 0)
        if hr != 0:
            return False
        self._fac_defined = self._procs_defined = False
        for name, var, unit in SIMVARS:
            self.dll.SimConnect_AddToDataDefinition(self.h, DEF_TELEMETRY, var.encode(), unit.encode(),
                                                    DATATYPE_FLOAT64, 0.0, UNUSED)
        self.dll.SimConnect_AddToDataDefinition(self.h, DEF_TITLE, b"TITLE", None, DATATYPE_STRING256, 0.0, UNUSED)
        self.dll.SimConnect_RequestDataOnSimObject(self.h, REQ_TELEMETRY, DEF_TELEMETRY, OBJECT_ID_USER,
                                                   PERIOD_SIM_FRAME, 0, 0, 0, 0)
        self.dll.SimConnect_RequestDataOnSimObject(self.h, REQ_TITLE, DEF_TITLE, OBJECT_ID_USER,
                                                   4, 0, 0, 0, 0)  # PERIOD_SECOND
        self.dll.SimConnect_MapClientEventToSimEvent(self.h, EVT_PAUSE_ON, b"PAUSE_ON")
        for name, eid in EVT_ZULU.items():
            self.dll.SimConnect_MapClientEventToSimEvent(self.h, eid, name.encode())
        return True

    def do_command(self, c: Command) -> None:
        enc = lambda s: str(s).encode("mbcs" if sys.platform == "win32" else "utf-8", "replace")
        if c.kind == "save":
            hr = self.dll.SimConnect_FlightSave(self.h, enc(c.args["path"]), enc(c.args.get("title", "Flare autosave")),
                                                enc(c.args.get("description", "")), 0)
            c.finish(ok=hr == 0, error=None if hr == 0 else f"MSFS refused the save (0x{hr & 0xFFFFFFFF:08X})")
        elif c.kind == "load":
            hr = self.dll.SimConnect_FlightLoad(self.h, enc(c.args["path"]))
            c.finish(ok=hr == 0, error=None if hr == 0 else f"MSFS refused to load the flight (0x{hr & 0xFFFFFFFF:08X})")
        elif c.kind == "sync_time":
            import datetime
            now = datetime.datetime.now(datetime.timezone.utc)
            vals = {"ZULU_YEAR_SET": now.year, "ZULU_DAY_SET": now.timetuple().tm_yday,
                    "ZULU_HOURS_SET": now.hour, "ZULU_MINUTES_SET": now.minute}
            bad = [n for n, v in vals.items() if self.dll.SimConnect_TransmitClientEvent(
                self.h, OBJECT_ID_USER, EVT_ZULU[n], v, GROUP_PRIORITY_HIGHEST, EVENT_FLAG_GROUPID_IS_PRIORITY) != 0]
            c.finish(ok=not bad, time=now.strftime("%H:%MZ"), error="MSFS didn't accept the time" if bad else None)
        elif c.kind == "pause":
            hr = self.dll.SimConnect_TransmitClientEvent(self.h, OBJECT_ID_USER, EVT_PAUSE_ON, 0,
                                                         GROUP_PRIORITY_HIGHEST, EVENT_FLAG_GROUPID_IS_PRIORITY)
            c.finish(ok=hr == 0, error=None if hr == 0 else "MSFS didn't pause")
        elif c.kind in ("missed_approach", "procedures"):
            self._request_facility(c)
        else:
            c.finish(error="not supported")

    def _request_facility(self, c: Command) -> None:
        d = self.dll
        if not hasattr(d, "SimConnect_RequestFacilityData"):
            c.finish(error="This SimConnect doesn't offer airport data")
            return
        procs = c.kind == "procedures"
        defn, fields = (DEF_PROCS, PROC_FIELDS) if procs else (DEF_FACILITY, FACILITY_FIELDS)
        if not (self._procs_defined if procs else self._fac_defined):
            for fld in fields:
                if d.SimConnect_AddToFacilityDefinition(self.h, defn, fld.encode()) != 0:
                    c.finish(error=f"MSFS refused the facility field {fld}")
                    return
            if procs:
                self._procs_defined = True
            else:
                self._fac_defined = True
        self._fac_req += 1
        req = self._fac_req
        if d.SimConnect_RequestFacilityData(self.h, defn, req, str(c.args["icao"]).encode(), b"") != 0:
            c.finish(error="MSFS refused the airport request")
            return
        c.deferred = True
        self._fac[req] = {"cmd": c, "airport": None, "approaches": {}, "legs": [], "at": time.monotonic()}
        if procs:
            self._fac[req]["nodes"] = {}
        for k in [k for k, v in self._fac.items() if time.monotonic() - v["at"] > 30]:   # never answered
            self._fac.pop(k)["cmd"].finish(error="MSFS didn't answer")

    def _facility(self, rid: int, addr: int) -> None:
        """A facility data message: the airport, one of its approaches or a missed-approach leg."""
        if rid == RECV_ID_FACILITY_DATA_END:
            st = self._fac.pop(c_uint32.from_address(addr + 12).value, None)
            if st is not None and "nodes" in st:
                st["cmd"].finish(ok=True, **procedure_tree(st["nodes"]))
            elif st is not None:
                rows = list(st["approaches"].values())
                for parent, alts in st["legs"]:
                    if parent in st["approaches"]:
                        st["approaches"][parent]["alts_m"] += alts
                st["cmd"].finish(ok=True, approaches=rows)
            return
        user, unique, parent, kind, _is_list, index = (c_uint32 * 6).from_address(addr + 12)
        st = self._fac.get(user)
        if st is None:
            return
        data = addr + 40
        if "nodes" in st:
            st["nodes"][unique] = {"kind": kind, "parent": parent, "index": index, **_proc_payload(kind, data)}
            return
        if st["airport"] is None:                     # the first message is the airport itself
            st["airport"] = unique
        elif parent == st["airport"]:                 # an approach: TYPE, SUFFIX, RUNWAY_NUMBER, RUNWAY_DESIGNATOR
            t, suffix, num, des = (ctypes.c_int32 * 4).from_address(data)
            st["approaches"][unique] = {"type": t, "suffix": suffix, "runway": num, "designator": des, "alts_m": []}
        else:                                         # a missed-approach leg: ALTITUDE1, ALTITUDE2 (metres)
            st["legs"].append((parent, list((c_float * 2).from_address(data))))

    def _close(self) -> None:
        for st in self._fac.values():
            st["cmd"].finish(error="MSFS disconnected")
        self._fac.clear()
        if self.h:
            self.dll.SimConnect_Close(self.h)
        self.h = c_void_p()

    def __iter__(self) -> Iterator[Sample]:
        while True:
            if not self._ready_to_connect() or not self._connect():
                self.status = "Waiting for simulator"
                time.sleep(self.retry_s)
                continue
            self.status = "Connected to MSFS"
            self._sim = sim_pids()
            log.info("Connected to SimConnect (%s)", self.dll_path)
            try:
                yield from self._pump()
            finally:
                self._close()
            self.status = "Simulator disconnected"
            time.sleep(self.retry_s)

    def _ready_to_connect(self) -> bool:
        """False while the MSFS that said it's quitting is still closing: connecting to it again can keep it from
        ever finishing. A newly started MSFS is fine to connect to."""
        if self._quitting:
            now = sim_pids()
            if now and now <= self._sim:
                return False
            self._quitting = False
        return True

    def _pump(self) -> Iterator[Sample]:
        p, n = c_void_p(), c_uint32()
        heard = checked = time.monotonic()
        while True:
            self.run_commands()
            hr = self.dll.SimConnect_GetNextDispatch(self.h, byref(p), byref(n))
            if hr != 0 or not p.value:
                time.sleep(0.002)
                now = time.monotonic()
                if now - heard > 30:  # no data for 30 s: assume the sim went away
                    return
                if self._sim and now - max(heard, checked) > 3:   # MSFS 2024 doesn't always say it's quitting
                    checked = now
                    if not self._sim & sim_pids():
                        return
                continue
            heard = time.monotonic()
            size, _ver, rid = (c_uint32 * 3).from_address(p.value)
            if rid == RECV_ID_QUIT:
                self._quitting = True
                return
            if rid == RECV_ID_EXCEPTION:          # e.g. a facility field this MSFS doesn't know: logged to find out which
                exc, send_id, index = (c_uint32 * 3).from_address(p.value + 12)
                log.warning("SimConnect exception %d (send id %d, index %d)", exc, send_id, index)
                continue
            if rid in (RECV_ID_FACILITY_DATA, RECV_ID_FACILITY_DATA_END):
                try:
                    self._facility(rid, p.value)
                except Exception:
                    log.exception("Couldn't read MSFS airport data")
                continue
            if rid != RECV_ID_SIMOBJECT_DATA:
                continue
            req = c_uint32.from_address(p.value + 12).value
            if req == REQ_TITLE:
                self.title = ctypes.string_at(p.value + DATA_OFFSET, TITLE_LEN).split(b"\0")[0] \
                    .decode("utf-8", "replace")
                continue
            if req != REQ_TELEMETRY or size < DATA_OFFSET + ctypes.sizeof(Telemetry):
                continue
            d = Telemetry.from_address(p.value + DATA_OFFSET)
            yield Sample(
                t=d.sim_time, lat=d.lat, lon=d.lon, alt_ft=d.alt_ft, agl_ft=d.agl_ft,
                on_ground=d.on_ground > 0.5, vs_fpm=d.vs_fpm, ias_kt=d.ias_kt, gs_kt=d.gs_kt,
                # MSFS reports pitch as negative-nose-up and bank as positive-left; normalise.
                pitch_deg=-d.pitch_deg, bank_deg=-d.bank_deg,
                heading_deg=d.heading_deg, track_deg=d.track_deg, g_force=d.g_force,
                wind_dir_deg=d.wind_dir_deg, wind_kt=d.wind_kt, gear_down=d.gear > 0.5,
                flaps_pct=d.flaps_pct, beta_deg=d.beta_deg,
                td_normal_fps=d.td_normal_fps, td_pitch_deg=-d.td_pitch_deg, td_bank_deg=-d.td_bank_deg,
                weight_lb=d.weight_lb or None, fuel_lb=d.fuel_lb if d.fuel_lb > 0 else None,
                visibility_m=d.visibility_m, temp_c=d.temp_c, qnh_hpa=d.qnh_hpa or None,
                precip=int(d.precip), in_cloud=d.in_cloud > 0.5,
                engines_running=engines_running(d),
                ils_gs_deg=d.nav_gs_deg if d.nav_has_loc > 0.5 and d.nav_has_gs > 0.5 and d.nav_gs_deg > 0 else None,
                ils_loc_dev=max(-1.0, min(1.0, d.nav_cdi / 127.0)) if d.nav_has_loc > 0.5 else None,
                aircraft=self.title,
            )
