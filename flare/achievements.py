"""Achievements (badges) earned from the logbook.

Badges are derived from the stored landings and departures: on start-up the
whole history is replayed in order (so existing logbooks earn badges straight
away), and every new report is fed in as it is saved. Unlocks are stored with
the report that earned them.

There are three kinds:
- one-off badges (BADGES), earned once: a greaser, a perfect flight…
- milestone badges (MILESTONES) with levels: landings, airports, countries, a
  daily streak… Each level is stored as its own unlock ("landings:3").
- event badges (EVENTS), only earnable while the event runs and kept for good.
"""
from __future__ import annotations

import logging
import threading
from datetime import date, timedelta
from dataclasses import asdict, dataclass
from typing import Callable, Optional

from .countries import continent, country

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

TIERS = ("bronze", "silver", "gold", "platinum")


@dataclass(frozen=True)
class Milestone:
    """A badge with levels: level n is reached at levels[n - 1]."""
    id: str
    name: str
    icon: str
    one: str                      # the description of a level of 1 ("Log your first landing")
    many: str                     # of the others, with {n} for the number ("Log {n} landings")
    levels: tuple

    def tier(self, level: int) -> str:
        """Bronze for the first third of the levels, then silver and gold; the top level is platinum."""
        if level >= len(self.levels):
            return "platinum"
        return TIERS[min(2, 3 * (level - 1) // max(1, len(self.levels) - 1))]

    def desc(self, level: int) -> str:
        n = self.levels[level - 1]
        return self.one if n == 1 else self.many.replace("{n}", f"{n:,}")


M = Milestone
MILESTONES: list[Milestone] = [
    M("landings", "Landings", "🛬", "Log your first landing", "Log {n} landings", (1, 10, 50, 100, 250, 500, 1000)),
    M("departures", "Departures", "🛫", "Log your first departure", "Log {n} departures", (1, 10, 25, 100, 250, 500)),
    M("airports", "Airports", "🗺️", "Land at an airport", "Land at {n} different airports", (5, 10, 25, 50, 100, 250, 500)),
    M("countries", "Countries", "🌍", "Land in a country", "Land in {n} different countries", (2, 5, 10, 25, 50, 100, 150)),
    M("continents", "Continents", "🧭", "Land on a continent", "Land on {n} continents", (2, 3, 4, 5, 6)),
    M("types", "Aircraft types", "🧰", "Land an aircraft", "Land {n} different aircraft types", (2, 5, 10, 20, 40)),
    M("streak", "Daily streak", "📅", "Land on a day", "Land on {n} days in a row", (3, 7, 14, 30, 60, 100, 365)),
    M("smooth_count", "Smooth landings", "☁️", "Land at 150 fpm or softer", "Land at 150 fpm or softer {n} times",
      (5, 25, 100, 250, 500, 1000)),
    M("days", "Days flown", "🗓️", "Land on a day", "Land on {n} different days", (5, 25, 50, 100, 250, 500)),
]
MS_BY_ID = {m.id: m for m in MILESTONES}
LEVEL_COUNT = sum(len(m.levels) for m in MILESTONES)


@dataclass(frozen=True)
class Event:
    """A seasonal badge: land at `airports` different airports in at least `countries` countries between
    `start` and `end` (UTC dates, end not included). It unlocks on the landing that completes it."""
    id: str
    name: str
    icon: str
    desc: str
    start: str
    end: str
    airports: int
    countries: int
    tier: str = "gold"

    def running(self, day: str) -> bool:
        return self.start <= day[:10] < self.end


EVENTS: list[Event] = [
    Event("xmas_2026", "Christmas Delivery Run 2026", "🎅",
          "Deliver presents between 1 December and New Year: land at 12 different airports in at least 4 countries",
          "2026-12-01", "2027-01-01", 12, 4),
]
EV_BY_ID = {e.id: e for e in EVENTS}


def _today() -> str:
    return date.today().isoformat()


def known(uid: str) -> bool:
    """Whether an unlock id is a badge this version of Flare has (retired ones stay in the database)."""
    if ":" in uid:
        mid, _, lv = uid.partition(":")
        return mid in MS_BY_ID and lv.isdigit() and 1 <= int(lv) <= len(MS_BY_ID[mid].levels)
    return uid in BY_ID or uid in EV_BY_ID


def describe(uid: str) -> dict:
    """The badge an unlock id stands for, as the UI shows it."""
    if ":" in uid:
        mid, _, lv = uid.partition(":")
        m, level = MS_BY_ID[mid], int(lv)
        return {"id": uid, "milestone": mid, "level": level, "target": m.levels[level - 1], "name": m.name,
                "desc": m.desc(level), "icon": m.icon, "category": "Milestones", "tier": m.tier(level)}
    if uid in EV_BY_ID:
        e = EV_BY_ID[uid]
        return {"id": uid, "name": e.name, "desc": e.desc, "icon": e.icon, "category": "Events", "tier": e.tier,
                "event": True}
    return asdict(BY_ID[uid])


class Tracker:
    """Replays reports in order and reports which badge conditions each one satisfies."""

    def __init__(self):
        self.landings = 0
        self.departures = 0
        self.butter_run = 0
        self.a_run = 0
        self.clean_run = 0
        self.smooth = 0
        self.scores: list[int] = []
        self.airports: set[str] = set()
        self.countries: set[str] = set()
        self.continents: set[str] = set()
        self.types: set[str] = set()
        self.days: set[str] = set()
        self.day_run = 0                            # days in a row with a landing, ending on last_day
        self.best_day_run = 0
        self.last_day: Optional[str] = None
        self.flight_deps: dict[str, int] = {}       # SimBrief flight id -> departure score
        self.ev_airports: dict[str, set] = {e.id: set() for e in EVENTS}
        self.ev_countries: dict[str, set] = {e.id: set() for e in EVENTS}

    def values(self) -> dict[str, int]:
        """Each milestone's count."""
        return {"landings": self.landings, "departures": self.departures, "airports": len(self.airports),
                "countries": len(self.countries), "continents": len(self.continents), "types": len(self.types),
                "streak": self.best_day_run, "smooth_count": self.smooth, "days": len(self.days)}

    def progress(self) -> dict[str, int]:
        return {"butter_streak_3": self.butter_run, "butter_streak_5": self.butter_run,
                "straight_a": self.a_run, "clean_10": self.clean_run}

    def current_streak(self, today: Optional[str] = None) -> int:
        """The daily streak still alive today: landed today or yesterday."""
        if not self.last_day:
            return 0
        today = today or _today()
        try:
            gap = (date.fromisoformat(today) - date.fromisoformat(self.last_day)).days
        except ValueError:
            return 0
        return self.day_run if gap <= 1 else 0

    def _levels(self, ids: tuple) -> list[str]:
        vals = self.values()
        return [f"{mid}:{i + 1}" for mid in ids for i, n in enumerate(MS_BY_ID[mid].levels) if vals[mid] >= n]

    def process(self, kind: str, rep: dict) -> list[str]:
        return self._departure(rep) if kind == "departure" else self._landing(rep)

    def _day(self, created: str) -> None:
        day = (created or "")[:10]
        try:
            d = date.fromisoformat(day)
        except ValueError:
            return
        self.days.add(day)
        if self.last_day == day:
            return
        prev = date.fromisoformat(self.last_day) if self.last_day else None
        self.day_run = self.day_run + 1 if prev and d - prev == timedelta(days=1) else 1
        self.last_day = day
        self.best_day_run = max(self.best_day_run, self.day_run)

    def _landing(self, r: dict) -> list[str]:
        hit: list[str] = []
        t = r.get("touchdown") or {}
        rw = r.get("runway") or {}
        f = r.get("flight") or {}
        vs = abs(t.get("vs_fpm", 9999))
        score = (r.get("score") or {}).get("total", 0)
        bounces = len(r.get("bounces") or [])
        self.landings += 1
        apt = (rw.get("airport") or "").upper()
        if apt:
            self.airports.add(apt)
            c, cont = country(apt), continent(apt)
            if c and cont:
                self.countries.add(c)
                self.continents.add(cont)
        if r.get("aircraft"):
            self.types.add(r["aircraft"])
        if vs <= 150:
            self.smooth += 1
        self._day(r.get("created_at") or "")
        self.butter_run = self.butter_run + 1 if vs <= 150 else 0
        self.a_run = self.a_run + 1 if score >= 88 else 0
        self.clean_run = self.clean_run + 1 if bounces == 0 else 0
        self.scores.append(score)
        hit += self._levels(("landings", "airports", "countries", "continents", "types", "streak", "smooth_count",
                             "days"))
        for bid, n in self.progress().items():
            target = BY_ID[bid].target
            if target and n >= target:
                hit.append(bid)
        for e in EVENTS:
            if apt and e.running(r.get("created_at") or ""):
                self.ev_airports[e.id].add(apt)
                c = country(apt)
                if c:
                    self.ev_countries[e.id].add(c)
                if len(self.ev_airports[e.id]) >= e.airports and len(self.ev_countries[e.id]) >= e.countries:
                    hit.append(e.id)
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
        hit += self._levels(("departures",))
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
        """Rebuild progress from history; award anything earned before badges existed (or before the badge did:
        an upgrade turns old one-off milestone badges into the levels of the new milestone badges)."""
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

    def earned(self) -> int:
        return sum(1 for uid in self.unlocked if known(uid))

    def total(self, today: Optional[str] = None) -> int:
        """Every badge there is to earn: one-off badges, every milestone level, and the events that are running
        or that you earned."""
        today = today or _today()
        return len(BADGES) + LEVEL_COUNT + sum(1 for e in EVENTS if e.running(today) or e.id in self.unlocked)

    def record(self, kind: str, rep: dict) -> list[dict]:
        """Feed a newly saved report; returns badges unlocked by it."""
        with self._lock:
            new = []
            for bid in self.tracker.process(kind, rep):
                if bid not in self.unlocked:
                    self._unlock(bid, kind, rep)
                    new.append({**describe(bid), **self.unlocked[bid]})
            if new:
                log.info("Badges unlocked: %s", ", ".join(
                    b["name"] + (f" level {b['level']}" if b.get("level") else "") for b in new))
                self.publish("achievement", {"badges": new, "earned": self.earned(), "total": self.total()})
            return new

    def _milestone(self, m: Milestone, value: int) -> dict:
        level = sum(1 for n in m.levels if value >= n)
        nxt = m.levels[level] if level < len(m.levels) else None
        floor = m.levels[level - 1] if level else 0
        return {"id": m.id, "name": m.name, "icon": m.icon, "category": "Milestones", "value": value,
                "level": level, "levels": list(m.levels), "max_level": len(m.levels),
                "tier": m.tier(level) if level else "bronze", "next": nxt,
                "next_desc": m.desc(level + 1) if nxt else None, "desc": m.desc(max(level, 1)),
                "one": m.one, "many": m.many,
                "progress": None if nxt is None else round((value - floor) / (nxt - floor), 3),
                "unlocks": [{"level": i + 1, "target": n, "tier": m.tier(i + 1),
                             **{k: (self.unlocked.get(f"{m.id}:{i + 1}") or {}).get(k)
                                for k in ("unlocked_at", "ev_type", "ev_id")}}
                            for i, n in enumerate(m.levels)]}

    def _event(self, e: Event, today: str) -> dict:
        u = self.unlocked.get(e.id) or {}
        aps, cs = self.tracker.ev_airports[e.id], self.tracker.ev_countries[e.id]
        return {"id": e.id, "name": e.name, "icon": e.icon, "desc": e.desc, "tier": e.tier, "category": "Events",
                "start": e.start, "end": e.end, "running": e.running(today), "upcoming": today < e.start,
                "airports": {"have": len(aps), "need": e.airports, "list": sorted(aps)},
                "countries": {"have": len(cs), "need": e.countries, "list": sorted(cs)},
                "unlocked_at": u.get("unlocked_at"), "ev_type": u.get("ev_type"), "ev_id": u.get("ev_id")}

    def summary(self, today: Optional[str] = None) -> dict:
        today = today or _today()
        prog = self.tracker.progress()
        items = []
        for b in BADGES:
            u = self.unlocked.get(b.id)
            items.append({**asdict(b), "unlocked_at": u and u["unlocked_at"], "ev_type": u and u["ev_type"],
                          "ev_id": u and u["ev_id"],
                          "progress": min(prog.get(b.id, 0), b.target) if b.target else None})
        vals = self.tracker.values()
        return {"earned": self.earned(), "total": self.total(today), "items": items,
                "milestones": [self._milestone(m, vals[m.id]) for m in MILESTONES],
                "events": [self._event(e, today) for e in EVENTS if e.running(today) or e.id in self.unlocked],
                "streak": {"current": self.tracker.current_streak(today), "best": self.tracker.best_day_run,
                           "last_day": self.tracker.last_day}}

    def for_report(self, kind: str, rid: int) -> list[dict]:
        return [{**describe(u["id"]), **u} for u in self.unlocked.values()
                if u["ev_type"] == kind and u["ev_id"] == rid and known(u["id"])]
