"""Shadow under the runner, speed lines trailing back to the hourglass, kicked-up dust."""
FX, FY, FEET = 128, 50, 136    # runner cell (0, 0) and planted-shoe row (farmers/runner.json)
HORIZON = 90


def disc(cx, cy, r):
    return {(i, j) for j in range(cy - r, cy + r + 1) for i in range(cx - r, cx + r + 1)
            if (i - cx) ** 2 + (j - cy) ** 2 <= r * r + r * 0.6}


def puff(cv, cx, cy, parts):
    pts = set()
    for (dx, dy, r) in parts:
        pts |= disc(cx + dx, cy + dy, r)
    ring = {q for (x, y) in pts for q in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)) if q not in pts}
    for (x, y) in ring:
        if (x + y) % 2 == 0:
            cv.px(x, y, "pt0")
    for (x, y) in pts:
        cv.px(x, y, "pt1" if (x, y + 2) not in pts else ("white" if (x, y - 1) not in pts else "pt2"))


def draw(cv, rng, params):
    for y in range(FEET - 2, FEET + 4):
        for x in range(FX, FX + 70):
            if ((x - FX - 28) / 22) ** 2 + ((y - FEET - 1) / 2.4) ** 2 <= 1:
                cv.px(x, y, "pt0")
    for (y, x1, n) in ((FY + 15, FX + 11, 42), (FY + 26, FX + 5, 53), (FY + 36, FX + 3, 32),
                       (FY + 44, FX + 8, 46), (FY + 52, FX + 11, 27), (FY + 6, FX + 17, 24)):
        for i in range(n):
            x = x1 - i
            if i < n * 0.55 or (i < n * 0.8 and x % 6 < 3) or x % 6 == 0:
                cv.rect(x, y, 1, 2, "spd")
                if i < n * 0.3:
                    cv.px(x, y + 2, "sk3" if y + 2 < HORIZON else "gr2")
    puff(cv, FX + 5, FEET - 3, [(-5, 0, 3), (2, -2, 5), (7, 0, 3)])
    puff(cv, FX - 11, FEET - 2, [(-2, 0, 3), (2, -2, 3)])
    puff(cv, FX - 25, FEET - 1, [(0, 0, 2)])
    for (x, y) in ((FX - 5, FEET - 11), (FX - 16, FEET - 8), (FX - 32, FEET - 5)):
        cv.rect(x, y, 3, 1, "pt2")
        cv.rect(x + 1, y + 1, 2, 1, "pt0")
