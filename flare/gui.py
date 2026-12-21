"""Native desktop window (Edge WebView2 on Windows) around the local dashboard."""
from __future__ import annotations

import logging
import sys
import threading
import time

log = logging.getLogger(__name__)


def available() -> bool:
    try:
        import webview  # noqa: F401
        return True
    except Exception:
        return False


def startup(app, show_main, close_splash, sleep=time.sleep) -> None:
    """The launch screen's steps: check for (and install) updates, then open the main window."""
    st = app.startup = {"text": "Launching…", "progress": 0.15}
    sleep(0.6)
    up = app.updater
    if up.exe_path is not None and app.settings.get("auto_update"):
        st.update(text="Checking for updates…", progress=0.35, busy=True)
        try:
            state = up.check(auto_download=False)
            if state.get("status") == "available":
                st.update(text=f"Downloading Flare {state.get('latest')}…", busy=False, progress=0.4)
                t = threading.Thread(target=up.download, daemon=True)
                t.start()
                while t.is_alive():
                    st["progress"] = 0.4 + 0.5 * float(up.state.get("progress") or 0)
                    sleep(0.2)
            if up.state.get("status") == "ready":
                st.update(text=f"Installing Flare {up.state.get('latest')}…", progress=0.95, busy=True)
                sleep(0.8)
                if up.install_and_restart():          # starts the new version; this one closes
                    close_splash()
                    if callable(getattr(app, "quit", None)):
                        app.quit()
                    return
        except Exception:
            log.exception("Startup update check failed")
        st.update(busy=False, note="")
    st.update(text="Getting your logbook ready…", progress=0.8)
    sleep(0.5)
    st.update(text="Ready", progress=1.0)
    sleep(0.35)
    show_main()
    close_splash()


# ------------------------------------------------------------------ title bar colour (Windows)
DWMWA_USE_IMMERSIVE_DARK_MODE = 20     # Windows 10 (20H1) and 11: dark title bar
DWMWA_BORDER_COLOR = 34                # Windows 11 only: exact colours
DWMWA_CAPTION_COLOR = 35
DWMWA_TEXT_COLOR = 36
DARK_BAR = "#141416"                   # Flare's dark header (--header in flare.css)


def colorref(hex_color: str) -> int:
    """#rrggbb as a Windows COLORREF (0x00bbggrr)."""
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return (b << 16) | (g << 8) | r


def titlebar_attributes(dark: bool, color: str) -> list:
    """The DWM attributes that colour the title bar like Flare's own header: [(attribute, value)]."""
    text = "#ededef" if dark else "#18181b"
    return [(DWMWA_USE_IMMERSIVE_DARK_MODE, 1 if dark else 0), (DWMWA_CAPTION_COLOR, colorref(color)),
            (DWMWA_TEXT_COLOR, colorref(text)), (DWMWA_BORDER_COLOR, colorref(color))]


def window_handle(window, title: str) -> int:
    try:
        return int(window.native.Handle.ToInt64())
    except Exception:
        pass
    try:
        import ctypes
        return int(getattr(ctypes, "windll").user32.FindWindowW(None, title) or 0)
    except Exception:
        return 0


def color_titlebar(hwnd: int, dark: bool, color: str) -> None:
    """Paint the window's title bar. Windows 10 only takes dark/light; older versions ignore it all."""
    if not hwnd:
        return
    try:
        import ctypes
        dwm = getattr(ctypes, "windll").dwmapi
        for attr, value in titlebar_attributes(dark, color):
            v = ctypes.c_int(value)
            dwm.DwmSetWindowAttribute(ctypes.c_void_p(hwnd), attr, ctypes.byref(v), ctypes.sizeof(v))
        # Windows 10 only repaints the caption when the frame changes: nudge it
        getattr(ctypes, "windll").user32.SetWindowPos(ctypes.c_void_p(hwnd), None, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0004 | 0x0010 | 0x0020)
    except Exception:
        log.debug("Couldn't colour the title bar", exc_info=True)


