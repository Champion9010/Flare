"""Your profile's pictures: screenshots from your flights, your profile background and your profile picture.

Everything stays on this PC, in a `gallery` folder beside the logbook. The page shrinks a picture before sending it
here (screenshots to 2560 px, the profile picture to 512 px), so the folder stays small. A screenshot can belong to a
flight in the logbook, have a caption, and be starred to show among your top screenshots.

A screenshot posted from the map (mapshots.py) also keeps where it was taken ("pos": lat, lon, alt, callsign, type and
airports), its id on the map ("map_id") and how many likes it has there ("likes").
"""
from __future__ import annotations

import base64
import json
import secrets
import threading
import time
from pathlib import Path
from typing import Any, Optional

MAX_BYTES = 15 * 1024 * 1024
MAX_CAPTION = 200
KINDS = ("background", "avatar")
# what a picture starts with, by type: only these are kept (and served back as that type)
MAGIC = {"jpg": (b"\xff\xd8\xff",), "png": (b"\x89PNG\r\n\x1a\n",), "webp": (b"RIFF",)}
POS_KEYS = ("lat", "lon", "alt", "on_ground", "callsign", "type", "dep", "arr")
CTYPE = {"jpg": "image/jpeg", "png": "image/png", "webp": "image/webp"}


def decode(data: str) -> tuple[Optional[bytes], Optional[str]]:
    """A data URL (or bare base64) to (bytes, extension), or (None, error)."""
    if not isinstance(data, str) or not data:
        return None, "No picture"
    b64 = data.split(",", 1)[1] if data.startswith("data:") and "," in data else data
    try:
        raw = base64.b64decode(b64, validate=False)
    except (ValueError, TypeError):
        return None, "That picture couldn't be read"
    if len(raw) > MAX_BYTES:
        return None, "That picture is too big (15 MB at most)"
    for ext, heads in MAGIC.items():
        if any(raw.startswith(h) for h in heads) and (ext != "webp" or raw[8:12] == b"WEBP"):
            return raw, ext
    return None, "Use a JPG, PNG or WebP picture"


class Gallery:
    def __init__(self, home: Path):
        self.dir = Path(home) / "gallery"
        self._lock = threading.Lock()

    # ------------------------------------------------------------------ index
    def _index(self) -> dict:
        try:
            d = json.loads((self.dir / "gallery.json").read_text(encoding="utf-8"))
            return d if isinstance(d, dict) else {}
        except (OSError, ValueError):
            return {}

    def _save(self, d: dict) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        tmp = self.dir / "gallery.json.tmp"
        tmp.write_text(json.dumps(d, indent=1), encoding="utf-8")
        tmp.replace(self.dir / "gallery.json")

    def list(self) -> list[dict]:
        """Newest first."""
        shots = [s for s in self._index().get("shots", []) if isinstance(s, dict) and (self.dir / s.get("file", "")).is_file()]
        return sorted(shots, key=lambda s: s.get("created", 0), reverse=True)

    def info(self) -> dict:
        d = self._index()
        prof = {k: d.get(k) for k in KINDS if d.get(k) and (self.dir / d[k]["file"]).is_file()}
        return {"shots": self.list(), **{k: (prof.get(k) or {}).get("v") for k in KINDS}}

    # ------------------------------------------------------------------ screenshots
    def add(self, data: str, flight_id=None, caption: str = "", pos: Optional[dict] = None) -> dict:
        raw, ext = decode(data)
        if raw is None:
            return {"error": ext}
        sid = secrets.token_hex(6)
        shot: dict[str, Any] = {"id": sid, "file": f"{sid}.{ext}", "created": int(time.time() * 1000),
                "flight_id": _fid(flight_id), "caption": str(caption or "").strip()[:MAX_CAPTION], "top": False}
        if pos:
            shot["pos"] = {k: pos.get(k) for k in POS_KEYS if pos.get(k) not in (None, "")}
        with self._lock:
            self.dir.mkdir(parents=True, exist_ok=True)
            (self.dir / shot["file"]).write_bytes(raw)
            d = self._index()
            d.setdefault("shots", []).append(shot)
            self._save(d)
        return {"ok": True, "shot": shot}

    def update(self, sid: str, changes: dict) -> dict:
        with self._lock:
            d = self._index()
            shot = next((s for s in d.get("shots", []) if s.get("id") == sid), None)
            if not shot:
                return {"error": "not found"}
            if "caption" in changes:
                shot["caption"] = str(changes.get("caption") or "").strip()[:MAX_CAPTION]
            if "flight_id" in changes:
                shot["flight_id"] = _fid(changes.get("flight_id"))
            if "top" in changes:
                shot["top"] = bool(changes.get("top"))
            self._save(d)
        return {"ok": True, "shot": shot}

    def delete(self, sid: str) -> bool:
        with self._lock:
            d = self._index()
            shot = next((s for s in d.get("shots", []) if s.get("id") == sid), None)
            if not shot:
                return False
            d["shots"].remove(shot)
            self._save(d)
            (self.dir / shot["file"]).unlink(missing_ok=True)
        return True

    def get(self, sid: str) -> Optional[dict]:
        return next((s for s in self._index().get("shots", []) if s.get("id") == sid), None)

    def set_map(self, sid: str, map_id: Optional[str]) -> None:
        """The screenshot is on the map with this id (None: taken off the map)."""
        with self._lock:
            d = self._index()
            shot = next((s for s in d.get("shots", []) if s.get("id") == sid), None)
            if not shot:
                return
            if map_id:
                shot["map_id"], shot["likes"] = map_id, int(shot.get("likes") or 0)
            else:
                shot.pop("map_id", None)
            self._save(d)

    def set_likes(self, likes: dict) -> None:
        """{map id: likes} from the Flare service: kept with each screenshot that's on the map."""
        with self._lock:
            d = self._index()
            changed = False
            for s in d.get("shots", []):
                n = likes.get(s.get("map_id") or "")
                if n is not None and s.get("likes") != n:
                    s["likes"], changed = n, True
            if changed:
                self._save(d)

    def forget_flight(self, flight_id: int) -> None:
        """A flight was deleted: its screenshots stay in the gallery, no longer linked to it."""
        with self._lock:
            d = self._index()
            hit = [s for s in d.get("shots", []) if s.get("flight_id") == flight_id]
            for s in hit:
                s["flight_id"] = None
            if hit:
                self._save(d)

    def shot_file(self, sid: str) -> Optional[tuple[Path, str]]:
        shot = next((s for s in self._index().get("shots", []) if s.get("id") == sid), None)
        if not shot:
            return None
        p = self.dir / shot["file"]
        return (p, CTYPE[p.suffix[1:]]) if p.is_file() and p.suffix[1:] in CTYPE else None

    # ------------------------------------------------------------------ profile background and picture
    def set_image(self, kind: str, data: Optional[str]) -> dict:
        """data None removes it."""
        if kind not in KINDS:
            return {"error": "not found"}
        raw, ext = (None, None) if data is None else decode(data)
        if data is not None and raw is None:
            return {"error": ext}
        with self._lock:
            d = self._index()
            old = d.pop(kind, None)
            if old:
                (self.dir / old["file"]).unlink(missing_ok=True)
            if raw is not None:
                self.dir.mkdir(parents=True, exist_ok=True)
                v = secrets.token_hex(4)                   # a new name each time, so the page never shows the old one
                d[kind] = {"file": f"{kind}-{v}.{ext}", "v": v}
                (self.dir / d[kind]["file"]).write_bytes(raw)
            self._save(d)
        return {"ok": True, kind: (d.get(kind) or {}).get("v")}

    def use_shot(self, kind: str, sid: str) -> dict:
        """Make one of your screenshots your background (or picture)."""
        f = self.shot_file(sid)
        if not f:
            return {"error": "not found"}
        return self.set_image(kind, base64.b64encode(f[0].read_bytes()).decode())

    def image_file(self, kind: str) -> Optional[tuple[Path, str]]:
        e = self._index().get(kind) if kind in KINDS else None
        if not e:
            return None
        p = self.dir / e["file"]
        return (p, CTYPE[p.suffix[1:]]) if p.is_file() and p.suffix[1:] in CTYPE else None


def _fid(v) -> Optional[int]:
    try:
        n = int(v)
        return n if n > 0 else None
    except (TypeError, ValueError):
        return None
