#!/usr/bin/env python3
"""Side-by-side of <png> and a reference image (nearest-neighbour) plus a palette/size summary.

  compare.py <png> <ref.png> [--out FILE] [--height PX]

Left = png, right = reference, both scaled to the same height. Prints dimensions and unique colour
counts (opaque pixels), and the colours of each image sorted by frequency (top 12).
"""
import argparse
import os
import sys

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import imgutil as u   # noqa: E402


def stats(img):
    counts = {}
    for n, rgba in img.getcolors(maxcolors=img.width * img.height):
        if rgba[3] > 0:
            counts[rgba[:3]] = counts.get(rgba[:3], 0) + n
    return counts


def hexc(c):
    return "#%02x%02x%02x" % c


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("png")
    ap.add_argument("ref")
    ap.add_argument("--out")
    ap.add_argument("--height", type=int, default=720)
    a = ap.parse_args(argv)
    imgs = [u.load(a.png), u.load(a.ref)]
    tiles = []
    for im in imgs:
        k = max(1, round(a.height / im.height))
        tiles.append(u.flat(im.resize((im.width * k, im.height * k), Image.NEAREST)))
    h = max(t.height for t in tiles)
    out_img = Image.new("RGB", (tiles[0].width + tiles[1].width + 12, h), (24, 24, 24))
    out_img.paste(tiles[0], (0, 0))
    out_img.paste(tiles[1], (tiles[0].width + 12, 0))
    out = a.out or u.default_out("compare.png")
    out_img.save(out)
    print(out)
    for name, path, im in (("png", a.png, imgs[0]), ("ref", a.ref, imgs[1])):
        s = stats(im)
        top = ", ".join(f"{hexc(c)}:{n}" for c, n in sorted(s.items(), key=lambda kv: -kv[1])[:12])
        print(f"{name}: {path}  {im.width}x{im.height}  colors={len(s)}\n  top: {top}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
