"""One version per day: 1.2 -> 1.3 on a new day, 1.3 -> 1.3.1 for another release the same day."""
import datetime as dt
import importlib.util
from pathlib import Path

from flare import __version__
from flare.changelog import load, since
from flare.updater import is_newer

spec = importlib.util.spec_from_file_location("release_version", Path(__file__).parent.parent / "tools" / "release_version.py")
rv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rv)
DAY = dt.date(2026, 12, 1)


def test_next_version():
    assert rv.next_version(DAY, "1.2", "2026-11-30", {"1.2"}) == "1.3"                 # a new day
    assert rv.next_version(DAY, "1.2", "2026-11-30", {"1.2.0"}) == "1.3"               # tag written as v1.2.0
    assert rv.next_version(DAY, "1.3", "2026-12-01", set()) == "1.3"                   # not released yet: keep it
    assert rv.next_version(DAY, "1.3", "2026-12-01", {"1.3"}) == "1.3.1"               # same day again
    assert rv.next_version(DAY, "1.3.1", "2026-12-01", {"1.3", "1.3.1"}) == "1.3.2"
    assert rv.next_version(DAY, "1.3.2", "2026-11-30", {"1.3.2"}) == "1.4"


def test_new_numbers_update_old_installs():
    assert is_newer("1.2", "0.32.2") and is_newer("1.0", "0.99.9")
    assert is_newer("1.2.1", "1.2") and is_newer("1.3", "1.2.9") and is_newer("1.10", "1.9")
    assert not is_newer("1.2", "1.2.0")


def test_changelog_has_one_entry_per_day_and_matches_the_version():
    entries = load()
    dates = [e["date"] for e in entries]
    assert len(dates) == len(set(dates))
    assert entries[0]["version"] == __version__
    assert [e["version"] for e in entries[-2:]] == ["1.1", "1.0"]                      # the restart: one per day
    assert all(e["version"].split(".")[0] == "1" for e in entries)
    assert dates == sorted(dates, reverse=True)


def test_whats_new_after_switching_from_old_numbers():
    entries = [{"version": "1.2"}, {"version": "1.1"}, {"version": "1.0"}]
    assert [e["version"] for e in since(entries, "0.32.2", "1.2")] == ["1.2"]
    assert [e["version"] for e in since(entries, "1.0", "1.2")] == ["1.2", "1.1"]
    assert [e["version"] for e in since(entries, None, "1.2")] == ["1.2", "1.1", "1.0"]
    assert since(entries, "1.2", "1.2") == []


def test_set_version_renames_todays_entry(tmp_path, monkeypatch):
    (tmp_path / "flare").mkdir()
    (tmp_path / "pyproject.toml").write_text('[project]\nversion = "1.3"\n')
    (tmp_path / "flare" / "__init__.py").write_text('__version__ = "1.3"\n')
    (tmp_path / "CHANGELOG.md").write_text("# Changelog\n\n## [1.3] - 2026-12-01\n\n### Added\n- A\n")
    monkeypatch.setattr(rv, "ROOT", tmp_path)
    rv.set_version("1.3.1", DAY)
    assert "## [1.3.1] - 2026-12-01\n\n### Added\n- A" in (tmp_path / "CHANGELOG.md").read_text()
    assert 'version = "1.3.1"' in (tmp_path / "pyproject.toml").read_text()
    rv.set_version("1.4", dt.date(2026, 12, 2))
    text = (tmp_path / "CHANGELOG.md").read_text()
    assert text.index("## [1.4] - 2026-12-02") < text.index("## [1.3.1]")
