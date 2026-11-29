"""Pixel canvas.

All drawing uses logical-cell coordinates on a GRID_W x GRID_H grid. One cell is
exactly CELL_PX output pixels; the SVG is OUT_W x OUT_H with every rect a whole
multiple of CELL_PX. Every coordinate and scale must be an int (bool and float are
rejected) so nothing can land off-grid.
"""

GRID_W, GRID_H = 256, 144          # logical cells
CELL_PX = 5                        # output pixels per cell: the single pixel size
OUT_W, OUT_H = GRID_W * CELL_PX, GRID_H * CELL_PX   # 1280 x 720


class CanvasError(ValueError):
    pass


def check_int(name, v):
    if isinstance(v, bool) or not isinstance(v, int):
        raise CanvasError(f"{name} must be an integer logical-cell value, got {v!r}")
    return v


def ortho_outline(pts):
    s = set(pts)
    return {q for (x, y) in s for q in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)) if q not in s}


def outline_of(pts):
    s = set(pts)
    return {(x + dx, y + dy) for (x, y) in s for dx in (-1, 0, 1) for dy in (-1, 0, 1)
            if (x + dx, y + dy) not in s}


class Canvas:
    def __init__(self, bg="s1"):
        self.W, self.H = GRID_W, GRID_H
        self.grid = [[bg] * self.W for _ in range(self.H)]
        self.clip = None          # (x0, y0, x1, y1) inclusive, logical cells
        self.scales = []          # (kind, asset id, logical multiple m) for validate_canvas
        self.asset = None         # id of the asset currently drawing; stamped on every cell it sets
        self.owner = [[None] * self.W for _ in range(self.H)]

    def set_clip(self, b):
        if b is not None:
            for v in b:
                check_int("clip", v)
        self.clip = b

    def px(self, x, y, c):
        check_int("x", x)
        check_int("y", y)
        if self.clip and not (self.clip[0] <= x <= self.clip[2] and self.clip[1] <= y <= self.clip[3]):
            return
        if 0 <= x < self.W and 0 <= y < self.H:
            self.grid[y][x] = c
            self.owner[y][x] = self.asset

    def rect(self, x, y, w, h, c):
        for v, n in ((x, "x"), (y, "y"), (w, "w"), (h, "h")):
            check_int(n, v)
        if w < 0 or h < 0:
            raise CanvasError(f"rect size must be non-negative, got {w}x{h}")
        for j in range(y, y + h):
            for i in range(x, x + w):
                self.px(i, j, c)

    def dither(self, x, y, w, h, a, b, phase=0):
        check_int("phase", phase)
        for j in range(y, y + h):
            for i in range(x, x + w):
                self.px(i, j, a if (i + j + phase) % 2 == 0 else b)

    def pts(self, points, c):
        for (x, y) in points:
            self.px(x, y, c)

    def note_scale(self, kind, asset, m):
        """Record a sprite/text scale (logical multiple m >= 1); reject anything else."""
        check_int("scale", m)
        if m < 1:
            raise CanvasError(f"{kind} {asset!r}: scale must be >= 1, got {m}")
        self.scales.append((kind, asset, m))

    def sprite(self, rows, x0, y0, cmap, m=1, outline=True, asset="sprite"):
        """Blit a char-grid sprite at integer multiple m with an optional ortho ink outline
        (key "ink" in the canvas palette). (x0, y0) is the outline's top-left cell, or cell
        (0, 0) when outline=False."""
        for v, n in ((x0, "x0"), (y0, "y0")):
            check_int(n, v)
        self.note_scale("sprite", asset, m)
        cells = {}
        for j, line in enumerate(rows):
            if len(line) != len(rows[0]):
                raise CanvasError(f"{asset}: ragged sprite row {line!r}")
            for i, v in enumerate(line):
                if v != ".":
                    cells[(i + 1, j + 1)] = cmap[v]
        if not outline:
            cells = {(i - 1, j - 1): c for (i, j), c in cells.items()}
        ring = ortho_outline(cells) if outline else set()
        for (i, j) in ring | set(cells):
            if not (0 <= x0 + i * m and x0 + (i + 1) * m <= self.W
                    and 0 <= y0 + j * m and y0 + (j + 1) * m <= self.H):
                raise CanvasError(f"{asset}: sprite cell out of bounds")
        for (i, j) in ring:
            self.rect(x0 + i * m, y0 + j * m, m, m, "ink")
        for (i, j), c in cells.items():
            self.rect(x0 + i * m, y0 + j * m, m, m, c)
