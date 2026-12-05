"""Mine floor after the game's brown levels (colours resampled from the reference screenshot).

Deconstructed from the game: warm dirt that is reddish in shadow and orange-brown where lit; a
staggered lattice of short dark diagonal scratches, each with a lit cell on its lower edge (a groove
lit from the top-left); a few round pebbles (lit cap, dark crescent below); the wall's cast shadow
along the top; and a lip of rounded rocks before the dark void along the bottom.
The rng draw order is scratches, pebbles, then the rim rocks; keep it fixed.
"""
import importlib.util
import math
import os

HORIZON = 90
BAYER = ((0.0, 0.5), (0.75, 0.25))
FL = ["fl0", "fl1", "fl2", "fl3", "fl4"]


def light(x, y):
    v = 1.2 - 1.05 * math.hypot((x - 140) / 140.0, (y - 112) / 36.0)
    v -= max(0, 6 - (y - HORIZON)) * 0.16      # cast shadow under the wall
    return v


def level(x, y):
    """1..3 base level (fl1..fl3); fl0 is for scratches and shadow, fl4 for highlights and glow."""
    d = 1.0 + max(0.0, min(2.0, 2.2 * light(x, y)))
    n = math.floor(d)
    if max(0.0, min(1.0, (d - n - 0.4) / 0.2)) > BAYER[y % 2][x % 2]:
        n += 1
    return min(n, 3)


def rim(x):
    return 138 + round(1.2 * math.sin(x / 6.0 + 0.7) + 0.8 * math.sin(x / 2.7))


def draw(cv, rng, params):
    W, H = cv.W, cv.H
    lv = [[level(x, y) for x in range(W)] for y in range(H)]
    for y in range(HORIZON, H):
        for x in range(W):
            cv.px(x, y, FL[lv[y][x]])

    # scratches: staggered lattice (9 x 6), "\" dashes 2-3 cells long, lit cell under the first one
    for r, gy in enumerate(range(HORIZON + 4, H - 6, 6)):
        for gx in range((r % 2) * 4 + 1, W, 9):
            x, y = gx + rng.randrange(-1, 2), gy + rng.randrange(-1, 2)
            if not (0 <= x < W - 3):
                continue
            b = lv[y][x]
            n = rng.randrange(2, 4)
            for i in range(n):
                cv.px(x + i, y + i, FL[b - 1])
            cv.px(x, y + 1, FL[b + 1])

    # pebbles: round bumps, lit cap and dark crescent below
    for _ in range(14):
        x, y = rng.randrange(4, W - 4), rng.randrange(HORIZON + 8, H - 10)
        b = lv[y][x]
        for (i, j) in ((-1, 0), (0, 0), (1, 0), (0, -1), (-1, -1)):
            cv.px(x + i, y + j, FL[b + 1] if j < 0 or i < 0 else FL[b])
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
