#!/usr/bin/env python3
"""Contact sheet of N PNG variants labelled A, B, C... for best-of-N comparison.

  sheet.py <a.png> <b.png> ... [--crop x y w h] [--cols N] [--width PX] [--out FILE]

--crop is in grid cells (256x144 grid). Each tile is scaled (nearest) to --width px (default 640).
Prints the output path (default: $COVER_SCRATCH or /tmp/cover-scratch/sheet.png) and the letter -> file map.
"""
import argparse
import os
import sys

from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import imgutil as u   # noqa: E402

LABELS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def make_sheet(paths, crop=None, cols=None, width=640):
    if not 1 <= len(paths) <= len(LABELS):
        sys.exit(f"need 1..{len(LABELS)} images")
    tiles = []
    for p in paths:
        img = u.load(p)
        if crop:
            img = u.crop_cells(img, *crop)
        k = max(1, width // img.width)          # integer factor keeps pixels square
        img = img.resize((img.width * k, img.height * k), Image.NEAREST) if img.width * k <= width or k > 1 \
            else img.resize((width, round(img.height * width / img.width)), Image.NEAREST)
        tiles.append(u.flat(img))
    cols = cols or min(len(tiles), 2)
    rows = -(-len(tiles) // cols)
    f = u.font(28)
    cw, ch = max(t.width for t in tiles), max(t.height for t in tiles)
    pad, head = 12, 36
    sheet = Image.new("RGB", (cols * (cw + pad) + pad, rows * (ch + head + pad) + pad), (24, 24, 24))
    d = ImageDraw.Draw(sheet)
    for i, t in enumerate(tiles):
        cx, cy = pad + (i % cols) * (cw + pad), pad + (i // cols) * (ch + head + pad)
        d.text((cx, cy), LABELS[i], fill=(255, 255, 0), font=f)
        sheet.paste(t, (cx, cy + head))
    return sheet


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("pngs", nargs="+")
    ap.add_argument("--crop", nargs=4, type=int, metavar=("X", "Y", "W", "H"))
    ap.add_argument("--cols", type=int)
    ap.add_argument("--width", type=int, default=640)
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    out = a.out or u.default_out("sheet.png")
    make_sheet(a.pngs, tuple(a.crop) if a.crop else None, a.cols, a.width).save(out)
    print(out)
    for i, p in enumerate(a.pngs):
        print(f"  {LABELS[i]} = {p}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
