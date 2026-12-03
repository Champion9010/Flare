"""Telemetry sample shared by every data source."""
from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Optional


@dataclass
class Sample:
    t: float                 # simulation time, seconds (monotonic while unpaused)
    lat: float
    lon: float
    alt_ft: float            # MSL
    agl_ft: float            # height of the gear/CG above ground
    on_ground: bool
    vs_fpm: float            # vertical speed, negative = descending
    ias_kt: float
    gs_kt: float
    pitch_deg: float         # nose up positive
    bank_deg: float          # right wing down positive
    heading_deg: float       # true
    track_deg: float         # true ground track
    g_force: float
    wind_dir_deg: float      # direction the wind blows FROM, true
    wind_kt: float
    gear_down: bool = True
    flaps_pct: float = 0.0
    beta_deg: float = 0.0    # sideslip angle
    # Simulator-latched touchdown values (MSFS "PLANE TOUCHDOWN ..."), if available.
    td_normal_fps: Optional[float] = None
    td_pitch_deg: Optional[float] = None
    td_bank_deg: Optional[float] = None
    aircraft: str = ""
    weight_lb: Optional[float] = None    # total aircraft weight
    fuel_lb: Optional[float] = None      # total fuel on board
    visibility_m: Optional[float] = None
    temp_c: Optional[float] = None
    qnh_hpa: Optional[float] = None
    precip: Optional[int] = None         # MSFS precip state mask: 2 none, 4 rain, 8 snow
    in_cloud: Optional[bool] = None
    engines_running: Optional[bool] = None   # any engine running; None when the sim doesn't say
    # NAV1 ILS, when it has a localizer and glideslope tuned (MSFS): the glideslope's published angle and the
    # localizer needle (-1 full left .. +1 full right). None when nothing is tuned or the sim doesn't say.
    ils_gs_deg: Optional[float] = None
    ils_loc_dev: Optional[float] = None

    def to_dict(self) -> dict:
        return asdict(self)
