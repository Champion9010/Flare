"""Reads CHANGELOG.md (Keep a Changelog style) for the in-app "What's new" window."""
from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Optional

from .updater import parse_version


def changelog_path() -> Optional[Path]:
    here = Path(__file__).resolve().parent
    for p in (Path(getattr(sys, "_MEIPASS", here)) / "flare" / "CHANGELOG.md", here / "CHANGELOG.md",
              here.parent / "CHANGELOG.md"):
        if p.is_file():
            return p
    return None


def parse(text: str) -> list[dict]:
    """[{version, date, sections: [{title, items: [{text, level}]}]}], newest first."""
    out: list[dict] = []
    cur: Optional[dict] = None
    sec: Optional[dict] = None
    for line in text.splitlines():
        m = re.match(r"^## \[([^\]]+)\](?:\s*-\s*(\S+))?", line)
        if m:
            cur = {"version": m.group(1), "date": m.group(2), "sections": []}
            out.append(cur)
            sec = None
            continue
        if cur is None:
            continue
        m = re.match(r"^### (.+)", line)
        if m:
            sec = {"title": m.group(1).strip(), "items": []}
            cur["sections"].append(sec)
            continue
        m = re.match(r"^(\s*)[-*] (.+)", line)
        if m and sec is not None:
            sec["items"].append({"text": m.group(2).strip(), "level": len(m.group(1)) // 2})
        elif sec is not None and sec["items"] and line.startswith("  ") and line.strip():
            sec["items"][-1]["text"] += " " + line.strip()    # wrapped text continues the bullet
    return out


def load() -> list[dict]:
    p = changelog_path()
    return parse(p.read_text(encoding="utf-8")) if p else []


def since(entries: list[dict], last_seen: Optional[str], current: str) -> list[dict]:
    """Entries newer than last_seen, up to and including the current version."""
    lo = parse_version(last_seen) if last_seen else (0,)
    hi = parse_version(current)
    if last_seen and lo[0] == 0 and hi[0] >= 1:
        # last seen before the numbering restarted at 1.0 (one version per day): the renumbered history
        # would all look new, so show only this version's entry
        return [e for e in entries if parse_version(e["version"]) == hi]
    return [e for e in entries if lo < parse_version(e["version"]) <= hi]


def section_markdown(version: str, text: str) -> str:
    """The body of one version's section, for GitHub release notes."""
    m = re.search(rf"^## \[{re.escape(version)}\].*?$\n(.*?)(?=^## \[|\Z)", text, re.M | re.S)
    return m.group(1).strip() if m else ""
