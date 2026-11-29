"""Anatomy of the reference farmer (default_farmer.py), split into named body parts.

PARTS is a 14x29 map in the same cells as default_farmer.ROWS: each character names
the part that owns that sprite cell ("." where the sprite is transparent). Sides are
the viewer's: "_l" is the image's left (the farmer's own right). Cell coordinates are
(x, y) = (column, row) of default_farmer.ROWS, origin top-left.

    python3 -I tools/cover/reference/farmer_anatomy.py            # check only
    python3 -I tools/cover/reference/farmer_anatomy.py --render   # check, then write anatomy/*.png

The check exits non-zero if PARTS does not cover exactly the sprite's opaque cells,
if recombining the parts does not reproduce default_farmer.ROWS cell for cell, or if
an untransformed Figure does not render default_farmer.ROWS exactly.

Figure is the posing API every cover farmer is built with (farmer assets in
assets/<cover>/farmers/*.json): it starts as the reference, split into PARTS, and each method
transforms one part's cells around the JOINTS. See README.md in this folder.
"""

import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

# code -> (part name, what it covers). Order is drawing order (back to front is irrelevant:
# parts never overlap) and the order used in the images.
PART_NAMES = {
    "h": ("hair", "hair and its dark outline, incl. the side lock beside the viewer-right eye"),
    "f": ("head", "face skin, forehead shadow, cheeks, chin, skin outline"),
    "b": ("brows", "the two brows"),
    "e": ("eyes", "eye whites, irises, the eye-outline cell left of the left eye"),
    "n": ("neck", "neck skin and its collar shadow"),
    "s": ("shirt", "red shirt at the collar and shoulders, with its outline"),
    "o": ("bib", "overall bib: straps, buttons, bib fill"),
    "L": ("sleeve_l", "viewer-left sleeve and its outline"),
    "l": ("hand_l", "viewer-left wrist and hand, with skin outline"),
    "R": ("sleeve_r", "viewer-right sleeve and its outline"),
    "r": ("hand_r", "viewer-right wrist and hand, with skin outline"),
    "w": ("belt", "belt and buckle"),
    "p": ("hips", "overalls seat across both legs, above the split"),
    "[": ("leg_l", "viewer-left pant leg"),
    "]": ("leg_r", "viewer-right pant leg"),
    "(": ("shoe_l", "viewer-left shoe"),
    ")": ("shoe_r", "viewer-right shoe"),
}

PARTS = [
    "...hhhhhh.....",
    "....hhhhhhh...",
    ".hhhhhhhhhhh..",
    "..hhhhhhhhhhh.",
    ".hhhhhhhhhhhh.",
    "hhhhhfhhhhhhh.",
    "hhhhfffffhhhhh",
    "h.hbbbffbbhhhh",
    "..feeeffeehh..",
    "..ffeeffeeff..",
    "...ffffffff...",
    "....ffffff....",
    "...sonnnnos...",
    "..ssossssoss..",
    "..ssossssoss..",
    ".LLLooooooRRR.",
    ".LLLooooooRRR.",
    ".LlLooooooRrR.",
    ".llLooooooRrr.",
    "llllwwwwwwrrrr",
    "llllpppppprrrr",
    ".llpppppppprr.",
    "...[[[[]]]]...",
    "...[[[[]]]]...",
    "...[[[[]]]]...",
    "...(((())))...",
    "..((((()))))..",
    "..((((()))))..",
    "...(((..)))...",
]

# Joint points for posing, as (x, y) cell coordinates in default_farmer.ROWS. A joint
# names the cell a part pivots on or attaches at; move or rotate the part around it.
JOINTS = {
    "neck": (6.5, 12),        # head sits on the neck; head centre line is x = 6.5..7
    "shoulder_l": (3, 15),    # top-inner sleeve cell, under the shirt shoulder
    "shoulder_r": (10, 15),
    "wrist_l": (2, 17),       # first skin cell below the sleeve
    "wrist_r": (11, 17),
    "hand_l": (1, 19),        # inner middle of the hand (rows 19-21)
    "hand_r": (12, 19),
    "waist": (6.5, 19),       # belt row, buckle at x = 6..7
    "hip_l": (5, 21),         # seat row above each leg
    "hip_r": (8, 21),
    "ankle_l": (4, 25),       # top shoe row, under each leg
    "ankle_r": (9, 25),
}


