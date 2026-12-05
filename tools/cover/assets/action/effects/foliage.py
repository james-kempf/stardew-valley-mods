"""Cave-edge fern clumps after the game's mines: fans of 5-8 broad, tapered blades that arch out of a
common base and droop under their own weight. Each blade is 2-3 cells wide in the middle, lit on its
upper edge, dark on its lower edge, darker toward the base and brightest at the tip; outer (back)
blades sit one ramp step darker than the front ones. A dark lf0 rim on the lower-right separates a
clump from the wall and floor. Colours resampled from the reference screenshot (teal-tinted greens).
The rng draw order is clump by clump, blade by blade; keep it fixed.
"""
import math

# base x, base y, fan centre angle (deg, 90 = down, -90 = up), spread (deg), blades, blade length
CLUMPS = (
    (-1, 46, 20, 140, 6, 15),
    (181, -1, 95, 150, 7, 16),
    (254, -1, 120, 130, 7, 16),
    (3, 145, -65, 140, 7, 17),
    (100, 145, -90, 150, 6, 13),
    (254, 145, -115, 130, 7, 16),
)
RAMP = ["lf0", "lf1", "lf3", "lf4", "sl0"]   # brighter fronds, as in the PixelLab study


def blade(cells, x0, y0, ang, length, back):
    a = math.radians(ang)
    dx, dy = math.cos(a), math.sin(a)
    x, y = float(x0), float(y0)
    steps = int(length * 4)
    for s in range(steps):
        t = s / steps
        x += dx * 0.25
        y += dy * 0.25
        dy += 0.012                       # droop
        nrm = math.hypot(dx, dy)
        ux, uy = dx / nrm, dy / nrm
        nx, ny = -uy, ux                  # normal, turned to point at the lit (upper) side
        if ny > 0 or (ny == 0 and nx > 0):
            nx, ny = -nx, -ny
        hw = 0.35 + 0.85 * math.sin(math.pi * min(1.0, t * 1.15))
        o = -hw
        while o <= hw + 1e-9:
            k = 2 if abs(o) <= 0.35 * hw else (3 if o > 0 else 1)
            if t > 0.75 and o >= 0:
                k += 1                    # bright tip
            if t < 0.25:
                k -= 1                    # shaded base
            k -= back
            cells[(round(x + nx * o), round(y + ny * o))] = RAMP[max(0, min(4, k))]
            o += 0.5


def draw(cv, rng, params):
    for (bx, by, centre, spread, n, length) in CLUMPS:
        cells = {}
        mid = (n - 1) / 2
        for i in sorted(range(n), key=lambda i: -abs(i - mid)):      # outer blades first (behind)
            ang = centre - spread / 2 + spread * i / (n - 1) + rng.uniform(-5, 5)
            ln = length * (0.75 + 0.25 * math.cos(math.pi * (i - mid) / n)) + rng.uniform(-1, 1)
            blade(cells, bx, by, ang, ln, 1 if abs(i - mid) > n / 4 else 0)
        for (x, y) in cells:              # shadow rim, lower-right side
            for q in ((x + 1, y), (x, y + 1), (x + 1, y + 1)):
                if q not in cells and 0 <= q[0] < cv.W and 0 <= q[1] < cv.H:
                    cv.px(q[0], q[1], "lf0")
        for (x, y), c in cells.items():
            if 0 <= x < cv.W and 0 <= y < cv.H:
                cv.px(x, y, c)
