"""Slime lunge streaks (pointing back down-left) and the whiff star where it misses the afterimage."""
import math

STREAKS = ((26, 112, 19), (22, 122, 13), (19, 101, 10))   # x0, y0, length
WHIFF = (93, 90)


def draw(cv, rng, params):
    for (x0, y0, n) in STREAKS:
        for c in range(n):
            col = "sl2" if c < n // 3 else ("sl1" if c < 2 * n // 3 else "sl0")
            cv.rect(x0 - c, y0 + c // 2, 1, 2, col)
    cx, cy = WHIFF
    for n in range(8):
        ang = n * math.pi / 4 + math.pi / 8
        long = n % 2 == 0
        for r in range(3, 9 if long else 6):
            cv.rect(cx + round(r * math.cos(ang)), cy + round(r * math.sin(ang)), 1 + long, 1 + long, "glc" if long else "gl2")
