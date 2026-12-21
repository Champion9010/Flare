"""Remember where the main window was (which screen, where on it, its size, maximised or not).

Flare saves the window's place to window.json when it closes (including when it restarts for an update) and
puts the window back there at the next launch, as long as that spot is still on a connected screen. The launch
screen opens in the middle of the same screen. The checks are plain functions so they can be tested anywhere;
the Win32 calls only run on Windows.
"""
from __future__ import annotations

import ctypes
import json
import logging
from pathlib import Path
from typing import Optional

log = logging.getLogger(__name__)

MIN_W, MIN_H = 420, 500
GRAB = 40                     # this much of the top of the window must be on a screen to drag it


# ---------------------------------------------------------------------- testable
def parse(data) -> Optional[dict]:
    """A saved place {x, y, w, h, maximized} if it looks right, else None."""
    try:
        p = {k: int(data[k]) for k in ("x", "y", "w", "h")}
    except Exception:
        return None
    if p["w"] < 100 or p["h"] < 100 or abs(p["x"]) > 100000 or abs(p["y"]) > 100000:
        return None
    p["maximized"] = bool(data.get("maximized"))
    return p


def on_screen(place: dict, screens: list) -> bool:
    """True if enough of the window's top bar is on one of the screens (work areas as (l, t, r, b)) to grab it."""
    l, t, r = place["x"], place["y"], place["x"] + place["w"]
    for sl, st, sr, sb in screens:
        wide = min(r, sr) - max(l, sl)
        if wide >= min(100, place["w"]) and st - GRAB < t + GRAB // 2 and t < sb - GRAB:
            return True
    return False


def fitted(place: dict, screen: tuple) -> dict:
    """The place shrunk to fit on its screen if the screen got smaller (resolution or scaling changed)."""
    sl, st, sr, sb = screen
    w, h = min(place["w"], sr - sl), min(place["h"], sb - st)
    x = max(sl, min(place["x"], sr - w))
    y = max(st, min(place["y"], sb - h))
    return dict(place, x=x, y=y, w=w, h=h)


def screen_of(place: dict, screens: list) -> Optional[tuple]:
    """The screen with most of the window on it."""
    best, area = None, 0
    l, t, r, b = place["x"], place["y"], place["x"] + place["w"], place["y"] + place["h"]
    for s in screens:
        a = max(0, min(r, s[2]) - max(l, s[0])) * max(0, min(b, s[3]) - max(t, s[1]))
        if a > area:
            best, area = s, a
    return best


def centred(size: tuple, place: dict) -> tuple:
    """(x, y) that puts a window of this size in the middle of the place."""
    return place["x"] + (place["w"] - size[0]) // 2, place["y"] + (place["h"] - size[1]) // 2


def load(path: Path) -> Optional[dict]:
    try:
        return parse(json.loads(Path(path).read_text(encoding="utf-8")))
    except Exception:
        return None


def save(path: Path, place: Optional[dict]) -> None:
    if not place:
        return
    try:
        Path(path).write_text(json.dumps(place), encoding="utf-8")
    except Exception:
        log.debug("Couldn't save the window's place", exc_info=True)


