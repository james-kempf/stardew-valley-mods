"""Mine wall after the game's brown mine levels: packed amber boulders under a black void ceiling.

Deconstructed from the game: rounded lumps (~12x9 cells) in offset rows, each lit from the top-left
(highlight cap, base, dark lower-right rim) with dark crevices between; the wall's top edge is a bumpy
silhouette against the void; light pools around the lanterns and the wall darkens toward its foot.
The rng draw order is boulder rows, then the edge bumps; keep it fixed.
"""
import importlib.util
import math
import os

HORIZON = 90                              # first floor row (floor.py uses the same)
LANTERNS = ((216, 27, 46), (40, 63, 40))  # glass centre x, y, glow radius (props lantern*.json)
KEYS = ["wa0", "wa1", "wa2", "wa3", "wa4"]


def top_edge(x):
    """Base height of the wall top: low under the title, rising behind the timbers on the right."""
    t = max(0.0, min(1.0, (x - 172) / 16.0))
    return round(44 - 37 * (t * t * (3 - 2 * t)))


def light(x, y):
    v = 0.25 + 0.35 * max(0.0, 1 - math.hypot((x - 128) / 150.0, (y - 80) / 60.0))
    for (lx, ly, r) in LANTERNS:
        v = max(v, 1.0 - math.hypot(x - lx, (y - ly) * 1.15) / r)
    if y > HORIZON - 8:                       # the wall foot sits in shadow
        v -= (y - (HORIZON - 8)) * 0.06
    return v


def drop(x, y):
    """Ramp steps to darken a whole boulder (lit at its centre): 0 in full light, 3 in the dark."""
    return min(3, round(2.6 * (1.0 - max(0.0, min(1.0, light(x, y))))))


def draw(cv, rng, params):
    W = cv.W
    shade = [[None] * W for _ in range(HORIZON)]     # None = crevice, else 1..4 ramp index
    dk = [[0] * W for _ in range(HORIZON)]           # per-boulder darkening
    y, row = 0, 0
    while y < HORIZON + 4:
        h = rng.randrange(9, 12)
        x = -rng.randrange(0, 10) - (row % 2) * 7
        while x < W:
            w = rng.randrange(9, 14)
            jy = rng.randrange(-2, 2)
            hh = h + rng.randrange(0, 3)
            cx, cy = x + (w - 1) / 2.0, y + jy + (hh - 1) / 2.0
            bd = drop(round(cx), round(cy))
            rx, ry = (w - 1) / 2.0, (hh - 1) / 2.0
            for j in range(int(cy - ry) - 1, int(cy + ry) + 2):
                for i in range(int(cx - rx) - 1, int(cx + rx) + 2):
                    if not (0 <= i < W and 0 <= j < HORIZON):
                        continue
                    u, v = (i - cx) / rx, (j - cy) / ry
                    r = abs(u) ** 2.1 + abs(v) ** 2.1
                    if r > 1.0:
                        continue
                    s = 0.45 * (-v) + 0.25 * (-u)          # facing the top-left light
                    if r > 0.55 and u + v > 0.2:
                        k = 1                                # dark lower-right rim
                    elif s > 0.3 and r < 0.8:
                        k = 4                                # highlight cap
                    elif s > 0.0:
                        k = 3
                    else:
                        k = 2
                    shade[j][i] = k
                    dk[j][i] = bd + (1 if j > HORIZON - 6 and k < 4 else 0)
            x += w
        y += h
        row += 1

    bumps = [round(1.6 * math.sin(x / 4.3 + rng.random()) + 1.2 * math.sin(x / 1.9)) for x in range(W)]
    for y in range(HORIZON):
        for x in range(W):
            edge = top_edge(x) + bumps[x]
            if y < edge:
                cv.px(x, y, "ink")
                continue
            k = shade[y][x]
            if k is None:
                cv.px(x, y, "wa0")
                continue
            if y == edge:                             # crown of the top boulders catches a rim of light
                k = max(k, 3)
            cv.px(x, y, KEYS[max(0, k - dk[y][x])])
    _glow().apply(cv)


def _glow():
    """Lantern glow helper effects/glow.py (effects load by path, so import it by path too)."""
    spec = importlib.util.spec_from_file_location("action_glow", os.path.join(os.path.dirname(__file__), "glow.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod
