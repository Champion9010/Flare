"""Airline names from ICAO airline codes (the first three letters of a callsign such as BAW123)."""
from __future__ import annotations

import re

NAMES = {
    "AAL": "American Airlines", "ACA": "Air Canada", "AFR": "Air France", "AIC": "Air India", "ANA": "All Nippon Airways",
    "ANZ": "Air New Zealand", "ASA": "Alaska Airlines", "AUA": "Austrian Airlines", "AUR": "Aurigny", "AZA": "ITA Airways",
    "ITY": "ITA Airways", "BAW": "British Airways", "BCY": "BA CityFlyer", "BEL": "Brussels Airlines", "BEE": "Flybe",
    "CAL": "China Airlines", "CCA": "Air China", "CES": "China Eastern", "CFE": "BA CityFlyer", "CPA": "Cathay Pacific",
    "CSN": "China Southern", "DAL": "Delta Air Lines", "DLH": "Lufthansa", "EIN": "Aer Lingus", "EJU": "easyJet Europe",
    "EZS": "easyJet Switzerland", "EZY": "easyJet", "ETD": "Etihad Airways", "ETH": "Ethiopian Airlines",
    "EWG": "Eurowings", "EXS": "Jet2", "FDX": "FedEx", "FIN": "Finnair", "IBE": "Iberia", "ICE": "Icelandair",
    "JAL": "Japan Airlines", "JBU": "JetBlue", "KAL": "Korean Air", "KLM": "KLM", "LOG": "Loganair", "LOT": "LOT Polish Airlines",
    "MSR": "EgyptAir", "NAX": "Norwegian", "NOZ": "Norwegian", "NSZ": "Norwegian", "QFA": "Qantas", "QTR": "Qatar Airways",
    "RYR": "Ryanair", "RUK": "Ryanair UK", "SAS": "SAS", "SHT": "British Airways Shuttle", "SIA": "Singapore Airlines",
    "SWA": "Southwest Airlines", "SWR": "Swiss", "TAP": "TAP Air Portugal", "THY": "Turkish Airlines", "TOM": "TUI",
    "TRA": "Transavia", "TVF": "Transavia France", "UAE": "Emirates", "UAL": "United Airlines", "UPS": "UPS",
    "VIR": "Virgin Atlantic", "VLG": "Vueling", "VOE": "Volotea", "WJA": "WestJet", "WZZ": "Wizz Air", "WUK": "Wizz Air UK",
    "BTI": "airBaltic", "SXS": "SunExpress", "CTN": "Croatia Airlines", "AEE": "Aegean Airlines", "SVA": "Saudia",
    "GLO": "GOL", "TAM": "LATAM Brasil", "LAN": "LATAM", "AMX": "Aeroméxico", "AVA": "Avianca", "ASL": "ASL Airlines",
}


def airline_name(code_or_callsign: str, known_only: bool = False) -> str:
    """'BAW' or 'BAW123' -> 'British Airways'. Unknown codes come back as the code, or '' with known_only."""
    m = re.match(r"[A-Z]{3}", str(code_or_callsign or "").strip().upper())
    if not m:
        return ""
    return NAMES.get(m.group(0), "" if known_only else m.group(0))
