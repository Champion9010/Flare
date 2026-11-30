"""Synthetic approaches and landings, so the app can be tried (and tested) without MSFS."""
from __future__ import annotations

import math
from pathlib import Path
import random
import time
from dataclasses import dataclass, replace
from typing import Iterator, Optional

from ..geo import destination, wind_components
from ..models import Sample
from ..runways import RunwayDB, RunwayEnd, BUNDLED_DEMO

G_FTS2 = 32.174
KT = 1.68781


@dataclass
class Scenario:
    vapp_kt: float = 140.0
    wind_dir: float = 0.0
    wind_kt: float = 0.0
    flare_height_ft: float = 30.0
    td_vs_fpm: float = -180.0     # target sink at contact
    flare_rate: float = 1.2       # how fast the sink decays toward the target in the flare
    lateral_ft: float = 0.0       # final offset from centerline
    bounce: bool = False
    decrab: float = 0.8           # fraction of crab removed before touchdown
    start_nm: float = 5.0

    @classmethod
    def random(cls, rng: random.Random, runway_hdg: float) -> "Scenario":
        return cls(
            vapp_kt=rng.uniform(125, 150),
            wind_dir=(runway_hdg + rng.uniform(-70, 70)) % 360,
            wind_kt=rng.uniform(0, 18),
            flare_height_ft=rng.uniform(15, 40),
            td_vs_fpm=-rng.choice([rng.uniform(40, 160), rng.uniform(120, 300), rng.uniform(250, 550)]),
            flare_rate=rng.uniform(1.0, 2.6),
            lateral_ft=rng.gauss(0, 8),
            bounce=rng.random() < 0.15,
            decrab=rng.uniform(0.4, 1.0),
        )


def fly(end: RunwayEnd, sc: Scenario, hz: float = 30.0, t0: float = 0.0,
        rng: Optional[random.Random] = None, aircraft: str = "Demo Jet") -> Iterator[Sample]:
    """Yield samples for one approach + landing + rollout to a stop on `end`."""
    rng = rng or random.Random()
    dt = 1.0 / hz
    elev = end.elevation_ft or 0.0
    tlat, tlon = end.threshold
    hdg_rwy = end.heading
    head, cross = wind_components(sc.wind_dir, sc.wind_kt, hdg_rwy)
    crab = math.degrees(math.atan2(cross, sc.vapp_kt)) if sc.vapp_kt else 0.0

    x = -sc.start_nm * 6076.12             # along track from threshold
    y = rng.gauss(0, 60)                    # lateral
    h = (1000 - x) * math.tan(math.radians(3.0))
    gs = (sc.vapp_kt - head) * KT
    vs = -gs * math.tan(math.radians(3.0))
    t = t0
    phase = "approach"
    contact_vs = None
    bounced = False
    contact_frames = 0
    rebound_vs = 0.0
    g = 1.0
    pitch = 2.5
    td_latched = rng.uniform(0.5, 3.0)       # stale value from a "previous" landing
    on_ground_t = t0                 # set at touchdown, before the roll uses it
    turb = 0.0

    while True:
        # ----------------------------------------------------------- dynamics
        if phase == "approach":
            target_h = (1000 - x) * math.tan(math.radians(3.0))
            base = -gs * math.tan(math.radians(3.0))
            turb += (rng.gauss(0, 1) - turb) * 0.05
            vs = base + (target_h - h) * 0.25 + turb * 2.0
            y += ((sc.lateral_ft - y) * 0.08 + rng.gauss(0, 0.6)) * dt
            if h <= sc.flare_height_ft:
                phase = "flare"
        elif phase == "flare":
            vs += (sc.td_vs_fpm / 60 - vs) * sc.flare_rate * dt
            pitch += (5.5 - pitch) * 1.5 * dt
            gs -= 1.0 * KT * dt
            y += (sc.lateral_ft - y) * 0.5 * dt
        elif phase == "contact":            # wheels on the ground for a few frames before the bounce
            contact_frames -= 1
            if contact_frames <= 0:
                phase = "bounce"
                vs = rebound_vs
        elif phase == "bounce":
            vs -= G_FTS2 * 0.35 * dt
        elif phase == "roll":
            vs = 0.0
            decel = 0.0 if t - on_ground_t < 1.5 else 4.5
            gs = max(0.0, gs - decel * KT * dt)
            pitch += (0.0 - pitch) * 1.2 * dt

        x += gs * dt
        if phase not in ("roll", "contact"):
            h += vs * dt
        on_ground = phase in ("roll", "contact")

        if phase in ("flare", "bounce", "approach") and h <= 0:
            h = 0.0
            contact_vs = vs * 60
            if phase != "bounce":
                td_latched = abs(vs)
            g = 1.0 + min(1.4, abs(contact_vs) / 600 * 0.55)
            if sc.bounce and not bounced and abs(contact_vs) > 120:
                bounced = True
                phase = "contact"
                contact_frames = 3
                rebound_vs = abs(vs) * 0.45 + 1.5
                vs = 0.0
                on_ground = True
            else:
                phase = "roll"
                on_ground_t = t
                on_ground = True
        g += (1.0 - g) * 6.0 * dt

        # ----------------------------------------------------------- attitude
        crab_now = crab if phase == "approach" else crab * (1 - sc.decrab) if phase != "roll" else 0.0
        heading = (hdg_rwy + crab_now + rng.gauss(0, 0.05)) % 360
        track = hdg_rwy  # the model flies straight down the extended centerline
        bank = rng.gauss(0, 1.0) if phase == "approach" else rng.gauss(0, 0.4)

        lat, lon = destination(tlat, tlon, hdg_rwy, x)
        lat, lon = destination(lat, lon, (hdg_rwy + 90) % 360, y)
        yield Sample(
            t=t, lat=lat, lon=lon, alt_ft=elev + h + 8.0, agl_ft=h + 8.0, on_ground=on_ground,
            vs_fpm=vs * 60, ias_kt=gs / KT + head, gs_kt=gs / KT, pitch_deg=pitch, bank_deg=bank,
            heading_deg=heading, track_deg=track, g_force=g, wind_dir_deg=sc.wind_dir,
            wind_kt=sc.wind_kt, gear_down=True, flaps_pct=100.0, beta_deg=0.0,
            td_normal_fps=td_latched, td_pitch_deg=pitch, td_bank_deg=bank, aircraft=aircraft,
        )
        t += dt
        if phase == "roll" and gs <= 0.5:
            return


