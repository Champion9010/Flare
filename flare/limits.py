"""Structural landing limits: maximum landing weight and the hard-landing inspection threshold.

Transport-category aircraft are certified to land at 10 ft/s (600 fpm) at their maximum landing weight
(MLW) and at 6 ft/s (360 fpm) above it (CS/FAR 25.473), and Airbus and Boeing call for a hard-landing
inspection past those rates. Flare uses the MLW from the SimBrief plan when there is one, otherwise a
typical MLW for the type (variants differ, so it's marked as typical).
"""
from __future__ import annotations

import re
from typing import Optional

LB_PER_KG = 2.20462
HARD_FPM = 600          # 10 ft/s at or below MLW
HARD_OVERWEIGHT_FPM = 360   # 6 ft/s above MLW

# (pattern on title + ICAO type, name, typical MLW in kg). Checked in order, so specific variants first.
_MLW_KG: list[tuple[str, str, int]] = [
    (r"a318", "A318", 57_500),
    (r"a319|a19n", "A319", 62_500),
    (r"a20n|a320 ?neo|a32nx", "A320neo", 67_400),
    (r"a320", "A320", 64_500),
    (r"a21n|a321 ?neo", "A321neo", 79_200),
    (r"a321", "A321", 77_800),
    (r"bcs1|a220-?100", "A220-100", 50_800),
    (r"bcs3|a220", "A220-300", 61_000),
    (r"a339|a330-?900", "A330-900", 191_000),
    (r"a332|a330-?200", "A330-200", 182_000),
    (r"a333|a330", "A330-300", 187_000),
    (r"a35k|a350-?1000", "A350-1000", 236_000),
    (r"a359|a350", "A350-900", 207_000),
    (r"a388|a380", "A380", 394_000),
    (r"b38m|737 ?max ?8", "737 MAX 8", 69_300),
    (r"b39m|737 ?max ?9", "737 MAX 9", 74_300),
    (r"b739|737-?900", "737-900", 71_400),
    (r"b738|737-?800", "737-800", 66_400),
    (r"b737|737-?700", "737-700", 58_600),
    (r"b752|757-?200", "757-200", 89_800),
    (r"b763|767-?300", "767-300ER", 145_100),
    (r"b77w|777-?300", "777-300ER", 251_300),
    (r"b77l|777-?200 ?lr|777f", "777-200LR", 223_200),
    (r"b772|777-?200|777", "777-200ER", 213_200),
    (r"b78x|787-?10", "787-10", 201_800),
    (r"b789|787-?9", "787-9", 192_800),
    (r"b788|787-?8|787", "787-8", 172_400),
    (r"b748|747-?8", "747-8", 312_100),
    (r"b744|747-?400|747", "747-400", 285_800),
    (r"md-?11", "MD-11", 218_200),
    (r"crj ?7|crj-?700", "CRJ700", 30_400),
    (r"crj ?9|crj-?900", "CRJ900", 34_100),
    (r"e170|e-?170|erj-?170", "E170", 33_000),
    (r"e175|e-?175|erj-?175", "E175", 34_000),
    (r"e190|e-?190|erj-?190", "E190", 44_000),
    (r"e195|e-?195|erj-?195", "E195", 45_000),
    (r"at76|atr ?72", "ATR 72-600", 22_350),
    (r"at46|at45|atr ?42", "ATR 42-600", 18_300),
    (r"dh8d|q400|dash ?8-?400", "Dash 8-400", 28_100),
]


def typical_mlw(title: str = "", icao: str = "") -> Optional[tuple[str, int]]:
    """(type name, MLW in kg) for a known type, matched on the SimBrief ICAO type first, then the sim title."""
    for text in (icao, title):
        text = f" {(text or '').lower()} "
        if not text.strip():
            continue
        for pat, name, kg in _MLW_KG:
            if re.search(rf"(?<![a-z0-9])(?:{pat})(?![0-9])", text):
                return name, kg
    return None


def landing_limits(rep: dict, profile_key: str) -> Optional[dict]:
    """Overweight and hard-landing checks for a landing report (None for light aircraft, which these don't fit)."""
    if profile_key == "ga":
        return None
    t = rep.get("touchdown") or {}
    f = rep.get("flight") or {}
    weight_lb = t.get("weight_lb")
    out: dict = {"weight_lb": weight_lb, "mlw_lb": None, "mlw_source": None, "mlw_type": None, "overweight": None}
    if f.get("max_ldw"):
        kg = (f.get("units") or "kgs").lower().startswith("kg")
        out["mlw_lb"] = round(f["max_ldw"] * LB_PER_KG) if kg else round(f["max_ldw"])
        out["mlw_source"] = "simbrief"
    else:
        typ = typical_mlw(rep.get("aircraft") or "", f.get("aircraft") or "")
        if typ:
            out["mlw_type"], kg_mlw = typ
            out["mlw_lb"] = round(kg_mlw * LB_PER_KG)
            out["mlw_source"] = "type"
    if weight_lb and out["mlw_lb"]:
        out["overweight"] = weight_lb > out["mlw_lb"]
        out["over_by_lb"] = round(weight_lb - out["mlw_lb"]) if out["overweight"] else 0
    limit = HARD_OVERWEIGHT_FPM if out["overweight"] else HARD_FPM
    vs = abs(t.get("vs_fpm") or 0)
    out["hard_limit_fpm"] = limit
    out["hard_landing"] = vs > limit
    return out
