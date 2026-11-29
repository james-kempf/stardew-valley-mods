"""Clouds: white body, flat bottom, s3/s2 shaded underside (original coop cover, x0.8)."""
import importlib.util
import os

_s = importlib.util.spec_from_file_location("coop_shapes", os.path.join(os.path.dirname(__file__), "_shapes.py"))
shapes = importlib.util.module_from_spec(_s)
_s.loader.exec_module(shapes)


def cloud(cv, cx, cy, parts):
    pts = set()
    for (dx, dy, r) in parts:
        pts |= set(shapes.disc(cx + dx, cy + dy, r))
    pts = {(x, y) for (x, y) in pts if y <= cy + 3}   # flatten bottom
    for (x, y) in pts:
        cv.px(x, y, "white")
    for (x, y) in pts:
        if (x, y + 1) not in pts or (x, y + 2) not in pts:
            cv.px(x, y, "s3")
    for (x, y) in pts:
        if (x, y + 1) not in pts:
            cv.px(x, y, "s2" if x % 2 else "s3")


def draw(cv, rng, params):
    # the sign fills the left sky, so only the strip above the monitor keeps clouds
    cloud(cv, 205, 6, [(-9, 2, 3), (-3, -1, 5), (5, 1, 4)])
    cloud(cv, 170, 5, [(-4, 1, 2), (0, -1, 3), (4, 1, 2)])
