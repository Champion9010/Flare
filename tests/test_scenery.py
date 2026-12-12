"""Finding add-on airport scenery: MSFS BGL files and package names, X-Plane apt.dat."""
import json
import struct

from flare import scenery

KNOWN = {"EGLL": (51.4706, -0.4619), "EGJJ": (49.2079, -2.1955), "LFPG": (49.0097, 2.5479)}


def _pack(icao: str) -> int:
    v = 0
    for ch in icao:
        v = v * 38 + (0 if ch == " " else ord(ch) - 48 + 2 if ch.isdigit() else ord(ch) - 65 + 12)
    return v


def make_bgl(path, airports, shifted=False, entry=16):
    """A minimal BGL file with one airport section holding the given airports [(icao, lat, lon)]."""
    recs = b""
    for icao, lat, lon in airports:
        rec = bytearray(0x38)
        struct.pack_into("<HI", rec, 0, 0x56, len(rec))
        struct.pack_into("<2I", rec, 0x0C, round((lon + 180) * 3 * 0x10000000 / 360), round((90 - lat) * 2 * 0x10000000 / 180))
        struct.pack_into("<I", rec, 0x28, _pack(icao) << 5 if shifted else _pack(icao))
        recs += bytes(rec)
    head = bytearray(0x38)
    struct.pack_into("<I", head, 0, 0x19920201)
    struct.pack_into("<I", head, 0x14, 2)
    sec_off = 0x38
    sub_off = sec_off + 40
    data_off = sub_off + entry
    sections = struct.pack("<5I", 0x65, 0, 0, 0, 0)          # some other section first
    sections += struct.pack("<5I", 0x3, 0x10000 if entry == 20 else 0, 1, sub_off, entry)
    sub = struct.pack("<4I", 0, len(airports), data_off, len(recs)) if entry == 16 else \
        struct.pack("<5I", 0, 0, len(airports), data_off, len(recs))
    path.write_bytes(bytes(head) + sections + sub + recs)


def test_ident_decoding():
    assert scenery._ident(_pack("EGLL")) == "EGLL" and scenery._ident(_pack("K1G4")) == "K1G4"


def test_bgl_airports(tmp_path):
    f = tmp_path / "a.bgl"
    make_bgl(f, [("EGLL", 51.4706, -0.4619), ("EGJJ", 49.2079, -2.1955)])
    got = scenery.bgl_airports(f, KNOWN.get)
    assert [a[0] for a in got] == ["EGLL", "EGJJ"] and abs(got[0][1] - 51.4706) < 1e-3 and abs(got[0][2] + 0.4619) < 1e-3
    make_bgl(f, [("LFPG", 49.0097, 2.5479)], shifted=True, entry=20)   # the other packing, 20-byte subsections
    assert [a[0] for a in scenery.bgl_airports(f, KNOWN.get)] == ["LFPG"]
    f.write_bytes(b"not a bgl at all" * 10)
    assert scenery.bgl_airports(f) == []


def _pkg(root, name, ctype="SCENERY", title=None):
    p = root / name
    (p / "scenery" / "global").mkdir(parents=True)
    (p / "manifest.json").write_text(json.dumps({"content_type": ctype, "title": title or name, "creator": "Studio"}))
    return p


def test_scan_msfs_packages(tmp_path):
    com = tmp_path / "Packages" / "Community"
    p = _pkg(com, "studio-airport-egll-heathrow")
    make_bgl(p / "scenery" / "global" / "egll.bgl", [("EGLL", 51.4706, -0.4619)])
    enc = _pkg(com, "studio-airport-lfpg", title="LFPG Paris Charles de Gaulle")
    (enc / "scenery" / "global" / "x.bgl").write_bytes(b"\x00" * 200)          # encrypted: matched by its name
    _pkg(com, "some-livery", ctype="LIVERY")
    off = tmp_path / "Packages" / "Official" / "OneStore"
    _pkg(off, "studio-airport-egjj-jersey", title="EGJJ Jersey")             # the Official folder: not read
    sc = scenery.Scenery(tmp_path, communities=lambda: [{"sim": "MSFS 2020", "path": str(com)}],
                         known=lambda: KNOWN.get, xplane=lambda: [])
    info = sc.scan()
    assert sorted(info["airports"]) == ["EGLL", "LFPG"] and info["n_airports"] == 2
    how = {p["name"]: p["how"] for p in info["packages"]}
    assert how == {"studio-airport-egll-heathrow": "files", "studio-airport-lfpg": "name"}
    assert info["airports"]["EGLL"][0]["title"] == "studio-airport-egll-heathrow" and info["airports"]["EGLL"][0]["sim"] == "MSFS 2020"
    # cached: a second scan finds the same without reading the files again, and it survives a restart
    again = scenery.Scenery(tmp_path, communities=lambda: [], known=lambda: KNOWN.get, xplane=lambda: [])
    assert sorted(again.airports()) == ["EGLL", "LFPG"]