@dataclass
class TakeoffScenario:
    vr_kt: float = 140.0
    rotation_rate: float = 2.5     # deg/s
    target_pitch: float = 15.0
    accel_kt_s: float = 3.2
    wind_dir: float = 0.0
    wind_kt: float = 0.0
    drift_ft: float = 6.0          # how far the roll wanders off the centerline
    gear_up_s: float = 6.0
    start_ft: float = 200.0        # roll start, from the physical runway end
    weight_lb: float = 150_000.0

    @classmethod
    def random(cls, rng: random.Random, runway_hdg: float) -> "TakeoffScenario":
        return cls(
            vr_kt=rng.uniform(125, 155), rotation_rate=rng.choice([rng.uniform(1.8, 3.2), rng.uniform(1.0, 4.5)]),
            target_pitch=rng.uniform(12, 17), accel_kt_s=rng.uniform(2.5, 4.0),
            wind_dir=(runway_hdg + rng.uniform(-70, 70)) % 360, wind_kt=rng.uniform(0, 15),
            drift_ft=rng.uniform(2, 20), gear_up_s=rng.uniform(3, 14),
            start_ft=rng.choice([rng.uniform(100, 400), rng.uniform(1500, 2500)]),
            weight_lb=rng.uniform(120_000, 170_000),
        )


