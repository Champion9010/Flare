"""What Discord shows for each moment of a flight."""
import time
from types import SimpleNamespace

from flare import discord
from flare.discord import DiscordPresence, phase_text


def _s(**kw):
    d = dict(on_ground=False, gs_kt=250, alt_ft=35000, agl_ft=34000, vs_fpm=0, ias_kt=260, engines_running=True,
             aircraft="Fenix A320")
    d.update(kw)
    return SimpleNamespace(**d)


def test_phase_text():
    assert phase_text(None) == "Getting ready"
    assert phase_text(_s(on_ground=True, gs_kt=0)) == "At the gate"
    assert phase_text(_s(on_ground=True, gs_kt=20)) == "Taxiing"
    assert phase_text(_s(on_ground=True, gs_kt=120)) == "Taking off"
    assert phase_text(_s(vs_fpm=2000, alt_ft=12000)) == "Climbing · 12,000 ft"
    assert phase_text(_s(vs_fpm=-1500, alt_ft=24000)) == "Descending · FL240"
    assert phase_text(_s()) == "Cruising · FL350 · 250 kt"
    assert phase_text(_s(agl_ft=1500, alt_ft=1600, vs_fpm=-700, ias_kt=139.6)) == "On approach · 140 kt"
    landed = {"fpm": -218, "grade": "A", "at": time.time()}
    assert phase_text(_s(on_ground=True, gs_kt=10), landed) == "Landed -218 fpm · A"
    assert phase_text(_s(on_ground=True, gs_kt=10), {**landed, "at": time.time() - 3600}) == "Taxiing"


def _presence(sample=None, report=None, plan=None, age=0):
    eng = SimpleNamespace(last_sample=sample, last_sample_wall=time.time() - age, last_report=report)
    return DiscordPresence({"discord": True}, eng, lambda: plan)


def test_idle_without_sim_or_when_parked():
    assert _presence().activity()["details"] == "Idle"
    assert _presence(_s(), age=120).activity()["state"] == "Between flights"   # sim stopped sending
    a = _presence(_s(on_ground=True, gs_kt=0, engines_running=False)).activity()
    assert a["details"] == "Idle" and a["state"] == "Parked at the gate"


def test_flying_shows_plan_and_keeps_its_clock():
    p = _presence(_s(), plan={"callsign": "BAW123", "origin": "EGLL", "destination": "LFPG", "aircraft": "A320"})
    a = p.activity()
    assert a["details"] == "BAW123 · EGLL → LFPG" and a["state"].startswith("Cruising")
    assert a["assets"]["large_text"] == "A320 · Flare"
    start = a["timestamps"]["start"]
    assert p.activity()["timestamps"]["start"] == start
    assert _presence(_s()).activity()["details"] == "Flying the Fenix A320"


def test_landing_report_shows_after_touchdown():
    rep = {"id": 7, "kind": "full_stop", "touchdown": {"vs_fpm": -143}, "score": {"grade": "A+"}}
    p = _presence(_s(on_ground=True, gs_kt=15, engines_running=True), report=rep)
    assert p.activity()["state"] == "Landed -143 fpm · A+"
    takeoff = {"id": 8, "kind": "departure", "score": {"grade": "B"}}
    assert _presence(_s(on_ground=True, gs_kt=15), report=takeoff).activity()["state"] == "Taxiing"


def test_client_id_must_be_numeric(monkeypatch):
    monkeypatch.setenv("FLARE_DISCORD_ID", "not-a-number")
    assert discord.client_id() == ""
    monkeypatch.setenv("FLARE_DISCORD_ID", "123456789")
    assert discord.client_id() == "123456789"
