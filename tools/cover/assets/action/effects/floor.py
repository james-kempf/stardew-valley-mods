"""Mine floor after the game's brown levels, restyled after the PixelLab study
(DodgeRoll/nexus/pixellab-v1.png).

A broad pool of lit dirt (fl4) in the middle of the floor that falls off through dithered fl3 to dark
fl2 toward the sides and the wall; the dirt is grainy with scattered specks (dark 1-2 cell flecks and
a few lit grains) instead of a regular pattern; a few round pebbles (lit cap, dark crescent below); the
wall's cast shadow along the top; and a lip of rounded rocks before the dark void along the bottom.
The rng draw order is specks, pebbles, then the rim rocks; keep it fixed.
"""
import importlib.util
import math
import os

HORIZON = 90
BAYER = ((0.0, 0.5), (0.75, 0.25))
FL = ["fl0", "fl1", "fl2", "fl3", "fl4"]


def light(x, y):
    v = 1.3 - 1.0 * math.hypot((x - 128) / 140.0, (y - 116) / 32.0)
    v -= max(0, 5 - (y - HORIZON)) * 0.2       # cast shadow under the wall
    return v


def level(x, y):
    """1..4 base level (fl1 only in the wall's shadow, fl2 at the sides, fl4 in the lit pool)."""
    d = 1.0 + max(0.0, min(3.0, 3.0 * light(x, y)))
    n = math.floor(d)
    if max(0.0, min(1.0, (d - n - 0.4) / 0.2)) > BAYER[y % 2][x % 2]:
        n += 1
    return max(1, min(n, 4))


def rim(x):
    return 138 + round(1.2 * math.sin(x / 6.0 + 0.7) + 0.8 * math.sin(x / 2.7))


def draw(cv, rng, params):
    W, H = cv.W, cv.H
    lv = [[level(x, y) for x in range(W)] for y in range(H)]
    for y in range(HORIZON, H):
        for x in range(W):
            cv.px(x, y, FL[lv[y][x]])

    # specks: dark flecks of 1-2 cells and a few lit grains
    for _ in range(240):
        x, y = rng.randrange(0, W - 1), rng.randrange(HORIZON + 1, H - 8)
        b = lv[y][x]
        if rng.random() < 0.8:
            cv.px(x, y, FL[b - 1])
            if rng.random() < 0.4:
                cv.px(x + 1, y, FL[b - 1])
        elif b < 4:
            cv.px(x, y, FL[b + 1])

    # pebbles: round bumps, lit cap and dark crescent below
    for _ in range(14):
        x, y = rng.randrange(4, W - 4), rng.randrange(HORIZON + 8, H - 10)
        b = lv[y][x]
        for (i, j) in ((-1, 0), (0, 0), (1, 0), (0, -1), (-1, -1)):
            cv.px(x + i, y + j, FL[min(4, b + 1)] if j < 0 or i < 0 else FL[b])
        for i in (-1, 0, 1):
            cv.px(x + i, y + 1, FL[b - 1])

    # bottom lip: a row of small rounded rocks, then the void
    x = -rng.randrange(0, 6)
    while x < W:
        w, h = rng.randrange(6, 11), rng.randrange(4, 6)
        top = rim(x + w // 2) - h + 2
        for j in range(h):
            for i in range(w):
                u, v = (i - (w - 1) / 2) / (w / 2), (j - (h - 1) / 2) / (h / 2)
                if u * u + v * v > 1.0:
                    continue
                k = 3 if v < -0.3 and u < 0.3 else (1 if v > 0.35 or u > 0.6 else 2)
                cv.px(x + i, top + j, FL[k])
        x += w - 1
    for x in range(W):
        e = rim(x) + 2
        cv.px(x, e - 1, "fl0")
        for y in range(e, H):
            cv.px(x, y, "ink")
    _glow().apply(cv)


def _glow():
    """Lantern glow helper effects/glow.py (effects load by path, so import it by path too)."""
    spec = importlib.util.spec_from_file_location("action_glow", os.path.join(os.path.dirname(__file__), "glow.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod
