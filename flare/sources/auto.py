"""Listens to several simulators at once and passes on data from whichever is flying."""
from __future__ import annotations

import logging
import queue
import threading
import time
from typing import Iterator

from ..models import Sample

log = logging.getLogger(__name__)


class AutoSource:
    name = "auto"

    def __init__(self, sources: list):
        self.sources = sources
        self.q: queue.Queue = queue.Queue(maxsize=2000)
        self.active = None
        self.last_from: dict[int, float] = {}

    def command(self, kind: str, timeout: float = 10.0, **args) -> dict:
        src = self.active
        if src is None or time.monotonic() - self.last_from.get(id(src), 0) > 5 or not hasattr(src, "command"):
            return {"error": "No simulator is connected"}
        return src.command(kind, timeout=timeout, **args)

    @property
    def status(self) -> str:
        if self.active is not None and time.monotonic() - self.last_from.get(id(self.active), 0) < 5:
            return getattr(self.active, "status", "")
        return "Waiting for MSFS or X-Plane"

    def _pump(self, src) -> None:
        while True:
            try:
                for s in src:
                    self.q.put((src, s))
            except Exception:
                log.exception("%s source failed; retrying", getattr(src, "name", src))
            time.sleep(5)

    def __iter__(self) -> Iterator[Sample]:
        for src in self.sources:
            threading.Thread(target=self._pump, args=(src,), daemon=True,
                             name=f"flare-src-{getattr(src, 'name', 'sim')}").start()
        while True:
            src, s = self.q.get()
            now = time.monotonic()
            self.last_from[id(src)] = now
            # stick with the simulator that is already flying; switch if it has gone quiet
            if self.active is None or self.active is src or now - self.last_from.get(id(self.active), 0) > 5:
                if self.active is not src:
                    log.info("Using data from %s", getattr(src, "name", src))
                self.active = src
                yield s
