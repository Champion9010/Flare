"""Achievements (badges) earned from the logbook.

Badges are derived from the stored landings and departures: on start-up the
whole history is replayed in order (so existing logbooks earn badges straight
away), and every new report is fed in as it is saved. Unlocks are stored with
the report that earned them.
"""
from __future__ import annotations

import logging
import threading
from collections import Counter
from dataclasses import asdict, dataclass
from typing import Callable, Optional

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Badge:
    id: str
    name: str
    desc: str
    icon: str
    category: str
    tier: str                     # bronze | silver | gold | platinum
    target: Optional[int] = None  # for progress bars


B = Badge
BADGES: list[Badge] = [
    # ---- milestones
    B("first_landing", "Wheels Down", "Log your first landing", "🛬", "Milestones", "bronze", 1),
    B("landings_10", "Regular", "Log 10 landings", "🔟", "Milestones", "bronze", 10),
    B("landings_50", "Frequent Flyer", "Log 50 landings", "✈️", "Milestones", "silver", 50),
    B("landings_100", "Centurion", "Log 100 landings", "💯", "Milestones", "gold", 100),
    B("landings_250", "Veteran", "Log 250 landings", "🎖️", "Milestones", "platinum", 250),
    B("first_departure", "Wheels Up", "Log your first departure", "🛫", "Milestones", "bronze", 1),
    B("departures_25", "Departure Regular", "Log 25 departures", "📈", "Milestones", "silver", 25),
    # ---- landing skill
    B("smooth", "Smooth Operator", "Land at 200 fpm or softer", "🙂", "Landing skill", "bronze"),
    B("butter", "Butter", "Land at 100 fpm or softer", "🧈", "Landing skill", "silver"),
    B("greaser", "Greaser", "Land at 60 fpm or softer with no bounce", "🪶", "Landing skill", "gold"),
    B("perfect_landing", "Perfect Landing", "Score 95 or more on a landing", "🏆", "Landing skill", "gold"),
    B("on_the_line", "On the Line", "Touch down within 3 ft of the centerline", "🎯", "Landing skill", "silver"),
    B("bullseye", "Bullseye", "Touch down 900–1,300 ft past the threshold and within 5 ft of the centerline",
      "🔴", "Landing skill", "gold"),
    B("by_the_book", "By the Book", "Stable at 1,000 and 500 ft and score 85+", "📘", "Landing skill", "silver"),
    B("no_float", "No Float", "Touch down within 6 s of crossing 50 ft and score 80+", "⏱️", "Landing skill", "silver"),
    B("crosswind_15", "Crosswind Pro", "Land with 15+ kt of crosswind and score 80+", "🌬️", "Landing skill", "silver"),
    B("crosswind_25", "Crosswind Master", "Land with 25+ kt of crosswind, no bounce, 300 fpm or softer",
      "🌪️", "Landing skill", "platinum"),
    B("gust_buster", "Gust Buster", "Land in gusts of 10+ kt over the mean wind and score 80+", "🌀", "Landing skill",
      "gold"),
    B("tailwind", "Tailwind Tamer", "Land with 10+ kt of tailwind and score 75+", "💨", "Landing skill", "silver"),
    # ---- streaks
    B("butter_streak_3", "Butter Streak", "3 landings in a row at 150 fpm or softer", "🔥", "Streaks", "silver", 3),
    B("butter_streak_5", "Butter Machine", "5 landings in a row at 150 fpm or softer", "⚡", "Streaks", "gold", 5),
    B("straight_a", "Straight A's", "5 landings in a row graded A or better", "🅰️", "Streaks", "gold", 5),
    B("clean_10", "Clean Sheet", "10 landings in a row without a bounce", "🧼", "Streaks", "silver", 10),
    B("improver", "Getting Better", "Average score of your last 10 landings is 10+ points above the 10 before",
      "📊", "Streaks", "silver"),
    # ---- departures
    B("textbook_rotation", "Textbook Rotation", "Rotate at 2–3°/s with no more than 10° pitch at liftoff",
      "📐", "Departures", "silver"),
    B("on_rails", "On Rails", "Stay within 5 ft of the centerline for the whole takeoff roll", "🛤️", "Departures", "silver"),
    B("perfect_departure", "Flawless Departure", "Score 95 or more on a departure", "🌟", "Departures", "gold"),
    B("positive_rate", "Positive Rate, Gear Up", "Gear up within 5 s of liftoff", "⬆️", "Departures", "bronze"),
    B("short_cut", "Short Cut", "Make an intersection departure", "✂️", "Departures", "bronze"),
    # ---- explorer & planning
    B("airports_10", "Globetrotter", "Land at 10 different airports", "🌍", "Explorer", "silver", 10),
    B("airports_25", "World Tour", "Land at 25 different airports", "🗺️", "Explorer", "gold", 25),
    B("types_5", "Type Rated", "Land 5 different aircraft", "🧰", "Explorer", "silver", 5),
    B("as_filed", "As Filed", "Land at your SimBrief destination on the planned runway", "📋", "Explorer", "bronze"),
    B("gate_to_gate", "Gate to Gate", "Depart and land on the same SimBrief flight, at its destination",
      "🧳", "Explorer", "silver"),
    B("perfect_flight", "Perfect Flight", "Score 90+ on both the departure and landing of one flight",
      "👑", "Explorer", "platinum"),
    B("diversion", "Diversion", "Land at your planned alternate", "↪️", "Explorer", "bronze"),
    # ---- just for fun
    B("kangaroo", "Kangaroo", "Bounce twice or more on one landing", "🦘", "Just for fun", "bronze"),
    B("inspection", "Inspection Required", "Land harder than 600 fpm", "🔧", "Just for fun", "bronze"),
    B("tail_scraper", "Tail Scraper", "More than 12° of pitch at liftoff", "🪛", "Just for fun", "bronze"),
]
BY_ID = {b.id: b for b in BADGES}


