"""Style lint for a drawn Canvas: warnings by default, errors only for clear rule breaks.

Checks (see README "Style checks"):
- error:   a cell colour key that is not in the palette (compile also rejects this).
- warning: near-duplicate palette entries that are both in use (accidental off-ramp shades,
           channel distance <= NEAR_DUP) - merge them or make the difference deliberate.
- warning: a component (asset id) uses more than MAX_COLORS distinct colours.
- warning: orphan single pixels in prop sprites: a non-outline cell with no 8-neighbour of
           the same colour from the same asset (stray pixel / accidental anti-aliasing).
Farmer assets are exempt from the colour limit and near-duplicate check (fixed reference palette); dither, text and effect assets are exempt from the orphan check (isolated pixels are intentional there).
"""
from collections import defaultdict

MAX_COLORS = 8
NEAR_DUP = 6          # max per-channel difference (0-255) that counts as a near-duplicate
SPRITE_KINDS = ("prop",)
EXEMPT_KINDS = ("farmer",)    # reference farmer: 28 fixed colours by design (reference/README.md)
OUTLINE_KEYS = ("ink",)


def _rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def near_duplicates(pal, used=None):
    keys = [k for k in pal if used is None or k in used]
    out = []
    for i, a in enumerate(keys):
        for b in keys[i + 1:]:
            ca, cb = _rgb(pal[a]), _rgb(pal[b])
            d = max(abs(x - y) for x, y in zip(ca, cb))
            if 0 < d <= NEAR_DUP:
                out.append((a, b, d))
    return out


def asset_colors(canvas):
    cols = defaultdict(set)
    for y in range(canvas.H):
        for x in range(canvas.W):
            who = canvas.owner[y][x]
            if who is not None:
                cols[who].add(canvas.grid[y][x])
    return cols


def orphan_pixels(canvas, asset_ids):
    """Cells (asset, x, y, key) of the given assets with no same-colour same-asset 8-neighbour."""
    out = []
    for y in range(canvas.H):
        for x in range(canvas.W):
            who = canvas.owner[y][x]
            c = canvas.grid[y][x]
            if who not in asset_ids or c in OUTLINE_KEYS:
                continue
            if not any(0 <= x + dx < canvas.W and 0 <= y + dy < canvas.H and (dx or dy)
                       and canvas.owner[y + dy][x + dx] == who and canvas.grid[y + dy][x + dx] == c
                       for dx in (-1, 0, 1) for dy in (-1, 0, 1)):
                out.append((who, x, y, c))
    return out


def check(canvas, pal, kinds=None, max_colors=MAX_COLORS):
    """Return (errors, warnings). kinds: {asset id: type} from the manifest (enables the orphan check)."""
    errors, warnings = [], []
    cols = asset_colors(canvas)
    used = set().union(*cols.values()) if cols else set()
    cols_checked = {w: ks for w, ks in cols.items() if (kinds or {}).get(w) not in EXEMPT_KINDS}
    used_checked = set().union(*cols_checked.values()) if cols_checked else set()
    for k in sorted(used - set(pal)):
        errors.append(f"style: colour key {k!r} is not in the palette")
    for a, b, d in near_duplicates(pal, used_checked):
        warnings.append(f"style: near-duplicate colours {a} {pal[a]} / {b} {pal[b]} (max channel diff {d}); "
                        f"likely accidental, merge them")
    for who, ks in sorted(cols_checked.items()):
        if len(ks) > max_colors:
            warnings.append(f"style: asset {who!r} uses {len(ks)} colours (> {max_colors}); use 4-6 ramp shades")
    sprites = {i for i, t in (kinds or {}).items() if t in SPRITE_KINDS}
    for who, x, y, c in orphan_pixels(canvas, sprites):
        warnings.append(f"style: asset {who!r} orphan single pixel {c!r} at cell ({x},{y})")
    return errors, warnings
