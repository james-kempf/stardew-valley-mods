"""Mine timbers after the game: a support frame (posts + bolted crossbeams) on the right and a
wooden ladder climbing into the dark, and a lone post framing the left lantern (as in the PixelLab
study DodgeRoll/nexus/pixellab-v1.png). Light from the top-left: lit left/top faces, ink on the
shadow side, a one-cell crevice-dark cast shadow on the wall.
"""
import importlib.util
import os

POSTS = ((188, 5, 7), (244, 5, 7), (9, 44, 6))   # x, top, width; posts stand on the floor line
BEAMS = ((180, 11, 256, 6), (184, 52, 256, 5))   # x0, y, x1 (exclusive), height
FLOOR = 90
LADDER = (62, 30, 13)                        # x, top, width (rails 2 wide)


def post(cv, x, top, w):
    for y in range(top, FLOOR):
        cv.px(x + w, y, "wa0")                   # cast shadow on the wall
        cv.px(x - 1, y, "ink")
        cv.px(x + w - 1, y, "ink")
        cv.px(x, y, "wb3")
        cv.rect(x + 1, y, w - 3, 1, "wb2")
        cv.px(x + w - 2, y, "wb1")
        if (y * 7 + x) % 11 == 0:            # grain
            cv.px(x + 2, y, "wb1")
            cv.px(x + 2, y + 1, "wb1")
    cv.rect(x - 1, top - 1, w, 1, "ink")


def beam(cv, x0, y, x1, h):
    cv.rect(x0 + 1, y + h, x1 - x0, 1, "wa0")    # cast shadow
    cv.rect(x0, y - 1, x1 - x0, 1, "ink")
    cv.rect(x0, y + h - 1, x1 - x0, 1, "ink")
    cv.rect(x0, y, 1, h, "ink")
    cv.rect(x0 + 1, y, x1 - x0 - 1, 1, "wb3")
    cv.rect(x0 + 1, y + 1, x1 - x0 - 1, h - 3, "wb2")
    cv.rect(x0 + 1, y + h - 2, x1 - x0 - 1, 1, "wb1")
    for x in range(x0 + 6, x1 - 2, 9):           # grain dashes
        cv.rect(x, y + 2, 3, 1, "wb1")


def bolt(cv, x, y):
    cv.px(x, y, "st3")
    cv.px(x + 1, y, "st1")
    cv.px(x, y + 1, "st1")
    cv.px(x + 1, y + 1, "wa0")


def ladder(cv, x, top, w):
    for rx in (x, x + w - 2):
        for y in range(top, FLOOR + 1):
            cv.px(rx, y, "wb3" if rx == x else "wb2")
            cv.px(rx + 1, y, "wb1")
            cv.px(rx + 2, y, "ink")
            cv.px(rx - 1, y, "ink")
    for y in range(top + 3, FLOOR - 1, 7):
        cv.rect(x + 1, y - 1, w - 2, 1, "ink")
        cv.rect(x + 2, y, w - 4, 1, "wb3")
        cv.rect(x + 2, y + 1, w - 4, 1, "wb1")
        cv.rect(x + 2, y + 2, w - 4, 1, "ink")
        cv.rect(x + 3, y + 3, w - 4, 1, "wa0")   # cast shadow


def draw(cv, rng, params):
    ladder(cv, *LADDER)
    for p in POSTS:
        post(cv, *p)
    for b in BEAMS:
        beam(cv, *b)
    for (x, top, w) in POSTS:
        for (x0, y, x1, h) in BEAMS:
            if x0 <= x and y >= top:                 # only where the beam crosses this post
                bolt(cv, x + w // 2 - 1, y + (h - 2) // 2)
    for (x0, y, x1, h) in BEAMS:                 # sawn end grain
        cv.rect(x0 + 1, y + 1, 2, h - 2, "wb3")
        cv.px(x0 + 2, y + h - 2, "wb1")
    _glow().apply(cv)


def _glow():
    """Lantern glow helper effects/glow.py (effects load by path, so import it by path too)."""
    spec = importlib.util.spec_from_file_location("action_glow", os.path.join(os.path.dirname(__file__), "glow.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod
