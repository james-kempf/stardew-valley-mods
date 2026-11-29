"""Far hills, meadow with tufts and flowers, dirt path with pebbles."""
import math

BAYER = ((0.0, 0.5), (0.75, 0.25))
HORIZON = 90


def lit(x, y, v, lo, hi):
    n = math.floor(v)
    if v - n > BAYER[y % 2][x % 2]:
        n += 1
    return max(lo, min(hi, n))


def hill_y(x):
    return int(HORIZON - 5 + 4 * math.sin(x / 32.8 + 0.6) + 1.6 * math.sin(x / 10.4))


def path_top(x):
    return int(120 + 1.6 * math.sin(x / 37.6 + 1.3))


def draw(cv, rng, params):
    W, H = cv.W, cv.H
    for x in range(W):
        h = hill_y(x)
        for y in range(h, H):
            cv.px(x, y, ("hl0", "hl1")[lit(x, y, 1.4 - (y - h) / 11.0, 0, 1)])
        cv.px(x, h, "ink")
        g = HORIZON + int(2.4 * math.sin(x / 23.2))
        for y in range(g, H):
            cv.px(x, y, ("gr0", "gr1", "gr2")[lit(x, y, 2.4 - (y - g) / 17.6, 0, 2)])
        cv.px(x, g, "ink")
    for _ in range(64):                    # grass tufts, 5 wide
        x = rng.randrange(3, W - 5)
        y = rng.randrange(HORIZON + 6, 117)
        c = "gr2" if y < 103 else "gr1"
        cv.rect(x, y, 5, 1, c)
        cv.rect(x + 1, y - 1, 3, 1, c)
        cv.px(x + 2, y - 2, c)
    for _ in range(11):                    # flowers
        x = rng.randrange(4, W - 4)
        y = rng.randrange(HORIZON + 8, 115)
        cv.rect(x - 1, y, 3, 1, "white")
        cv.px(x, y - 1, "white")
        cv.px(x, y + 1, "sd1")
        cv.rect(x, y + 2, 1, 2, "gr0")
    for x in range(W):
        t = path_top(x)
        for y in range(t, H):
            cv.px(x, y, ("pt0", "pt1", "pt2")[lit(x, y, 1.6 + (y - t) / 24.0, 0, 2)])
        cv.px(x, t, "ink")
        cv.px(x, t + 1, "pt0")
    for _ in range(32):                    # pebbles
        x = rng.randrange(3, W - 6)
        y = rng.randrange(path_top(x) + 4, H - 2)
        cv.rect(x, y, 3, 1, "pt2")
        cv.rect(x, y + 1, 2, 1, "pt0")
