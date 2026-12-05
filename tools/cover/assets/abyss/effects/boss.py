"""The boss: an unidentifiable dark shape standing in the fog wall. A hulking silhouette built from
ellipses (SHAPE picks the outline), its edge ragged and dithered into the fog so no feature reads,
a faint fog-lit rim on top from the halo behind it, and only a hint of two glowing eyes."""
import math
import os

from cover.compile import _load_py

A = _load_py(os.path.join(os.path.dirname(os.path.abspath(__file__)), "arch.py"), "abyss_arch")

C = 128.0                  # doorway centre x (canvas centre)
BOTTOM = 96
SHAPE = "hunch"
BAYER4 = ((0, 8, 2, 10), (12, 4, 14, 6), (3, 11, 1, 9), (15, 7, 13, 5))


def ell(x, y, cx, cy, rx, ry):
    return ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2


def field(x, y):
    """<= 1 inside the silhouette (min over the parts)."""
    if SHAPE == "hunch":         # a huge hunched mass: head sunk between massive shoulders, long arms
        parts = (ell(x, y, C, 44, 9, 8), ell(x, y, C - 15, 52, 17, 13), ell(x, y, C + 15, 52, 17, 13),
                 ell(x, y, C, 72, 24, 24), ell(x, y, C - 31, 74, 7, 20), ell(x, y, C + 31, 74, 7, 20))
    elif SHAPE == "horned":      # horned head on a broad chest, spiked shoulders
        parts = (ell(x, y, C, 46, 8, 9), ell(x, y, C, 66, 26, 12), ell(x, y, C, 84, 18, 16),
                 ell(x, y, C - 24, 80, 7, 14), ell(x, y, C + 24, 80, 7, 14))
        for side in (-1, 1):     # horns: thick arcs sweeping out and up
            for k in range(30):
                t = k / 29.0
                hx = C + side * (5 + 16 * t)
                hy = 40 - 16 * t + 10 * t * t
                parts += (ell(x, y, hx, hy, 2.6 - 1.6 * t, 2.6 - 1.6 * t),)
    else:                        # "shroud": a tall cowled shape with a jagged crest, cloak to the floor
        crest = 0.0
        if abs(x - C) < 18:
            crest = 3.0 * abs(math.sin((x - C) * 0.55))
        parts = (ell(x, y, C, 42 + crest * 0.5, 12, 12), ell(x, y, C, 72, 22, 28),
                 ell(x, y, C, 90, 30, 12))
    return min(parts)


def draw(cv, rng, params):
    body = set()
    for y in range(18, BOTTOM + 1):
        for x in range(81, 176):
            f = field(x, y)
            # ragged edge: noise pushes the outline in and out
            f += 0.10 * math.sin(x * 1.7 + y * 0.9) + 0.08 * math.sin(x * 0.6 - y * 2.3)
            if f <= 1.0 and A.inside(x, y):
                body.add((x, y, f))
    cells = {(x, y) for x, y, _ in body}
    # close one-cell fog holes left by the ragged edge (3+ body neighbours)
    for x in range(81, 176):
        for y in range(18, BOTTOM + 1):
            if (x, y) not in cells and A.inside(x, y) and sum((x + dx, y + dy) in cells
                                           for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))) >= 3:
                body.add((x, y, 0.5))
    cells = {(x, y) for x, y, _ in body}
    for x, y, f in body:
        t = BAYER4[y % 4][x % 4] / 16.0
        if f > 0.7 and (f - 0.7) / 0.3 > t:          # soft, dithered edge into the fog
            cv.px(x, y, "bs2")
            continue
        top = (x, y - 1) not in cells or (x, y - 2) not in cells
        cv.px(x, y, "bs1" if top else "ink")
    eyes = {"hunch": (52, 4), "horned": (47, 3), "shroud": (44, 4)}[SHAPE]
    ey, dx = eyes
    for sx in (-1, 1):
        x = int(C + sx * dx) - (1 if sx < 0 else 0)
        cv.px(x, ey, "ey0")
        cv.px(x + (1 if sx < 0 else -1), ey, "ey0")
        cv.px(x, ey, "ey1")
