"""Glidepath angle per approach, structural landing limits and landing fuel against the plan."""
import random
from dataclasses import replace

import pytest

from flare import coaching, glidepath
from flare.detector import LandingDetector
from flare.limits import landing_limits, typical_mlw
from flare.models import Sample
from flare.runways import BUNDLED_DEMO, RunwayDB
from flare.simbrief import landing_context
from flare.sources.demo import Scenario, fly

DB = RunwayDB.load(BUNDLED_DEMO)


def land(transform=None, sc=None):
    e = next(e for e in DB.ends if e.ident == "27L")
    det = LandingDetector(runways=DB)
    events = []
    for s in fly(e, sc or Scenario(vapp_kt=135, td_vs_fpm=-150), rng=random.Random(1)):
        events += det.feed(transform(s) if transform else s)
    return events[-1][1]


def _s(h, gs=None, dev=None):
    return Sample(t=0, lat=0, lon=0, alt_ft=100 + h, agl_ft=h, on_ground=False, vs_fpm=-700, ias_kt=140, gs_kt=140,
                  pitch_deg=2, bank_deg=0, heading_deg=270, track_deg=270, g_force=1, wind_dir_deg=0, wind_kt=0,
                  ils_gs_deg=gs, ils_loc_dev=dev)


# ------------------------------------------------------------------ glidepath
def test_default_glidepath_is_three_degrees():
    r = land()
    assert r["approach"]["glidepath_deg"] == 3.0 and r["approach"]["glidepath_source"] == "default"
    assert all(g["stable"] for g in r["approach"]["gates"])


def test_ils_angle_is_used_and_a_three_degree_approach_is_off_a_steep_ils():
    r = land(lambda s: replace(s, ils_gs_deg=5.5, ils_loc_dev=0.05))
    assert r["approach"]["glidepath_deg"] == 5.5 and r["approach"]["glidepath_source"] == "ils"
    assert any("Off glidepath" in v for g in r["approach"]["gates"] for v in g["violations"])


def test_ils_for_another_runway_is_ignored():
    # needle at full scale: the tuned ILS is a parallel runway's
    r = land(lambda s: replace(s, ils_gs_deg=3.5, ils_loc_dev=1.0))
    assert r["approach"]["glidepath_source"] == "default"


def test_from_ils_needs_a_sane_steady_reading():
    app = [_s(h, 4.5, 0.1) for h in (900, 700, 500, 300)]
    assert glidepath.from_ils(app, 100) == 4.5
    assert glidepath.from_ils([_s(h, 0.0, 0.0) for h in (900, 700, 500, 300)], 100) is None   # no glideslope
    assert glidepath.from_ils([_s(h, 12.0, 0.0) for h in (900, 700, 500, 300)], 100) is None  # nonsense angle
    assert glidepath.from_ils([_s(h, 4.5, 0.1) for h in (900, 700)], 100) is None             # too few readings


def test_published_steep_approaches():
    assert glidepath.for_landing([], 0, "EGLC", "27") == (5.5, "published")
    assert glidepath.for_landing([], 0, "LSZA", "01") == (6.65, "published")
    assert glidepath.for_landing([], 0, "LSZA", "19") == (3.0, "default")
    assert glidepath.for_landing([], 0, "EGLL", "27L") == (3.0, "default")


# ------------------------------------------------------------------ limits
def test_typical_mlw_by_type():
    assert typical_mlw("FlyByWire A32NX") == ("A320neo", 67_400)
    assert typical_mlw("Fenix A320 CEO") == ("A320", 64_500)
    assert typical_mlw("PMDG 737-800 BW") == ("737-800", 66_400)
    assert typical_mlw("PMDG 777-300ER") == ("777-300ER", 251_300)
    assert typical_mlw("", "B38M") == ("737 MAX 8", 69_300)
    assert typical_mlw("Some Jet", "B789")[0] == "787-9"
    assert typical_mlw("Cessna 172 Skyhawk") is None


def rep(vs, weight_lb, aircraft="Fenix A320", flight=None):
    return {"aircraft": aircraft, "touchdown": {"vs_fpm": -vs, "weight_lb": weight_lb}, "flight": flight}


def test_hard_landing_limits():
    l = landing_limits(rep(550, 130_000), "narrowbody")
    assert l["mlw_source"] == "type" and l["overweight"] is False and l["hard_landing"] is False
    assert landing_limits(rep(650, 130_000), "narrowbody")["hard_landing"] is True
    heavy = landing_limits(rep(400, 150_000), "narrowbody")              # above the A320's 142,196 lb
    assert heavy["overweight"] is True and heavy["hard_limit_fpm"] == 360 and heavy["hard_landing"] is True
    assert landing_limits(rep(900, 2_400, "Cessna 172"), "ga") is None   # not for light aircraft


def test_simbrief_mlw_wins_over_type():
    l = landing_limits(rep(200, 140_000, flight={"max_ldw": 60_000, "units": "kgs"}), "narrowbody")
    assert l["mlw_source"] == "simbrief" and l["mlw_lb"] == round(60_000 * 2.20462) and l["overweight"] is True


def test_coaching_flags_hard_and_overweight_landings():
    r = land(sc=Scenario(vapp_kt=135, td_vs_fpm=-700, flare_rate=0.3),
             transform=lambda s: replace(s, aircraft="Fenix A320", weight_lb=150_000))
    coaching.apply_landing(r)
    ids = {t["id"] for t in r["coaching"]}
    assert r["limits"]["overweight"] is True
    assert "overweight_type" in ids and "hard_overweight" in ids
    assert r["touchdown"]["label"] == "Inspection required"


# ------------------------------------------------------------------ fuel
PLAN = {"destination": "EGLL", "alternate": "EGKK", "units": "kgs", "max_ldw": 64_500,
        "fuel_plan": {"reserve": 1_200, "alternate_burn": 1_500}}


def ldg(fuel_lb, airport="EGLL"):
    return {"runway": {"airport": airport, "ident": "27L"}, "touchdown": {"weight_lb": 130_000, "fuel_lb": fuel_lb}}


@pytest.mark.parametrize("fuel_kg,below_res,below_div", [(4_000, False, False), (2_000, False, True), (1_000, True, True)])
def test_landing_fuel_against_plan(fuel_kg, below_res, below_div):
    ctx = landing_context(PLAN, ldg(fuel_kg * 2.20462))
    assert ctx["fuel_at_landing"] == fuel_kg and ctx["final_reserve"] == 1_200 and ctx["fuel_unit"] == "kg"
    assert ctx["below_reserve"] is below_res and ctx["below_divert_fuel"] is below_div
    r = {"touchdown": {"vs_fpm": -150, "weight_lb": 130_000}, "aircraft": "A320", "flight": ctx}
    coaching.apply_landing(r)
    ids = {t["id"] for t in r["coaching"]}
    assert ("below_reserve" in ids) is below_res
    assert ("below_divert" in ids) is (below_div and not below_res)


def test_landing_fuel_needs_a_reserve_and_divert_only_at_destination():
    assert "fuel_at_landing" not in landing_context({**PLAN, "fuel_plan": {}}, ldg(5_000))
    ctx = landing_context(PLAN, ldg(2_000 * 2.20462, airport="EGKK"))      # landed at the alternate
    assert "divert_fuel" not in ctx and ctx["below_reserve"] is False