def test_scan_xplane(tmp_path):
    pack = tmp_path / "X-Plane 12" / "Custom Scenery" / "EGJJ Jersey"
    (pack / "Earth nav data").mkdir(parents=True)
    (pack / "Earth nav data" / "apt.dat").write_text("I\n1100 Version\n\n1 277 0 0 EGJJ Jersey\n1302 datum_lat 49.2079\n"
                                                    "1302 datum_lon -2.1955\n100 45 1 0 0.25 1 3 0 08 49.20 -2.21 0 0 1 0 0 0 26 49.21 -2.18\n"
                                                    "17 0 0 0 XHEL Heliport\n99\n")
    sc = scenery.Scenery(tmp_path, communities=lambda: [], xplane=lambda: [tmp_path / "X-Plane 12"])
    info = sc.scan()
    assert sorted(info["airports"]) == ["EGJJ", "XHEL"] and info["airports"]["EGJJ"][0]["sim"] == "X-Plane 12"
    assert info["airports"]["EGJJ"][0]["lat"] == 49.2079


def test_known_from_runways():
    class E:
        def __init__(self, a, lat, lon):
            self.airport, self.lat, self.lon = a, lat, lon

    class DB:
        ends = [E("EGLL", 51.0, -0.5), E("EGLL", 51.2, -0.3)]
    k = scenery.known_from(lambda: DB())()
    assert k("EGLL") == (51.1, -0.4) and k("XXXX") is None
    assert scenery.known_from(lambda: None)() is None


def test_bgl_ignores_record_count_position(tmp_path):
    f = tmp_path / "a.bgl"
    make_bgl(f, [("EGLL", 51.4706, -0.4619), ("EGJJ", 49.2079, -2.1955)], entry=20)
    assert [a[0] for a in scenery.bgl_airports(f, KNOWN.get)] == ["EGLL", "EGJJ"]


def test_finds_scenery_kept_in_folders_and_encrypted_file_names(tmp_path):
    com = tmp_path / "Packages" / "Community"
    p = _pkg(com / "Airports" / "Europe" / "UK", "studio-heathrow")          # sorted into folders of its own
    make_bgl(p / "scenery" / "global" / "a.bgl", [("EGLL", 51.4706, -0.4619)])
    enc = _pkg(com, "studio-paris", title="Paris CDG")
    (enc / "scenery" / "lfpg").mkdir()
    (enc / "scenery" / "lfpg" / "LFPG_airport.bgl").write_bytes(b"\x00" * 200)  # encrypted, ICAO only in the file name
    sc = scenery.Scenery(tmp_path, communities=lambda: [{"sim": "MSFS 2024", "path": str(com)}],
                         known=lambda: KNOWN.get, xplane=lambda: [])
    info = sc.scan()
    assert sorted(info["airports"]) == ["EGLL", "LFPG"]


def test_old_cache_is_rescanned(tmp_path):
    com = tmp_path / "Packages" / "Community"
    p = _pkg(com, "studio-heathrow")
    make_bgl(p / "scenery" / "global" / "a.bgl", [("EGLL", 51.4706, -0.4619)])
    stamp = scenery._stamp(p, False)
    (tmp_path / "scenery.json").write_text(json.dumps({"packages": [], "cache": {
        str(p): {"stamp": stamp, "known": True, "result": None}}}))           # missed by an older scanner
    sc = scenery.Scenery(tmp_path, communities=lambda: [{"sim": "MSFS 2020", "path": str(com)}],
                         known=lambda: KNOWN.get, xplane=lambda: [])
    assert sorted(sc.scan()["airports"]) == ["EGLL"]


