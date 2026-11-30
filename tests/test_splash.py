import json

from flare.app import AppContext, Settings
from flare.gui import startup


class FakeUpdater:
    def __init__(self, exe=True, available=False, install_ok=True):
        self.exe_path = "Flare.exe" if exe else None
        self.state = {"status": "idle", "progress": 0.0, "latest": None}
        self.available, self.install_ok, self.installed = available, install_ok, False
        self.listeners = []
        self.seen = []

    def check(self, auto_download=False):
        self.seen.append(self.app.startup["text"])
        self.state.update(status="available" if self.available else "up_to_date", latest="9.9.9" if self.available else None)
        return self.state

    def download(self):
        self.seen.append(self.app.startup["text"])
        self.state.update(status="ready", progress=1.0)

    def install_and_restart(self):
        self.installed = True
        return self.install_ok


def run(tmp_path, up):
    app = AppContext(tmp_path, up, Settings(tmp_path / "s.json"))
    up.app = app
    seen, shown, closed, quit_ = [], [], [], []
    app.quit = lambda: quit_.append(1)
    startup(app, lambda: shown.append(1), lambda: closed.append(1), sleep=lambda s: seen.append(dict(app.startup)))
    return app, seen + [{"text": x} for x in up.seen], shown, closed, quit_


def test_launch_screen_without_update(tmp_path):
    app, seen, shown, closed, quit_ = run(tmp_path, FakeUpdater())
    texts = [s["text"] for s in seen]
    assert texts[0] == "Launching…" and "Checking for updates…" in texts and app.startup["text"] == "Ready"
    assert shown and closed and not quit_


def test_launch_screen_installs_update_and_restarts(tmp_path):
    up = FakeUpdater(available=True)
    app, seen, shown, closed, quit_ = run(tmp_path, up)
    assert any("Downloading Flare 9.9.9" in s["text"] for s in seen) and up.installed
    assert quit_ and not shown                                   # the new version opens instead


def test_launch_screen_skips_updates_when_not_exe(tmp_path):
    app, seen, shown, closed, quit_ = run(tmp_path, FakeUpdater(exe=False))
    assert all("update" not in s["text"].lower() for s in seen) and shown
