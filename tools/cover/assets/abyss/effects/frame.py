"""Stone arch around the fog opening, after the mod's gate sprite (MineBosses/assets/gate.png): a ring of
mottled dark purple-grey stones (gs ramp) with an ink outline inside and out. The arch top is laid as
voussoirs (wedge stones along the ring), the jambs as stacked blocks; a keystone at the apex. The light
is the fog, so each stone is lit on the face toward the opening and darkest on the outside.
The rng draw order is one shade per stone, then the mottle; keep it fixed.
"""
import math
import os

from cover.compile import _load_py

A = _load_py(os.path.join(os.path.dirname(os.path.abspath(__file__)), "arch.py"), "abyss_arch")
STONE = 9            # stone length along the ring
RAMP = ("gs0", "gs1", "gs2", "gs3", "gs4")


def along(x, y):
    """Distance along the ring from the apex (same on both sides), and the side (-1 left, 1 right)."""
    side = -1 if x < A.CX else 1
    rmid = (A.RX + A.RY) / 2.0 + A.RING / 2.0
    if y < A.SPRING:
        ang = math.atan2(abs(x - A.CX) / (A.RX + A.RING / 2.0), (A.SPRING - y) / (A.RY + A.RING / 2.0))
        return ang * rmid, side
    return math.pi / 2 * rmid + (y - A.SPRING), side


def draw(cv, rng, params):
    ring = {}
    for y in range(0, A.Y1 + 1):
        for x in range(int(A.X0 - A.RING - 2), int(A.X1 + A.RING + 3)):
            g = A.depth(x, y)
            if g:
                ring[(x, y)] = g
    keystone = 4.5                                  # half-length of the apex stone
    shades, cells = {}, {}
    for (x, y), g in ring.items():
        s, side = along(x, y)
        if s < keystone:
            sid, off = (0, 0), s + keystone
        else:
            k = int((s - keystone) // STONE)
            sid, off = (side, k), (s - keystone) - k * STONE
        cells[(x, y)] = (g, sid, off)
        shades.setdefault(sid, None)
    for sid in sorted(shades):
        shades[sid] = rng.choice((2, 2, 3, 1))
    for (x, y), (g, sid, off) in cells.items():
        if g == 1 or g == A.RING:
            c = "ink"                               # outline inside and out
        elif off < 1.0 and sid != (0, 0):
            c = "gs0"                               # joint between stones
        else:
            b = shades[sid]
            if g == 2:
                b += 2                              # face lit by the fog
            elif g == 3 or off < 2.0:
                b += 1                              # bevel toward the light / stone start
            elif g >= A.RING - 2:
                b -= 1                              # outer edge in shadow
            c = RAMP[max(0, min(4, b))]
        cv.px(x, y, c)
    for (x, y), (g, sid, off) in sorted(cells.items()):   # mottle, like the sprite's speckled stone
        if 3 < g < A.RING - 1 and off >= 1.0 and rng.random() < 0.12:
            cur = cv.grid[y][x]
            i = RAMP.index(cur)
            cv.px(x, y, RAMP[max(1, min(4, i + rng.choice((-1, 1))))])
    for y in range(0, A.Y1 + 1):                    # cast shadow on the wall around the ring
        for x in range(int(A.X0 - A.RING - 2), int(A.X1 + A.RING + 3)):
            if (x, y) not in ring and A.inside(x, y, A.RING + 1) and not A.inside(x, y, A.RING):
                cv.px(x, y, "wa0")
