from flare.trails import FORGET_S, MAX_POINTS, TrailStore


def test_trails_thin_break_and_forget():
    t = [1000.0]
    ts = TrailStore(now=lambda: t[0])
    ts.add("vatsim:BAW1", 51.0, 0.0, 30000)
    t[0] += 15
    ts.add("vatsim:BAW1", 51.001, 0.0, 30000)          # barely moved: skipped
    assert len(ts.full("vatsim:BAW1")) == 1
    for i in range(1, 40):
        t[0] += 15
        ts.add("vatsim:BAW1", 51.0 + i * 0.05, 0.0, 30000 + i)
    assert len(ts.full("vatsim:BAW1")) == 40 and len(ts.short("vatsim:BAW1")) == 24
    t[0] += 15
    ts.add("vatsim:BAW1", 40.0, 10.0, 0)                 # reconnected far away: new trail
    assert ts.full("vatsim:BAW1") == [[40.0, 10.0, 0]]
    ts.feed("ivao", [{"callsign": "EZY2", "lat": 50, "lon": 1, "alt": 9000}, {"callsign": None, "lat": 1, "lon": 1}])
    assert [p["trail"] for p in ts.attach("ivao", [{"callsign": "EZY2"}, {"callsign": "NEW"}])] == [[[50, 1, 9000]], []]
    t[0] += FORGET_S + 1
    ts.prune()
    assert ts.full("vatsim:BAW1") is None and ts.full("ivao:EZY2") is None
    for i in range(MAX_POINTS + 50):
        t[0] += 15
        ts.add("x", 10 + i * 0.01, 0, 0)
    assert len(ts.full("x")) == MAX_POINTS
