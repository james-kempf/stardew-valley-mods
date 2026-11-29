"""Shared text renderer. Layouts name a preset (plus colour overrides); every
effect is driven by preset fields, never by layout-specific code.

Glyphs are rasterised 1-bit at the font's native 16px brick, so one brick = one
logical cell; `scale` is an integer multiple of cells (physical = scale * CELL_PX).

Font lookup: $COVER_FONT_PATH, tools/cover/font/stardew-valley.otf (gitignored),
~/.local/share/fonts/stardew-valley.otf. COVER_FONT=bitmap uses the 5x7 fallback.
"""
import os
import sys

from .canvas import CanvasError, check_int, outline_of

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TTF_NATIVE = 16   # FontStruct brick = 125/2000 em -> exactly 1px at 16px
TTF_CAP_TOP = 2   # rows above cap height in PIL's layout box at 16px

# 5x7 cap height; variable width. Limited glyph set (COVER_FONT=bitmap only).
FONT_SRC = {
    "A": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "C": [".####", "#....", "#....", "#....", "#....", "#....", ".####"],
    "P": ["####.", "#...#", "#...#", "####.", "#....", "#....", "#...."],
    "S": [".####", "#....", "#....", ".###.", "....#", "....#", "####."],
    "a": [".....", ".....", ".###.", "....#", ".####", "#...#", ".####"],
    "c": [".....", ".....", ".####", "#....", "#....", "#....", ".####"],
    "e": [".....", ".....", ".###.", "#...#", "#####", "#....", ".####"],
    "i": [".#.", "...", "##.", ".#.", ".#.", ".#.", "###"],
    "j": ["..#", "...", ".##", "..#", "..#", "..#", "..#", "..#", "##."],
    "l": ["##.", ".#.", ".#.", ".#.", ".#.", ".#.", "###"],
    "m": [".....", ".....", "##.#.", "#.#.#", "#.#.#", "#.#.#", "#.#.#"],
    "n": [".....", ".....", "####.", "#...#", "#...#", "#...#", "#...#"],
    "o": [".....", ".....", ".###.", "#...#", "#...#", "#...#", ".###."],
    "p": [".....", ".....", "####.", "#...#", "#...#", "#...#", "####.", "#....", "#...."],
    "r": [".....", ".....", "#.##.", "##..#", "#....", "#....", "#...."],
    "s": [".....", ".....", ".####", "#....", ".###.", "....#", "####."],
    "t": [".#..", ".#..", "####", ".#..", ".#..", ".#..", "..##"],
    "u": [".....", ".....", "#...#", "#...#", "#...#", "#..##", ".##.#"],
    "y": [".....", ".....", "#...#", "#...#", "#...#", "#...#", ".####", "....#", "####."],
    "1": [".#.", "##.", ".#.", ".#.", ".#.", ".#.", "###"],
    "2": [".###.", "#...#", "....#", "..##.", ".#...", "#....", "#####"],
    "-": ["....", "....", "....", "####", "....", "....", "...."],
    " ": ["...", "...", "...", "...", "...", "...", "..."],
}


def use_ttf():
    return os.environ.get("COVER_FONT", "ttf") != "bitmap"


def find_font():
    env = os.environ.get("COVER_FONT_PATH")
    if env:
        return env
    for p in (os.path.join(HERE, "font", "stardew-valley.otf"),
              os.path.expanduser("~/.local/share/fonts/stardew-valley.otf")):
        if os.path.isfile(p):
            return p
    sys.exit("cover.text: font not found. Set COVER_FONT_PATH, put stardew-valley.otf in "
             "tools/cover/font/, or set COVER_FONT=bitmap.")


def ttf_pts(s, scale=1):
    """1-bit raster of s at native size scaled by an integer; origin = left edge, cap-height top."""
    from PIL import Image, ImageDraw, ImageFont
    ft = ImageFont.truetype(find_font(), TTF_NATIVE)
    l, t, r, b = ft.getbbox(s)
    im = Image.new("1", (r + 2, b + 2), 0)
    d = ImageDraw.Draw(im)
    d.fontmode = "1"
    d.text((0, 0), s, font=ft, fill=1)
    pts = []
    for y in range(im.size[1]):
        for x in range(im.size[0]):
            if im.getpixel((x, y)):
                for sy in range(scale):
                    for sx in range(scale):
                        pts.append((x * scale + sx, (y - TTF_CAP_TOP) * scale + sy))
    return pts, r * scale


def text_pts(s, scale=1, track=1):
    if use_ttf():
        return ttf_pts(s, scale)
    pts, x = [], 0
    for ch in s:
        g = FONT_SRC[ch]
        gw = len(g[0])
        for row, line in enumerate(g):
            assert len(line) == gw, ch
            for col, v in enumerate(line):
                if v == "#":
                    for sy in range(scale):
                        for sx in range(scale):
                            pts.append((x + col * scale + sx, row * scale + sy))
        x += (gw + track) * scale
    return pts, x - track * scale


def solidify(body, bold=0):
    """Thicken strokes `bold` cells right, then bridge corner-only diagonal contacts edge to edge.
    Counters stay open (only stair steps are bridged)."""
    body = set(body)
    for _ in range(bold):
        body |= {(x + 1, y) for (x, y) in body}
    add = set()
    for (x, y) in body:
        for dx in (-1, 1):
            for dy in (-1, 1):
                if (x + dx, y + dy) in body and (x + dx, y) not in body and (x, y + dy) not in body:
                    add.add((x + dx, y))
                    add.add((x, y + dy))
    return body | add


