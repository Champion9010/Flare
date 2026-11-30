"""Set the version and changelog heading before a release.

One version per day. A new day bumps the minor number (1.2 -> 1.3) and starts that day's CHANGELOG.md
entry. Another release on the same day bumps the patch number (1.3 -> 1.3.1 -> 1.3.2) and renames that
day's entry to the new version, so each day keeps a single entry (add your items under it).

    python tools/release_version.py            # set the version for today's release
    python tools/release_version.py --check    # only print it
"""
from __future__ import annotations

import argparse
import datetime as dt
import re
import subprocess
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parent.parent
HEADING = re.compile(r"(?m)^## \[([^\]]+)\] - (\S+)$")


def released_tags() -> set[str]:
    out = ""
    for cmd in (["git", "tag", "--list", "v*"], ["git", "ls-remote", "--tags", "origin"]):
        try:
            out += subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=30).stdout
        except (OSError, subprocess.SubprocessError):
            pass
    return set(re.findall(r"v(\d+(?:\.\d+)+)", out))


def _parts(v: str) -> list[int]:
    p = [int(x) for x in v.split(".")]
    return (p + [0, 0, 0])[:3]


def _fmt(major: int, minor: int, patch: int) -> str:
    return f"{major}.{minor}" + (f".{patch}" if patch else "")


def _released(v: str, released: set[str]) -> bool:
    major, minor, patch = _parts(v)
    return v in released or (not patch and f"{major}.{minor}.0" in released)


def next_version(today: dt.date, current: str, last_entry_date: Optional[str], released: set[str]) -> str:
    """The version for a release today, given the current version and the date of the newest changelog entry."""
    if not _released(current, released):
        return current                                     # this version hasn't shipped yet: keep it
    major, minor, patch = _parts(current)
    if last_entry_date == today.isoformat():
        return _fmt(major, minor, patch + 1)               # another release today
    return _fmt(major, minor + 1, 0)                        # a new day


def set_version(v: str, today: dt.date) -> None:
    for path, pat, rep in (("pyproject.toml", r'(?m)^version = ".*"', f'version = "{v}"'),
                           ("flare/__init__.py", r'__version__ = ".*"', f'__version__ = "{v}"')):
        p = ROOT / path
        p.write_text(re.sub(pat, rep, p.read_text(encoding="utf-8"), count=1), encoding="utf-8")
    p = ROOT / "CHANGELOG.md"
    text = p.read_text(encoding="utf-8")
    date = today.isoformat()
    m = HEADING.search(text)
    if m and m.group(2) == date:                           # today's entry exists: give it the new version
        text = text[:m.start()] + f"## [{v}] - {date}" + text[m.end():]
    else:                                                  # first release today: start the day's entry
        at = m.start() if m else len(text)
        text = text[:at] + f"## [{v}] - {date}\n\n### Added\n- \n\n" + text[at:]
    p.write_text(text, encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="only print the version")
    ap.add_argument("--date", type=dt.date.fromisoformat, default=dt.date.today(), help="release day (default today)")
    a = ap.parse_args()
    current = re.search(r'__version__ = "(.+)"', (ROOT / "flare/__init__.py").read_text()).group(1)
    m = HEADING.search((ROOT / "CHANGELOG.md").read_text(encoding="utf-8"))
    v = next_version(a.date, current, m.group(2) if m else None, released_tags())
    if not a.check:
        set_version(v, a.date)
    print(v)


if __name__ == "__main__":
    main()
