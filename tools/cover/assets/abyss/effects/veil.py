"""Fog in front of the boss, so it stands *behind* the fog wall: the lower part of the silhouette
dissolves into thick fog near the threshold (ordered dither over whatever is below)."""

import os

from cover.compile import _load_py

A = _load_py(os.path.join(os.path.dirname(os.path.abspath(__file__)), "arch.py"), "abyss_arch")

BAYER4 = ((0, 8, 2, 10), (12, 4, 14, 6), (3, 11, 1, 9), (15, 7, 13, 5))
X0, X1, Y0, Y1 = A.X0, A.X1, A.TOP, A.Y1
BOSS = ("ink", "bs1", "bs2", "ey0", "ey1")
FOG = ("fg0", "fg1", "fg2", "fg3")
WISP = ("mg", "mg1")


def draw(cv, rng, params):
    for y in range(Y0, Y1 + 1):
        for x in range(X0, X1 + 1):
            if not A.inside(x, y):
                continue
            t = BAYER4[y % 4][x % 4] / 16.0
            under = cv.grid[y][x]
            a = max(0.0, (y - 78) / 18.0) ** 1.3        # thick fog low in the doorway
            if a <= t:
                continue
            if under in BOSS:
                cv.px(x, y, "fg0" if a < 0.9 else "fg1")
            elif under in WISP and a > 0.6:
                cv.px(x, y, "fg2")
            elif under in FOG and a > 0.9 and under != "fg3":
                cv.px(x, y, FOG[FOG.index(under) + 1])