def fly_departure(end: RunwayEnd, sc: TakeoffScenario, hz: float = 30.0, t0: float = 0.0,
                  rng: Optional[random.Random] = None, aircraft: str = "Demo Jet") -> Iterator[Sample]:
    """Lined up and stopped, take-off roll, rotation, liftoff and climb to ~1,700 ft."""
    rng = rng or random.Random()
    dt = 1.0 / hz
    elev = end.elevation_ft or 0.0
    head, _ = wind_components(sc.wind_dir, sc.wind_kt, end.heading)
    x, y, h, gs, vs, pitch = sc.start_ft, 0.0, 0.0, 0.0, 0.0, 0.0
    t, phase = t0, "hold"
    lift_t: Optional[float] = None
    drift_dir = rng.choice((-1, 1))
    while True:
        ias = max(0.0, gs + head) if gs > 0 else 0.0
        if phase == "hold" and t - t0 >= 3.0:
            phase = "roll"
        if phase in ("roll", "rotate"):
            gs += sc.accel_kt_s * dt
            y += (drift_dir * sc.drift_ft * min(1.0, gs / sc.vr_kt) - y) * 0.6 * dt + rng.gauss(0, 0.05)
        if phase == "roll" and ias >= sc.vr_kt:
            phase = "rotate"
        if phase == "rotate":
            pitch = min(sc.target_pitch, pitch + sc.rotation_rate * dt)
            if ias >= sc.vr_kt + 5 and pitch >= 7.0:
                phase, lift_t = "climb", t
        if phase == "climb":
            pitch = min(sc.target_pitch, pitch + sc.rotation_rate * dt)
            gs += max(0.0, 1.5 - (t - (lift_t or t)) * 0.1) * dt
            vs += ((2200 / 60) - vs) * 0.8 * dt
            h += vs * dt
            y += (0 - y) * 0.2 * dt
        x += gs * KT * dt
        lat, lon = destination(end.lat, end.lon, end.heading, x)
        lat, lon = destination(lat, lon, (end.heading + 90) % 360, y)
        on_ground = phase != "climb"
        yield Sample(
            t=t, lat=lat, lon=lon, alt_ft=elev + h + 8.0, agl_ft=h + 8.0, on_ground=on_ground,
            vs_fpm=vs * 60, ias_kt=ias, gs_kt=gs, pitch_deg=pitch + rng.gauss(0, 0.05),
            bank_deg=rng.gauss(0, 0.6) if phase == "climb" else rng.gauss(0, 0.1),
            heading_deg=end.heading, track_deg=end.heading, g_force=1.0 + rng.gauss(0, 0.01),
            wind_dir_deg=sc.wind_dir, wind_kt=sc.wind_kt,
            gear_down=not (lift_t is not None and t - lift_t >= sc.gear_up_s),
            flaps_pct=25.0, aircraft=aircraft, weight_lb=sc.weight_lb,
        )
        t += dt
        if h >= 1700:
            return


def gate_and_taxi(end: RunwayEnd, sc: TakeoffScenario, hz: float = 30.0, t0: float = 0.0,
                  parked_s: float = 70.0, aircraft: str = "Demo Jet") -> Iterator[Sample]:
    """Parked at a stand beside the runway, then a 15 kt taxi to the take-off position."""
    dt = 1.0 / hz
    elev = end.elevation_ft or 0.0
    rlat, rlon = destination(end.lat, end.lon, end.heading, sc.start_ft)
    glat, glon = destination(rlat, rlon, (end.heading + 90) % 360, 1200)
    dist = 1200.0
    gs_fts = 15 * KT
    t, moved = t0, 0.0
    hdg = (end.heading - 90) % 360
    while True:
        moving = t - t0 >= parked_s
        if moving:
            moved = min(dist, moved + gs_fts * dt)
        lat, lon = destination(glat, glon, hdg, moved)
        yield Sample(t=t, lat=lat, lon=lon, alt_ft=elev + 8, agl_ft=8, on_ground=True, vs_fpm=0,
                     ias_kt=15 if moving else 0, gs_kt=15 if moving and moved < dist else 0, pitch_deg=0,
                     bank_deg=0, heading_deg=hdg, track_deg=hdg, g_force=1.0, wind_dir_deg=sc.wind_dir,
                     wind_kt=sc.wind_kt, gear_down=True, aircraft=aircraft, weight_lb=sc.weight_lb)
        if moved >= dist:
            return
        t += dt


