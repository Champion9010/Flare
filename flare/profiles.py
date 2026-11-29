"""Aircraft classes and the targets Flare scores against for each."""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, replace
from typing import Optional


@dataclass(frozen=True)
class Profile:
    key: str
    label: str
    # landing rate bands (fpm, absolute): <= ideal_max is ideal; firm/hard thresholds
    ideal_min: int
    ideal_max: int
    firm: int
    hard: int
    # flare
    flare_min_ft: int
    flare_max_ft: int
    # touchdown zone (ft past threshold)
    tdz_min: int
    tdz_max: int
    # rotation
    rot_min: float
    rot_max: float
    pitch_limit: float          # tail-strike attitude
    retractable: bool = True

    def to_dict(self) -> dict:
        return asdict(self)


PROFILES = {
    "ga": Profile("ga", "Light aircraft", 30, 150, 300, 500, 3, 15, 200, 1200, 2.0, 6.0, 15.0, retractable=False),
    "turboprop": Profile("turboprop", "Turboprop", 50, 200, 350, 550, 10, 25, 500, 1800, 2.0, 4.5, 12.0),
    "bizjet": Profile("bizjet", "Business jet", 60, 200, 350, 550, 15, 30, 750, 2000, 2.0, 4.0, 13.0),
    "narrowbody": Profile("narrowbody", "Narrow-body airliner", 80, 250, 400, 600, 20, 30, 1000, 2200, 2.0, 3.5, 11.0),
    "widebody": Profile("widebody", "Wide-body airliner", 100, 300, 450, 650, 25, 40, 1000, 2500, 1.5, 3.0, 10.0),
}
DEFAULT = "narrowbody"

# keyword / ICAO-type patterns per class (checked in order)
_PATTERNS = [
    ("widebody", r"\b(a3[3-8]\d|a33\d|a34\d|a35\d|a38\d|a359|a35k|a388|a332|a333|a339|a346|b74\d|b76\d|b77\d|b78\d|b77w|"
                 r"b748|b789|b78x|747|767|777|787|md-?11|dc-?10|l-?1011|a300|a310|il-?96|kc-?135|c-?17)(?!\d)"),
    ("narrowbody", r"\b(a31[89]|a32\d|a20n|a21n|a19n|a318|a319|a320|a321|b73\d|b38m|b39m|b737|737|757|b75\d|"
                   r"e1[79]\d|e17\d|e19\d|e2|crj\d*|crj-?\d+|bcs[13]|a22[01]|md-?8\d|md-?90|717|b712|fokker|f100|"
                   r"bae ?146|avro|rj\d\d|e-?jet|embraer 1[79]\d|a220)(?!\d)"),
    ("bizjet", r"\b(glex|gl5t|gl7t|global|challenger|cl[36]\d|falcon|fa[5-8]x|f2th|gulfstream|g[2-7]\d\d|glf\d|"
               r"citation|c[5-7]\d\d|c25[abc]|c56x|c68a|c700|longitude|latitude|learjet|lj\d\d|phenom|e5[05]p|"
               r"hondajet|ha4t|pc-?24|pc24|vision jet|sf50|cirrus jet|eclipse|ea50|praetor|legacy|lineage)(?!\d)"),
    ("turboprop", r"\b(king ?air|be\d\d|b350|tbm|tbm\d|pc-?12|pc12|caravan|c208|kodiak|kodi|atr|at7\d|at4\d|"
                  r"dash ?8|dh8\w|q400|saab ?340|sf34|twin otter|dhc6|beech 1900|b190|metro|sw4|pilatus)(?!\d)"),
    ("ga", r"\b(cessna 1[5-8]\d|c1[5-8]\d|skyhawk|skylane|152|172|182|piper|pa-?\d\d|p28\w|cub|da-?\d\d|da40|da42|"
           r"da62|diamond|sr2[02]|cirrus sr|bonanza|baron|be3\d|be5\d|be58|extra|xcub|savage|zlin|robin|icon a5|"
           r"mooney|m20\w|aviat|husky|vl-?3|cap ?10|stearman|tecnam|p2008|dv20)(?!\d)"),
]

# tail-strike attitudes for specific long-bodied types
_PITCH_LIMITS = [
    (r"\b(a321|a21n|b739|737-?9|b39m|737 max 9|737-?900)(?!\d)", 9.7),
    (r"\b(a350-?1000|a35k|777-?300|b77w|b773|777-?9|787-?10|b78x|a340-?600|a346)(?!\d)", 9.0),
    (r"\b(a320|a20n|b738|737-?800|b38m|737 max 8)(?!\d)", 11.0),
    (r"\b(757-?300|b753)(?!\d)", 8.5),
]


def classify(title: str = "", icao: str = "", weight_lb: Optional[float] = None) -> str:
    text = f" {title} {icao} ".lower()
    for key, pat in _PATTERNS:
        if re.search(pat, text):
            return key
    if weight_lb:
        if weight_lb < 13_000:
            return "ga"
        if weight_lb < 60_000:
            return "bizjet"
        if weight_lb > 400_000:
            return "widebody"
    return DEFAULT


def profile_for(title: str = "", icao: str = "", weight_lb: Optional[float] = None,
                override: Optional[str] = None) -> Profile:
    key = override if override in PROFILES else classify(title, icao, weight_lb)
    p = PROFILES[key]
    text = f" {title} {icao} ".lower()
    for pat, limit in _PITCH_LIMITS:
        if re.search(pat, text):
            p = replace(p, pitch_limit=limit)
            break
    return p
