"""Flare's own window frame: the move/resize geometry, and the window endpoints."""
from flare.winframe import resized, unmaximized


def test_resize_each_edge_and_keep_a_minimum_size():
    r = (100, 100, 1100, 900)
    assert resized(r, "e", 50, 0, 420, 500) == (100, 100, 1150, 900)
    assert resized(r, "w", -30, 0, 420, 500) == (70, 100, 1100, 900)
    assert resized(r, "se", 20, 40, 420, 500) == (100, 100, 1120, 940)
    assert resized(r, "nw", 10, 10, 420, 500) == (110, 110, 1100, 900)
    assert resized(r, "w", 900, 0, 420, 500) == (680, 100, 1100, 900)       # can't go below the minimum width
    assert resized(r, "n", 0, 600, 420, 500) == (100, 400, 1100, 900)


def test_dragging_off_maximised_keeps_the_cursor_on_the_window():
    work = (0, 0, 1920, 1040)
    # grabbed in the middle of a maximised window: the 1000-wide window is centred under the cursor
    assert unmaximized((960, 10), work, (1000, 700), work) == (460, 0, 1460, 700)
    # near the right edge: kept on screen
    assert unmaximized((1900, 10), work, (1000, 700), work)[2] <= 1920


class FakeUser32:
    """Just enough of user32 for WinFrame: a window rect, a scripted cursor and mouse button."""
    def __init__(self, rect, path):
        self.rect, self.path, self.sets = list(rect), list(path), []

    def GetWindowRect(self, hwnd, ref):
        r = ref._obj
        r.left, r.top, r.right, r.bottom = self.rect

    def SetWindowPos(self, hwnd, after, x, y, w, h, flags):
        self.rect = [x, y, x + w, y + h]
        self.sets.append(tuple(self.rect))

    def GetCursorPos(self, ref):
        p = ref._obj
        p.x, p.y = self.path[0]

    def GetAsyncKeyState(self, vk):                  # pressed until the scripted path runs out
        if len(self.path) > 1:
            self.path.pop(0)
            return 0x8000
        return 0

    def GetSystemMetrics(self, i): return 0

    def GetDpiForWindow(self, hwnd): return 96

    def ShowWindow(self, hwnd, cmd): self.shown = cmd


def frame(user32, work=(0, 0, 1920, 1040)):
    import ctypes
    from ctypes import wintypes
    from flare.winframe import WinFrame
    f = WinFrame.__new__(WinFrame)
    f.ct, f.wt, f.u, f._hwnd, f.fallback, f.normal = ctypes, wintypes, user32, lambda: 1, None, None
    f.publish, f._busy = (lambda e, d: None), __import__("threading").Lock()
    f._work = lambda point=None: work
    return f


def test_follow_moves_resizes_and_snaps(monkeypatch):
    monkeypatch.setattr("flare.winframe.time.sleep", lambda s: None)
    u = FakeUser32((100, 100, 1100, 800), [(500, 110), (520, 130), (600, 200), (600, 200)])
    f = frame(u)
    f._busy.acquire()
    f._follow("move", "")
    assert u.rect == [200, 190, 1200, 890]
    u = FakeUser32((100, 100, 1100, 800), [(1100, 500), (1150, 520), (1150, 520)])
    f = frame(u)
    f._busy.acquire()
    f._follow("resize", "e")
    assert u.rect == [100, 100, 1150, 800]
    # let go at the top of the screen: maximised, and the size before is kept for restoring
    u = FakeUser32((100, 100, 1100, 800), [(500, 110), (500, 50), (500, 0), (500, 0)])
    f = frame(u)
    f._busy.acquire()
    f._follow("move", "")
    assert u.rect == [0, 0, 1920, 1040] and f.maximized and f.normal == (100, -10, 1100, 690)
    f.toggle_maximize()
    assert u.rect == [100, -10, 1100, 690] and not f.maximized


def test_dragging_a_maximised_window_restores_it(monkeypatch):
    monkeypatch.setattr("flare.winframe.time.sleep", lambda s: None)
    u = FakeUser32((0, 0, 1920, 1040), [(960, 10), (970, 20), (1000, 300), (1000, 300)])
    f = frame(u)
    f.normal = (100, 100, 1100, 800)
    f._busy.acquire()
    f._follow("move", "")
    assert not f.maximized and u.rect[2] - u.rect[0] == 1000 and u.rect[3] - u.rect[1] == 700
    assert u.rect[0] < 1000 < u.rect[2]                                     # still under the cursor