def with_fuel(samples: Iterator[Sample], rng: random.Random) -> Iterator[Sample]:
    """Adds a fuel quantity that burns slowly on the ground and faster in the air, and simple weather
    (visibility, temperature, QNH, sometimes rain and gusts)."""
    fuel, last_t = None, None
    wx: dict = {"visibility_m": 9999.0, "temp_c": 12.0, "qnh_hpa": 1013.0, "precip": 2, "gust": 0.0}
    for s in samples:
        if last_t is None or s.t - last_t > 2.0:
            wx = {"visibility_m": rng.choice([9999.0, 9999.0, 6000.0, 3500.0]), "temp_c": rng.uniform(-5, 28),
                  "qnh_hpa": rng.uniform(995, 1030), "precip": rng.choice([2, 2, 2, 4]),
                  "gust": rng.choice([0.0, 0.0, 8.0, 14.0])}
        g = wx["gust"] * max(0.0, rng.gauss(0.3, 0.5)) if wx["gust"] else 0.0
        s = replace(s, visibility_m=wx["visibility_m"], temp_c=wx["temp_c"], qnh_hpa=wx["qnh_hpa"],
                    precip=wx["precip"], in_cloud=False, wind_kt=s.wind_kt + g)
        if fuel is None or (last_t is not None and s.t - last_t > 2.0 and s.on_ground and s.gs_kt == 0):
            fuel = fuel if fuel is not None and fuel > 9000 else rng.uniform(15000, 22000)
        elif last_t is not None and s.t > last_t:
            fuel -= (0.7 if s.on_ground else 2.6) * (s.t - last_t)
        last_t = s.t
        yield replace(s, fuel_lb=round(fuel, 1))


from .control import Command, Controllable


class DemoSource(Controllable):
    """Endless stream of random landings at the bundled demo runways."""
    name = "demo"

    def __init__(self, realtime: bool = True, speed: float = 1.0, seed: Optional[int] = None,
                 runways: Optional[RunwayDB] = None, hz: float = 30.0):
        self.realtime = realtime
        self.speed = speed
        self.rng = random.Random(seed)
        self.runways = runways or RunwayDB.load(BUNDLED_DEMO)
        self.hz = hz
        self.status = "Demo mode (synthetic flights)"

    def do_command(self, c: Command) -> None:
        """Pretend simulator: writes a small .FLT file so saving and resuming can be tried without MSFS."""
        if c.kind == "save":
            p = Path(c.args["path"]).with_suffix(".FLT")
            p.write_text(f"[Main]\nTitle={c.args.get('title', '')}\nDescription={c.args.get('description', '')}\n", encoding="utf-8")
            c.finish(ok=True)
        elif c.kind in ("load", "pause", "sync_time"):
            c.finish(ok=True)
        else:
            c.finish(error="not supported")

    def __iter__(self) -> Iterator[Sample]:
        for s in with_fuel(self._flights(), self.rng):
            self.run_commands()
            yield self._pace(s)

    def _flights(self) -> Iterator[Sample]:
        """Gate, taxi, takeoff, climb; (slew to) final approach, landing, stop at the gate. Repeat."""
        t = 0.0
        while True:
            dep_end = self.rng.choice(self.runways.ends)
            tsc = TakeoffScenario.random(self.rng, dep_end.heading)
            for s in gate_and_taxi(dep_end, tsc, hz=self.hz, t0=t):
                t = s.t
                yield s
            for s in fly_departure(dep_end, tsc, hz=self.hz, t0=t + 1.0 / self.hz, rng=self.rng):
                t = s.t
                yield s
            t += 1.0          # the approach below starts elsewhere: an in-air slew, as in the sim
            end = self.rng.choice(self.runways.ends)
            sc = Scenario.random(self.rng, end.heading)
            last = None
            for s in fly(end, sc, hz=self.hz, t0=t, rng=self.rng):
                last = s
                yield s
            if last is None:
                continue
            # parked at the gate (block-on), then the next flight starts at another airport
            for _ in range(int(self.hz * 20)):
                last = replace(last, t=last.t + 1.0 / self.hz)
                yield last
            t = last.t + 1.0

    def _pace(self, s: Sample) -> Sample:
        if self.realtime:
            time.sleep(1.0 / (self.hz * self.speed))
        return s
