from flare.trails import FORGET_S, MAX_POINTS, TrailStore


def test_trails_thin_break_and_forget():
    t = [1000.0]
    ts = TrailStore(now=lambda: t[0])
    ts.add("vatsim:BAW1", 51.0, 0.0, 30000)
    t[0] += 15
    ts.add("vatsim:BAW1", 51.0001, 0.0, 30000)         # barely moved (~10 m): skipped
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


def test_seed_from_service_and_full_track(tmp_path, monkeypatch):
    import json
    from flare.networks import Networks
    monkeypatch.setenv("FLARE_SERVER", "https://live.example")
    t = [5000.0]
    ts = TrailStore(now=lambda: t[0])
    ts.add("vatsim:BAW1", 52.0, 1.0, 36000)
    assert ts.seed("vatsim:BAW1", [[50.0, 0.0, 30000], [51.0, 0.5, 34000]])          # the service knows more
    assert ts.full("vatsim:BAW1") == [[50.0, 0.0, 30000], [51.0, 0.5, 34000], [52.0, 1.0, 36000]]
    assert not ts.seed("vatsim:BAW1", [[1, 1, 1]])                                      # never shorten
    calls = []

    def fetch(url):
        calls.append(url)
        if "/v1/track?" in url:
            return json.dumps({"track": [[48, -2, 10000], [49, -1, 20000], [50, 0, 30000]]}).encode()
        raise OSError("offline")
    n = Networks(tmp_path, fetch=fetch)
    n.trails.add("vatsim:EZY9", 50.5, 0.2, 31000)
    tr = n.trail("vatsim", "EZY9")
    assert tr[0] == [48, -2, 10000] and tr[-1] == [50.5, 0.2, 31000] and "cs=EZY9" in calls[-1]
    n.fetch = lambda url: (_ for _ in ()).throw(OSError("offline"))
    assert n.trail("vatsim", "EZY9") == [[50.5, 0.2, 31000]]                           # service down: what we saw


def test_taxiing_is_kept_to_the_metre():
    t = [0.0]
    ts = TrailStore(now=lambda: t[0])
    for i in range(10):                                  # ~70 m every 15 s, like a taxiing aircraft
        t[0] += 15
        ts.add("vatsim:EZY1", 51.27 + i * 0.0006, -0.77 + i * 0.0004, 200)
    tr = ts.full("vatsim:EZY1")
    assert len(tr) == 10 and tr[3] == [51.2718, -0.7688, 200]
