#!/usr/bin/env python3
"""Split each boss sheet (assets/bosses/<band>.png, 6 columns x 10 rows of 48x48 frames) into one PNG per frame.

Writes <out>/<band>/r<row>_c<col>.png for every non-empty frame (row = sheet row, col = column, as in BossRules.Clips),
and reports frames whose art touches the frame edge (3+ opaque pixels on an edge row/column), which would look cut off.

Usage:
  python3 -I MineBosses/tools/split_boss_sheets.py [--out DIR] [--only BAND] [--scale N]
Defaults: --out MineBosses/art/frames, all bosses, --scale 1 (N > 1 also writes nearest-neighbour enlargements to
<out>/<band>/x<N>/ for viewing). Requires numpy and Pillow.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
from PIL import Image

FRAME, COLUMNS, ROWS = 48, 6, 10
HERE = Path(__file__).resolve().parent
ASSETS = HERE.parent / "assets" / "bosses"


def split(sheet_path: Path, out_dir: Path, scale: int) -> tuple[int, list[str]]:
    sheet = np.array(Image.open(sheet_path).convert("RGBA"))
    if sheet.shape[:2] != (ROWS * FRAME, COLUMNS * FRAME):
        raise SystemExit(f"{sheet_path}: expected {COLUMNS * FRAME}x{ROWS * FRAME}, got {sheet.shape[1]}x{sheet.shape[0]}")
    out_dir.mkdir(parents=True, exist_ok=True)
    big_dir = out_dir / f"x{scale}"
    if scale > 1:
        big_dir.mkdir(exist_ok=True)
    written, edges = 0, []
    for r in range(ROWS):
        for c in range(COLUMNS):
            frame = sheet[r * FRAME:(r + 1) * FRAME, c * FRAME:(c + 1) * FRAME]
            a = frame[..., 3] > 0
            if not a.any():
                continue
            name = f"r{r}_c{c}.png"
            img = Image.fromarray(frame)
            img.save(out_dir / name, optimize=True)
            if scale > 1:
                img.resize((FRAME * scale, FRAME * scale), Image.NEAREST).save(big_dir / name, optimize=True)
            written += 1
            touch = [n for n, e in (("top", a[0]), ("bottom", a[-1]), ("left", a[:, 0]), ("right", a[:, -1])) if e.sum() >= 3]
            if touch:
                edges.append(f"r{r}_c{c}: {', '.join(touch)}")
    return written, edges


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=HERE.parent / "art" / "frames", help="output folder")
    ap.add_argument("--only", action="append", help="one boss key (repeatable)")
    ap.add_argument("--scale", type=int, default=1, help="also write enlargements at this scale")
    args = ap.parse_args()
    bands = args.only or sorted(p.stem for p in ASSETS.glob("*.png"))
    for band in bands:
        src = ASSETS / f"{band}.png"
        if not src.is_file():
            print(f"missing {src}", file=sys.stderr)
            return 1
        n, edges = split(src, args.out / band, args.scale)
        print(f"{band}: {n} frames -> {args.out / band}")
        for e in edges:
            print(f"  touches edge {e}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
