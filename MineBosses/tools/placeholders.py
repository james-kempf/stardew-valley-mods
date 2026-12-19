#!/usr/bin/env python3
"""Deterministic placeholder art and arena layouts for MineBosses, plus an asset_contract checker.

Usage (from anywhere):
  python3 MineBosses/tools/placeholders.py            # write missing PNGs and layouts, then check
  python3 MineBosses/tools/placeholders.py --force    # also overwrite existing PNGs (layouts are never overwritten)
  python3 MineBosses/tools/placeholders.py --check    # only check sizes and layouts; exit 1 on any problem
  --root DIR                                          # assets folder (default: MineBosses/assets)

Generation never replaces existing files without --force, so PixelLab art swapped in later (T8) is safe.
Requires Pillow.
"""
from __future__ import annotations

import argparse
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw

BANDS = ["brown", "shadow", "frost", "castle", "lava", "crimson"]

# Weapon kinds per band slot A/B, matching BandTable.cs (0 stabbing, 1 dagger, 2 club, 3 slashing).
WEAPON_KINDS = {
    "brown": (3, 2), "shadow": (1, 2), "frost": (0, 2),
    "castle": (3, 1), "lava": (3, 1), "crimson": (3, 2),
}

COLORS = {
    "brown": (139, 94, 60), "shadow": (78, 64, 112), "frost": (140, 200, 230),
    "castle": (150, 160, 180), "lava": (210, 90, 30), "crimson": (170, 24, 44),
}
ACCENTS = {
    "brown": (214, 170, 90), "shadow": (170, 120, 230), "frost": (235, 250, 255),
    "castle": (110, 170, 220), "lava": (255, 200, 60), "crimson": (255, 120, 40),
}

# asset_contract sizes (plan.yaml shared_context).
FRAME = 48
# Sheet rows as BossRules.SheetRows: up to 9 animation rows (row 0 idle, 4 frames), then the death row 9.
# The real sheets come from import_boss_sheets.py; row meanings per boss are in BossRules.Clips.
BOSS_ROWS = [4, 6, 6, 6, 6, 6, 6, 6, 6, 6]
LAYOUT_W, LAYOUT_H = 24, 18
LAYOUT_CHARS = set(".#dhPBX")


def expected_pngs() -> dict[str, tuple[int, int]]:
    sizes: dict[str, tuple[int, int]] = {}
    for band in BANDS:
        sizes[f"bosses/{band}.png"] = (FRAME * 6, FRAME * len(BOSS_ROWS))
        sizes[f"arenas/{band}_tiles.png"] = (64, 64)
    sizes["items/souls.png"] = (96, 16)
    sizes["items/weapons.png"] = (192, 16)
    sizes["gate.png"] = (16, 32)
    sizes["altar.png"] = (16, 32)
    return sizes


# ---------------------------------------------------------------- drawing helpers

def shade(rgb: tuple[int, int, int], f: float, a: int = 255) -> tuple[int, int, int, int]:
    return tuple(max(0, min(255, int(c * f))) for c in rgb) + (a,)  # type: ignore[return-value]


def new(w: int, h: int) -> Image.Image:
    return Image.new("RGBA", (w, h), (0, 0, 0, 0))


