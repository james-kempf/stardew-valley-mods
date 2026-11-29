"""Sun: checkered cream halo, flat gold disc, cream highlight (original coop cover, x0.8)."""
import importlib.util
import os

_s = importlib.util.spec_from_file_location("coop_shapes", os.path.join(os.path.dirname(__file__), "_shapes.py"))
shapes = importlib.util.module_from_spec(_s)
_s.loader.exec_module(shapes)


def draw(cv, rng, params):
    cx, cy = 240, 6
    for (x, y) in shapes.disc(cx, cy, 11):
        if (x + y) % 2 == 0:
            cv.px(x, y, "cream")
    for (x, y) in shapes.disc(cx, cy, 9):
        cv.px(x, y, "gold")
    for (x, y) in shapes.disc(cx - 3, cy - 3, 2):
        cv.px(x, y, "cream")
