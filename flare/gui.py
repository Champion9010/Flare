"""Native desktop window (Edge WebView2 on Windows) around the local dashboard."""
from __future__ import annotations

import logging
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


def run_window(url: str, app, title: str = "Flare", minimized: bool = False) -> None:
    """Blocks on the GUI loop (must be called from the main thread)."""
    import webview

    splash = None
    if not minimized:
        # launch screen first; the main window opens once updates are checked
        splash = webview.create_window("Flare", url + "splash", width=380, height=460, frameless=True, easy_drag=True,
                                       resizable=False, on_top=True, background_color="#0f0f10")
    main = webview.create_window(title, url, width=1400, height=900, min_size=(420, 500), hidden=splash is not None,
                                 background_color="#0f0f10", text_select=True, minimized=minimized)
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
        overlay["w"] = w

    def on_main_closed():
        app.before_quit()                       # save the flight in progress before the windows go
        for w in list(webview.windows):
            try:
                w.destroy()
            except Exception:
                pass

    def quit_app():
        on_main_closed()

    main.events.closed += on_main_closed

    def boot():
        if splash is None:
            return

        def close_splash():
            try:
                splash.destroy()
            except Exception:
                pass
        try:
            startup(app, main.show, close_splash)
        except Exception:
            log.exception("Launch screen failed")
            main.show()
            close_splash()
    app.open_overlay = open_overlay
    app.quit = quit_app
    try:
        webview.settings["ALLOW_DOWNLOADS"] = True
    except Exception:
        pass
    webview.start(boot, private_mode=False, storage_path=str(app.home / "webview"))
