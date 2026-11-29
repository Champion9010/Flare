"""Native desktop window (Edge WebView2 on Windows) around the local dashboard."""
from __future__ import annotations

import logging

log = logging.getLogger(__name__)


def available() -> bool:
    try:
        import webview  # noqa: F401
        return True
    except Exception:
        return False


def run_window(url: str, app, title: str = "Flare", minimized: bool = False) -> None:
    """Blocks on the GUI loop (must be called from the main thread)."""
    import webview

    main = webview.create_window(title, url, width=1400, height=900, min_size=(420, 500),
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
        for w in list(webview.windows):
            try:
                w.destroy()
            except Exception:
                pass

    def quit_app():
        on_main_closed()

    main.events.closed += on_main_closed
    app.open_overlay = open_overlay
    app.quit = quit_app
    try:
        webview.settings["ALLOW_DOWNLOADS"] = True
    except Exception:
        pass
    webview.start(private_mode=False, storage_path=str(app.home / "webview"))
