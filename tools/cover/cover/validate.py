#!/usr/bin/env python3
"""Validate a cover SVG (or a Canvas) against the pixel-grid contract.

  python3 -I validate.py cover.svg     exit 1 if any element violates the grid

Rules: the root viewBox is 0 0 OUT_W OUT_H; every rect x, y, width, height is a positive
whole multiple of CELL_PX inside OUT_W x OUT_H; no `transform` attribute anywhere; no shape
element other than <rect> (circle, path, polygon, image, use, ...); sprite/text scales recorded
on a Canvas are integers >= 1.
"""
import sys
import xml.etree.ElementTree as ET

if __package__ in (None, ""):   # run as a script: python3 -I cover/validate.py
    import os
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from cover.canvas import CELL_PX, OUT_W, OUT_H
else:
    from .canvas import CELL_PX, OUT_W, OUT_H

ALLOWED = {"svg", "title", "rect", "g"}   # g only groups fills; transforms are rejected separately


def _num(v):
    f = float(v)
    return int(f) if f == int(f) else f


def validate_svg(path):
    """Return a list of violation strings (empty = conforming)."""
    errs = []
    root = ET.parse(path).getroot()
    vb = root.attrib.get("viewBox", "").split()
    if vb != ["0", "0", str(OUT_W), str(OUT_H)]:
        errs.append(f"viewBox {root.attrib.get('viewBox')!r} must be '0 0 {OUT_W} {OUT_H}'")
    for n, el in enumerate(root.iter()):
        tag = el.tag.rsplit("}", 1)[-1]
        a = el.attrib
        if "transform" in a:
            errs.append(f"<{tag}>#{n}: transform attribute is not allowed")
        if tag not in ALLOWED:
            errs.append(f"<{tag}>#{n}: only <rect> shapes are allowed")
            continue
        if tag != "rect":
            continue
        try:
            x, y = _num(a.get("x", 0)), _num(a.get("y", 0))
            w, h = _num(a.get("width", 0)), _num(a.get("height", 0))
        except ValueError:
            errs.append(f"rect#{n}: non-numeric geometry")
            continue
        who = f"rect#{n} id={a.get('data-asset', a.get('id', '-'))} ({x},{y},{w},{h})"
        for name, v in (("x", x), ("y", y), ("width", w), ("height", h)):
            if v % CELL_PX:
                errs.append(f"{who}: {name}={v} is not a multiple of CELL_PX={CELL_PX}")
        if w <= 0 or h <= 0:
            errs.append(f"{who}: non-positive size")
        if x < 0 or y < 0 or x + w > OUT_W or y + h > OUT_H:
            errs.append(f"{who}: outside {OUT_W}x{OUT_H}")
    return errs


def validate_canvas(canvas):
    """Scales recorded by sprite()/text must be integers >= 1 (physical size = m * CELL_PX)."""
    errs = []
    for kind, asset, m in canvas.scales:
        if isinstance(m, bool) or not isinstance(m, int) or m < 1:
            errs.append(f"{kind} asset={asset}: scale {m!r} is not an integer >= 1 (cell = {CELL_PX}px)")
    return errs


def main(argv):
    if len(argv) != 1:
        print(__doc__)
        return 2
    errs = validate_svg(argv[0])
    for e in errs:
        print(e)
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
