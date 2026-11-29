"""Torch-lit mine cavern: stone wall, stalactites, floor, pebbles, cracks and the torch handle.

Dithered light uses a 2x2 Bayer matrix on logical cells. The rng draw order is wall courses,
then pebbles, then cracks; keep it fixed.
"""
import math

from cover.canvas import ortho_outline

HORIZON = 90          # first floor row
TORCH = (201, 21)
BAYER = ((0.0, 0.5), (0.75, 0.25))
STALACTITES = ((154, 11, 22), (170, 6, 13), (227, 13, 27), (245, 6, 14), (130, 6, 11))   # x, width, height
RAMP = {"gap": ["ink", "cv0", "cv1", "cv1"], "lo": ["cv0", "cv0", "cv1", "cv2"],
        "stone": ["cv0", "cv1", "cv2", "cv3"], "hi": ["cv1", "cv2", "cv3", "cv3"]}


def step(v):
    """Continuous light level -> integer, dithered only near each step."""
    n = math.floor(v)
    return n + max(0.0, min(1.0, (v - n - 0.35) / 0.3))


def lit(x, y, v, lo, hi):
    lv = step(v)
    n = math.floor(lv)
    if lv - n > BAYER[y % 2][x % 2]:
        n += 1
    return max(lo, min(hi, n))


def wall_light(x, y):
    d = math.hypot(x - TORCH[0], (y - TORCH[1]) * 1.2)
    torch = max(0.0, 2.6 - d / 27.0)
    amb = max(0.0, 1.2 - math.hypot((x - 144) / 120.0, (y - 96) / 56.0))
    return max(torch, amb)


def floor_light(x, y):
    return max(0.0, 2.7 - 2.4 * math.hypot((x - 139) / 120.0, (y - 120) / 27.0))


def draw(cv, rng, params):
    W, H = cv.W, cv.H
    px, rect = cv.px, cv.rect

    # wall: irregular stone courses
    cls = [["gap"] * W for _ in range(HORIZON)]
    y, row = -5, 0
    while y < HORIZON:
        h = rng.randrange(9, 12)
        x = -rng.randrange(0, 16) - (row % 2) * 6
        while x < W:
            w = rng.randrange(13, 25)
            jy = rng.randrange(-2, 3)
            for j in range(h - 1 + rng.randrange(0, 2)):
                for i in range(w - 1):
                    dx, dy = min(i, w - 2 - i), min(j, h - 2 - j)
                    if dx + dy < 3:
                        continue
                    xx, yy = x + i, y + j + jy
                    if 0 <= xx < W and 0 <= yy < HORIZON:
                        c = "stone"
                        if j <= 2 or (i <= 1 and j < h - 4):
                            c = "hi"
                        elif j >= h - 3:
                            c = "lo"
                        cls[yy][xx] = c
            x += w
        y += h
        row += 1
    for y in range(HORIZON):
        for x in range(W):
            px(x, y, RAMP[cls[y][x]][lit(x, y, wall_light(x, y), 0, 3)])
    # stalactites hanging from the ceiling: stepped spikes, lit from the left
    for (sx, sw, sh) in STALACTITES:
        pts = set()
        for j in range(sh):
            half = max(0, round(sw * (sh - j) / (2 * sh)))
            pts |= {(sx + i, j) for i in range(-half, half + 1)}
        for (x, y) in ortho_outline(pts):
            px(x, y, "ink")
        for (x, y) in pts:
            px(x, y, "cv3" if x < sx - 1 else ("cv2" if x <= sx + 1 else "cv1"))

    # floor
    for y in range(HORIZON, H):
        for x in range(W):
            px(x, y, ["fl0", "fl1", "fl2", "fl3"][lit(x, y, floor_light(x, y), 0, 2)])
    # wall foot: ink seam and a dark rubble band
    for x in range(W):
        bump = int(1.5 * math.sin(x / 7.2) + 0.8 * math.sin(x / 3.0))
        for y in range(HORIZON - 2 + bump, HORIZON + 2):
            px(x, y, "ink" if y < HORIZON + bump + 1 else "fl0")
        if x % 2 == 0:
            px(x, HORIZON + 2, "fl0")
            if x % 4 == 0:
                px(x, HORIZON + 3, "fl0")
    # pebbles and cracks
    for _ in range(80):
        x = rng.randrange(1, W - 2)
        y = rng.randrange(HORIZON + 5, H - 3)
        base = lit(x, y, floor_light(x, y), 0, 2)
        n = rng.randrange(2, 5)
        rect(x, y, n, 2, ["fl1", "fl2", "fl3", "fl3"][base + 1])
        rect(x, y + 2, n, 1, ["fl0", "fl0", "fl1"][base])
    for _ in range(8):
        x = rng.randrange(3, W - 15)
        y = rng.randrange(HORIZON + 6, H - 3)
        for i in range(rng.randrange(7, 15)):
            rect(x + i, y + (i // 3) % 2 - (i // 8), 1, 2, "fl0")

    # torch handle and bracket (the flame is the flame prop)
    tx, ty = TORCH
    for j in range(11):
        rect(tx - 1, ty + 4 + j, 8, 1, "ink")
        rect(tx, ty + 4 + j, 3, 1, "wm" if j < 10 else "wd")
        rect(tx + 3, ty + 4 + j, 3, 1, "wd" if j < 10 else "ink")
    rect(tx - 3, ty + 1, 12, 3, "ink")
    rect(tx - 2, ty + 2, 10, 1, "wd")