def run_window(url: str, app, title: str = "Flare", minimized: bool = False) -> None:
    """Blocks on the GUI loop (must be called from the main thread)."""
    import webview
    from . import winplace

    place_file = app.home / "window.json"
    saved = winplace.load(place_file) if sys.platform == "win32" else None   # where the window was last time
    splash = None
    if not minimized:
        # launch screen first; the main window opens once updates are checked
        splash = webview.create_window("Flare", url + "splash", width=380, height=460, frameless=True, easy_drag=True,
                                       resizable=False, on_top=True, background_color="#0f0f10",
                                       hidden=saved is not None)   # shown once it's on the right screen
    # Flare draws its own title bar on Windows (window buttons in its top bar), unless turned off in Settings
    custom = sys.platform == "win32" and app.settings.get("window_frame") != "windows"
    main = webview.create_window(title, url, width=1400, height=900, min_size=(420, 500), hidden=splash is not None,
                                 background_color="#0f0f10", text_select=True, minimized=minimized,
                                 frameless=custom, easy_drag=False)
    if custom:
        try:
            from .winframe import WinFrame
            hwnd = {"v": 0}

            def handle() -> int:
                if not hwnd["v"]:
                    hwnd["v"] = window_handle(main, title)
                return hwnd["v"]
            app.window = WinFrame(handle, fallback=main, publish=app.publish)
        except Exception:
            log.exception("Flare's own window frame isn't available")
    if sys.platform == "win32":
        try:
            from .webpane import attach
            app.browser = attach(main, app)          # the Web dock's tabs (Navigraph Charts and other sites)
        except Exception:
            log.exception("The Web dock isn't available")
    overlay = {"w": None}

    def open_overlay():
        if overlay["w"] is not None:
            try:
                overlay["w"].show()
                return
            except Exception:
                overlay["w"] = None
        # Same compact view as the in-sim panel: live data plus the last landing.
        w = webview.create_window("Flare overlay", url + "panel", width=380, height=350,
                                  on_top=True, resizable=True, background_color="#0f0f10")
        w.events.closed += lambda: overlay.update(w=None)
        w.events.shown += lambda: color_titlebar(window_handle(w, "Flare overlay"), True, "#0f0f10")
        overlay["w"] = w

    bar: dict = {"dark": True, "color": DARK_BAR}     # until the page says which theme it's showing

    def set_titlebar(dark: bool, color: str) -> None:
        bar.update(dark=dark, color=color)
        color_titlebar(window_handle(main, title), dark, color)
    main.events.shown += lambda: set_titlebar(bar["dark"], bar["color"])
    app.set_titlebar = set_titlebar

    def on_main_closed():
        app.before_quit()                       # save the flight in progress before the windows go
        for w in list(webview.windows):
            try:
                w.destroy()
            except Exception:
                pass

    def quit_app():
        remember()                              # e.g. restarting for an update: open on the same screen next time
        on_main_closed()

    seen = {"shown": False}

    def note_shown():
        seen["shown"] = True
    main.events.shown += note_shown

    def remember():
        """Save which screen the window is on, where, its size and whether it's maximised."""
        if sys.platform != "win32" or not seen["shown"]:
            return
        winplace.save(place_file, winplace.capture(window_handle(main, title), app.window if custom else None))

    def show_main():
        if saved is not None:
            main.events.loaded.wait(5)
            hwnd = window_handle(main, title)
            if winplace.restore(hwnd, saved):
                main.show()
                if saved["maximized"]:
                    winplace.maximize(hwnd, app.window if custom else None)
                return
        main.show()

    main.events.closing += remember
    main.events.closed += on_main_closed

    def boot():
        if splash is None:
            if saved is not None and minimized:
                main.events.loaded.wait(5)
                winplace.restore_minimized(window_handle(main, title), saved)
            return
        if saved is not None:
            try:
                splash.events.loaded.wait(5)
                winplace.centre(window_handle(splash, "Flare"), saved)
            finally:
                splash.show()

        def close_splash():
            try:
                splash.destroy()
            except Exception:
                pass
        try:
            startup(app, show_main, close_splash)
        except Exception:
            log.exception("Launch screen failed")
            show_main()
            close_splash()
    app.open_overlay = open_overlay
    app.quit = quit_app
    try:
        webview.settings["ALLOW_DOWNLOADS"] = True
    except Exception:
        pass
    webview.start(boot, private_mode=False, storage_path=str(app.home / "webview"))
