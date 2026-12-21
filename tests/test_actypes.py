"""Aircraft icons by type (flare/web/js/actypes.js): ICAO codes and simulator titles to silhouette families."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parent.parent / "flare" / "web" / "js" / "actypes.js"
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="node not installed")


def run(tmp_path, expr: str):
    f = tmp_path / "ac.js"
    f.write_text(f"const A = require({json.dumps(str(JS))});\nconsole.log(JSON.stringify({expr}));", encoding="utf-8")
    return json.loads(subprocess.run(["node", str(f)], capture_output=True, text=True, encoding="utf-8", check=True).stdout)


def test_codes_map_to_families(tmp_path):
    codes = ["A20N", "B738", "B77W", "A388", "B744", "CRJ9", "E145", "C56X", "GLF6", "DH8D", "AT76", "C130", "DA62", "C172",
             "PA28", "GLID", "F16", "CONC", "EC35", "H135", "BALL", "SHIP", "DRON", "B712", "MD82"]
    got = run(tmp_path, f"{json.dumps(codes)}.map((c) => A.acFamily(c))")
    assert dict(zip(codes, got)) == {
        "A20N": "narrow", "B738": "narrow", "B77W": "wide", "A388": "quad", "B744": "quad", "CRJ9": "rearjet", "E145": "rearjet",
        "C56X": "bizjet", "GLF6": "bizjet", "DH8D": "turboprop", "AT76": "turboprop", "C130": "turboprop4", "DA62": "twin",
        "C172": "single", "PA28": "single", "GLID": "glider", "F16": "fighter", "CONC": "delta", "EC35": "heli", "H135": "heli",
        "BALL": "balloon", "SHIP": "airship", "DRON": "drone", "B712": "rearjet", "MD82": "rearjet"}


def test_network_type_strings_and_unknowns(tmp_path):
    got = run(tmp_path, """[A.acDesignator("H/B744/L"), A.acDesignator("B738/M"), A.acDesignator("a20n"), A.acDesignator(""),
        A.acFamily("H/B744/L"), A.acFamily("B78X/H"), A.acFamily("ZZZZ"), A.acFamily(null), A.acIconFor("ZZZZ")]""")
    assert got[:4] == ["B744", "B738", "A20N", ""]
    assert got[4:8] == ["quad", "wide", None, None]
    assert got[8] == {"family": "narrow", "shape": "narrow", "model": None, "size": 1, "known": False}   # unknown types are drawn as a jet


def test_guesses_from_simulator_titles(tmp_path):
    titles = {"Airbus A320 Neo Asobo": "narrow", "PMDG 737-800": "narrow", "PMDG 737 MAX 8": "narrow", "Boeing 787-10 Asobo": "wide",
              "Cessna 172 Skyhawk G1000": "single", "Asobo King Air 350": "turboprop", "Robinson R44": "heli",
              "FBW A32NX": "narrow", "iniBuilds A350-900": "wide", "Just Flight PA-28 Warrior": "single", "Demo Jet": None}
    got = run(tmp_path, f"Object.fromEntries(Object.keys({json.dumps(titles)}).map((t) => [t, A.acFamily(A.acTypeFromTitle(t))]))")
    assert got == titles


def test_every_family_is_complete_and_codes_are_unique(tmp_path):
    got = run(tmp_path, """(() => {
      const fams = Object.keys(A.AC_FAMILIES), seen = {}, dups = [];
      for (const [f, c] of Object.entries(A.AC_FAMILIES)) for (const x of c.split(/\\s+/)) { if (seen[x] && seen[x] !== f) dups.push(x); seen[x] = f; }
      return {fams, shapes: Object.keys(A.AC_SHAPES), sizes: Object.keys(A.AC_SIZES), dups,
              paths: fams.map((f) => A.acSvgPaths(f).body.length > 20)};
    })()""")
    assert sorted(got["fams"]) == sorted(got["shapes"]) == sorted(got["sizes"])
    assert got["dups"] == [] and all(got["paths"])


def test_types_with_their_own_icon(tmp_path):
    got = run(tmp_path, """(() => {
      const codes = Object.keys(A.AC_MODELS);
      return {n: codes.length, noFamily: codes.filter((c) => !A.acFamily(c)),
        badAlias: Object.entries(A.AC_MODEL_ALIASES).filter(([a, c]) => !A.AC_MODELS[c] || A.AC_MODELS[a]).map(([a]) => a),
        empty: codes.filter((c) => !(A.acSvgPaths(c).body.length > 40)),
        outside: codes.filter((c) => A.acSvgPaths(c).body.match(/-?[\\d.]+/g).some((v) => +v < -0.5 || +v > 24.5)),
        icons: ["H/B77W/L", "B738/M", "A21N", "MD83", "C172", "PA28"].map((t) => A.acIconFor(t)),
        sizes: [A.AC_MODEL_SIZES.A388, A.AC_MODEL_SIZES.A320, A.AC_MODEL_SIZES.C152]};
    })()""")
    assert got["n"] >= 89 and got["noFamily"] == [] and got["badAlias"] == []
    assert got["empty"] == [] and got["outside"] == []                       # every silhouette fits the 24×24 box
    assert [(i["shape"], i["family"]) for i in got["icons"]] == [
        ("B77W", "wide"), ("B738", "narrow"), ("A321", "narrow"), ("MD80", "rearjet"), ("C172", "single"), ("single", "single")]
    big, a320, small = got["sizes"]
    assert big > a320 > small and a320 == 1


def test_map_scale_by_size_and_ground(tmp_path):
    got = run(tmp_path, """[A.acMapScale("A388"), A.acMapScale("A320"), A.acMapScale("C172"), A.acMapScale("A320", true),
      A.acOnGround({type: "B738", gs: 12}), A.acOnGround({type: "B738", gs: 250}), A.acOnGround({type: "H135", gs: 5}),
      A.acOnGround({type: "B738", gs: 5, on_ground: false}), A.acOnGround({type: "B738", on_ground: true}), A.acOnGround({type: "B738"})]""")
    a388, a320, c172, a320_gnd = got[:4]
    assert a388 >= 1.7 * a320 and a320 == 1 and c172 == 0.75                # an A380 is clearly bigger than an A320
    assert a320_gnd == 0.65
    assert got[4:] == [True, False, False, False, True, False]
