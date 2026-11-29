"""Night sky lit by the flash, then the storm clouds. Draw order: sky, cloud puffs, lumps (rng: puffs only)."""
import math

BAYER = ((0.0, 0.5), (0.75, 0.25))
HIT = (83, 85)       # top of the raised hand, cells
TOP = (122, 14)       # where the bolt leaves the cloud


def step(v):
    n = math.floor(v)
    return n + max(0.0, min(1.0, ((v - n) - 0.35) / 0.3))


def lit(x, y, v, lo, hi):
    lv = step(v)
    n = math.floor(lv)
    if lv - n > BAYER[y % 2][x % 2]:
        n += 1
    return max(lo, min(hi, n))


def flash(x, y, cx, cy, r, amp, sy=1.0):
    """Light falloff; r is a radius in tenths of a cell so the tuning values stay readable."""
    return amp * max(0.0, 1.0 - math.hypot(x - cx, (y - cy) * sy) / (r / 10.0))


def disc(cx, cy, r):
    return {(i, j) for j in range(cy - r, cy + r + 1) for i in range(cx - r, cx + r + 1)
            if (i - cx) ** 2 + (j - cy) ** 2 <= r * r + r * 0.6}


def draw(cv, rng, params):
    W, H = cv.W, cv.H
    px = cv.px
    for y in range(H):
        for x in range(W):
            v = 0.2 + 1.3 * y / 104.0
            v += flash(x, y, HIT[0], HIT[1] - 16, 900, 2.9, 1.15)
            v = max(v, flash(x, y, TOP[0], TOP[1], 560, 3.2))
            px(x, y, ("sk0", "sk1", "sk2", "sk3", "sk4")[lit(x, y, v, 0, 4)])

    puffs = []
    x = -8
    while x < W + 8:
        r = rng.randrange(8, 16)
        puffs.append((x, rng.randrange(-5, 7), r))
        if rng.random() < 0.7:
            puffs.append((x + rng.randrange(-5, 7), rng.randrange(11, 19), r - rng.randrange(3, 6)))
        x += rng.randrange(10, 16)
    puffs += [(TOP[0] - 11, TOP[1] - 2, 11), (TOP[0] + 8, TOP[1] - 3, 11), (TOP[0] - 2, TOP[1] + 3, 8)]
    cloud = set()
    for (cx, cy, r) in puffs:
        cloud |= {(i, j) for (i, j) in disc(cx, cy, r) if 0 <= i < W and 0 <= j < H}
    ramp = ("cl0", "cl1", "cl2", "cl3")
    for (x, y) in cloud:
        under = (x, y + 1) not in cloud
        rim = (x, y - 1) not in cloud
        v = 0.8 + (1.0 if under else 0.0) + (0.6 if rim else 0.0) - 0.4 * ((x, y - 2) not in cloud and not rim)
        v += flash(x, y, TOP[0], TOP[1], 760, 2.2, 1.4)
        px(x, y, ramp[lit(x, y, v, 0, 3)])
    for (cx, cy, r) in puffs:   # lumps: upper arc of each lower puff, one shade lighter
        if cy < 10:
            continue
        own = disc(cx, cy, r)
        for (x, y) in own:
            if (x, y - 1) not in own and y < cy - r // 3 and (x, y) in cloud:
                px(x, y, ramp[min(3, int(1.4 + flash(x, y, TOP[0], TOP[1], 760, 2.2, 1.4)))])