# Preset fields (all colours are palette keys supplied by the layout):
#   scale     integer multiple of cells
#   fill      flat colour, used when `gradient` is None
#   gradient  {"edge": top-edge row, "upper": above split, "lower": below split, "band": rows of
#              upper/lower checker at the split}; split row = 5 * scale below the cap top
#   outline   ink ring colour around the glyphs (1 cell)
#   shadow    colour of an offset copy of glyph+ring; shadow_offset = (dx, dy)
#   extrude   {"depth": n, "fill": c, "edge": c}: diagonal extrusion, edged
#   glow      {"inner": c, "outer": c, "halo": c}: ring glow (inner/outer by distance from ring)
#             plus a checker halo ring
#   bold, track  solidify thickening / bitmap-font tracking
PRESETS = {
    "title": dict(scale=3, fill="wd", gradient=None, outline=None, shadow="ink",
                  shadow_offset=(1, 1), extrude=None, glow=None, bold=0, track=1),
    "title_stack": dict(scale=5, fill="gl1", gradient={"edge": "glc", "upper": "gl2", "lower": "gl1", "band": 2},
                        outline="ink", shadow=None, shadow_offset=(1, 1),
                        extrude={"depth": 5, "fill": "wd", "edge": "ink"}, glow=None, bold=0, track=1),
    "title_glow": dict(scale=5, fill="yl1", gradient={"edge": "white", "upper": "yl1", "lower": "yl0", "band": 2},
                       outline="ink", shadow=None, shadow_offset=(1, 1), extrude=None,
                       glow={"inner": "el1", "outer": "el0", "halo": "el0"}, bold=0, track=1),
    "tagline": dict(scale=2, fill="cream", gradient=None, outline=None, shadow="ink",
                    shadow_offset=(1, 1), extrude=None, glow=None, bold=0, track=1),
    "ribbon": dict(scale=2, fill="cream", gradient=None, outline=None, shadow="ribd",
                   shadow_offset=(1, 1), extrude=None, glow=None, bold=0, track=1),
    "badge": dict(scale=2, fill="white", gradient=None, outline=None, shadow=None,
                  shadow_offset=(1, 1), extrude=None, glow=None, bold=0, track=1),
}


def resolve(preset, **overrides):
    if preset not in PRESETS:
        raise CanvasError(f"unknown text preset {preset!r}; have {sorted(PRESETS)}")
    p = dict(PRESETS[preset])
    unknown = set(overrides) - set(p)
    if unknown:
        raise CanvasError(f"unknown text preset fields {sorted(unknown)}")
    p.update(overrides)
    for k in ("gradient", "extrude", "glow"):   # copy so a layout's override never mutates PRESETS
        if p[k] is not None:
            p[k] = {**PRESETS[preset][k], **p[k]} if PRESETS[preset][k] else dict(p[k])
    return p


def measure(s, preset, **overrides):
    p = resolve(preset, **overrides)
    return text_pts(s, p["scale"], p["track"])[1] + p["bold"]


def render(canvas, s, x0, top, preset, **overrides):
    """Draw s with its left edge at logical x0 and cap-top at y=top. Returns the width."""
    check_int("x0", x0)
    check_int("top", top)
    p = resolve(preset, **overrides)
    m = p["scale"]
    canvas.note_scale("text", f"{preset}:{s}", m)
    pts, w = text_pts(s, m, p["track"])
    w += p["bold"]
    body = solidify({(x + x0, y + top) for (x, y) in pts}, p["bold"])
    if body:
        xs, ys = [x for x, _ in body], [y for _, y in body]
        if min(xs) < 0 or min(ys) < 0 or max(xs) >= canvas.W or max(ys) >= canvas.H:
            raise CanvasError(f"text {s!r} ({preset}) spans x {min(xs)}..{max(xs)}, y {min(ys)}..{max(ys)}; "
                              f"canvas is {canvas.W}x{canvas.H}")
    ring = outline_of(body) if p["outline"] else set()
    solid = body | ring
    px = canvas.px

    if p["glow"]:
        g = p["glow"]
        glow = outline_of(solid)
        halo = outline_of(solid | glow)
        for (x, y) in halo:
            if (x + y) % 2 == 0:
                px(x, y, g["halo"])
        for (x, y) in glow:
            px(x, y, g["inner"] if (x, y + 1) in ring or (x, y + 2) in ring else g["outer"])
    if p["shadow"]:
        dx, dy = p["shadow_offset"]
        for (x, y) in solid:
            px(x + dx, y + dy, p["shadow"])
    if p["extrude"]:
        e = p["extrude"]
        ext = set()
        for d in range(1, e["depth"] + 1):
            ext |= {(x + d, y + d) for (x, y) in solid}
        ext -= solid
        for (x, y) in outline_of(solid | ext):
            px(x, y, e["edge"])
        for (x, y) in ext:
            px(x, y, e["fill"])
    for (x, y) in ring:
        px(x, y, p["outline"])
    grad = p["gradient"]
    mid = top + 5 * m
    for (x, y) in body:
        if not grad:
            c = p["fill"]
        elif (x, y - 1) not in body:
            c = grad["edge"]
        elif y < mid:
            c = grad["upper"]
        elif y < mid + grad["band"]:
            c = grad["upper"] if (x + y) % 2 else grad["lower"]
        else:
            c = grad["lower"]
        px(x, y, c)
    return w