def test_xplane_packs_elsewhere_and_lower_case(tmp_path):
    root = tmp_path / "X-Plane 12"
    (root / "Custom Scenery" / "Global Airports" / "Earth nav data").mkdir(parents=True)
    (root / "Custom Scenery" / "Global Airports" / "Earth nav data" / "apt.dat").write_text("I\n1 0 0 0 EGLL Heathrow\n99\n")
    far = tmp_path / "D" / "XP Scenery" / "LFPG Paris"
    (far / "Earth Nav Data").mkdir(parents=True)
    (far / "Earth Nav Data" / "apt.dat").write_text("I\n1 0 0 0 LFPG Paris\n99\n")
    (root / "Custom Scenery" / "scenery_packs.ini").write_text(
        f"I\n1000 Version\nSCENERY\n\nSCENERY_PACK *GLOBAL_AIRPORTS*\nSCENERY_PACK {far.as_posix()}/\n")
    sc = scenery.Scenery(tmp_path, communities=lambda: [], xplane=lambda: [root])
    assert sorted(sc.scan()["airports"]) == ["LFPG"]


def test_community_only_and_world_data_left_out(tmp_path):
    com = tmp_path / "Packages" / "Community"
    nav = _pkg(com, "navigraph-navdata-base", ctype="CORE")                   # every airport in the world
    make_bgl(nav / "scenery" / "global" / "a.bgl", [("EGLL", 51.4706, -0.4619)])
    big = _pkg(com, "someone-world-airports")
    world = {f"E{chr(65 + i // 26)}{chr(65 + i % 26)}A": (50 + i / 1000, i / 1000) for i in range(scenery.MAX_PACKAGE_AIRPORTS + 1)}
    make_bgl(big / "scenery" / "global" / "a.bgl", [(k, *v) for k, v in world.items()])
    mine = _pkg(com, "studio-jersey")
    make_bgl(mine / "scenery" / "global" / "a.bgl", [("EGJJ", 49.2079, -2.1955)])
    off = _pkg(tmp_path / "Packages" / "Official" / "OneStore", "studio-airport-lfpg", title="LFPG Paris")
    make_bgl(off / "scenery" / "global" / "a.bgl", [("LFPG", 49.0097, 2.5479)])
    sc = scenery.Scenery(tmp_path, communities=lambda: [{"sim": "MSFS 2024", "path": str(com)}],
                         known=lambda: KNOWN.get, xplane=lambda: [])
    assert sorted(sc.scan()["airports"]) == ["EGJJ"]


def test_community2024_and_removal_packages(tmp_path):
    com = tmp_path / "Packages" / "Community"
    bars = _pkg(com, "bars-removals", title="BARS-Removals")                   # removes lights: not an airport
    make_bgl(bars / "scenery" / "global" / "a.bgl", [("EGLL", 51.4706, -0.4619)])
    xp = _pkg(com, "xpguard-exclusions", title="XPGuard Exclusions")
    make_bgl(xp / "scenery" / "global" / "a.bgl", [("LFPG", 49.0097, 2.5479)])
    c24 = _pkg(tmp_path / "Packages" / "Community2024", "studio-jersey")      # MSFS 2024's own Community2024 folder
    make_bgl(c24 / "scenery" / "global" / "a.bgl", [("EGJJ", 49.2079, -2.1955)])
    nob = tmp_path / "Packages" / "Community2024" / "studio-2024-pack"      # no BGLs: the airport in its folder names
    (nob / "scenery" / "egll").mkdir(parents=True)
    (nob / "manifest.json").write_text(json.dumps({"content_type": "SCENERY", "title": "Heathrow", "creator": "Studio"}))
    sc = scenery.Scenery(tmp_path, communities=lambda: [{"sim": "MSFS 2024", "path": str(com)}],
                         known=lambda: KNOWN.get, xplane=lambda: [])
    info = sc.scan()
    assert sorted(info["airports"]) == ["EGJJ", "EGLL"]
    assert {p["name"] for p in info["packages"]} == {"studio-jersey", "studio-2024-pack"}
