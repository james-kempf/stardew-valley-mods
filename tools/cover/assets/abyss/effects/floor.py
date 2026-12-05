"""Mine floor in the style of the action (DodgeRoll) cover: grainy dirt with a lit pool that falls off
through dithered steps (fl4 -> fl1) away from the light, scattered dark specks and lit grains, a few
round pebbles, and the wall's cast shadow along the top. Here the pool sits in front of the fog doorway
and its brightest grains take the fog tint (wf).
The rng draw order is specks, then pebbles; keep it fixed.
"""
import math

FLOOR = 97
BAYER = ((0.0, 0.5), (0.75, 0.25))
FL = ["fl0", "fl1", "fl2", "fl3", "fl4"]


def light(x, y):
    v = 1.25 - 1.0 * math.hypot((x - 128) / 120.0, (y - 104) / 26.0)
    v -= max(0, 4 - (y - FLOOR)) * 0.2         # cast shadow under the wall
    return v


def level(x, y):
    d = 1.0 + max(0.0, min(3.0, 3.0 * light(x, y)))
    n = math.floor(d)
    if max(0.0, min(1.0, (d - n - 0.4) / 0.2)) > BAYER[y % 2][x % 2]:
        n += 1
    return max(1, min(n, 4))


def draw(cv, rng, params):
    W, H = cv.W, cv.H
    lv = {(x, y): level(x, y) for y in range(FLOOR, H) for x in range(W)}
    for (x, y), b in lv.items():
        cv.px(x, y, FL[b])
    for _ in range(200):
        x, y = rng.randrange(0, W - 1), rng.randrange(FLOOR + 1, H - 1)
        b = lv[(x, y)]
        if rng.random() < 0.8:
            cv.px(x, y, FL[b - 1])
            if rng.random() < 0.4:
                cv.px(x + 1, y, FL[b - 1])
        elif b < 4:
            cv.px(x, y, FL[b + 1])
        else:
            cv.px(x, y, "wf")
    for _ in range(12):
        x, y = rng.randrange(4, W - 4), rng.randrange(FLOOR + 3, H - 3)
        b = lv[(x, y)]
        for (i, j) in ((-1, 0), (0, 0), (1, 0), (0, -1), (1, -1)):
            cv.px(x + i, y + j, FL[min(4, b + 1)] if j < 0 or i > 0 else FL[b])
        for i in (-1, 0, 1):
            cv.px(x + i, y + 1, FL[b - 1])
