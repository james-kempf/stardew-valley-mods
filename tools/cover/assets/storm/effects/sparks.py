"""Ring band on the raised hand, crackles around the body, ring glint (four-point star)."""

RING = (82, 87)


def draw(cv, rng, params):
    cv.rect(RING[0], RING[1], 2, 2, "gold")
    for (x0, y0, dx) in ((52, 98, -1), (52, 112, -1), (90, 113, 1), (92, 100, 1)):
        for s, dy in enumerate((0, -1, 0, 1, 1, 0, -1, 0, 1)):
            cv.px(x0 + dx * s, y0 + dy + s // 2, "el1" if s % 3 else "white")
    cv.px(RING[0], RING[1], "white")
    gx, gy = RING[0] + 5, RING[1] - 2
    for d in range(1, 6):
        c = "white" if d < 4 else "yl1"
        cv.px(gx + d, gy, c)
        cv.px(gx - d, gy, c)
        cv.px(gx, gy - d, c)
        cv.px(gx, gy + d, c)
    for (dx, dy) in ((1, 1), (-1, -1), (1, -1), (-1, 1), (2, 2), (-2, -2), (2, -2), (-2, 2)):
        cv.px(gx + dx, gy + dy, "yl1" if abs(dx) == 1 else "white")
    cv.px(gx, gy, "white")
