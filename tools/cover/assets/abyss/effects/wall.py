"""Mine wall in the style of the action (DodgeRoll) cover's cave: packed cobble boulders in offset rows
(~9-13 x 8-11 cells) separated by near-black crevices, under a black void ceiling with a bumpy edge.
Same warm brown ramps (wa/fl, wb3), but the only light is the fog doorway (DOOR): each boulder is lit on
the side facing the door (cap + bright fleck), has a dark rim on the far side, and darkens with distance
from the door; caps closest to the door take the cool fog tint (wf).
The rng draw order is boulder rows, then the edge bumps; keep it fixed.
"""
import math

FLOOR = 97                    # first floor row (floor.py uses the same)
DOOR = (128.0, 56.0)          # glow centre of the fog gate (arch.py geometry)
KEYS = ["wa0", "fl1", "fl2", "wb3", "fl4", "wa5"]    # crevice, rim, base, light, cap, fleck


def top_edge(x):
    """Wall top: rock up to the ceiling across the whole width (only the edge bumps show the void)."""
    return 0


def light(x, y):
    v = 1.0 - math.hypot((x - DOOR[0]) / 1.5, y - DOOR[1]) / 160.0
    if y > FLOOR - 8:                         # the wall foot sits in shadow
        v -= (y - (FLOOR - 8)) * 0.05
    return v


def drop(x, y):
    """Ramp steps to darken a whole boulder: 0 by the door, 3 far from it."""
    return min(3, round(2.8 * (1.0 - max(0.0, min(1.0, light(x, y))))))


def draw(cv, rng, params):
    W = cv.W
    shade = [[None] * W for _ in range(FLOOR)]
    dk = [[0] * W for _ in range(FLOOR)]
    near = [[False] * W for _ in range(FLOOR)]
    y, row = -4, 0
    while y < FLOOR + 4:
        h = rng.randrange(8, 11)
        x = -rng.randrange(0, 8) - (row % 2) * 5
        while x < W:
            w = rng.randrange(9, 14)
            jy = rng.randrange(-1, 2)
            hh = h + rng.randrange(0, 2)
            cx, cy = x + (w - 1) / 2.0, y + jy + (hh - 1) / 2.0
            bd = drop(round(cx), round(cy))
            # unit vector from the boulder toward the door: the lit side
            lx, ly = DOOR[0] - cx, DOOR[1] - cy
            n = math.hypot(lx, ly) or 1.0
            lx, ly = lx / n, ly / n
            ly = min(ly, 0.2) - 0.35           # light also falls a little from above
            nb = math.hypot(lx, ly)
            lx, ly = lx / nb, ly / nb
            close = math.hypot((cx - DOOR[0]) / 1.5, cy - DOOR[1]) < 72
            rx, ry = (w - 2) / 2.0, (hh - 2) / 2.0
            for j in range(int(cy - ry) - 1, int(cy + ry) + 2):
                for i in range(int(cx - rx) - 1, int(cx + rx) + 2):
                    if not (0 <= i < W and 0 <= j < FLOOR):
                        continue
                    u, v = (i - cx) / rx, (j - cy) / ry
                    r = abs(u) ** 2.1 + abs(v) ** 2.1
                    if r > 1.0:
                        continue
                    s = 0.5 * (u * lx + v * ly)          # facing the door
                    if r > 0.55 and s < -0.12:
                        k = 1                            # dark rim away from the light
                    elif s > 0.3 and r < 0.6 and bd == 0:
                        k = 5                            # bright fleck
                    elif s > 0.18 and r < 0.85:
                        k = 4                            # lit cap
                    elif s > -0.05:
                        k = 3
                    else:
                        k = 2
                    shade[j][i] = k
                    dk[j][i] = bd + (1 if j > FLOOR - 6 and k < 4 else 0)
                    near[j][i] = close
            x += w
        y += h
        row += 1

    bumps = [round(1.6 * math.sin(x / 4.3 + rng.random()) + 1.2 * math.sin(x / 1.9)) for x in range(W)]
    for y in range(FLOOR):
        for x in range(W):
            edge = top_edge(x) + bumps[x]
            if y < edge:
                cv.px(x, y, "ink")
                continue
            k = shade[y][x]
            if k is None:
                cv.px(x, y, "wa0")
                continue
            if y == edge:
                k = max(k, 3)
            k = max(1, k - dk[y][x])
            c = KEYS[k]
            if near[y][x] and KEYS[shade[y][x]] in ("fl4", "wa5") and dk[y][x] == 0:
                c = "wf" if shade[y][x] == 5 or (x + y) % 2 else c   # cool fog light on the nearest caps
            cv.px(x, y, c)
