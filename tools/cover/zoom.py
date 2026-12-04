#!/usr/bin/env python3
"""Zoom into a cover PNG with a labelled grid, in grid-cell coordinates (256x144 cells, 5px each).

  zoom.py <png> [x y w h] [--cell N] [--out FILE]

With x y w h: crop that cell region, nearest-neighbour upscale by N output px per cell, overlay grid
(labels at every 8th absolute cell coordinate). Without a region: the whole image with grid labels.
Prints the output path (default: $COVER_SCRATCH or /tmp/cover-scratch/zoom-<name>.png).
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import imgutil as u   # noqa: E402


def zoom(path, region=None, cell=None):
    img = u.load(path)
    x, y, w, h = region or (0, 0, u.GRID_W, u.GRID_H)
    if cell is None:
        cell = 6 if region is None else max(4, min(40, 1500 // w, 900 // h))
    if cell < 1:
        sys.exit("--cell must be >= 1")
    big = u.upscale(u.crop_cells(img, x, y, w, h), w, h, cell)
    return u.with_grid(u.flat(big).convert("RGBA"), x, y, w, h, cell)


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("png")
    ap.add_argument("region", nargs="*", type=int, help="x y w h in cells (omit for whole image)")
    ap.add_argument("--cell", type=int)
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    if len(a.region) not in (0, 4):
        ap.error("region needs exactly four integers: x y w h")
    out = a.out or u.default_out("zoom-" + os.path.splitext(os.path.basename(a.png))[0] + ".png")
    zoom(a.png, tuple(a.region) or None, a.cell).convert("RGB").save(out)
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
