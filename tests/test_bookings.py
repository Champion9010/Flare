"""VATSIM's booked ATC positions: due on within 2 hours, not online yet."""
import datetime as dt

from flare.networks import VatSpy, normalise_bookings

DAT = "[Airports]\nLHBP|Budapest|47.43|19.26|BUD|LHCC|0\n[FIRs]\nLHCC|Budapest|LHCC|\n"


def ts(h, m):
    return dt.datetime(2026, 12, 11, h, m, tzinfo=dt.timezone.utc).timestamp()


def test_due_soon_and_not_online():
    data = [
        {"callsign": "LHBP_APP", "start": "2026-12-11 17:45:00", "end": "2026-12-11 20:00:00", "type": "booking"},
        {"callsign": "LHBP_TWR", "start": "2026-12-11 19:30:00", "end": "2026-12-11 21:00:00"},   # too far ahead
        {"callsign": "LHBP_DEL", "start": "2026-12-11 19:00:00", "end": "2026-12-11 21:00:00"},   # 1 h 40 ahead: shown
        {"callsign": "LHCC_CTR", "start": "2026-12-11 16:00:00", "end": "2026-12-11 18:00:00"},   # already online
        {"callsign": "LHBP_GND", "start": "2026-12-11 15:00:00", "end": "2026-12-11 17:00:00"},   # over
        {"callsign": "LHBP_TWR_X", "start": "bad", "end": "2026-12-11 21:00:00"},
    ]
    out = normalise_bookings(data, VatSpy(DAT), {"LHCC_CTR"}, ts(17, 20))
    assert [a["callsign"] for a in out] == ["LHBP_APP", "LHBP_DEL"]
    a = out[0]
    assert a["booked"] and a["start"] == "2026-12-11T17:45:00Z" and a["end"] == "2026-12-11T20:00:00Z"
    assert a["kind"] == "APP" and a["lat"] == 47.43


def test_late_booking_still_shows_until_it_ends():
    data = [{"callsign": "LHBP_APP", "start": "2026-12-11T17:00:00Z", "end": "2026-12-11T20:00:00Z"}]
    assert normalise_bookings(data, VatSpy(DAT), set(), ts(18, 0))
    assert normalise_bookings("nonsense", VatSpy(DAT), set(), ts(18, 0)) == []
