"""The Web dock: what the address bar opens, which pages may open, where the tab's browser goes, and its API."""
import json

from flare.webpane import SEARCH, address, allowed, bounds, tab_id

from test_server_api import api  # noqa: F401  (the running local API)


def test_address_bar():
    assert address("charts.navigraph.com") == "https://charts.navigraph.com"
    assert address("  https://charts.navigraph.com/airport/EGLL ") == "https://charts.navigraph.com/airport/EGLL"
    assert address("http://example.com") == "http://example.com"
    assert address("skyvector.com/airport/KMIA?x=1") == "https://skyvector.com/airport/KMIA?x=1"
    assert address("localhost:8080") == "https://localhost:8080"
    assert address("EGLL charts") == SEARCH + "EGLL+charts"
    assert address("EGLL") == SEARCH + "EGLL"                  # one word without a dot: a search
    assert address("") == "" and address("   ") == ""
    assert address("https://") == ""


def test_only_web_pages_open():
    assert allowed("https://charts.navigraph.com/") and allowed("http://example.com/x")
    for bad in ("javascript:alert(1)", "file:///C:/Windows", "data:text/html,hi", "http://127.0.0.1:8765/api/app",
                "http://localhost/", "https://", "", None, "ftp://example.com"):
        assert not allowed(bad), bad


def test_bounds_follow_the_screen_scale():
    assert bounds({"x": 900, "y": 120, "w": 500, "h": 700}, 1) == (900, 120, 500, 700)
    assert bounds({"x": 900.4, "y": 120, "w": 500, "h": 700}, 1.5) == (1351, 180, 750, 1050)
    assert bounds({"x": 0, "y": 0, "w": 0, "h": 700}, 1) is None          # dock hidden
    assert bounds({"x": 0, "y": 0}, 1) is None
    assert bounds("nope", 1) is None
    assert bounds({"x": 0, "y": 0, "w": 10, "h": 10}, 100) is None


def test_tab_ids():
    assert tab_id("tk3x9a1b") == "tk3x9a1b" and tab_id("w12") == "w12"
    assert tab_id("../x") == "" and tab_id("") == "" and tab_id("a" * 41) == ""


def test_browser_api(api):  # noqa: F811
    call, app, _ = api
    post = lambda d, **kw: call("/api/browser", "POST", d, **kw)              # noqa: E731
    # the address bar works without the desktop window (Flare open in a browser falls back to a frame)
    assert json.loads(post({"op": "address", "text": "charts.navigraph.com"})[2])["url"] == "https://charts.navigraph.com"
    assert json.loads(post({"op": "address", "text": "javascript:alert(1)"})[2])["url"].startswith(SEARCH)
    assert post({"op": "open", "id": "t1", "url": "charts.navigraph.com"})[0] == 404      # no desktop window
    assert post({"op": "external", "url": "file:///etc/passwd"})[0] == 400
    assert post({"op": "address", "text": "x.com"}, flare=False)[0] == 403
    done = []

    class Pane:
        def open(self, tid, url): done.append(("open", tid, url))

        def go(self, tid, action): done.append((action, tid))

        def close(self, tid): done.append(("close", tid))

        def layout(self, rect, visible, active=""): done.append(("layout", rect, visible, active))
    app.browser = Pane()
    assert json.loads(call("/api/app")[2])["can_browser"] is True
    r = post({"op": "open", "id": "t1", "url": "charts.navigraph.com"})
    assert r[0] == 200 and json.loads(r[2])["url"] == "https://charts.navigraph.com"
    assert post({"op": "open", "id": "t1", "url": "http://127.0.0.1:1/api/app"})[0] == 400
    assert post({"op": "open", "id": "../x", "url": "a.com"})[0] == 400
    post({"op": "back", "id": "t1"})
    post({"op": "reload", "id": "t1"})
    post({"op": "layout", "id": "t1", "visible": True, "dpr": 2, "rect": {"x": 10, "y": 20, "w": 300, "h": 400}})
    post({"op": "layout", "id": "t1", "visible": True, "dpr": 1, "rect": {"x": 0, "y": 0, "w": 0, "h": 0}})
    post({"op": "close", "id": "t1"})
    assert post({"op": "explode", "id": "t1"})[0] == 400
    assert done == [("open", "t1", "https://charts.navigraph.com"), ("back", "t1"), ("reload", "t1"),
                    ("layout", (20, 40, 600, 800), True, "t1"), ("layout", None, False, "t1"), ("close", "t1")]
