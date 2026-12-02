"""Flare's own window frame on Windows, like Volanta: no Windows title bar, the window buttons in Flare's top bar.

The window is frameless (pywebview), so Flare does what the title bar did:
* drag the top bar to move the window (drag it to the top of the screen to maximise, or away to restore);
* drag an edge or corner to resize it;
* minimise, maximise/restore (also by double-clicking the top bar) and close.

The page starts a move or resize when the mouse goes down (POST /api/window/...). Flare then follows the
cursor with Win32 calls until the button is released, so it doesn't matter that the page can't see the mouse
once it leaves the window. The geometry is in plain functions below so it can be tested anywhere.
"""
from __future__ import annotations

import ctypes
import logging
import threading
import time
from typing import Callable, Optional

log = logging.getLogger(__name__)

EDGES = ("n", "s", "e", "w", "ne", "nw", "se", "sw")
SNAP_PX = 2                 # let go this close to the top of the screen: maximise


# ---------------------------------------------------------------------- geometry (testable)
def resized(rect: tuple, edge: str, dx: int, dy: int, min_w: int, min_h: int) -> tuple:
    """(left, top, right, bottom) after dragging an edge or corner by (dx, dy), keeping a minimum size."""
    l, t, r, b = rect
    if "w" in edge:
        l = min(l + dx, r - min_w)
    if "e" in edge:
        r = max(r + dx, l + min_w)
    if "n" in edge:
        t = min(t + dy, b - min_h)
    if "s" in edge:
        b = max(b + dy, t + min_h)
    return l, t, r, b


def unmaximized(cursor: tuple, max_rect: tuple, normal_size: tuple, work: tuple) -> tuple:
    """Where the window goes when you drag it off a maximised state: back to its normal size, under the cursor,
    keeping the cursor at the same share of the width (as Windows does)."""
    cx, cy = cursor
    l, t, r, _ = max_rect
    w, h = normal_size
    share = (cx - l) / max(1, r - l)
    x = int(cx - w * share)
    x = max(work[0], min(x, work[2] - w))
    return x, t, x + w, t + h


