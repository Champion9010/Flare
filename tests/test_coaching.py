import copy
import random

import pytest

from flare.coaching import apply_departure, apply_landing, label_for
from flare.detector import LandingDetector
from flare.profiles import PROFILES, classify, profile_for
from flare.runways import BUNDLED_DEMO, RunwayDB
from flare.sources.demo import Scenario, TakeoffScenario, fly, fly_departure

DB = RunwayDB.load(BUNDLED_DEMO)


@pytest.mark.parametrize("title,icao,expected", [
    ("Cessna Skyhawk G1000 Asobo", "", "ga"),
    ("Diamond DA40 NG", "", "ga"),
    ("Daher TBM 930", "", "turboprop"),
    ("ATR 72-600", "", "turboprop"),
    ("King Air 350i", "", "turboprop"),
    ("iniBuilds Global Jet", "GLEX", "bizjet"),
    ("Cessna Citation Longitude", "", "bizjet"),
    ("FlyByWire A320neo", "", "narrowbody"),
    ("PMDG 737-800", "B738", "narrowbody"),
    ("Fenix A321", "", "narrowbody"),
    ("Embraer E190", "", "narrowbody"),
    ("iniBuilds A350-1000", "", "widebody"),
    ("PMDG 777-300ER", "B77W", "widebody"),
    ("Boeing 787-10 Dreamliner", "", "widebody"),
    ("Some Payware Thing", "B748", "widebody"),
    ("Unknown aircraft", "", "narrowbody"),
    ("PMDG 737 MAX 8", "", "narrowbody"),
    ("Cessna 172 Skyhawk", "", "ga"),
])
def test_classify(title, icao, expected):
    assert classify(title, icao) == expected


def test_weight_fallback_and_pitch_limits():
    assert classify("Mystery", "", 9000) == "ga"
    assert classify("Mystery", "", 40000) == "bizjet"
    assert classify("Mystery", "", 600000) == "widebody"
    assert profile_for("Fenix A321").pitch_limit == pytest.approx(9.7)
    assert profile_for("PMDG 777-300ER").pitch_limit == pytest.approx(9.0)
    assert profile_for("Generic A330").pitch_limit == PROFILES["widebody"].pitch_limit
    assert profile_for("Cessna 172", override="widebody").key == "widebody"


def test_labels_depend_on_class():
    assert label_for(280, PROFILES["ga"]) == "Hard" or label_for(280, PROFILES["ga"]) == "Firm"
    assert label_for(280, PROFILES["widebody"]) == "Smooth"
    assert label_for(90, PROFILES["narrowbody"]) == "Butter"


def _landing(sc, aircraft="Demo Jet", seed=1):
    det = LandingDetector(runways=DB)
    out = []
    for s in fly(DB.ends[3], sc, rng=random.Random(seed), aircraft=aircraft):
        out += det.feed(s)
    return [r for e, r in out if e == "landing"][0]


def test_same_landing_scored_per_class():
    base = _landing(Scenario(td_vs_fpm=-290))
    ga, wide = copy.deepcopy(base), copy.deepcopy(base)
    apply_landing(ga, "ga")
    apply_landing(wide, "widebody")
    assert ga["aircraft_class"]["key"] == "ga" and wide["aircraft_class"]["key"] == "widebody"
    assert wide["score"]["breakdown"]["landing_rate"]["points"] > ga["score"]["breakdown"]["landing_rate"]["points"]
    assert wide["score"]["total"] > ga["score"]["total"]
    assert wide["touchdown"]["label"] == "Smooth" and ga["touchdown"]["label"] in ("Firm", "Hard")
    assert any("firm" in t["text"].lower() for t in ga["coaching"])
    assert not any("firm" in t["text"].lower() for t in wide["coaching"])


def test_landing_tips():
    r = _landing(Scenario(td_vs_fpm=-520, flare_height_ft=45, bounce=True), aircraft="FlyByWire A320neo", seed=4)
    apply_landing(r)
    assert r["aircraft_class"]["key"] == "narrowbody" and r["aircraft_class"]["auto"] is True
    texts = " ".join(t["text"] for t in r["coaching"])
    assert "Firm touchdown" in texts
    assert "bounce" in texts.lower()
    good = _landing(Scenario(td_vs_fpm=-150, lateral_ft=1), aircraft="FlyByWire A320neo", seed=2)
    apply_landing(good)
    assert any(t["level"] == "good" for t in good["coaching"])


def test_departure_profile_and_tips():
    det = LandingDetector(runways=DB)
    out = []
    for s in fly_departure(DB.ends[0], TakeoffScenario(rotation_rate=4.0, target_pitch=13, drift_ft=25, gear_up_s=20),
                           rng=random.Random(1), aircraft="Fenix A321"):
        out += det.feed(s)
    r = out[0][1]
    before = r["score"]["total"]
    apply_departure(r)
    assert r["aircraft_class"]["key"] == "narrowbody" and r["aircraft_class"]["pitch_limit"] == pytest.approx(9.7)
    texts = " ".join(t["text"] for t in r["coaching"])
    assert "quick" in texts and "Gear came up" in texts
    ga = copy.deepcopy(r)
    apply_departure(ga, "ga")
    assert ga["score"]["breakdown"]["rotation"]["points"] == 25.0   # 4°/s is fine in a light aircraft


def test_coaching_keeps_chart_data():
    r = _landing(Scenario())
    apply_landing(r)
    assert "t" in r["profile"] and "hat" in r["profile"]          # chart series untouched
    assert r["aircraft_class"]["key"] == "narrowbody"