class Tracker:
    """Replays reports in order and reports which badge conditions each one satisfies."""

    def __init__(self):
        self.landings = 0
        self.departures = 0
        self.butter_run = 0
        self.a_run = 0
        self.clean_run = 0
        self.scores: list[int] = []
        self.airports: set[str] = set()
        self.types: set[str] = set()
        self.flight_deps: dict[str, int] = {}       # SimBrief flight id -> departure score

    def progress(self) -> dict[str, int]:
        return {"first_landing": self.landings, "landings_10": self.landings, "landings_50": self.landings,
                "landings_100": self.landings, "landings_250": self.landings,
                "first_departure": self.departures, "departures_25": self.departures,
                "butter_streak_3": self.butter_run, "butter_streak_5": self.butter_run,
                "straight_a": self.a_run, "clean_10": self.clean_run,
                "airports_10": len(self.airports), "airports_25": len(self.airports),
                "types_5": len(self.types)}

    def process(self, kind: str, rep: dict) -> list[str]:
        return self._departure(rep) if kind == "departure" else self._landing(rep)

    def _landing(self, r: dict) -> list[str]:
        hit: list[str] = []
        t = r.get("touchdown") or {}
        rw = r.get("runway") or {}
        f = r.get("flight") or {}
        vs = abs(t.get("vs_fpm", 9999))
        score = (r.get("score") or {}).get("total", 0)
        bounces = len(r.get("bounces") or [])
        self.landings += 1
        if rw.get("airport"):
            self.airports.add(rw["airport"])
        if r.get("aircraft"):
            self.types.add(r["aircraft"])
        self.butter_run = self.butter_run + 1 if vs <= 150 else 0
        self.a_run = self.a_run + 1 if score >= 88 else 0
        self.clean_run = self.clean_run + 1 if bounces == 0 else 0
        self.scores.append(score)
        for bid, n in self.progress().items():
            if BY_ID[bid].target and n >= BY_ID[bid].target and bid not in ("first_departure", "departures_25"):
                hit.append(bid)
        if vs <= 200:
            hit.append("smooth")
        if vs <= 100:
            hit.append("butter")
        if vs <= 60 and bounces == 0:
            hit.append("greaser")
        if score >= 95:
            hit.append("perfect_landing")
        if rw and abs(rw.get("centerline_offset_ft", 99)) <= 3:
            hit.append("on_the_line")
        if rw and 900 <= rw.get("touchdown_distance_ft", -1) <= 1300 and abs(rw.get("centerline_offset_ft", 99)) <= 5:
            hit.append("bullseye")
        gates = (r.get("approach") or {}).get("gates") or []
        if len(gates) == 2 and all(g.get("reached") and g.get("stable") for g in gates) and score >= 85:
            hit.append("by_the_book")
        fl = r.get("flare") or {}
        if fl.get("time_from_50ft_s") is not None and fl["time_from_50ft_s"] <= 6 and score >= 80:
            hit.append("no_float")
        xw, hw = abs(t.get("crosswind_kt", 0)), t.get("headwind_kt", 0)
        if xw >= 15 and score >= 80:
            hit.append("crosswind_15")
        if xw >= 25 and bounces == 0 and vs <= 300:
            hit.append("crosswind_25")
        wx = r.get("weather") or {}
        if (wx.get("gust_spread_kt") or 0) >= 10 and score >= 80:
            hit.append("gust_buster")
        if hw <= -10 and score >= 75:
            hit.append("tailwind")
        if len(self.scores) >= 20:
            last, before = self.scores[-10:], self.scores[-20:-10]
            if sum(last) / 10 - sum(before) / 10 >= 10:
                hit.append("improver")
        if f.get("at_destination") and f.get("planned_runway_used"):
            hit.append("as_filed")
        if f.get("at_alternate"):
            hit.append("diversion")
        if f.get("id") and f.get("at_destination") and f["id"] in self.flight_deps:
            hit.append("gate_to_gate")
            if self.flight_deps[f["id"]] >= 90 and score >= 90:
                hit.append("perfect_flight")
        if bounces >= 2:
            hit.append("kangaroo")
        if vs > 600:
            hit.append("inspection")
        return hit

    def _departure(self, r: dict) -> list[str]:
        hit: list[str] = []
        rot = r.get("rotation") or {}
        rw = r.get("runway") or {}
        cl = r.get("climb") or {}
        f = r.get("flight") or {}
        score = (r.get("score") or {}).get("total", 0)
        self.departures += 1
        if f.get("id"):
            self.flight_deps[f["id"]] = score
        if self.departures >= 1:
            hit.append("first_departure")
        if self.departures >= 25:
            hit.append("departures_25")
        rate, pitch = rot.get("rotation_rate_dps"), rot.get("pitch_at_liftoff_deg", 0)
        if rate is not None and 2.0 <= rate <= 3.0 and pitch <= 10:
            hit.append("textbook_rotation")
        if rw and rw.get("max_centerline_dev_ft", 99) <= 5:
            hit.append("on_rails")
        if score >= 95:
            hit.append("perfect_departure")
        if cl.get("gear_up_s") is not None and cl["gear_up_s"] <= 5:
            hit.append("positive_rate")
        if rw.get("intersection_departure"):
            hit.append("short_cut")
        if pitch > 12:
            hit.append("tail_scraper")
        return hit


