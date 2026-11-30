import json

from flare.networks import Networks, normalise_events

SAMPLE = {"data": [
    {"id": 2, "type": "Event", "name": "Later Fly-in", "link": "https://my.vatsim.net/events/later",
     "organisers": [{"region": "EMEA", "division": "UK", "subdivision": None, "organised_by_vatsim": False}],
     "airports": [{"icao": "egll"}], "routes": [{"departure": "EGLL", "arrival": "EGPH", "route": "UMLAT T418 WELIN"}],
     "start_time": "2026-12-02T18:00:00.000000Z", "end_time": "2026-12-02T21:00:00.000000Z",
     "short_description": "**Come** and [fly](https://x) with us!<br>Bring friends", "description": "", "banner": "https://b/1.png"},
    {"id": 1, "type": "Event", "name": "Sooner", "airports": [], "routes": [],
     "start_time": "2026-12-01T18:00:00.000000Z", "end_time": "2026-12-01T20:00:00.000000Z"},
    {"id": 3, "name": "", "start_time": "2026-12-01T18:00:00Z"},
]}


def test_events_are_normalised_and_sorted():
    ev = normalise_events(SAMPLE)
    assert [e["name"] for e in ev] == ["Sooner", "Later Fly-in"]
    e = ev[1]
    assert e["airports"] == ["EGLL"]
    assert e["routes"] == [{"dep": "EGLL", "arr": "EGPH", "route": "UMLAT T418 WELIN"}]
    assert e["organiser"] == "UK"
    assert e["summary"] == "Come and fly with us! Bring friends"


def test_events_are_cached_and_survive_a_failed_fetch(tmp_path):
    calls = []

    def fetch(url):
        calls.append(url)
        if len(calls) > 1:
            raise OSError("offline")
        return json.dumps(SAMPLE).encode()

    n = Networks(tmp_path, fetch=fetch)
    assert len(n.events()["events"]) == 2
    assert len(n.events()["events"]) == 2 and len(calls) == 1
    n._cache["events"] = (0, n._cache["events"][1])      # expire it
    d = n.events()
    assert len(d["events"]) == 2 and d["error"]