# -------------------------------------------------------------------------------- Win32
class WinFrame:
    def __init__(self, hwnd: Callable[[], int], fallback=None, publish: Callable[[str, dict], None] = lambda e, d: None):
        from ctypes import wintypes
        self.ct, self.wt = ctypes, wintypes
        self.u = getattr(ctypes, "windll").user32
        self._hwnd = hwnd
        self.fallback = fallback                 # the pywebview window: minimise/close/maximise if Win32 fails
        self.publish = publish
        self.normal: Optional[tuple] = None      # the rect to restore to while maximised
        self._busy = threading.Lock()
        u, w = self.u, wintypes
        u.SetWindowPos.argtypes = [w.HWND, w.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, w.UINT]
        u.GetWindowRect.argtypes = [w.HWND, ctypes.POINTER(w.RECT)]
        u.MonitorFromWindow.argtypes = [w.HWND, w.DWORD]
        u.MonitorFromWindow.restype = w.HMONITOR
        u.MonitorFromPoint.argtypes = [w.POINT, w.DWORD]
        u.MonitorFromPoint.restype = w.HMONITOR
        u.ShowWindow.argtypes = [w.HWND, ctypes.c_int]

    @property
    def maximized(self) -> bool:
        return self.normal is not None

    # ------------------------------------------------------------ Win32 helpers
    def hwnd(self) -> int:
        return self._hwnd() or 0

    def _rect(self) -> tuple:
        r = self.wt.RECT()
        self.u.GetWindowRect(self.hwnd(), self.ct.byref(r))
        return r.left, r.top, r.right, r.bottom

    def _set(self, rect: tuple) -> None:
        l, t, r, b = rect
        self.u.SetWindowPos(self.hwnd(), None, l, t, r - l, b - t, 0x0004 | 0x0010)    # NOZORDER | NOACTIVATE

    def _cursor(self) -> tuple:
        p = self.wt.POINT()
        self.u.GetCursorPos(self.ct.byref(p))
        return p.x, p.y

    def _button_down(self) -> bool:
        vk = 0x02 if self.u.GetSystemMetrics(23) else 0x01      # SM_SWAPBUTTON: the primary button
        return bool(self.u.GetAsyncKeyState(vk) & 0x8000)

    def _work(self, point: Optional[tuple] = None) -> tuple:
        """The work area (the screen without the taskbar) of the monitor under a point, or the window's."""
        from ctypes import wintypes

        class MONITORINFO(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT), ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]
        mon = self.u.MonitorFromPoint(self.wt.POINT(*point), 2) if point else self.u.MonitorFromWindow(self.hwnd(), 2)
        mi = MONITORINFO()
        mi.cbSize = self.ct.sizeof(MONITORINFO)
        self.u.GetMonitorInfoW(mon, self.ct.byref(mi))
        w = mi.rcWork
        return w.left, w.top, w.right, w.bottom

    def _min_size(self) -> tuple:
        try:
            dpi = self.u.GetDpiForWindow(self.hwnd()) or 96
        except Exception:
            dpi = 96
        return int(420 * dpi / 96), int(500 * dpi / 96)

    def _changed(self) -> None:
        self.publish("window", {"maximized": self.maximized})

    # ------------------------------------------------------------------ actions
    def minimize(self) -> None:
        if not self.hwnd() and self.fallback is not None:
            return self.fallback.minimize()
        self.u.ShowWindow(self.hwnd(), 6)                        # SW_MINIMIZE

    def toggle_maximize(self) -> None:
        if not self.hwnd():
            return
        if self.normal is not None:
            rect, self.normal = self.normal, None
            self._set(rect)
        else:
            self.normal = self._rect()
            self._set(self._work())
        self._changed()

    def close(self) -> None:
        if self.fallback is not None:
            self.fallback.destroy()

    def start(self, kind: str, edge: str = "") -> None:
        """Follow the mouse until its button is let go: kind "move", or "resize" with an edge."""
        if not self.hwnd() or (kind == "resize" and (edge not in EDGES or self.maximized)):
            return
        if not self._busy.acquire(blocking=False):
            return
        threading.Thread(target=self._follow, args=(kind, edge), daemon=True, name="flare-window").start()

    def _follow(self, kind: str, edge: str) -> None:
        try:
            c0, r0 = self._cursor(), self._rect()
            min_w, min_h = self._min_size()
            moved = False
            while self._button_down():                           # a click that's already over ends at once
                c = self._cursor()
                dx, dy = c[0] - c0[0], c[1] - c0[1]
                if not moved and abs(dx) + abs(dy) < 3:
                    time.sleep(0.008)
                    continue
                if kind == "resize":
                    self._set(resized(r0, edge, dx, dy, min_w, min_h))
                else:
                    n = self.normal
                    if n is not None:                            # dragging a maximised window restores it
                        r0 = unmaximized(c, r0, (n[2] - n[0], n[3] - n[1]), self._work(c))
                        c0 = c
                        self.normal = None
                        self._changed()
                        dx = dy = 0
                    l, t, r, b = r0
                    self._set((l + dx, t + dy, r + dx, b + dy))
                moved = True
                time.sleep(0.008)
            if moved and kind == "move":
                c = self._cursor()
                work = self._work(c)
                if c[1] <= work[1] + SNAP_PX and not self.maximized:   # let go at the top of the screen
                    self.normal = (r0[0] + c[0] - c0[0], r0[1] + c[1] - c0[1], r0[2] + c[0] - c0[0], r0[3] + c[1] - c0[1])
                    self._set(work)
                    self._changed()
        except Exception:
            log.exception("Window %s failed", kind)
        finally:
            self._busy.release()
