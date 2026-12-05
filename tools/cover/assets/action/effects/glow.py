"""Lantern glow helper (not a manifest asset): wall.py, floor.py and timbers.py call apply() at the
end of their draw. It brightens only the cells the calling effect drew, by one ramp step in an outer
ring, two in an inner disc and three in a small core, with a checker-dithered edge on each ring (as in
the game's soft light circles). Each effect owns its glowing cells, so baking an effect to a layer in
the pixel editor keeps the glow.
"""
import math

# glass centre x, y, core, inner and outer radius (props lantern.json, lantern_wall.json)
LIGHTS = ((216, 26, 6, 13, 24), (40, 62, 6, 12, 22))
RAMPS = (["wa0", "wa1", "wa2", "wa3", "wa4", "wa5"],
         ["fl0", "fl1", "fl2", "fl3", "fl4"],
         ["wb1", "wb2", "wb3"],
         ["st0", "st1", "st2", "st3"])
UP = {}
for ramp in RAMPS:
    for i, k in enumerate(ramp):
        UP[k] = ramp[i + 1:] or [k]


def steps(x, y, ix, iy, *radii):
    d = math.hypot(x - ix, y - iy)
    n = 0
    for r in radii:
        if d < r - 1 or (d < r + 1 and (x + y) % 2 == 0):
            n += 1
    return n


def apply(cv):
    for (lx, ly, r0, r1, r2) in LIGHTS:
        for y in range(ly - r2 - 1, ly + r2 + 2):
            for x in range(lx - r2 - 1, lx + r2 + 2):
                if not (0 <= x < cv.W and 0 <= y < cv.H) or cv.owner[y][x] != cv.asset:
                    continue
                n = steps(x, y, lx, ly, r0, r1, r2)
                k = cv.grid[y][x]
                if n and k in UP:
                    cv.px(x, y, UP[k][min(n, len(UP[k])) - 1])