# -------------------------------------------------------------------------------- Win32
class _Win:
    def __init__(self):
        from ctypes import wintypes as w
        self.w = w
        self.u = u = getattr(ctypes, "windll").user32
        u.SetWindowPos.argtypes = [w.HWND, w.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, w.UINT]
        u.GetWindowRect.argtypes = [w.HWND, ctypes.POINTER(w.RECT)]
        u.IsZoomed.argtypes = [w.HWND]
        u.IsIconic.argtypes = [w.HWND]
        u.ShowWindow.argtypes = [w.HWND, ctypes.c_int]

    def screens(self) -> list:
        """The work area (without the taskbar) of every connected screen."""
        w, out = self.w, []

        class MONITORINFO(ctypes.Structure):
            _fields_ = [("cbSize", w.DWORD), ("rcMonitor", w.RECT), ("rcWork", w.RECT), ("dwFlags", w.DWORD)]
        proc = ctypes.WINFUNCTYPE(  # type: ignore[attr-defined,unused-ignore]
            w.BOOL, w.HMONITOR, w.HDC, ctypes.POINTER(w.RECT), w.LPARAM)

        def each(mon, hdc, rect, data):
            mi = MONITORINFO()
            mi.cbSize = ctypes.sizeof(MONITORINFO)
            if self.u.GetMonitorInfoW(mon, ctypes.byref(mi)):
                r = mi.rcWork
                out.append((r.left, r.top, r.right, r.bottom))
            return True
        self.u.EnumDisplayMonitors(None, None, proc(each), 0)
        return out

    def rect(self, hwnd: int) -> tuple:
        r = self.w.RECT()
        self.u.GetWindowRect(hwnd, ctypes.byref(r))
        return r.left, r.top, r.right, r.bottom

    def placement(self, hwnd: int):
        w = self.w

        class WINDOWPLACEMENT(ctypes.Structure):
            _fields_ = [("length", w.UINT), ("flags", w.UINT), ("showCmd", w.UINT), ("ptMinPosition", w.POINT),
                        ("ptMaxPosition", w.POINT), ("rcNormalPosition", w.RECT)]
        wp = WINDOWPLACEMENT()
        wp.length = ctypes.sizeof(WINDOWPLACEMENT)
        self.u.GetWindowPlacement(hwnd, ctypes.byref(wp))
        return wp

    def normal_rect(self, hwnd: int) -> tuple:
        """The window's restored rect, also while it's maximised or minimised."""
        r = self.placement(hwnd).rcNormalPosition
        return r.left, r.top, r.right, r.bottom

    def move(self, hwnd: int, place: dict) -> None:
        self.u.SetWindowPos(hwnd, None, place["x"], place["y"], place["w"], place["h"], 0x0004 | 0x0010)  # NOZORDER|NOACTIVATE


def capture(hwnd: int, frame=None) -> Optional[dict]:
    """Where the window is now. `frame` is Flare's own WinFrame, which maximises without telling Windows."""
    if not hwnd:
        return None
    try:
        win = _Win()
        if frame is not None and getattr(frame, "normal", None) is not None:
            l, t, r, b = frame.normal
            maxed = True
        elif win.u.IsZoomed(hwnd) or win.u.IsIconic(hwnd):
            l, t, r, b = win.normal_rect(hwnd)
            maxed = bool(win.u.IsZoomed(hwnd))
        else:
            l, t, r, b = win.rect(hwnd)
            maxed = False
        return parse({"x": l, "y": t, "w": r - l, "h": b - t, "maximized": maxed})
    except Exception:
        log.debug("Couldn't read the window's place", exc_info=True)
        return None


def restore(hwnd: int, place: Optional[dict]) -> Optional[dict]:
    """Move the (still hidden) window to its saved place if that's on a connected screen. Returns the place used."""
    if not hwnd or not place:
        return None
    try:
        win = _Win()
        screens = win.screens()
        if not on_screen(place, screens):
            return None
        place = fitted(place, screen_of(place, screens) or screens[0])
        win.move(hwnd, place)
        return place
    except Exception:
        log.debug("Couldn't put the window back", exc_info=True)
        return None


def restore_minimized(hwnd: int, place: Optional[dict]) -> None:
    """Flare started minimised: set where the window opens when it's restored from the taskbar."""
    if not hwnd or not place:
        return
    try:
        win = _Win()
        screens = win.screens()
        if not on_screen(place, screens):
            return
        place = fitted(place, screen_of(place, screens) or screens[0])
        wp = win.placement(hwnd)
        r = wp.rcNormalPosition
        r.left, r.top, r.right, r.bottom = place["x"], place["y"], place["x"] + place["w"], place["y"] + place["h"]
        wp.showCmd = 7                                 # SW_SHOWMINNOACTIVE: stays minimised
        win.u.SetWindowPlacement(hwnd, ctypes.byref(wp))
    except Exception:
        log.debug("Couldn't set where the window opens", exc_info=True)


def maximize(hwnd: int, frame=None) -> None:
    try:
        if frame is not None:
            if not frame.maximized:
                frame.toggle_maximize()               # fills the work area of the screen it's on
        else:
            _Win().u.ShowWindow(hwnd, 3)               # SW_MAXIMIZE
    except Exception:
        log.debug("Couldn't maximise the window", exc_info=True)


def centre(hwnd: int, place: Optional[dict]) -> None:
    """Put a window (the launch screen) in the middle of where the main window will open."""
    if not hwnd or not place:
        return
    try:
        win = _Win()
        if not on_screen(place, win.screens()):
            return
        l, t, r, b = win.rect(hwnd)
        x, y = centred((r - l, b - t), place)
        win.move(hwnd, {"x": x, "y": y, "w": r - l, "h": b - t})
    except Exception:
        log.debug("Couldn't move the launch screen", exc_info=True)
