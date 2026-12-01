"""Tower areas drawn from an airport's runways."""
import math

from flare.networks import Networks
from flare.runways import BUNDLED_DEMO, RunwayDB
from flare.towerzone import FINAL_NM, RADIUS_NM, tower_zone


def nm(a, b):
    k = math.cos(math.radians(a[0]))
    return math.hypot((a[0] - b[0]) * 60, (a[1] - b[1]) * 60 * k)


def test_circle_with_lobes_along_the_approaches():
    db = RunwayDB.load(BUNDLED_DEMO)
    ends = [e for e in db.ends if e.airport == "EGLL"]
    z = tower_zone(ends)
    assert z[0] == z[-1] and len(z) == 73
    c = (sum(e.lat for e in ends) / len(ends), sum(e.lon for e in ends) / len(ends))
    dists = [nm(c, p) for p in z]
    assert min(dists) >= RADIUS_NM - 0.05                          # never inside the circle
    assert max(dists) > FINAL_NM + 2                               # 8 nm out past the runway ends on the finals
    east = max(z, key=lambda p: p[1])
    north = max(z, key=lambda p: p[0])
    assert nm(c, east) > nm(c, north) + 3                          # Heathrow's runways run east-west


def test_no_runways_no_area(tmp_path):
    assert tower_zone([]) is None
    n = Networks(tmp_path, runways=lambda: RunwayDB.load(BUNDLED_DEMO))
    assert n.tower_zone("EGLL") and n.tower_zone("ZZZZ") is None
    assert Networks(tmp_path).tower_zone("EGLL") is None              # no runway database
