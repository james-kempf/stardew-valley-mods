"""Sky gradient (Bayer-dithered across each step) and three clouds."""
import math

BAYER = ((0.0, 0.5), (0.75, 0.25))
HORIZON = 90


def lit(x, y, v, lo, hi):
    n = math.floor(v)
    if v - n > BAYER[y % 2][x % 2]:
        n += 1
    return max(lo, min(hi, n))


def disc(cx, cy, r):
    return {(i, j) for j in range(cy - r, cy + r + 1) for i in range(cx - r, cx + r + 1)
            if (i - cx) ** 2 + (j - cy) ** 2 <= r * r + r * 0.6}


def cloud(cv, cx, cy, parts):
    pts = set()
    for (dx, dy, r) in parts:
        pts |= disc(cx + dx, cy + dy, r)
    pts = {(x, y) for (x, y) in pts if y <= cy + 3}
    ring = {q for (x, y) in pts for q in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)) if q not in pts}
    for (x, y) in ring:
        if (x, y - 1) in pts or (x + y) % 2 == 0:
            cv.px(x, y, "sk2")
    for (x, y) in pts:
        cv.px(x, y, "cl0" if (x, y + 2) not in pts else "white")


def draw(cv, rng, params):
    for y in range(HORIZON + 8):
        for x in range(cv.W):
            cv.px(x, y, ("sk0", "sk1", "sk2", "sk3")[lit(x, y, 3.4 * y / float(HORIZON), 0, 3)])
    cloud(cv, 86, 64, [(-6, 2, 3), (0, -2, 5), (6, 2, 3)])
    cloud(cv, 210, 74, [(-7, 2, 5), (0, -3, 6), (8, 2, 5)])
    cloud(cv, 24, 11, [(-5, 2, 3), (2, -2, 5), (8, 2, 3)])
