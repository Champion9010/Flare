"""Self-update from GitHub Releases.

Flow (Windows exe only):
  1. check(): ask the GitHub API for the latest release of the repo.
  2. download(): fetch its Flare.exe into ~/.flare/updates, verify size and
     SHA-256 (GitHub's published asset digest), and record it as pending.
  3. Either the user clicks "Restart to update" (install_and_restart) or the
     update is applied automatically the next time Flare starts
     (apply_pending). A running exe can be renamed on Windows, so the swap is:
     Flare.exe -> Flare.exe.old, new file -> Flare.exe, relaunch, exit.
     The new instance deletes Flare.exe.old as soon as the old one has exited.

Updates never restart the program by themselves, so a flight is never
interrupted.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Callable, Optional

log = logging.getLogger(__name__)

REPO = "Champion9010/Flare"
API = "https://api.github.com"
ASSET_NAME = "Flare.exe"
CHECK_INTERVAL_S = 3600             # hourly, so a release made today shows up while you fly


def parse_version(v: str) -> tuple[int, ...]:
    m = re.match(r"^\s*v?(\d+(?:\.\d+)*)", v or "")
    if not m:
        return (0,)
    parts = [int(x) for x in m.group(1).split(".")]
    while len(parts) > 1 and parts[-1] == 0:
        parts.pop()
    return tuple(parts)


def version_key(v: str) -> tuple:
    """Sortable version: 0.20.0-beta.2 < 0.20.0 < 0.20.1."""
    nums = list(parse_version(v)) + [0] * 3
    m = re.search(r"-[A-Za-z]*\.?(\d*)", v or "")
    pre = (0, int(m.group(1) or 0)) if m else (1, 0)
    return tuple(nums[:4]) + pre


def is_newer(latest: str, current: str) -> bool:
    return version_key(latest) > version_key(current)


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class Updater:
    def __init__(self, current: str, home: Path, exe_path: Optional[Path] = None,
                 repo: str = REPO, api: str = API, asset_name: str = ASSET_NAME,
                 relaunch: Optional[Callable[[Path], None]] = None, site: str = "https://github.com"):
        self.current = current
        self.home = Path(home)
        self.dir = self.home / "updates"
        self.exe_path = Path(exe_path) if exe_path else (
            Path(sys.executable) if getattr(sys, "frozen", False) else None)
        self.repo, self.api, self.asset_name, self.site = repo, api.rstrip("/"), asset_name, site.rstrip("/")
        self._relaunch = relaunch or self._default_relaunch
        self.beta: Callable[[], bool] = lambda: False   # early access (Flare Premium): also offer pre-releases
        self._lock = threading.RLock()
        self.listeners: list[Callable[[dict], None]] = []
        self.state: dict = {
            "current": current, "latest": None, "status": "idle", "error": None,
            "progress": 0.0, "notes_url": None, "can_install": self.exe_path is not None,
            "checked_at": None,
        }

    # ----------------------------------------------------------------- state
    def _set(self, **kw) -> None:
        with self._lock:
            self.state.update(kw)
            snap = dict(self.state)
        for fn in list(self.listeners):
            try:
                fn(snap)
            except Exception:
                log.exception("update listener failed")

    @property
    def pending_file(self) -> Path:
        return self.dir / "pending.json"

    def _read_pending(self) -> Optional[dict]:
        try:
            p = json.loads(self.pending_file.read_text(encoding="utf-8"))
            path = Path(p["path"])
            if path.is_file() and _sha256(path) == p["sha256"]:
                return p
        except Exception:
            pass
        return None

    # ----------------------------------------------------------------- check
    def _get_json(self, url: str) -> dict:
        """GitHub API GET, remembering the last answer: when nothing changed GitHub replies 304, which doesn't count
        against its limit of 60 requests an hour for apps that aren't signed in."""
        cache_file = self.dir / "api-cache.json"
        try:
            cache = json.loads(cache_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            cache = {}
        hit = cache.get(url) or {}
        headers = {"User-Agent": "Flare-updater", "Accept": "application/vnd.github+json"}
        if hit.get("etag"):
            headers["If-None-Match"] = hit["etag"]
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                body = json.load(r)
                etag = r.headers.get("ETag")
        except urllib.error.HTTPError as e:
            if e.code == 304 and "body" in hit:
                return hit["body"]
            raise
        if etag:
            cache[url] = {"etag": etag, "body": body}
            try:
                self.dir.mkdir(parents=True, exist_ok=True)
                cache_file.write_text(json.dumps(cache), encoding="utf-8")
            except OSError:
                pass
        return body

    def _latest_from_site(self) -> dict:
        """When GitHub's API says no (e.g. its hourly limit), read the latest release from the normal website:
        github.com/<repo>/releases/latest redirects to the release's page, whose address names the version."""
        # a plain GET (Python 3.12 turns a redirected HEAD into a GET anyway); only the final address is read
        req = urllib.request.Request(f"{self.site}/{self.repo}/releases/latest", headers={"User-Agent": "Flare-updater"})
        with urllib.request.urlopen(req, timeout=20) as r:
            final = r.geturl()
        m = re.search(r"/releases/tag/([^/?#]+)$", final)
        if not m:
            raise IOError("couldn't read the latest version from GitHub")
        tag = urllib.parse.unquote(m.group(1))
        return {"tag_name": tag, "html_url": final, "assets": [{
            "name": self.asset_name,
            "browser_download_url": f"{self.site}/{self.repo}/releases/download/{tag}/{self.asset_name}"}]}

    def _newest(self, stable: dict) -> dict:
        """Early access: the newest release including pre-releases (a final release wins a tie)."""
        try:
            rels = self._get_json(f"{self.api}/repos/{self.repo}/releases?per_page=15")
        except Exception as e:
            log.info("Couldn't list pre-releases: %s", e)
            return stable
        listed: list[dict] = rels if isinstance(rels, list) else []
        cands = [r for r in listed if not r.get("draft")] + [stable]
        return max(cands, key=lambda r: version_key(r.get("tag_name", "")))

    def check(self, auto_download: bool = False) -> dict:
        self._set(status="checking", error=None)
        try:
            rel = self._get_json(f"{self.api}/repos/{self.repo}/releases/latest")
            if self.beta():
                rel = self._newest(rel)
        except Exception as e:
            log.info("GitHub API update check failed (%s); asking the GitHub website instead", e)
            try:
                rel = self._latest_from_site()
            except Exception as e2:
                limited = "403" in str(e) or "429" in str(e) or "rate limit" in str(e).lower()
                log.warning("Update check failed: %s / %s", e, e2)
                self._set(status="error", checked_at=time.time(), error=(
                    "GitHub is limiting update checks from your connection right now. Flare will try again later."
                    if limited else f"Update check failed: {e2}"))
                return self.state
        tag = rel.get("tag_name", "")
        asset = next((a for a in rel.get("assets", []) if a.get("name") == self.asset_name), None)
        self._release = rel
        self._asset = asset
        latest = tag.lstrip("v")
        if not is_newer(tag, self.current):
            self._set(status="up_to_date", latest=latest, notes_url=rel.get("html_url"),
                      checked_at=time.time())
            return self.state
        pending = self._read_pending()
        if pending and pending.get("version") == latest:
            self._set(status="ready", latest=latest, notes_url=rel.get("html_url"), checked_at=time.time())
            return self.state
        if not asset:
            self._set(status="error", latest=latest, error=f"Release {tag} has no {self.asset_name}",
                      checked_at=time.time())
            return self.state
        self._set(status="available", latest=latest, notes_url=rel.get("html_url"), checked_at=time.time())
        log.info("Update available: %s -> %s", self.current, latest)
        if auto_download and self.state["can_install"]:
            self.download()
        return self.state

    # -------------------------------------------------------------- download
    def download(self) -> dict:
        asset = getattr(self, "_asset", None)
        latest = self.state.get("latest")
        if not asset or not latest:
            return self.state
        self.dir.mkdir(parents=True, exist_ok=True)
        dest = self.dir / f"Flare-{latest}.exe"
        part = dest.with_suffix(".part")
        self._set(status="downloading", progress=0.0, error=None)
        try:
            req = urllib.request.Request(asset["browser_download_url"],
                                         headers={"User-Agent": "Flare-updater"})
            size = int(asset.get("size") or 0)
            got = 0
            with urllib.request.urlopen(req, timeout=60) as r, open(part, "wb") as f:
                while True:
                    chunk = r.read(1 << 16)
                    if not chunk:
                        break
                    f.write(chunk)
                    got += len(chunk)
                    if size:
                        self.state["progress"] = round(got / size, 3)
            if size and got != size:
                raise IOError(f"size mismatch ({got} of {size} bytes)")
            digest = _sha256(part)
            expected = (asset.get("digest") or "").removeprefix("sha256:").lower()
            if expected and digest != expected:
                raise IOError("SHA-256 mismatch — download corrupted or tampered with")
            part.replace(dest)
            self.pending_file.write_text(json.dumps(
                {"version": latest, "path": str(dest), "sha256": digest}), encoding="utf-8")
        except Exception as e:
            log.warning("Update download failed: %s", e)
            part.unlink(missing_ok=True)
            self._set(status="error", error=f"Download failed: {e}")
            return self.state
        log.info("Update %s downloaded and verified", latest)
        self._set(status="ready", progress=1.0)
        return self.state

    # --------------------------------------------------------------- install
    def _swap(self, new_file: Path) -> None:
        exe = self.exe_path
        if exe is None:
            raise RuntimeError("Not running as Flare.exe")
        old = exe.with_name(exe.name + ".old")
        if old.exists():
            old.unlink()
        exe.rename(old)                      # allowed for a running exe on Windows
        try:
            shutil.copy2(new_file, exe)
        except Exception:
            exe.unlink(missing_ok=True)
            old.rename(exe)                  # roll back
            raise

    def install_and_restart(self) -> bool:
        """Swap in the downloaded exe and launch it. Caller must then exit."""
        p = self._read_pending()
        if not p or not self.exe_path:
            self._set(status="error", error="No verified update is ready to install")
            return False
        try:
            self._swap(Path(p["path"]))
        except PermissionError:
            self._set(status="error", error=f"Can't replace {self.exe_path} — move Flare.exe to a folder "
                                            "you can write to (e.g. Documents or Desktop)")
            return False
        except Exception as e:
            self._set(status="error", error=f"Install failed: {e}")
            return False
        self.pending_file.unlink(missing_ok=True)
        Path(p["path"]).unlink(missing_ok=True)
        log.info("Installed %s; restarting", p["version"])
        self._relaunch(self.exe_path)
        return True

    def apply_pending(self) -> bool:
        """At startup: if a newer verified update is waiting, install it and relaunch."""
        if not self.exe_path:
            return False
        p = self._read_pending()
        if not p:
            return False
        if not is_newer(p["version"], self.current):
            self.pending_file.unlink(missing_ok=True)
            return False
        return self.install_and_restart()

    def cleanup(self, retry_s: float = 0.0, interval_s: float = 1.0) -> bool:
        """Delete the Flare.exe.old left by the last update. Returns True once it is gone.

        Right after an update the previous instance is still shutting down and
        Windows keeps its file locked, so a first attempt usually fails. With
        retry_s > 0 a background thread keeps trying for that long."""
        if not self.exe_path:
            return True
        old = self.exe_path.with_name(self.exe_path.name + ".old")

        def attempt() -> bool:
            try:
                old.unlink(missing_ok=True)
                return True
            except OSError:
                return False   # previous instance may still be exiting

        if attempt():
            return True
        if retry_s > 0:
            def loop():
                deadline = time.monotonic() + retry_s
                while time.monotonic() < deadline:
                    time.sleep(interval_s)
                    if attempt():
                        log.info("Removed %s", old.name)
                        return
                log.warning("Could not remove %s; will retry next start", old)
            threading.Thread(target=loop, daemon=True, name="flare-cleanup").start()
        return False

    @staticmethod
    def _default_relaunch(exe: Path) -> None:
        env = os.environ.copy()
        env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"   # new onefile process must unpack itself
        subprocess.Popen([str(exe), *sys.argv[1:]], env=env, close_fds=True, cwd=str(exe.parent))

    # ------------------------------------------------------------ background
    def start_background(self, auto_download: Callable[[], bool], interval_s: float = CHECK_INTERVAL_S,
                         first_delay_s: float = 5.0) -> None:
        def loop():
            time.sleep(first_delay_s)
            while True:
                recent = self.state.get("checked_at") and time.time() - self.state["checked_at"] < 15 * 60 \
                    and self.state["status"] != "error"
                if self.state["status"] not in ("downloading", "ready") and not recent:   # the launch screen just checked
                    self.check(auto_download=auto_download())
                time.sleep(interval_s)
        threading.Thread(target=loop, daemon=True, name="flare-updater").start()
