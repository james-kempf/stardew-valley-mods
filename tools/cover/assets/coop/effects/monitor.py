"""Monitor with two scenic panes, farmer ground shadows and P1/P2 badge plates, stand, divider
(original coop cover, x0.8). Farmers and badge text are separate assets drawn on top."""
import importlib.util
import os

_s = importlib.util.spec_from_file_location("coop_shapes", os.path.join(os.path.dirname(__file__), "_shapes.py"))
shapes = importlib.util.module_from_spec(_s)
_s.loader.exec_module(shapes)

MX, MY, MW, MH = 168, 14, 84, 88
PX0, PY0 = MX + 5, MY + 5
PW, PH = (MW - 10 - 2) // 2, MH - 10
LX, RXP = PX0, PX0 + PW + 2
HZ = PY0 + int(PH * 0.62)
FARMER_W, FARMER_H = 28, 58      # reference farmer at m=2


def clip(x0):
    """Pane interior inside the inner bezel line and clear of the divider."""
    return (x0 + 1 if x0 == LX else x0, PY0 + 1, x0 + PW - 1 if x0 == LX else x0 + PW - 2, PY0 + PH - 2)


def pane(cv, x0, sky_a, sky_b, grass_a, grass_b):
    cv.set_clip(clip(x0))
    cv.rect(x0, PY0, PW, PH, sky_a)
    cv.rect(x0, PY0 + PH // 3, PW, HZ - PY0 - PH // 3, sky_b)
    cv.dither(x0, PY0 + PH // 3 - 1, PW, 2, sky_a, sky_b)
    cv.rect(x0, HZ, PW, PY0 + PH - HZ, grass_a)
    cv.dither(x0, HZ + 8, PW, 2, grass_a, grass_b)
    cv.rect(x0, HZ + 10, PW, PY0 + PH - HZ - 10, grass_b)
    cv.rect(x0, HZ, PW, 1, "g3")
    cv.set_clip(None)


def badge_plate(cv, x0, fill):
    cx, top, bw, bh = x0 + PW // 2, PY0 + 2, 21, 14
    shapes.panel(cv, cx - bw // 2 - 1, top - 1, bw + 2, bh + 2, "white", "ink", cut=2)
    shapes.panel(cv, cx - bw // 2, top, bw, bh, fill, "white", cut=1)


def draw(cv, rng, params):
    cv.rect(MX + MW // 2 - 9, MY + MH, 19, 10, "ink")
    cv.rect(MX + MW // 2 - 8, MY + MH, 17, 9, "wd")
    cv.rect(MX + MW // 2 - 8, MY + MH, 2, 9, "wm")
    shapes.panel(cv, MX + MW // 2 - 22, MY + MH + 8, 44, 7, "wd", "ink", cut=2)
    cv.rect(MX + MW // 2 - 20, MY + MH + 9, 40, 1, "wm")
    shapes.panel(cv, MX, MY, MW, MH, "wd", "ink", cut=2)
    cv.rect(MX + 3, MY + 1, MW - 6, 1, "wm")
    cv.rect(MX + 1, MY + 3, 1, MH - 6, "wm")
    for _ in range(10):
        gy = MY + 3 if rng.choice("tb") == "t" else MY + MH - 4
        cv.rect(rng.randrange(MX + 5, MX + MW - 13), gy, rng.randrange(3, 8), 1, "wm")
    cv.rect(MX + MW - 8, MY + MH - 3, 2, 1, "g1")

    pane(cv, LX, "s2", "s3", "g1", "g2")
    pane(cv, RXP, "wh", "cream", "g1", "g2")
    cv.rect(PX0, PY0, PW * 2 + 2, 1, "ink")
    cv.rect(PX0, PY0, 1, PH, "ink")
    cv.rect(RXP + PW - 1, PY0, 1, PH, "ink")
    cv.rect(PX0, PY0 + PH - 1, PW * 2 + 2, 1, "ink")

    for x0, c in ((LX, "white"), (RXP, "cream")):
        cv.set_clip(clip(x0))
        for (dx, dy) in ((6, 12), (7, 12), (8, 12), (5, 13), (6, 13), (7, 13), (8, 13), (9, 13)):
            cv.px(x0 + dx, PY0 + dy + 8, c)
        for k in range(4):
            for (ox, oy) in ((5 + k * 9, 4), (10 + k * 9, 12)):
                for (dx, dy) in ((0, 0), (-1, 1), (1, 1), (0, 1)):
                    cv.px(x0 + ox + dx, HZ + oy + dy, "g3")
        fx, fy = x0 + (PW - FARMER_W) // 2, PY0 + PH - 3 - FARMER_H
        for i in range(FARMER_W - 4):          # ground shadow just under the shoes
            cv.px(fx + 2 + i, fy + FARMER_H, "g3")
            cv.px(fx + 2 + i, fy + FARMER_H + 1, "g3" if i % 2 else "g2")
        badge_plate(cv, x0, "blue" if x0 == LX else "red")
    cv.set_clip(None)
    cv.rect(LX + PW, PY0, 2, PH, "cream")      # divider, last so nothing overlaps it
