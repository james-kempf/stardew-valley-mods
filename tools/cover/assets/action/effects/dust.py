"""Dust burst behind the rolling farmer, plus debris chips."""


def disc(cx, cy, r):
    return {(i, j) for j in range(cy - r, cy + r + 1) for i in range(cx - r, cx + r + 1)
            if (i - cx) ** 2 + (j - cy) ** 2 <= r * r + r * 0.6}


def puff(cv, cx, cy, parts):
    pts = set()
    for (dx, dy, r) in parts:
        pts |= disc(cx + dx, cy + dy, r)
    for (x, y) in pts:
        below = (x, y + 1) not in pts or (x, y + 2) not in pts
        above = (x, y - 1) not in pts
        cv.px(x, y, "fl3" if below else ("glc" if above and x < cx else "dust"))


def draw(cv, rng, params):
    puff(cv, 178, 126, [(-5, 0, 3), (2, -2, 5), (6, 2, 3)])
    puff(cv, 162, 129, [(-3, 0, 2), (2, 0, 3)])
    puff(cv, 136, 132, [(0, 0, 2)])
    puff(cv, 234, 128, [(0, 0, 3)])
    for (x, y) in ((165, 109), (157, 114), (174, 106), (230, 115)):
        cv.rect(x, y, 3, 2, "fl3")
        cv.rect(x + 1, y + 2, 2, 1, "fl1")