class Achievements:
    """Keeps the tracker in sync with the logbook and stores unlocks."""

    def __init__(self, logbook, publish: Optional[Callable[[str, dict], None]] = None):
        self.logbook = logbook
        self.publish = publish or (lambda ev, data: None)
        self.tracker = Tracker()
        self._lock = threading.Lock()
        self.unlocked: dict[str, dict] = {r["id"]: r for r in logbook.list_achievements()}
        self._replay()

    def _replay(self) -> None:
        """Rebuild progress from history; award anything earned before badges existed."""
        backfill = 0
        for kind, rep in self.logbook.history_for_achievements():
            for bid in self.tracker.process(kind, rep):
                if bid not in self.unlocked:
                    self._unlock(bid, kind, rep)
                    backfill += 1
        if backfill:
            log.info("Awarded %d badges from existing logbook history", backfill)

    def _unlock(self, bid: str, kind: str, rep: dict) -> dict:
        row = {"id": bid, "unlocked_at": rep.get("created_at"), "ev_type": kind, "ev_id": rep.get("id")}
        self.logbook.add_achievement(row)
        self.unlocked[bid] = row
        return row

    def record(self, kind: str, rep: dict) -> list[dict]:
        """Feed a newly saved report; returns badges unlocked by it."""
        with self._lock:
            new = []
            for bid in self.tracker.process(kind, rep):
                if bid not in self.unlocked:
                    self._unlock(bid, kind, rep)
                    new.append({**asdict(BY_ID[bid]), **self.unlocked[bid]})
            if new:
                log.info("Badges unlocked: %s", ", ".join(b["name"] for b in new))
                self.publish("achievement", {"badges": new, "earned": len(self.unlocked), "total": len(BADGES)})
            return new

    def summary(self) -> dict:
        prog = self.tracker.progress()
        items = []
        for b in BADGES:
            u = self.unlocked.get(b.id)
            items.append({**asdict(b), "unlocked_at": u and u["unlocked_at"], "ev_type": u and u["ev_type"],
                          "ev_id": u and u["ev_id"],
                          "progress": min(prog.get(b.id, 0), b.target) if b.target else None})
        return {"earned": len(self.unlocked), "total": len(BADGES), "items": items}

    def for_report(self, kind: str, rid: int) -> list[dict]:
        return [{**asdict(BY_ID[u["id"]]), **u} for u in self.unlocked.values()
                if u["ev_type"] == kind and u["ev_id"] == rid and u["id"] in BY_ID]
