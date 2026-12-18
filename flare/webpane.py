"""The Web dock: a small web browser docked on the right of the Flare window (Navigraph Charts, SimBrief, ...).

Most sites, Navigraph Charts among them, refuse to be shown inside another page (an <iframe>), so in the desktop
app each browser tab is a real Edge WebView2 placed over the dock's empty area in Flare's own window. The page
draws the toolbar and the tabs and tells Flare where the web area is (POST /api/browser); Flare moves, shows
and hides the WebView2 controls to match and sends back each tab's address and title ("browser" events).

The WebView2s share the main window's profile (Flare's "webview" folder), so a sign-in such as Navigraph's
is kept between launches. Outside the desktop app (Flare open in a browser) the page falls back to an
<iframe>, which works for sites that allow it.

The address and layout rules are plain functions so they can be tested anywhere.
"""
from __future__ import annotations

import itertools
import logging
import re
import threading
from typing import Any, Callable, Optional
from urllib.parse import quote_plus, urlsplit

log = logging.getLogger(__name__)

HOME = "https://charts.navigraph.com/"
SEARCH = "https://duckduckgo.com/?q="
_HOSTLIKE = re.compile(r"^(localhost|\d{1,3}(\.\d{1,3}){3}|[\w-]+(\.[\w-]+)+)(:\d+)?([/?#].*)?$", re.I)


def address(text: str) -> str:
    """What the address bar goes to: a web address as typed (https:// added when it has none), else a search."""
    s = " ".join(str(text or "").split())
    if not s:
        return ""
    if re.match(r"^https?://", s, re.I):
        return s if urlsplit(s).netloc else ""
    if " " not in s and _HOSTLIKE.match(s):
        return "https://" + s
    return SEARCH + quote_plus(s)


def allowed(url: str) -> bool:
    """Only web pages: no file:, javascript:, data: or Flare's own pages in the dock."""
    try:
        u = urlsplit(str(url or ""))
    except ValueError:
        return False
    return u.scheme in ("http", "https") and bool(u.hostname) and u.hostname not in ("127.0.0.1", "localhost", "::1")


def bounds(rect: Any, dpr: Any) -> Optional[tuple]:
    """The page's rect (CSS px: x, y, w, h) in window pixels; None if it's empty or not a rect."""
    try:
        x, y, w, h = (float(rect[k]) for k in ("x", "y", "w", "h"))
        scale = float(dpr or 1)
    except (KeyError, TypeError, ValueError):
        return None
    if not (0.25 <= scale <= 8) or w < 1 or h < 1:
        return None
    left, top = round(x * scale), round(y * scale)
    return left, top, max(1, round((x + w) * scale) - left), max(1, round((y + h) * scale) - top)


def tab_id(value: Any) -> str:
    s = str(value or "")
    return s if re.fullmatch(r"[\w-]{1,40}", s) else ""


