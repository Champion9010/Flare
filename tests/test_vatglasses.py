"""Tower airspace from the VATGlasses data project."""
import io
import json
import zipfile

from flare.networks import Networks, VatSpy
from flare.vatglasses import URL, VatGlasses, _deg, read_zip, towers

SQ = [["635000", "-0230000"], ["641000", "-0230000"], ["641000", "-0222000"], ["635000", "-0222000"]]
UP = [["630000", "-0240000"], ["650000", "-0240000"], ["650000", "-0200000"], ["630000", "-0200000"]]
BI = {"positions": {"KFT": {"pre": ["BIKF"], "type": "TWR", "callsign": "Keflavik Tower"},
                    "KFA": {"pre": ["BIKF"], "type": "APP", "callsign": "Keflavik Approach"}},
      "airspace": [{"id": "Keflavik", "owner": ["KFT", "KFA"], "sectors": [{"min": 0, "max": 29, "points": SQ}, {"min": 30, "points": UP}]},
                   {"id": "Faxi", "owner": ["KFA", "KFT"], "sectors": [{"points": UP}]},                 # approach's first
                   {"id": "High", "owner": ["KFT"], "sectors": [{"min": 100, "points": UP}]}]}
RW = {"positions": {"DT": {"pre": ["EIDW"], "type": "TWR", "callsign": "Dublin Tower"}}}
RW_AIR = {"airspace": {"D1": {"sectors": [{"runways": [{"icao": "EIDW", "runway": "28"}], "points": SQ},
                                          {"runways": [{"icao": "EIDW", "runway": "10"}], "points": UP}]}}}


def project():
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for n, d in {"bi.json": BI, "ei/airspace.json": RW_AIR, "ei/positions.json": RW,
                     "ei/ownership/default.json": {"airspace": {"D1": ["DT"]}}, "ei/ownership/split.json": {"airspace": {}}}.items():
            z.writestr("vatglasses-data-main/data/" + n, json.dumps(d))
        z.writestr("vatglasses-data-main/data/bad.json", "{")
    return b.getvalue()


def test_coordinates():
    assert _deg("-0221945") == -(22 + 19 / 60 + 45 / 3600) and _deg("641130") == 64 + 11 / 60 + 30 / 3600
    assert _deg("535460") == 53 + 55 / 60 and _deg(51.5) == 51.5 and _deg("7") is None


def test_towers_from_the_project():
    t = read_zip(project())
    assert set(t) == {"BIKF", "EIDW"} and t["BIKF"]["name"] == "Keflavik Tower"
    assert len(t["BIKF"]["polys"]) == 1 and t["BIKF"]["polys"][0][0] == [63.83333, -23.0]   # its own, lowest area only
    assert len(t["EIDW"]["polys"]) == 1 and t["EIDW"]["polys"] == t["BIKF"]["polys"]        # one runway setup
    tiny = [["635500", "-0225000"], ["640000", "-0225000"], ["640000", "-0224000"]]            # inside SQ: left out
    assert len(towers([(BI["positions"], [(["KFT"], [{"points": SQ}]), (["KFT"], [{"points": tiny}])])])["BIKF"]["polys"]) == 1
    assert towers([({}, [(["X"], [{"points": SQ}]), ([], [])])]) == {}


def test_kept_on_disk(tmp_path):
    asked = []

    def fetch(url):
        asked.append(url)
        return project()
    g = VatGlasses(tmp_path, fetch, background=False)
    assert g.get("KXXX", "BIKF")["name"] == "Keflavik Tower" and g.get("ZZZZ") is None and asked == [URL]
    assert VatGlasses(tmp_path, fetch, background=False).get("BIKF") and len(asked) == 1       # read back, not fetched again

    def down(url):
        raise OSError("offline")
    assert VatGlasses(tmp_path / "new", down, background=False).get("BIKF") is None


def test_first_choice_for_towers(tmp_path):
    spy = VatSpy()
    spy.airports = {"BIKF": (63.985, -22.605, "Keflavik"), "EIDW": (53.42, -6.27, "Dublin")}
    n = Networks(tmp_path, vatglasses=VatGlasses(tmp_path, lambda url: project(), background=False))
    z = n.tower_zones([{"callsign": "BIKF_TWR", "kind": "TWR"}, {"callsign": "EIDW_TWR", "kind": "TWR"}], spy)
    assert set(z) == {"BIKF"} and z["BIKF"]["by"] == "VATGlasses" and z["BIKF"]["real"]      # Dublin's isn't over Dublin
