"""Flash halo around the ring, then the bolt with its two forks (glow dithered by cell parity)."""
import math

from cover.canvas import outline_of

RING = (82, 87)
HIT = (83, 85)
TOP = (122, 14)


def line(p0, p1):
    n = max(abs(p1[0] - p0[0]), abs(p1[1] - p0[1]), 1)
    return [(round(p0[0] + (p1[0] - p0[0]) * t / n), round(p0[1] + (p1[1] - p0[1]) * t / n)) for t in range(n + 1)]


def bolt(cv, pts, inner_c, fat):
    core = set()
    for a, b in zip(pts, pts[1:]):
        core |= set(line(a, b))
    if fat:
        core |= {(x + 1, y) for (x, y) in core}
    inner = outline_of(core)
    outer = outline_of(core | inner)
    outer2 = outline_of(core | inner | outer)
    for (x, y) in outer2:
        if (x + y) % 2 == 0 and x % 2 == 0:
            cv.px(x, y, "el0")
    for (x, y) in outer:
        if (x + y) % 2 == 0:
            cv.px(x, y, "el0")
    for (x, y) in inner:
        cv.px(x, y, inner_c)
    for (x, y) in core:
        cv.px(x, y, "white")


def draw(cv, rng, params):
    cx, cy = RING[0], RING[1]
    for y in range(cy - 18, cy + 19):
        for x in range(cx - 18, cx + 19):
            d = math.hypot(x - cx, y - cy)
            if d <= 3:
                cv.px(x, y, "white")
            elif d <= 5:
                cv.px(x, y, "yl1")
            elif d <= 8:
                cv.px(x, y, "yl1" if (x + y) % 2 else "el1")
            elif d <= 12:
                cv.px(x, y, "el1" if (x + y) % 2 == 0 else "el0")
            elif d <= 16 and (x + y) % 2 == 0 and x % 2 == 0:
                cv.px(x, y, "el1")
    main = [TOP, (116, 26), (118, 31), (101, 44), (109, 48), (89, 63), (94, 66), (81, 78), (87, 81), (HIT[0], HIT[1])]
    bolt(cv, [(117, 30), (109, 32), (100, 35), (90, 36), (81, 43), (72, 49)], "el1", False)
    bolt(cv, [(109, 49), (112, 60), (116, 64), (118, 69)], "el1", False)
    bolt(cv, main, "yl1", True)
