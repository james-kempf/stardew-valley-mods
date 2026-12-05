"""Fog filling the stone gate, in the gate sprite's colours: swirling bands of pale lilac light, brightest
behind the boss's shoulders and low near the threshold, dimmer at the stones, crossed by thin magenta wisps
that slant down to the right like the sprite's streaks (wisp placement: rng). A halo behind the boss's head and shoulders makes its silhouette read."""
import math
import os

from cover.compile import _load_py

A = _load_py(os.path.join(os.path.dirname(os.path.abspath(__file__)), "arch.py"), "abyss_arch")

BAYER = ((0.0, 0.5), (0.75, 0.25))
X0, X1, Y0, Y1 = A.X0, A.X1, A.TOP, A.Y1
HALO = (128, 40)
RAMP = ("fg0", "fg1", "fg2", "fg3")


def lit(x, y, v, lo, hi):
    """Quantise v onto the ramp; only the middle 40% between two steps is dithered, so flat areas stay flat."""
    n = math.floor(v)
    f = min(1.0, max(0.0, (v - n - 0.3) / 0.4))
    if f > BAYER[y % 2][x % 2]:
        n += 1
    return max(lo, min(hi, n))


def draw(cv, rng, params):
    cx = (X0 + X1) / 2.0
    for y in range(Y0, Y1 + 1):
        for x in range(X0, X1 + 1):
            if not A.inside(x, y):
                continue
            swirl = math.sin(y * 0.19 + x * 0.06 + 1.6 * math.sin(x * 0.11)) \
                + 0.6 * math.sin(y * 0.07 - x * 0.17 + 1.0)
            v = 1.6 + 0.5 * swirl + 0.9 * (y - Y0) / (Y1 - Y0)
            v -= 1.6 * (abs(x - cx) / ((X1 - X0) / 2.0)) ** 2
            v += 1.1 * max(0.0, 1.0 - math.hypot((x - HALO[0]) / 1.3, y - HALO[1]) / 40.0)   # glow behind the boss
            cv.px(x, y, RAMP[lit(x, y, v, 0, 3)])
    for k in range(9):                                  # magenta wisps, slanting down to the right
        x0 = rng.randrange(X0 + 4, X1 - 20)
        y0 = rng.randrange(Y0 + 10, Y1 - 10)
        n = rng.randrange(14, 30)
        ph = rng.random() * 6.3
        for i in range(n):
            x = x0 + i
            y = round(y0 + 0.3 * i + 1.5 * math.sin(i * 0.25 + ph))
            if A.inside(x, y) and A.inside(x, y - 1) and 2 < i < n - 2:
                cv.px(x, y, "mg")
                cv.px(x, y - 1, "mg1")
            elif A.inside(x, y):
                cv.px(x, y, "mg1")