class WebPane:
    """Browser tabs as WebView2 controls inside the main pywebview window (Windows, Edge WebView2 only).

    Every call can come from any thread; the work runs on the window's UI thread."""

    def __init__(self, window, publish: Callable[[str, dict], None]):
        self.window = window                     # the pywebview main window
        self.publish = publish
        self.views: dict[str, Any] = {}          # tab id -> WebView2
        self.cores: dict[str, Any] = {}          # tab id -> CoreWebView2, once it's ready
        self.pending: dict[str, str] = {}        # tab id -> address to load once it's ready
        self.rect: Optional[tuple] = None
        self.visible = False
        self.active = ""
        self._ids = itertools.count(1)
        self._lock = threading.Lock()

    # ------------------------------------------------------------------ plumbing
    def _form(self):
        return self.window.native

    def _ui(self, fn: Callable[[], None]) -> None:
        from System import Action                                # type: ignore[import-not-found]

        def run():
            try:
                fn()
            except Exception:
                log.exception("Web dock call failed")
        form = self._form()
        if form is None:
            raise RuntimeError("the window isn't open yet")
        form.BeginInvoke(Action(run))

    def _env(self):
        form = self._form()
        main = getattr(getattr(form, "browser", None), "webview", None) or getattr(form, "webview", None)
        return main.CoreWebView2.Environment

    def _state(self, tid: str, **extra) -> None:
        core = self.cores.get(tid)
        data = {"id": tid, **extra}
        if core is not None:
            try:
                data.update(url=str(core.Source or ""), title=str(core.DocumentTitle or ""),
                            back=bool(core.CanGoBack), forward=bool(core.CanGoForward))
                icon = getattr(core, "FaviconUri", None)
                if icon:
                    data["icon"] = str(icon)
            except Exception:
                pass
        self.publish("browser", data)

    # ------------------------------------------------------------------ the tabs
    def _create(self, tid: str, url: str = "", on_ready: Optional[Callable[[Any], None]] = None) -> None:
        """Make the WebView2 for a tab (UI thread)."""
        from Microsoft.Web.WebView2.WinForms import WebView2     # type: ignore[import-not-found]
        from System.Drawing import Color                         # type: ignore[import-not-found]
        form = self._form()
        wv = WebView2()
        wv.DefaultBackgroundColor = Color.FromArgb(255, 15, 15, 16)
        wv.Visible = False
        form.Controls.Add(wv)
        _ = wv.Handle                                            # WebView2 needs its window to start, even hidden
        self.views[tid] = wv
        if url:
            self.pending[tid] = url

        def ready(sender, args):
            if not args.IsSuccess:
                log.warning("Web dock tab didn't start: %s", args.InitializationException)
                self.publish("browser", {"id": tid, "error": "This page couldn't open (Edge WebView2 failed to start)."})
                return
            core = wv.CoreWebView2
            self.cores[tid] = core
            core.SourceChanged += lambda s, e: self._state(tid)
            core.DocumentTitleChanged += lambda s, e: self._state(tid)
            core.HistoryChanged += lambda s, e: self._state(tid)
            core.NavigationStarting += lambda s, e: self._state(tid, loading=True)
            core.NavigationCompleted += lambda s, e: self._state(tid, loading=False)
            if hasattr(core, "FaviconChanged"):
                core.FaviconChanged += lambda s, e: self._state(tid)
            core.NewWindowRequested += lambda s, e: self._new_window(e)
            if on_ready is not None:
                on_ready(core)
            go = self.pending.pop(tid, "")
            if go:
                core.Navigate(go)
            self._place()
        wv.CoreWebView2InitializationCompleted += ready
        wv.EnsureCoreWebView2Async(self._env())

    def _new_window(self, e) -> None:
        """A link that opens a new window (target=_blank, window.open, a sign-in popup) opens a new tab,
        keeping the link to the page that opened it."""
        url = str(e.Uri or "")
        if not allowed(url):
            e.Handled = True
            return
        tid = f"w{next(self._ids)}"
        deferral = e.GetDeferral()

        def ready(core):
            e.NewWindow = core
            e.Handled = True
            deferral.Complete()
        self._create(tid, on_ready=ready)
        self.active = tid
        self.publish("browser", {"id": tid, "opened": True, "url": url})

    def _place(self) -> None:
        """Show the active tab over the dock's web area; hide the others (UI thread)."""
        rect = self.rect
        for tid, wv in self.views.items():
            show = self.visible and tid == self.active and rect is not None
            if show and rect is not None:
                wv.SetBounds(*rect)
                wv.BringToFront()
            if bool(wv.Visible) != show:
                wv.Visible = show

    # ------------------------------------------------------------------ what the page asks for
    def open(self, tid: str, url: str) -> None:
        def do():
            self.active = tid
            core = self.cores.get(tid)
            if tid not in self.views:
                self._create(tid, url)
            elif core is not None and url:
                core.Navigate(url)
            elif url:
                self.pending[tid] = url
            self._place()
        self._ui(do)

    def go(self, tid: str, action: str) -> None:
        def do():
            core = self.cores.get(tid)
            if core is None:
                return
            if action == "back" and core.CanGoBack:
                core.GoBack()
            elif action == "forward" and core.CanGoForward:
                core.GoForward()
            elif action == "reload":
                core.Reload()
            elif action == "stop":
                core.Stop()
        self._ui(do)

    def close(self, tid: str) -> None:
        def do():
            wv = self.views.pop(tid, None)
            self.cores.pop(tid, None)
            self.pending.pop(tid, None)
            if wv is not None:
                self._form().Controls.Remove(wv)
                wv.Dispose()
        self._ui(do)

    def layout(self, rect: Optional[tuple], visible: bool, active: str = "") -> None:
        def do():
            self.rect, self.visible = rect, visible and rect is not None
            if active:
                self.active = active
            self._place()
        self._ui(do)


def attach(window, app) -> Optional[WebPane]:
    """The Web dock for the desktop window, when it runs on Edge WebView2 (Windows)."""
    try:
        import clr  # type: ignore[import-not-found]  # noqa: F401  (pythonnet: only there with WinForms)
        from webview.platforms import edgechromium  # noqa: F401
    except Exception:
        return None
    return WebPane(window, app.publish)
