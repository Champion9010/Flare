"""Flight autosave and crash recovery (Flare Premium, MSFS).

While a flight is in progress Flare asks MSFS to save it every few minutes (SimConnect FlightSave),
keeps the last few saves on this PC and a copy in the cloud. After a crash: start any flight in the
sim, open Flare → Resume flight, pick a save and Flare loads it (SimConnect FlightLoad).

Several saves are kept on purpose: the newest one may have captured whatever went wrong.
"""
from __future__ import annotations

import base64
import io
import json
import logging
import threading
import time
import zipfile
from pathlib import Path
from typing import Optional

from .presence import server_url

log = logging.getLogger(__name__)

TICK_S = 20
FILE_WAIT_S = 25
MAX_CLOUD_BYTES = 900 * 1024


class AutoSaver:
    def __init__(self, home: Path, settings, engine, premium, flight=lambda: None):
        self.dir = Path(home) / "saves"
        self.settings, self.engine, self.premium, self.flight = settings, engine, premium, flight
        self.last_save = 0.0
        self.status = ""
        self._lock = threading.Lock()

    # ------------------------------------------------------------------ index
    def _index_path(self) -> Path:
        return self.dir / "saves.json"

    def local(self) -> list[dict]:
        try:
            return json.loads(self._index_path().read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []

    def _write(self, items: list[dict]) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        self._index_path().write_text(json.dumps(items, indent=1), encoding="utf-8")

    def _files(self, sid: str) -> list[Path]:
        return sorted(p for p in self.dir.glob(f"flare-{sid}.*") if p.suffix.lower() != ".json")

    # ------------------------------------------------------------------ saving
    def due(self) -> bool:
        if not self.settings.get("autosave") or not self.premium.active:
            return False
        if self.engine.sim_name not in ("msfs", "demo"):
            return False
        s = self.engine.last_sample
        if s is None or time.time() - getattr(self.engine, "last_sample_wall", 0) > 10:
            return False
        if getattr(self.engine.flights, "flight", None) is None:     # only while a flight is in progress
            return False
        every = max(1, int(self.settings.get("autosave_every") or 5)) * 60
        return time.time() - self.last_save >= every

    def save(self, reason: str = "auto") -> dict:
        with self._lock:
            s = self.engine.last_sample
            if s is None:
                return {"error": "No simulator data yet"}
            sid = time.strftime("%Y%m%d-%H%M%S")
            base = self.dir / f"flare-{sid}"
            self.dir.mkdir(parents=True, exist_ok=True)
            plan = self.flight() or {}
            route = f"{plan.get('origin') or '?'}→{plan.get('destination') or '?'}" if plan else ""
            title = f"Flare {route} {time.strftime('%H:%M')}".strip()
            r = self.engine.sim_command("save", path=str(base), title=title,
                                        description=f"Flare {reason} save, {round(s.alt_ft):,} ft")
            self.last_save = time.time()                         # don't hammer the sim if it refuses
            if r.get("error"):
                self.status = r["error"]
                return r
            deadline = time.time() + FILE_WAIT_S
            while time.time() < deadline and not self._files(sid):
                time.sleep(0.5)
            files = self._files(sid)
            if not files:
                self.status = "MSFS didn't write the save file"
                return {"error": self.status}
            time.sleep(1.0)                                      # let the sim finish writing
            meta = {"sid": sid, "created": int(time.time() * 1000), "reason": reason, "title": title,
                    "lat": round(s.lat, 4), "lon": round(s.lon, 4), "alt": round(s.alt_ft), "gs": round(s.gs_kt),
                    "hdg": round(s.heading_deg) % 360, "on_ground": bool(s.on_ground), "aircraft": s.aircraft,
                    "callsign": plan.get("callsign") or plan.get("flight") or "", "dep": plan.get("origin") or "",
                    "arr": plan.get("destination") or "", "files": [p.name for p in files], "sim": self.engine.sim_name}
            items = [meta] + [m for m in self.local() if m["sid"] != sid]
            keep = max(2, int(self.settings.get("autosave_keep") or 6))
            for old in items[keep:]:
                for p in self._files(old["sid"]):
                    try:
                        p.unlink()
                    except OSError:
                        pass
            self._write(items[:keep])
            self.status = f"Saved {time.strftime('%H:%M')}"
            log.info("Flight saved: %s (%s)", title, reason)
        threading.Thread(target=self._upload, args=(meta,), daemon=True).start()
        return {"ok": True, "save": meta}

    def _upload(self, meta: dict) -> None:
        if not self.premium.active or not server_url():
            return
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            for name in meta["files"]:
                p = self.dir / name
                if p.is_file():
                    z.write(p, name)
        data = base64.b64encode(buf.getvalue()).decode()
        if len(data) > MAX_CLOUD_BYTES:
            log.info("Save %s too big for the cloud (%d KB)", meta["sid"], len(data) // 1024)
            return
        try:
            d = self.premium._call("/v1/saves/put", {"sid": meta["sid"], "meta": meta, "data": data})
            if d.get("error"):
                log.info("Cloud save refused: %s", d["error"])
        except (OSError, ValueError) as e:
            log.debug("Cloud save failed: %s", e)

    # ------------------------------------------------------------------ listing and resuming
    def all(self) -> dict:
        local = {m["sid"]: {**m, "local": True, "cloud": False} for m in self.local()}
        cloud_error = None
        if self.premium.active and server_url():
            try:
                d = self.premium._call("/v1/saves/list")
                for c in d.get("saves", []):
                    m = c.get("meta") or {}
                    if c["sid"] in local:
                        local[c["sid"]]["cloud"] = True
                    else:
                        local[c["sid"]] = {**m, "sid": c["sid"], "created": c.get("created"), "local": False, "cloud": True}
                cloud_error = d.get("error")
            except (OSError, ValueError):
                cloud_error = "Couldn't reach the cloud"
        items = sorted(local.values(), key=lambda m: m.get("created") or 0, reverse=True)
        return {"saves": items, "status": self.status, "cloud_error": cloud_error, "premium": self.premium.active,
                "enabled": bool(self.settings.get("autosave")), "every": int(self.settings.get("autosave_every") or 5),
                "sim": self.engine.sim_name}

    def _fetch(self, sid: str) -> Optional[str]:
        """Make sure a save's files are on this PC (download from the cloud if needed)."""
        if self._files(sid):
            return None
        try:
            d = self.premium._call("/v1/saves/get", {"sid": sid})
        except (OSError, ValueError) as e:
            return str(e)
        if d.get("error") or not d.get("data"):
            return d.get("error") or "That save isn't in the cloud any more"
        self.dir.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(io.BytesIO(base64.b64decode(d["data"]))) as z:
            for name in z.namelist():
                if name.startswith(f"flare-{sid}.") and "/" not in name and "\\" not in name and ".." not in name:
                    (self.dir / name).write_bytes(z.read(name))
        meta = d.get("meta") or {"sid": sid}
        self._write([{**meta, "sid": sid}] + [m for m in self.local() if m["sid"] != sid])
        return None

    def load(self, sid: str) -> dict:
        if not self.premium.active:
            return {"error": "premium required"}
        if not sid.replace("-", "").isdigit():
            return {"error": "bad save"}
        err = self._fetch(sid)
        if err:
            return {"error": err}
        r = self.engine.sim_command("load", path=str(self.dir / f"flare-{sid}"), timeout=30)
        if r.get("error"):
            return r
        log.info("Loaded save %s into the sim", sid)
        return {"ok": True}

    def delete(self, sid: str) -> dict:
        for p in self._files(sid):
            try:
                p.unlink()
            except OSError:
                pass
        self._write([m for m in self.local() if m["sid"] != sid])
        if self.premium.active and server_url():
            try:
                self.premium._call("/v1/saves/delete", {"sid": sid})
            except (OSError, ValueError):
                pass
        return {"ok": True}

    # ------------------------------------------------------------------ background
    def run(self) -> None:
        while True:
            try:
                if self.due():
                    self.save("auto")
            except Exception:
                log.exception("Autosave failed")
            time.sleep(TICK_S)

    def start(self) -> None:
        threading.Thread(target=self.run, daemon=True, name="flare-autosave").start()
