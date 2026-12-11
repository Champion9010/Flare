"""The country and continent an airport is in, from its ICAO code.

ICAO codes start with a prefix allocated to a country (EG for the United Kingdom, K for the
contiguous United States, LF for France…), so the country can be read off the code without an
airport database. Longer prefixes win (UTT is Uzbekistan even though UT alone isn't anything,
ZK is North Korea though Z is China). Territories count as the country that runs them.
Continents: AF, AS, EU, NA, OC, SA.
"""
from __future__ import annotations

from typing import Optional

# prefix -> (ISO 3166 country code, continent)
_RAW = {
    # A: western South Pacific
    "AG": ("SB", "OC"), "AN": ("NR", "OC"), "AY": ("PG", "OC"),
    # B: Greenland, Iceland, Kosovo
    "BG": ("GL", "NA"), "BI": ("IS", "EU"), "BK": ("XK", "EU"),
    "C": ("CA", "NA"),
    # D: west Africa
    "DA": ("DZ", "AF"), "DB": ("BJ", "AF"), "DF": ("BF", "AF"), "DG": ("GH", "AF"), "DI": ("CI", "AF"),
    "DN": ("NG", "AF"), "DR": ("NE", "AF"), "DT": ("TN", "AF"), "DX": ("TG", "AF"),
    # E: northern Europe
    "EB": ("BE", "EU"), "ED": ("DE", "EU"), "ET": ("DE", "EU"), "EE": ("EE", "EU"), "EF": ("FI", "EU"),
    "EG": ("GB", "EU"), "EH": ("NL", "EU"), "EI": ("IE", "EU"), "EK": ("DK", "EU"), "EKV": ("FO", "EU"),
    "EL": ("LU", "EU"), "EN": ("NO", "EU"), "EP": ("PL", "EU"), "ES": ("SE", "EU"), "EV": ("LV", "EU"),
    "EY": ("LT", "EU"),
    # F: central and southern Africa, Indian Ocean
    "FA": ("ZA", "AF"), "FB": ("BW", "AF"), "FC": ("CG", "AF"), "FD": ("SZ", "AF"), "FE": ("CF", "AF"),
    "FG": ("GQ", "AF"), "FH": ("SH", "AF"), "FI": ("MU", "AF"), "FJ": ("IO", "AS"), "FK": ("CM", "AF"),
    "FL": ("ZM", "AF"), "FM": ("MG", "AF"), "FMC": ("KM", "AF"), "FME": ("RE", "AF"), "FN": ("AO", "AF"),
    "FO": ("GA", "AF"), "FP": ("ST", "AF"), "FQ": ("MZ", "AF"), "FS": ("SC", "AF"), "FT": ("TD", "AF"),
    "FV": ("ZW", "AF"), "FW": ("MW", "AF"), "FX": ("LS", "AF"), "FY": ("NA", "AF"), "FZ": ("CD", "AF"),
    # G: west Africa, Canaries
    "GA": ("ML", "AF"), "GB": ("GM", "AF"), "GC": ("ES", "AF"), "GE": ("ES", "AF"), "GF": ("SL", "AF"),
    "GG": ("GW", "AF"), "GL": ("LR", "AF"), "GM": ("MA", "AF"), "GO": ("SN", "AF"), "GQ": ("MR", "AF"),
    "GS": ("EH", "AF"), "GU": ("GN", "AF"), "GV": ("CV", "AF"),
    # H: east Africa
    "HA": ("ET", "AF"), "HB": ("BI", "AF"), "HC": ("SO", "AF"), "HD": ("DJ", "AF"), "HE": ("EG", "AF"),
    "HH": ("ER", "AF"), "HJ": ("SS", "AF"), "HK": ("KE", "AF"), "HL": ("LY", "AF"), "HR": ("RW", "AF"),
    "HS": ("SD", "AF"), "HT": ("TZ", "AF"), "HU": ("UG", "AF"),
    "K": ("US", "NA"),
    # L: southern Europe, Israel
    "LA": ("AL", "EU"), "LB": ("BG", "EU"), "LC": ("CY", "EU"), "LD": ("HR", "EU"), "LE": ("ES", "EU"),
    "LF": ("FR", "EU"), "LG": ("GR", "EU"), "LH": ("HU", "EU"), "LI": ("IT", "EU"), "LJ": ("SI", "EU"),
    "LK": ("CZ", "EU"), "LL": ("IL", "AS"), "LM": ("MT", "EU"), "LN": ("MC", "EU"), "LO": ("AT", "EU"),
    "LP": ("PT", "EU"), "LQ": ("BA", "EU"), "LR": ("RO", "EU"), "LS": ("CH", "EU"), "LT": ("TR", "EU"),
    "LU": ("MD", "EU"), "LV": ("PS", "AS"), "LW": ("MK", "EU"), "LX": ("GI", "EU"), "LY": ("RS", "EU"),
    "LYP": ("ME", "EU"), "LYT": ("ME", "EU"), "LZ": ("SK", "EU"),
    # M: Central America and the Caribbean
    "MB": ("TC", "NA"), "MD": ("DO", "NA"), "MG": ("GT", "NA"), "MH": ("HN", "NA"), "MK": ("JM", "NA"),
    "MM": ("MX", "NA"), "MN": ("NI", "NA"), "MP": ("PA", "NA"), "MR": ("CR", "NA"), "MS": ("SV", "NA"),
    "MT": ("HT", "NA"), "MU": ("CU", "NA"), "MW": ("KY", "NA"), "MY": ("BS", "NA"), "MZ": ("BZ", "NA"),
    # N: South Pacific
    "NC": ("CK", "OC"), "NF": ("FJ", "OC"), "NFT": ("TO", "OC"), "NG": ("KI", "OC"), "NGF": ("TV", "OC"),
    "NI": ("NU", "OC"), "NL": ("WF", "OC"), "NS": ("WS", "OC"), "NSTU": ("US", "OC"), "NT": ("PF", "OC"),
    "NV": ("VU", "OC"), "NW": ("NC", "OC"), "NZ": ("NZ", "OC"),
    # O: Middle East
    "OA": ("AF", "AS"), "OB": ("BH", "AS"), "OE": ("SA", "AS"), "OI": ("IR", "AS"), "OJ": ("JO", "AS"),
    "OK": ("KW", "AS"), "OL": ("LB", "AS"), "OM": ("AE", "AS"), "OO": ("OM", "AS"), "OP": ("PK", "AS"),
    "OR": ("IQ", "AS"), "OS": ("SY", "AS"), "OT": ("QA", "AS"), "OY": ("YE", "AS"),
    # P: Alaska, Hawaii, north Pacific
    "PA": ("US", "NA"), "PF": ("US", "NA"), "PO": ("US", "NA"), "PP": ("US", "NA"), "PH": ("US", "OC"),
    "PG": ("GU", "OC"), "PGS": ("MP", "OC"), "PGW": ("MP", "OC"), "PK": ("MH", "OC"), "PL": ("KI", "OC"),
    "PM": ("US", "OC"), "PW": ("US", "OC"), "PJ": ("US", "OC"), "PT": ("FM", "OC"), "PTR": ("PW", "OC"),
    # R: east Asia
    "RC": ("TW", "AS"), "RJ": ("JP", "AS"), "RO": ("JP", "AS"), "RK": ("KR", "AS"), "RP": ("PH", "AS"),
    # S: South America
    "SA": ("AR", "SA"), "SB": ("BR", "SA"), "SD": ("BR", "SA"), "SI": ("BR", "SA"), "SJ": ("BR", "SA"),
    "SN": ("BR", "SA"), "SS": ("BR", "SA"), "SW": ("BR", "SA"), "SC": ("CL", "SA"), "SE": ("EC", "SA"),
    "SF": ("FK", "SA"), "SG": ("PY", "SA"), "SK": ("CO", "SA"), "SL": ("BO", "SA"), "SM": ("SR", "SA"),
    "SO": ("GF", "SA"), "SP": ("PE", "SA"), "SU": ("UY", "SA"), "SV": ("VE", "SA"), "SY": ("GY", "SA"),
    # T: the Caribbean, Bermuda
    "TA": ("AG", "NA"), "TB": ("BB", "NA"), "TD": ("DM", "NA"), "TF": ("FR", "NA"), "TG": ("GD", "NA"),
    "TI": ("VI", "NA"), "TJ": ("PR", "NA"), "TK": ("KN", "NA"), "TL": ("LC", "NA"), "TN": ("NL", "NA"),
    "TNCA": ("AW", "NA"), "TNCC": ("CW", "NA"), "TNCM": ("SX", "NA"), "TQ": ("AI", "NA"), "TR": ("MS", "NA"),
    "TT": ("TT", "NA"), "TU": ("VG", "NA"), "TV": ("VC", "NA"), "TX": ("BM", "NA"),
    # U: Russia and its neighbours
    "U": ("RU", "AS"), "UU": ("RU", "EU"), "UL": ("RU", "EU"), "UR": ("RU", "EU"), "UW": ("RU", "EU"),
    "UMK": ("RU", "EU"), "UA": ("KZ", "AS"), "UB": ("AZ", "AS"), "UC": ("KG", "AS"), "UD": ("AM", "AS"),
    "UG": ("GE", "AS"), "UK": ("UA", "EU"), "UM": ("BY", "EU"), "UTA": ("TM", "AS"), "UTD": ("TJ", "AS"),
    "UTN": ("UZ", "AS"), "UTS": ("UZ", "AS"), "UTT": ("UZ", "AS"),
    # V: south and southeast Asia
    "VA": ("IN", "AS"), "VE": ("IN", "AS"), "VI": ("IN", "AS"), "VO": ("IN", "AS"), "VC": ("LK", "AS"),
    "VD": ("KH", "AS"), "VG": ("BD", "AS"), "VH": ("HK", "AS"), "VL": ("LA", "AS"), "VM": ("MO", "AS"),
    "VN": ("NP", "AS"), "VQ": ("BT", "AS"), "VR": ("MV", "AS"), "VT": ("TH", "AS"), "VV": ("VN", "AS"),
    "VY": ("MM", "AS"),
    # W: maritime southeast Asia
    "WA": ("ID", "AS"), "WI": ("ID", "AS"), "WB": ("MY", "AS"), "WBSB": ("BN", "AS"), "WM": ("MY", "AS"),
    "WP": ("TL", "AS"), "WS": ("SG", "AS"),
    "Y": ("AU", "OC"),
    "Z": ("CN", "AS"), "ZK": ("KP", "AS"), "ZM": ("MN", "AS"),
}
_LONGEST = max(len(p) for p in _RAW)

CONTINENTS = {"AF": "Africa", "AS": "Asia", "EU": "Europe", "NA": "North America", "OC": "Oceania", "SA": "South America"}


def _lookup(icao: str) -> Optional[tuple]:
    code = (icao or "").strip().upper()
    if len(code) != 4 or not code.isalpha():          # pseudo-codes for strips and heliports ("K2W5", "XS12") aren't placed
        return None
    for n in range(min(_LONGEST, len(code)), 0, -1):
        hit = _RAW.get(code[:n])
        if hit:
            return hit
    return None


def country(icao: str) -> Optional[str]:
    """The ISO country code of the airport with this ICAO code (EGLL -> GB), or None when it can't be told."""
    hit = _lookup(icao)
    return hit[0] if hit else None


def continent(icao: str) -> Optional[str]:
    """The continent of the airport with this ICAO code (EGLL -> EU), or None."""
    hit = _lookup(icao)
    return hit[1] if hit else None
