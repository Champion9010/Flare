"""Remembering the main window's screen, position and size between launches."""
from flare.winplace import centred, fitted, load, on_screen, parse, save, screen_of

LEFT = (-1920, 0, 0, 1040)          # a second screen to the left of the main one
MAIN = (0, 0, 2560, 1400)


def test_saved_place_round_trips(tmp_path):
    f = tmp_path / "window.json"
    save(f, {"x": -1800, "y": 40, "w": 1400, "h": 900, "maximized": True})
    assert load(f) == {"x": -1800, "y": 40, "w": 1400, "h": 900, "maximized": True}
    assert load(tmp_path / "missing.json") is None
    f.write_text("{not json")
    assert load(f) is None


def test_bad_places_are_ignored():
    assert parse({"x": 0, "y": 0, "w": 50, "h": 900}) is None            # too small
    assert parse({"x": -32000, "y": -32000, "w": 160, "h": 28}) is None  # Windows' minimised spot
    assert parse({"x": 0, "y": 0}) is None


def test_only_restored_onto_a_connected_screen():
    on_left = parse({"x": -1800, "y": 40, "w": 1400, "h": 900})
    assert on_screen(on_left, [LEFT, MAIN])
    assert not on_screen(on_left, [MAIN])                                  # that screen is unplugged now
    assert not on_screen(parse({"x": 100, "y": 1380, "w": 800, "h": 600}), [MAIN])   # top bar below the screen
    assert not on_screen(parse({"x": 100, "y": -500, "w": 800, "h": 600}), [MAIN])   # top bar above it
    assert on_screen(parse({"x": 2400, "y": 10, "w": 800, "h": 600}), [MAIN])        # partly off the right: still grabbable


def test_fitted_to_a_screen_that_got_smaller():
    big = parse({"x": -1900, "y": 0, "w": 2400, "h": 1300})
    assert screen_of(big, [LEFT, MAIN]) == LEFT
    f = fitted(big, LEFT)
    assert (f["x"], f["y"], f["w"], f["h"]) == (-1920, 0, 1920, 1040)


def test_launch_screen_centred_where_the_window_opens():
    assert centred((380, 460), {"x": -1800, "y": 40, "w": 1400, "h": 900}) == (-1290, 260)
