"""Legs, framed sign with nails and four grained planks (original coop cover, x0.8; the sign is
taller than 0.8x because the title text is one integer scale (2) of the 16px font)."""
import importlib.util
import os

_s = importlib.util.spec_from_file_location("coop_shapes", os.path.join(os.path.dirname(__file__), "_shapes.py"))
shapes = importlib.util.module_from_spec(_s)
_s.loader.exec_module(shapes)

SX, SY, SW, SH = 8, 5, 150, 85


def draw(cv, rng, params):
    for lx in (SX + 14, SX + SW - 18):
        cv.rect(lx, SY + SH - 2, 6, 26, "ink")
        cv.rect(lx + 1, SY + SH - 2, 4, 25, "wm")
        cv.rect(lx + 1, SY + SH - 2, 1, 25, "wl")
    shapes.panel(cv, SX, SY, SW, SH, "wm", "ink", cut=2)
    cv.rect(SX + 3, SY + 1, SW - 6, 1, "wl")
    cv.rect(SX + 3, SY + SH - 2, SW - 6, 1, "wd")
    cv.rect(SX + 1, SY + 3, 1, SH - 6, "wl")
    cv.rect(SX + SW - 2, SY + 3, 1, SH - 6, "wd")
    for (nx, ny) in ((SX + 3, SY + 3), (SX + SW - 5, SY + 3), (SX + 3, SY + SH - 5), (SX + SW - 5, SY + SH - 5)):
        cv.rect(nx, ny, 2, 2, "wd")
        cv.px(nx, ny, "cream")
    ix, iy, iw, ih = SX + 5, SY + 4, SW - 10, SH - 8
    cv.rect(ix - 1, iy - 1, iw + 2, ih + 2, "wd")
    cv.rect(ix, iy, iw, ih, "wl")
    ph = ih // 4
    for p in range(4):
        y0 = iy + p * ph
        if p:
            cv.rect(ix, y0, iw, 1, "wm")
        cv.rect(ix, y0 + 1, iw, 1, "wh")
        for _ in range(7):
            gx = rng.randrange(ix + 2, ix + iw - 12)
            gy = rng.randrange(y0 + 3, y0 + ph - 1)
            cv.rect(gx, gy, rng.randrange(4, 11), 1, "wm" if rng.random() < 0.6 else "wh")
        kx, ky = rng.randrange(ix + 6, ix + iw - 6), y0 + ph // 2
        cv.rect(kx - 1, ky, 3, 1, "wm")
        cv.px(kx, ky, "wd")