def draw_boss(band: str) -> Image.Image:
    img = new(FRAME * 6, FRAME * len(BOSS_ROWS))
    d = ImageDraw.Draw(img)
    base, accent = COLORS[band], ACCENTS[band]
    for row, frames in enumerate(BOSS_ROWS):
        for f in range(frames):
            ox, oy = f * FRAME, row * FRAME
            bob = (0, -1, 0, 1, 0, -1)[f]
            dx = (f - 2) if row == 1 else 0
            grow = 2 if row == 2 and f in (2, 3) else 0
            if row == 4:  # death: shrink and fade
                r = max(4, 18 - f * 3)
                alpha = 255 - f * 35
            else:
                r = 16 + grow
                alpha = 255
            cx, cy = ox + 24 + dx, oy + 26 + bob
            d.ellipse([cx - r - 1, cy - r - 1, cx + r + 1, cy + r + 1], fill=shade(base, 0.35, alpha))
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=shade(base, 1.0, alpha))
            d.ellipse([cx - r + 3, cy - r + 3, cx - r + 9, cy - r + 7], fill=shade(base, 1.35, alpha))
            if row == 3:  # special: accent ring
                d.ellipse([ox + 2, oy + 4, ox + 45, oy + 47], outline=accent + (200,), width=1 + f % 2)
            if row != 4 or f < 4:  # eyes looking down-right
                ey = cy + r // 4
                for ex in (cx + r // 4, cx + r // 2 + 2):
                    d.rectangle([ex, ey, ex + 2, ey + 2], fill=accent + (alpha,))
            # Row/frame marker in the corner: row+1 dots on top, frame index bar on the bottom.
            for i in range(row + 1):
                d.point((ox + 2 + 2 * i, oy + 1), fill=(255, 255, 255, 255))
            d.line([ox + 2, oy + 46, ox + 2 + 2 * f, oy + 46], fill=accent + (255,))
    return img


def draw_tiles(band: str) -> Image.Image:
    img = new(64, 64)
    d = ImageDraw.Draw(img)
    base, accent = COLORS[band], ACCENTS[band]
    rnd = random.Random("tiles-" + band)
    for v in range(4):
        # Row 0: floor variants with speckles.
        x0 = v * 16
        d.rectangle([x0, 0, x0 + 15, 15], fill=shade(base, 0.55))
        for _ in range(6 + v * 2):
            px, py = rnd.randrange(16), rnd.randrange(16)
            d.point((x0 + px, py), fill=shade(base, 0.7 if rnd.random() < 0.5 else 0.45))
        # Row 1: walls with brick lines.
        d.rectangle([x0, 16, x0 + 15, 31], fill=shade(base, 0.3))
        for by in (19, 24, 29):
            d.line([x0, by, x0 + 15, by], fill=shade(base, 0.18))
        off = 4 if v % 2 else 0
        for bx in range(off, 16, 8):
            d.line([x0 + bx, 16, x0 + bx, 31], fill=shade(base, 0.18))
        d.line([x0, 16, x0 + 15, 16], fill=shade(base, 0.5))
        # Row 2: floor plus a small decoration.
        d.rectangle([x0, 32, x0 + 15, 47], fill=shade(base, 0.55))
        if v == 0:
            d.ellipse([x0 + 4, 37, x0 + 11, 44], fill=shade(base, 0.85))
        elif v == 1:
            d.rectangle([x0 + 6, 35, x0 + 9, 44], fill=shade(base, 0.9))
        elif v == 2:
            d.polygon([(x0 + 8, 34), (x0 + 12, 44), (x0 + 4, 44)], fill=shade(accent, 0.7))
        else:
            for p in ((4, 38), (10, 36), (7, 43)):
                d.point((x0 + p[0], 32 + p[1] - 32), fill=accent + (255,))
        # Row 3: hazard accents (0-2) and the exit marker (3).
        if v < 3:
            d.rectangle([x0, 48, x0 + 15, 63], fill=shade(accent, 0.55 + 0.1 * v))
            d.rectangle([x0 + 3, 51, x0 + 12, 60], fill=shade(accent, 0.85))
        else:
            d.rectangle([x0, 48, x0 + 15, 63], fill=shade(base, 0.25))
            d.rectangle([x0 + 3, 50, x0 + 12, 63], fill=(20, 20, 24, 255))
            d.polygon([(x0 + 8, 59), (x0 + 5, 54), (x0 + 11, 54)], fill=(240, 240, 240, 255))
    return img


def draw_souls() -> Image.Image:
    img = new(96, 16)
    d = ImageDraw.Draw(img)
    for i, band in enumerate(BANDS):
        x0 = i * 16
        d.ellipse([x0 + 2, 2, x0 + 13, 13], fill=shade(COLORS[band], 0.5))
        d.ellipse([x0 + 3, 3, x0 + 12, 12], fill=shade(COLORS[band], 1.0))
        d.ellipse([x0 + 5, 5, x0 + 9, 9], fill=ACCENTS[band] + (255,))
        d.point((x0 + 5, 4), fill=(255, 255, 255, 255))
    return img


def draw_weapons() -> Image.Image:
    img = new(192, 16)
    d = ImageDraw.Draw(img)
    for i, band in enumerate(BANDS):
        for j, kind in enumerate(WEAPON_KINDS[band]):
            x0 = (i * 2 + j) * 16
            blade, hilt = shade(ACCENTS[band], 0.95), shade(COLORS[band], 0.6)
            if kind == 2:  # club: handle plus heavy head
                d.line([x0 + 3, 13, x0 + 9, 7], fill=hilt, width=2)
                d.rectangle([x0 + 8, 2, x0 + 13, 7], fill=blade)
            elif kind == 1:  # dagger: short blade
                d.line([x0 + 4, 12, x0 + 6, 10], fill=hilt, width=2)
                d.line([x0 + 6, 10, x0 + 11, 5], fill=blade, width=2)
                d.line([x0 + 4, 8, x0 + 8, 12], fill=hilt)
            else:  # swords: long blade, thinner for stabbing
                d.line([x0 + 2, 14, x0 + 4, 12], fill=hilt, width=2)
                d.line([x0 + 4, 12, x0 + 14, 2], fill=blade, width=1 if kind == 0 else 2)
                d.line([x0 + 2, 10, x0 + 6, 14], fill=hilt)
    return img


def draw_gate() -> Image.Image:
    img = new(16, 32)
    d = ImageDraw.Draw(img)
    d.rectangle([1, 6, 14, 31], fill=(70, 66, 80, 255))
    d.ellipse([1, 0, 14, 12], fill=(70, 66, 80, 255))
    d.rectangle([3, 8, 12, 31], fill=(205, 210, 225, 200))
    d.ellipse([3, 2, 12, 14], fill=(205, 210, 225, 200))
    for y in range(6, 30, 5):
        d.line([4, y, 11, y + 2], fill=(240, 242, 250, 230))
    return img


def draw_altar() -> Image.Image:
    img = new(16, 32)
    d = ImageDraw.Draw(img)
    d.rectangle([2, 18, 13, 31], fill=(90, 86, 96, 255))
    d.rectangle([1, 16, 14, 19], fill=(120, 116, 128, 255))
    d.rectangle([4, 22, 11, 27], fill=(60, 56, 66, 255))
    d.ellipse([4, 6, 11, 13], fill=(170, 120, 230, 255))
    d.ellipse([6, 8, 9, 11], fill=(240, 220, 255, 255))
    d.line([7, 13, 7, 15], fill=(170, 120, 230, 255))
    return img


# ---------------------------------------------------------------- layouts

def base_grid() -> list[list[str]]:
    g = [["." for _ in range(LAYOUT_W)] for _ in range(LAYOUT_H)]
    for x in range(LAYOUT_W):
        g[0][x] = g[LAYOUT_H - 1][x] = "#"
    for y in range(LAYOUT_H):
        g[y][0] = g[y][LAYOUT_W - 1] = "#"
    return g


def cut_corners(g: list[list[str]], n: int) -> None:
    for i in range(n):
        for j in range(n - i):
            for x, y in ((1 + j, 1 + i), (LAYOUT_W - 2 - j, 1 + i), (1 + j, LAYOUT_H - 2 - i), (LAYOUT_W - 2 - j, LAYOUT_H - 2 - i)):
                g[y][x] = "#"


def put(g: list[list[str]], pts, ch: str) -> None:
    for x, y in pts:
        g[y][x] = ch


def make_layout(band: str) -> list[str]:
    g = base_grid()
    if band == "brown":  # rough cave with boulders and dirt
        cut_corners(g, 3)
        put(g, [(5, 5), (6, 5), (18, 5), (17, 6), (4, 11), (19, 11), (20, 11)], "#")
        put(g, [(8, 3), (14, 4), (3, 8), (20, 8), (9, 13), (15, 12), (11, 9)], "d")
    elif band == "shadow":  # pillared hall, dark pools
        for x in (5, 10, 13, 18):
            for y in (4, 10):
                put(g, [(x, y), (x, y + 1)], "#")
        put(g, [(7, 7), (16, 7), (11, 13), (12, 13)], "h")
        put(g, [(2, 2), (21, 2), (2, 15), (21, 15)], "d")
    elif band == "frost":  # round grotto with an ice ring
        cut_corners(g, 4)
        put(g, [(x, 3) for x in range(9, 15)] + [(x, 10) for x in range(9, 15)] + [(8, y) for y in range(4, 10)] + [(15, y) for y in range(4, 10)], "h")
        put(g, [(4, 6), (19, 6), (6, 12), (17, 12)], "d")
    elif band == "castle":  # rectangular keep with columns and banners
        for x in range(1, LAYOUT_W - 1):
            g[1][x] = "#"
        for x in (4, 8, 15, 19):
            put(g, [(x, 5), (x, 9), (x, 13)], "#")
        put(g, [(x, 2) for x in (3, 7, 11, 12, 16, 20)], "d")
    elif band == "lava":  # sanctum with lava pools in the corners
        cut_corners(g, 2)
        for cx, cy in ((4, 4), (18, 4), (4, 12), (18, 12)):
            put(g, [(cx, cy), (cx + 1, cy), (cx, cy + 1), (cx + 1, cy + 1)], "h")
        put(g, [(11, 3), (12, 3), (9, 8), (14, 8)], "d")
    elif band == "crimson":  # forge floor split by magma channels
        cut_corners(g, 2)
        put(g, [(x, 8) for x in range(3, 9)] + [(x, 8) for x in range(15, 21)], "h")
        put(g, [(11, y) for y in range(2, 5)] + [(12, y) for y in range(2, 5)], "h")
        put(g, [(5, 4), (18, 4), (5, 12), (18, 12)], "#")
        put(g, [(8, 12), (15, 12)], "d")
    # Shared markers: boss up centre, player entry near the bottom, exit set into the bottom wall beside the entry.
    g[6][12] = "B"
    g[15][11] = "P"
    g[16][13] = "."
    g[17][13] = "X"
    return ["".join(row) for row in g]


# ---------------------------------------------------------------- check

def check(root: Path) -> list[str]:
    errors: list[str] = []
    for rel, size in expected_pngs().items():
        path = root / rel
        if not path.is_file():
            errors.append(f"missing {rel}")
            continue
        with Image.open(path) as img:
            if img.size != size:
                errors.append(f"{rel}: size {img.size[0]}x{img.size[1]}, expected {size[0]}x{size[1]}")
            if rel.startswith("bosses/") and "A" not in img.getbands() and "transparency" not in img.info:
                errors.append(f"{rel}: no alpha channel (needs a transparent background)")
    for band in BANDS:
        rel = f"arenas/{band}.txt"
        path = root / rel
        if not path.is_file():
            errors.append(f"missing {rel}")
            continue
        rows = [r.rstrip("\r") for r in path.read_text(encoding="utf-8").split("\n") if r.rstrip("\r")]
        if len(rows) != LAYOUT_H:
            errors.append(f"{rel}: {len(rows)} rows, expected {LAYOUT_H}")
        for y, row in enumerate(rows):
            if len(row) != LAYOUT_W:
                errors.append(f"{rel}: row {y} has {len(row)} columns, expected {LAYOUT_W}")
            bad = set(row) - LAYOUT_CHARS
            if bad:
                errors.append(f"{rel}: row {y} has invalid characters {sorted(bad)}")
        text = "".join(rows)
        for marker in "PBX":
            if text.count(marker) != 1:
                errors.append(f"{rel}: expected exactly one '{marker}', found {text.count(marker)}")
    return errors


def generate(root: Path, force: bool) -> None:
    makers = {f"bosses/{b}.png": (lambda b=b: draw_boss(b)) for b in BANDS}
    makers.update({f"arenas/{b}_tiles.png": (lambda b=b: draw_tiles(b)) for b in BANDS})
    makers.update({"items/souls.png": draw_souls, "items/weapons.png": draw_weapons, "gate.png": draw_gate, "altar.png": draw_altar})
    for rel, make in makers.items():
        path = root / rel
        if path.exists() and not force:
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        make().save(path, optimize=True)
        print(f"wrote {rel}")
    for band in BANDS:
        path = root / f"arenas/{band}.txt"
        if path.exists():
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(make_layout(band)) + "\n", encoding="utf-8")
        print(f"wrote arenas/{band}.txt")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="only validate; exit 1 on any mismatch")
    parser.add_argument("--force", action="store_true", help="overwrite existing PNGs (never layouts)")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent / "assets")
    args = parser.parse_args()

    if not args.check:
        generate(args.root, args.force)
    errors = check(args.root)
    for e in errors:
        print(f"FAIL {e}", file=sys.stderr)
    if errors:
        return 1
    print(f"OK {len(expected_pngs())} PNGs and {len(BANDS)} layouts match the asset contract")
    return 0


if __name__ == "__main__":
    sys.exit(main())
