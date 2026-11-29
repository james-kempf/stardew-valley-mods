"""Far hill, farmhouse, bare tree, foreground meadow, tufts, puddles. Rng: tufts only."""
import math

BAYER = ((0.0, 0.5), (0.75, 0.25))
HIT = (83, 85)
FEET = 125


def lit(x, y, v, lo, hi):
    n = math.floor(v)
    f = v - n
    lv = n + max(0.0, min(1.0, (f - 0.35) / 0.3))
    n = math.floor(lv)
    if lv - n > BAYER[y % 2][x % 2]:
        n += 1
    return max(lo, min(hi, n))


def flash(x, y, cx, cy, r, amp, sy):
    """Light falloff; r is a radius in tenths of a cell."""
    return amp * max(0.0, 1.0 - math.hypot(x - cx, (y - cy) * sy) / (r / 10.0))


def hill_y(x):
    return int(94 + 4 * math.sin(x / 29.6 + 1.0) + 1.6 * math.sin(x / 8.8))


def ground_y(x):
    return int(108 + 3 * math.sin(x / 49 + 2.2))


def draw(cv, rng, params):
    W, H = cv.W, cv.H
    px, rect = cv.px, cv.rect
    for x in range(W):
        for y in range(hill_y(x), H):
            px(x, y, ("hl0", "hl1")[lit(x, y, flash(x, y, HIT[0], FEET, 880, 1.6, 1.6), 0, 1)])
        px(x, hill_y(x), "ink")

    hx = 108                                # farmhouse silhouette: walls, stepped roof, chimney, lit window, door
    base = hill_y(hx + 13) + 2
    rect(hx, base - 13, 26, 13, "ink")
    for j in range(9):
        rect(hx - 3 + j, base - 14 - j, 32 - 2 * j, 1, "ink")
    rect(hx + 19, base - 25, 4, 9, "ink")
    rect(hx + 5, base - 9, 5, 5, "win")
    rect(hx + 7, base - 9, 1, 5, "ink")
    rect(hx + 5, base - 7, 5, 1, "ink")
    rect(hx + 16, base - 8, 4, 8, "hl0")

    def branch(x, y, ang, length, width):
        for s in range(length):
            rect(x + round(s * math.cos(ang)), y - round(s * math.sin(ang)), width, 1, "ink")
        return x + round(length * math.cos(ang)), y - round(length * math.sin(ang))

    tx = 17                                 # bare tree bent by the wind
    ty = hill_y(tx) + 3
    top = branch(tx, ty, math.radians(97), 32, 3)
    branch(top[0], top[1], math.radians(150), 12, 2)
    branch(top[0], top[1], math.radians(70), 13, 2)
    branch(top[0] + 1, top[1] + 1, math.radians(20), 10, 2)
    branch(tx, ty - 17, math.radians(25), 14, 2)
    branch(tx, ty - 22, math.radians(165), 11, 2)
    branch(tx + 8, ty - 22, math.radians(75), 6, 1)
    branch(tx + 3, ty - 9, math.radians(150), 8, 1)
    branch(tx + 2, ty - 12, math.radians(35), 7, 1)
    for s in range(6):                      # roots
        rect(tx - 3 + s * 1, ty - 1 + s // 3, 1, 1, "ink")

    ramp = ("gr0", "gr1", "gr2", "gr3")
    for x in range(W):
        g = ground_y(x)
        for y in range(g, H):
            v = 0.6 + 0.5 * (y - g) / 32.0 + flash(x, y, HIT[0] - 5, FEET, 960, 2.6, 2.2)
            px(x, y, ramp[lit(x, y, v, 0, 3)])
        px(x, g, "ink")
        if x % 3 == 0:
            px(x, g - 1, "ink")
    for _ in range(115):                    # grass tufts
        x = rng.randrange(1, W - 3)
        y = rng.randrange(ground_y(x) + 3, H - 1)
        c = ramp[min(3, int(1.1 + flash(x, y, HIT[0] - 5, FEET, 960, 2.6, 2.2)))]
        px(x, y, c)
        px(x + 2, y, c)
        px(x + 1, y - 1, c)
        px(x + 1, y - 2, c)
    for (cx, cy, rx) in ((19, 134, 12), (152, 131, 30), (218, 137, 18)):   # puddles
        for y in range(cy - 2, cy + 3):
            for x in range(cx - rx, cx + rx + 1):
                if ((x - cx) / rx) ** 2 + ((y - cy) / 2.2) ** 2 <= 1:
                    px(x, y, "sk1" if y <= cy else "sk0")
        rect(cx - rx // 2, cy - 1, rx // 2, 1, "sk3")
        rect(cx + 3, cy + 1, max(3, rx // 3), 1, "sk2")