def load_farmer():
    """default_farmer.py from this folder, loaded by path (works under python3 -I)."""
    spec = importlib.util.spec_from_file_location("default_farmer", os.path.join(HERE, "default_farmer.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Figure:
    """A farmer built from the anatomy parts, posed by per-part transforms.

    Every part keeps its cells as {(x, y): sprite char} in default_farmer.ROWS
    coordinates; a pose may move cells outside the 14x29 box (x < 0, x > 13), and
    sprite()/rows() then take a wider frame. Parts must not overlap when rendered:
    draw() claims the cells it sets from every other part, so only move-like
    transforms (move, mirror, shear, swap) can collide, and render() reports it.
    Methods return self so calls chain. Untransformed, rows() == default_farmer.ROWS.
    """

    def __init__(self, farmer=None):
        self.farmer = farmer or load_farmer()
        self.keys = {ch: key for ch, (key, _) in self.farmer.PALETTE.items()}
        self.parts = {name: {} for name, _ in PART_NAMES.values()}
        for y, (row, prow) in enumerate(zip(self.farmer.ROWS, PARTS)):
            for x, (ch, code) in enumerate(zip(row, prow)):
                if code != ".":
                    self.parts[PART_NAMES[code][0]][(x, y)] = ch
        self.recolors = {}      # part name -> {palette key: palette key}

    def _cells(self, name):
        if name not in self.parts:
            raise KeyError(f"unknown part {name!r}; parts are {', '.join(self.parts)}")
        return self.parts[name]

    def _axis(self, name, about, i):
        """Mirror line for axis i (0 = x, 1 = y): a JOINTS name, a number, or None
        for the part's own centre line (so the part stays in its box)."""
        if isinstance(about, str):
            return JOINTS[about][i]
        if about is not None:
            return about
        vals = [c[i] for c in self._cells(name)]
        return (min(vals) + max(vals)) / 2

    # ---------------------------------------------------------- transforms
    def move(self, name, dx=0, dy=0):
        """Offset a part by (dx, dy) cells."""
        self.parts[name] = {(x + dx, y + dy): ch for (x, y), ch in self._cells(name).items()}
        return self

    def mirror(self, name, axis="x", about=None):
        """Flip a part left-right (axis "x") or upside down ("y") about a JOINTS
        name, a cell coordinate, or (None) the part's own centre line."""
        i = "xy".index(axis)
        m = self._axis(name, about, i)

        def flip(c):
            c = list(c)
            c[i] = int(round(2 * m - c[i]))
            return tuple(c)
        self.parts[name] = {flip(c): ch for c, ch in self._cells(name).items()}
        return self

    def swap(self, a, b):
        """Exchange a left/right pair: each part mirrored about the body's centre
        line (x = 6.5) into the other's place, e.g. swap("shoe_l", "shoe_r")."""
        self.mirror(a, "x", 6.5).mirror(b, "x", 6.5)
        self.parts[a], self.parts[b] = self.parts[b], self.parts[a]
        return self

    def shear(self, name, shifts):
        """Shift a part's rows sideways: shifts is {row: dx}; other rows stay."""
        self.parts[name] = {(x + shifts.get(y, 0), y): ch for (x, y), ch in self._cells(name).items()}
        return self

    def drop_rows(self, name, rows):
        """Remove a part's cells in the given rows (e.g. to shorten a leg)."""
        rows = set(rows)
        self.parts[name] = {(x, y): ch for (x, y), ch in self._cells(name).items() if y not in rows}
        return self

    def hide(self, *names):
        """Remove whole parts."""
        for name in names:
            self._cells(name).clear()
        return self

    def recolor(self, names, mapping):
        """Draw these parts' cells with other palette keys: mapping is {key: key}.
        Cells and characters stay; sprite() returns the remapped cell map."""
        for name in names:
            self._cells(name)
            self.recolors.setdefault(name, {}).update(mapping)
        return self

    def draw(self, name, left, top, rows, replace=False):
        """Per-part override, for a pose the transforms cannot express: an overlay
        whose cell (i, j) is (left + i, top + j). " " keeps the cell, "." clears it
        from every part, any other sprite char sets it and makes `name` its only
        owner. replace=True first clears the part, so the overlay is all of it."""
        cells = self._cells(name)
        if replace:
            cells.clear()
        for j, row in enumerate(rows):
            for i, ch in enumerate(row):
                if ch == " ":
                    continue
                c = (left + i, top + j)
                for other in self.parts.values():
                    other.pop(c, None)
                if ch != ".":
                    if ch not in self.keys:
                        raise ValueError(f"{name}: {ch!r} at {c} is not a reference sprite char")
                    cells[c] = ch
        return self

    def redraw(self, rows, parts, left=0, top=0):
        """Whole-figure override: every part replaced by its cells in a new grid.
        parts is a code map in PART_NAMES codes, the same shape as rows; parts
        that do not appear in it are hidden."""
        if len(parts) != len(rows) or any(len(p) != len(r) for p, r in zip(parts, rows)):
            raise ValueError("redraw: rows and parts differ in shape")
        self.hide(*self.parts)
        for j, (row, prow) in enumerate(zip(rows, parts)):
            for i, (ch, code) in enumerate(zip(row, prow)):
                if (ch == ".") != (code == "."):
                    raise ValueError(f"redraw: cell {(i, j)} is {ch!r} with part {code!r}")
                if ch != ".":
                    self.draw(PART_NAMES[code][0], left + i, top + j, [ch])
        return self

    # ---------------------------------------------------------- output
    def render(self, frame=None):
        """{(x, y): (part name, sprite char)} for every cell, inside frame
        (x0, y0, width, height); default the reference box (0, 0, 14, 29)."""
        x0, y0, w, h = frame or (0, 0, len(self.farmer.ROWS[0]), len(self.farmer.ROWS))
        out = {}
        for name, cells in self.parts.items():
            for (x, y), ch in cells.items():
                if not (x0 <= x < x0 + w and y0 <= y < y0 + h):
                    raise ValueError(f"{name} cell {(x, y)} is outside frame {(x0, y0, w, h)}")
                if (x, y) in out:
                    raise ValueError(f"{name} overlaps {out[(x, y)][0]} at {(x, y)}")
                out[(x, y)] = (name, ch)
        return out

    def rows(self, frame=None):
        """Sprite rows (reference chars, "." transparent) for frame, without recolours."""
        x0, y0, w, h = frame or (0, 0, len(self.farmer.ROWS[0]), len(self.farmer.ROWS))
        cells = self.render((x0, y0, w, h))
        return ["".join(cells.get((x, y), (None, "."))[1] for x in range(x0, x0 + w))
                for y in range(y0, y0 + h)]

    def sprite(self, frame=None):
        """(rows, cmap) for the canvas sprite blit (no auto outline): frame's top-left
        cell is the sprite's (0, 0). Recoloured cells get spare chars, so cmap
        maps every char in rows to its palette key."""
        x0, y0, w, h = frame or (0, 0, len(self.farmer.ROWS[0]), len(self.farmer.ROWS))
        cells = self.render((x0, y0, w, h))
        cmap = dict(self.keys)
        spare = iter(c for c in map(chr, range(0x100, 0x200)) if c not in cmap)
        by_key = {}
        grid = [["."] * w for _ in range(h)]
        for (x, y), (name, ch) in cells.items():
            key = self.recolors.get(name, {}).get(self.keys[ch], self.keys[ch])
            if key != self.keys[ch]:
                if key not in by_key:
                    by_key[key] = next(spare)
                    cmap[by_key[key]] = key
                ch = by_key[key]
            grid[y - y0][x - x0] = ch
        return ["".join(r) for r in grid], cmap


def components(rows, parts=PARTS):
    """Split sprite rows by the part map.

    Returns {name: dict(code, rows, offset, bbox, size, colors)}: rows is the cropped
    grid ("." outside the part), offset the (x, y) of its top-left cell in the full
    sprite, bbox (x0, y0, x1, y1) inclusive, colors the sprite characters it uses.
    """
    out = {}
    for code, (name, _) in PART_NAMES.items():
        cells = [(x, y) for y, row in enumerate(parts) for x, p in enumerate(row) if p == code]
        if not cells:
            continue
        x0, x1 = min(x for x, _ in cells), max(x for x, _ in cells)
        y0, y1 = min(y for _, y in cells), max(y for _, y in cells)
        crop = [["."] * (x1 - x0 + 1) for _ in range(y1 - y0 + 1)]
        for x, y in cells:
            crop[y - y0][x - x0] = rows[y][x]
        out[name] = {
            "code": code,
            "rows": ["".join(r) for r in crop],
            "offset": (x0, y0),
            "bbox": (x0, y0, x1, y1),
            "size": (x1 - x0 + 1, y1 - y0 + 1),
            "colors": "".join(sorted({rows[y][x] for x, y in cells})),
        }
    return out


def recombine(comps, width, height):
    """Paste every component back at its offset; a cell written twice is an error."""
    grid = [["."] * width for _ in range(height)]
    for name, c in comps.items():
        ox, oy = c["offset"]
        for j, row in enumerate(c["rows"]):
            for i, ch in enumerate(row):
                if ch == ".":
                    continue
                if grid[oy + j][ox + i] != ".":
                    raise ValueError(f"{name} overlaps another part at {(ox + i, oy + j)}")
                grid[oy + j][ox + i] = ch
    return ["".join(r) for r in grid]


def check(rows, parts=PARTS):
    """List of problems (empty when the part map is valid and recombination is exact)."""
    errs = []
    if len(parts) != len(rows) or any(len(p) != len(r) for p, r in zip(parts, rows)):
        return ["PARTS shape differs from ROWS"]
    for y, (row, prow) in enumerate(zip(rows, parts)):
        for x, (c, p) in enumerate(zip(row, prow)):
            if (c == ".") != (p == "."):
                errs.append(f"cell {(x, y)}: sprite {c!r}, part {p!r}")
            elif p != "." and p not in PART_NAMES:
                errs.append(f"cell {(x, y)}: unknown part code {p!r}")
    if errs:
        return errs
    try:
        back = recombine(components(rows, parts), len(rows[0]), len(rows))
    except ValueError as e:
        return [str(e)]
    errs += [f"row {y}: {a!r} != {b!r}" for y, (a, b) in enumerate(zip(back, rows)) if a != b]
    for name, (jx, jy) in JOINTS.items():
        if not (0 <= jx < len(rows[0]) and 0 <= jy < len(rows)):
            errs.append(f"joint {name} outside the sprite")
    return errs


def check_figure(farmer):
    """List of problems with the posing API: an untransformed Figure must give
    default_farmer.ROWS and its own cell map exactly."""
    fig = Figure(farmer)
    errs = [f"Figure row {y}: {a!r} != {b!r}" for y, (a, b) in enumerate(zip(fig.rows(), farmer.ROWS)) if a != b]
    rows, cmap = fig.sprite()
    if rows != farmer.ROWS:
        errs.append("Figure.sprite() rows differ from default_farmer.ROWS")
    if cmap != {ch: key for ch, (key, _) in farmer.PALETTE.items()}:
        errs.append("Figure.sprite() cmap differs from default_farmer.PALETTE")
    # the reference shoes are mirror images, so swapping them must change nothing
    # (catches an off-by-one mirror line)
    if Figure(farmer).swap("shoe_l", "shoe_r").rows() != farmer.ROWS:
        errs.append("Figure.swap() of the symmetric shoes changed the sprite")
    try:   # a transform that lands on another part must fail, not overwrite silently
        Figure(farmer).move("hair", 0, 1).rows()
        errs.append("Figure.render() let moved hair overlap the head")
    except ValueError:
        pass
    return errs


# ------------------------------------------------------------------ images

# One distinct tint per part for the overlay and exploded view (not game colours).
PART_TINT = {
    "hair": "#e6194b", "head": "#f58231", "brows": "#000000", "eyes": "#ffe119",
    "neck": "#bcf60c", "shirt": "#3cb44b", "bib": "#46f0f0", "sleeve_l": "#4363d8",
    "hand_l": "#911eb4", "sleeve_r": "#008080", "hand_r": "#f032e6", "belt": "#9a6324",
    "hips": "#fabebe", "leg_l": "#800000", "leg_r": "#000075", "shoe_l": "#808000",
    "shoe_r": "#aaffc3",
}
BG = "#dddddd"

# Exploded view: (dx, dy) cells added to each part's offset. Bands move down, paired
# parts move apart, and brows/eyes move out beside the head they sit on.
EXPLODE = {
    "hair": (0, 0), "head": (0, 6), "brows": (13, 6), "eyes": (13, 9), "neck": (0, 9),
    "shirt": (0, 12), "bib": (0, 17), "sleeve_l": (-5, 12), "sleeve_r": (5, 12),
    "hand_l": (-5, 16), "hand_r": (5, 16), "belt": (0, 19), "hips": (0, 21),
    "leg_l": (-1, 24), "leg_r": (1, 24), "shoe_l": (-1, 27), "shoe_r": (1, 27),
}


def _rgb(hexs):
    return tuple(int(hexs[i:i + 2], 16) for i in (1, 3, 5))


def _font(size):
    from PIL import ImageFont
    try:
        return ImageFont.load_default(size=size)
    except TypeError:        # Pillow without FreeType sizing
        return ImageFont.load_default()


def _paint(draw, rows, ox, oy, k, colors, tint=None, alpha=0.0):
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch == ".":
                continue
            c = _rgb(colors[ch])
            if tint:
                t = _rgb(tint)
                c = tuple(round(a * (1 - alpha) + b * alpha) for a, b in zip(c, t))
            draw.rectangle([ox + x * k, oy + y * k, ox + (x + 1) * k - 1, oy + (y + 1) * k - 1], fill=c)


def render(farmer, out_dir):
    from PIL import Image, ImageDraw

    rows = farmer.ROWS
    colors = {ch: hexs for ch, (_, hexs) in farmer.PALETTE.items()}
    comps = components(rows)
    W, H = len(rows[0]), len(rows)
    os.makedirs(os.path.join(out_dir, "parts"), exist_ok=True)
    written = []

    # each part alone, at 16x, inside a 1-cell margin
    k = 16
    for name, c in comps.items():
        w, h = c["size"]
        img = Image.new("RGB", ((w + 2) * k, (h + 2) * k), BG)
        _paint(ImageDraw.Draw(img), c["rows"], k, k, k, colors)
        path = os.path.join(out_dir, "parts", f"{name}.png")
        img.save(path)
        written.append(path)

    # overlay: original | part tints | legend
    k = 20
    font = _font(16)
    legend_w = 300
    img = Image.new("RGB", (2 * (W + 2) * k + legend_w, (H + 2) * k), BG)
    d = ImageDraw.Draw(img)
    _paint(d, rows, k, k, k, colors)
    for name, c in comps.items():
        ox, oy = c["offset"]
        _paint(d, c["rows"], (W + 3) * k + ox * k, k + oy * k, k, colors, PART_TINT[name], 0.7)
    for name, (jx, jy) in JOINTS.items():
        cx, cy = (W + 3) * k + (jx + 0.5) * k, k + (jy + 0.5) * k
        d.ellipse([cx - 4, cy - 4, cx + 4, cy + 4], fill="white", outline="black")
    lx = 2 * (W + 2) * k + 10
    for i, (name, c) in enumerate(comps.items()):
        y = k + i * 26
        d.rectangle([lx, y, lx + 18, y + 18], fill=PART_TINT[name], outline="black")
        d.text((lx + 26, y), f"{c['code']} {name}", fill="black", font=font)
    y = k + len(comps) * 26 + 8
    d.ellipse([lx + 5, y + 5, lx + 13, y + 13], fill="white", outline="black")
    d.text((lx + 26, y), "joint (JOINTS)", fill="black", font=font)
    path = os.path.join(out_dir, "overlay.png")
    img.save(path)
    written.append(path)

    # exploded view: each part at its offset + EXPLODE shift, labelled above its box
    k, pad = 12, 3
    placed = {n: (c["offset"][0] + EXPLODE[n][0], c["offset"][1] + EXPLODE[n][1]) for n, c in comps.items()}
    # inclusive cell boxes: the part, a 2-row label strip above it, 1 column of margin left
    boxes = {n: (x - 1, y - 2, x + comps[n]["size"][0] - 1, y + comps[n]["size"][1] - 1) for n, (x, y) in placed.items()}
    for a in boxes:
        for b in boxes:
            A, B = boxes[a], boxes[b]
            if a < b and A[0] <= B[2] and B[0] <= A[2] and A[1] <= B[3] and B[1] <= A[3]:
                raise ValueError(f"exploded view: {a} and {b} overlap; adjust EXPLODE")
    minx = min(x for x, _ in placed.values()) - pad
    miny = min(y for _, y in placed.values()) - pad
    maxx = max(placed[n][0] + comps[n]["size"][0] for n in comps) + pad
    maxy = max(placed[n][1] + comps[n]["size"][1] for n in comps) + pad
    img = Image.new("RGB", ((maxx - minx) * k + 120, (maxy - miny) * k), BG)
    d = ImageDraw.Draw(img)
    font = _font(13)
    for name, c in comps.items():
        px, py = (placed[name][0] - minx) * k + 60, (placed[name][1] - miny) * k
        w, h = c["size"]
        d.rectangle([px - 2, py - 2, px + w * k + 1, py + h * k + 1], outline=PART_TINT[name], width=2)
        _paint(d, c["rows"], px, py, k, colors)
        d.text((px, py - 16), name, fill="black", font=font)
    path = os.path.join(out_dir, "exploded.png")
    img.save(path)
    written.append(path)
    return written


def main(argv):
    farmer = load_farmer()
    errs = check(farmer.ROWS) or check_figure(farmer)
    if errs:
        print("farmer anatomy check FAILED:", *errs, sep="\n  ", file=sys.stderr)
        return 1
    comps = components(farmer.ROWS)
    print(f"farmer anatomy OK: {len(comps)} parts recombine to default_farmer.ROWS exactly;"
          " an untransformed Figure renders it exactly")
    if "--render" in argv:
        for path in render(farmer, os.path.join(HERE, "anatomy")):
            print("wrote", os.path.relpath(path, os.getcwd()))
    if "--table" in argv:
        for name, c in comps.items():
            print(f"{c['code']} {name:9} offset={c['offset']} size={c['size']} bbox={c['bbox']} colors={c['colors']}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
