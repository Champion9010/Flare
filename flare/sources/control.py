"""Commands sent to the simulator from other threads (save/load a flight, pause).

Each source runs its own loop, so commands are queued and carried out by that loop between data
packets; the caller waits for the answer.
"""
from __future__ import annotations

import queue
import threading
from typing import Optional


class Command:
    def __init__(self, kind: str, **args):
        self.kind, self.args = kind, args
        self.done = threading.Event()
        self.result: dict = {}
        self.deferred = False                     # answered later by the source (not when the queue is drained)

    def finish(self, **result) -> None:
        self.result = result
        self.done.set()


class Controllable:
    """Mixin: a command queue the source's loop drains with run_commands()."""
    _cmdq: Optional[queue.Queue] = None

    def _q(self) -> queue.Queue:
        if self._cmdq is None:
            self._cmdq = queue.Queue()
        return self._cmdq

    def command(self, kind: str, timeout: float = 10.0, **args) -> dict:
        c = Command(kind, **args)
        self._q().put(c)
        if not c.done.wait(timeout):
            return {"error": "The simulator didn't respond — is it running and in a flight?"}
        return c.result

    def run_commands(self) -> None:
        q = self._q()
        while True:
            try:
                c = q.get_nowait()
            except queue.Empty:
                return
            try:
                self.do_command(c)
            except Exception as e:                    # never let a command kill the data loop
                c.finish(error=str(e))
            if not c.done.is_set() and not getattr(c, "deferred", False):   # deferred: answered later
                c.finish(error="not supported")

    def do_command(self, c: Command) -> None:          # overridden by each source
        c.finish(error="not supported")
