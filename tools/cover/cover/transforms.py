"""Pure helpers on the prop sprite representation: `rows` (list of equal-length strings, "." transparent)
plus `cmap` ({char: palette key}). Every function returns a new (rows, cmap); inputs are never mutated.

  mirror(rows, "h"|"v")                      flip horizontally / vertically
  recolor(cmap, {old_key: new_key})          palette swap (keys of the cover palette)
  add_outline(rows, cmap, key, sides="udlr", diagonal=False)
                                             one-cell outline in `key` (pick a dark non-black palette
                                             colour, not pure black), only on the chosen sides
  drop_shadow(rows, cmap, key, dx=1, dy=1)   silhouette shifted by (dx, dy), drawn behind the sprite
  dither_fill(w, h, a, b, level, phase=0)    ordered (Bayer 4x4) fill; level 0..16 = how many of 16
                                             threshold steps are `b` (0 = all a, 16 = all b)

Outline/shadow grow the grid so nothing is clipped. New cmap chars are chosen from unused characters.
CLI: python3 -I cover/transforms.py <op> <prop.json> [args] prints the transformed prop JSON to stdout.
"""
import json
import sys

BAYER4 = ((0, 8, 2, 10), (12, 4, 14, 6), (3, 11, 1, 9), (15, 7, 13, 5))
_SPARE = "#@%&*+=~^$!?ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"


def _check(rows):
    if not rows or any(len(r) != len(rows[0]) for r in rows):
        raise ValueError("rows must be a non-empty rectangle of equal-length strings")


def _free_char(cmap):
    for c in _SPARE:
        if c not in cmap and c != ".":
            return c
    raise ValueError("no free cmap character")


def mirror(rows, axis):
    _check(rows)
    if axis == "h":
        return [r[::-1] for r in rows]
    if axis == "v":
        return list(reversed(rows))
    raise ValueError("axis must be 'h' or 'v'")


def recolor(cmap, mapping):
    return {ch: mapping.get(key, key) for ch, key in cmap.items()}


def _pad(rows, n):
    w = len(rows[0]) + 2 * n
    return ["." * w] * n + ["." * n + r + "." * n for r in rows] + ["." * w] * n


def _ring(rows, sides, diagonal):
    """Transparent cells that touch a filled cell on a selected side. sides: u/d/l/r = the ring cell is
    above/below/left/right of the sprite."""
    offs = {"u": (0, 1), "d": (0, -1), "l": (1, 0), "r": (-1, 0)}   # ring cell -> filled neighbour offset
    bad = set(sides) - set(offs)
    if bad:
        raise ValueError(f"unknown sides {sorted(bad)}; use u d l r")
    pts = [(dx, dy) for s in sides for (dx, dy) in [offs[s]]]
    if diagonal:
        pts += [(a, b) for a in (-1, 1) for b in (-1, 1)]
    h, w = len(rows), len(rows[0])
    out = set()
    for y in range(h):
        for x in range(w):
            if rows[y][x] != ".":
                continue
            if any(0 <= x + dx < w and 0 <= y + dy < h and rows[y + dy][x + dx] != "." for dx, dy in pts):
                out.add((x, y))
    return out


def add_outline(rows, cmap, key, sides="udlr", diagonal=False):
    _check(rows)
    ch = _free_char(cmap)
    padded = _pad(rows, 1)
    ring = _ring(padded, sides, diagonal)
    grid = [list(r) for r in padded]
    for x, y in ring:
        grid[y][x] = ch
    return ["".join(r) for r in grid], {**cmap, ch: key}


def drop_shadow(rows, cmap, key, dx=1, dy=1):
    _check(rows)
    ch = _free_char(cmap)
    px, py = abs(dx), abs(dy)
    big = [list(r) for r in _pad(rows, max(px, py))]
    n = max(px, py)
    h, w = len(big), len(big[0])
    sil = [(x, y) for y in range(h) for x in range(w) if big[y][x] != "."]
    for x, y in sil:
        tx, ty = x + dx, y + dy
        if 0 <= tx < w and 0 <= ty < h and big[ty][tx] == ".":
            big[ty][tx] = ch
    # a shadow that would have been shifted by a later sprite cell is naturally hidden: sprite cells are never overwritten
    out = ["".join(r) for r in big]
    # trim empty border rows/cols left unused
    return _trim(out), {**cmap, ch: key}


def _trim(rows):
    ys = [y for y, r in enumerate(rows) if set(r) != {"."}]
    xs = [x for r in rows for x, c in enumerate(r) if c != "."]
    if not ys:
        return rows
    x0, x1 = min(xs), max(xs)
    return [r[x0:x1 + 1] for r in rows[ys[0]:ys[-1] + 1]]


def dither_fill(w, h, a, b, level, phase=0):
    """Return (rows, cmap) of a w x h ordered-dither block of palette keys a and b."""
    if not (0 <= level <= 16):
        raise ValueError("level must be 0..16")
    rows = ["".join("b" if BAYER4[(y + phase) % 4][x % 4] < level else "a" for x in range(w)) for y in range(h)]
    return rows, {"a": a, "b": b}


def _main(argv):
    ops = {"mirror": 1, "recolor": 1, "outline": 1, "shadow": 1}
    if len(argv) < 2 or argv[0] not in ops:
        print(__doc__)
        return 2
    op, path, args = argv[0], argv[1], argv[2:]
    with open(path) as f:
        prop = json.load(f)
    rows, cmap = prop["rows"], prop["cmap"]
    if op == "mirror":
        rows = mirror(rows, args[0] if args else "h")
    elif op == "recolor":      # recolor prop.json old=new ...
        cmap = recolor(cmap, dict(a.split("=", 1) for a in args))
    elif op == "outline":      # outline prop.json KEY [sides]
        rows, cmap = add_outline(rows, cmap, args[0], args[1] if len(args) > 1 else "udlr")
    elif op == "shadow":       # shadow prop.json KEY [dx dy]
        rows, cmap = drop_shadow(rows, cmap, args[0], *(int(v) for v in args[1:3]))
    json.dump({**prop, "rows": rows, "cmap": cmap}, sys.stdout, indent=1)
    print()
    return 0


if __name__ == "__main__":
    sys.exit(_main(sys.argv[1:]))
