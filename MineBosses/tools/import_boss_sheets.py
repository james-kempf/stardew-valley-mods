#!/usr/bin/env python3
"""Import the AI-generated boss sheets into MineBosses/assets/bosses/<band>.png (local only, no API calls).

Each source is one image of 7-9 animation rows by up to 6 cells on a white (JPEG) or transparent background. This
script, for every boss:

  1. masks the background (transparent pixels, or near-white pixels connected to the border or in large patches),
  2. finds the row and column cuts at the emptiest lines near the nominal grid (cells are not evenly spaced),
  3. measures each cell's anchor: x by matching the idle frame's feet and shadow, y on the row's shared ground
     line (see anchors), so changing frames never hops,
  4. reduces the boss to one palette (Pillow median cut, fitted on interior pixels so the JPEG fringe gets no colours)
     and samples every 48x48 frame by majority vote per output pixel: binary alpha, no blended edge pixels,
     then strips the pale background fringe left on the silhouette edge (defringe),
  5. drops orphan pixels and writes a 288 x 480 sheet: source row r -> sheet row r (unused rows empty), plus the
     death row 9 (one of the boss's own rows, reversed, or a Bayer dissolve of the idle frame).

Row meanings and the move each row plays are in BossRules.Clips (C#); keep the two in step.

Usage:
  python3 -I MineBosses/tools/import_boss_sheets.py [--src DIR] [--out DIR] [--preview DIR] [--only BAND]
Defaults: --src ~/Downloads, --out MineBosses/assets/bosses. --preview writes <band>_preview.png contact sheets
(4x, checkerboard, row numbers). Requires numpy and Pillow.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

FRAME, COLUMNS, SHEET_ROWS, DEATH_ROW = 48, 6, 10, 9
GROUND_Y = 45  # output row of the feet/shadow bottom line
ANCHOR_X = 24  # output column whose left edge is the anchor centre
HERE = Path(__file__).resolve().parent
ASSETS = HERE.parent / "assets" / "bosses"

# rows: rows in the source image. mirror: the source faces left (attacks go left); the game expects right.
# colours: palette size. holes: enclosed near-white patches wider than 2*holes px are background (default 2;
# 0 = every near-white pixel is, for a boss with no white in it; bigger keeps white armour).
# peel: layers of light JPEG halo stripped off the silhouette edge (default 0).
# defringe: passes of pale edge-pixel removal after sampling (default 2; 0 = off); fringe: defringe() thresholds
# (min_luma, max_sat, lift) for a boss whose halo is tinted rather than white.
# ref: the cell whose feet set the anchor (default the first idle frame). ground: output row of the feet line.
# death: how row 9 is made: ("row", r, cols) copies source row r (cols None = all; a repeated col holds that frame
# while the tail dissolves it), ("reverse", r) plays it
# backwards, ("dissolve",) dissolves the first idle frame.
BOSSES = {
    "brown": dict(src="Gemini_Generated_Image_brown.jpeg", rows=8, mirror=True, colours=28, holes=0, peel=4, death=("row", 4, None)),
    "shadow": dict(src="Gemini_Generated_Image_shadow.jpeg", rows=9, mirror=False, colours=28, holes=1, death=("row", 6, (0, 1, 2, 2, 2, 2))),
    "frost": dict(src="Gemini_Generated_Image_frost.jpeg", rows=9, mirror=False, colours=24, holes=3, death=("reverse", 8)),
    "castle": dict(src="Gemini_Generated_Image_castle.jpeg", rows=9, mirror=False, colours=28, holes=4, death=("dissolve",),
                   defringe=1, fringe=dict(lift=45)),  # the pale steel blade reads as fringe at the default lift
    "lava": dict(src="Gemini_Generated_Image_lava.png", rows=7, mirror=False, colours=28, death=("row", 4, None),
                 fringe=dict(min_luma=100, max_sat=0.55, lift=30)),
    "crimson": dict(src="Gemini_Generated_Image_crimson.png", rows=9, mirror=False, colours=32, ref=(1, 0), ground=43, death=("row", 7, None)),
}
IDLE_FRAMES = 4
DEATH_TAIL = (0, 0, 0, 4, 8, 12)  # Bayer levels (of 16) removed from each death frame
BAYER4 = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]])


# ---------- masks ----------

def shift(a: np.ndarray, dy: int, dx: int) -> np.ndarray:
    """a shifted by (dy, dx), padded with False."""
    out = np.zeros_like(a)
    h, w = a.shape
    out[max(dy, 0):h + min(dy, 0), max(dx, 0):w + min(dx, 0)] = a[max(-dy, 0):h + min(-dy, 0), max(-dx, 0):w + min(-dx, 0)]
    return out


def dilate(a: np.ndarray, r: int) -> np.ndarray:
    for _ in range(r):
        a = a | shift(a, 1, 0) | shift(a, -1, 0) | shift(a, 0, 1) | shift(a, 0, -1)
    return a


def erode(a: np.ndarray, r: int) -> np.ndarray:
    return ~dilate(~a, r)


def border_flood(cand: np.ndarray) -> np.ndarray:
    """Pixels of cand connected (4-way) to the image border."""
    h, w = cand.shape
    img = Image.new("L", (w + 2, h + 2), 255)
    img.paste(Image.fromarray(np.where(cand, 255, 0).astype(np.uint8)), (1, 1))
    ImageDraw.floodfill(img, (0, 0), 128, thresh=0)
    return np.array(img)[1:-1, 1:-1] == 128


def foreground(rgba: np.ndarray, holes: int, peel: int = 0) -> np.ndarray:
    alpha = rgba[..., 3]
    if (alpha < 255).mean() > 0.2:  # already cut out
        return alpha >= 128
    rgb = rgba[..., :3].astype(int)
    lo, hi = rgb.min(-1), rgb.max(-1)
    cand = (lo >= 206) & (hi - lo <= 34)  # white paper with JPEG noise
    # enclosed white gaps (between legs) wider than 2*holes px; smaller highlights don't survive the erosion
    big = dilate(erode(cand, holes), holes + 1) & cand if holes else cand  # 0: the boss has no white at all
    fg = ~(border_flood(cand) | big)
    fg &= dilate(erode(fg, 1), 1)  # opening: drop 1-px JPEG specks and hairline fringe
    # JPEG ringing leaves a light, greyish-tan band just outside the dark outline and shadow that the white key
    # misses: peel light (V >= 150), low-saturation (S <= 0.38) pixels off the silhouette edge, one layer per
    # step, but only within `peel` px of a dark pixel. Free-standing pale art (claw-swipe arc, dust) keeps its
    # far edges; saturated light art (gold ring, yellow eyes) and anything inside the outline stay.
    sat = (hi - lo) / np.maximum(hi, 1)
    halo = (hi >= 150) & (sat <= 0.38) & dilate(fg & (hi < 150), peel)
    for _ in range(peel):
        fg &= ~(fg & ~erode(fg, 1) & halo)
    return fg


# ---------- grid ----------

def cuts(profile: np.ndarray, n: int, lo: int, hi: int) -> list[int]:
    """n+1 cut positions: the content ends and the emptiest line near each nominal boundary."""
    pitch = (hi - lo) / n
    smooth = np.convolve(profile, np.ones(5) / 5, mode="same")
    out = [lo]
    for i in range(1, n):
        guess = lo + i * pitch
        a, b = int(guess - 0.3 * pitch), int(guess + 0.3 * pitch)
        win = smooth[a:b]
        best = win.min()
        ok = np.nonzero(win <= best + 0.5)[0] + a
        # the run of near-empty lines closest to the guess; cut at its middle
        near = ok[np.argmin(np.abs(ok - guess))]
        run = [near]
        while run[-1] + 1 in ok:
            run.append(run[-1] + 1)
        while run[0] - 1 in ok:
            run.insert(0, run[0] - 1)
        out.append((run[0] + run[-1]) // 2)
    out.append(hi)
    return out


def extent(profile: np.ndarray, min_count: int = 3) -> tuple[int, int]:
    idx = np.nonzero(profile >= min_count)[0]
    return int(idx[0]), int(idx[-1]) + 1


# ---------- anchors ----------

def measure(fg: np.ndarray, box: tuple[int, int, int, int]) -> tuple[float, float] | None:
    """(centre x of the bottom band, bottom line y) of the cell's content, or None if the cell is empty."""
    x0, y0, x1, y1 = box
    m = fg[y0:y1, x0:x1]
    rows = m.sum(1)
    if rows.sum() < 200:
        return None
    wide = np.nonzero(rows >= 4)[0]
    if len(wide) == 0:
        return None
    bottom = int(wide[-1])
    band = m[max(0, bottom - 14):bottom + 1]
    xs = np.nonzero(band)[1]
    return x0 + float(xs.min() + xs.max()) / 2, y0 + bottom


def correlate(frame: np.ndarray, tmpl: np.ndarray) -> np.ndarray:
    """Overlap count of tmpl placed at every top-left offset of frame (FFT; out-of-frame positions wrap and are
    excluded by the caller)."""
    h, w = frame.shape[0] + tmpl.shape[0], frame.shape[1] + tmpl.shape[1]
    f = np.fft.rfft2(frame.astype(float), (h, w))
    t = np.fft.rfft2(tmpl.astype(float), (h, w))
    return np.fft.irfft2(f * np.conj(t), (h, w))[:frame.shape[0], :frame.shape[1]]


def anchors(fg, boxes, nrows, ref):
    """Source anchor (x centre, ground y) per cell. The idle frame's feet/shadow anchor is measured; every other
    frame is matched to it by the overlap of the idle frame's lower half (body base and shadow), so effects around
    the feet don't move it. Weak matches (vanished or wholly changed bodies) take their row's median offset."""
    x0, y0, x1, y1 = boxes[ref]
    ax, ay = measure(fg, boxes[ref])
    cell = fg[y0:y1, x0:x1]
    ys = np.nonzero(cell.any(1))[0]
    top = int(ys[0] + (ay - y0 - ys[0]) * 0.45)
    xs = np.nonzero(cell[top:].any(0))[0]
    tmpl = cell[top:int(ay - y0) + 1, xs[0]:xs[-1] + 1]
    # anchor relative to the template's top-left
    off = (ax - x0 - xs[0], ay - y0 - top)
    found = {}
    for (r, c), (bx0, by0, bx1, by1) in boxes.items():
        f = fg[by0:by1, bx0:bx1]
        if measure(fg, (bx0, by0, bx1, by1)) is None:
            continue
        corr = correlate(f, tmpl)
        # keep the template inside the cell, near the bottom two thirds
        corr[:, max(0, f.shape[1] - tmpl.shape[1] + 8):] = -1
        corr[max(0, f.shape[0] - tmpl.shape[0] + 8):, :] = -1
        # the ground stays near the cell's measured bottom line; effects below the feet (rings, debris) only push
        # that line down, so allow the match up to 14 px above it and 4 below
        my = measure(fg, (bx0, by0, bx1, by1))[1] - by0
        rows = np.arange(corr.shape[0]) + off[1]
        corr[(rows < my - 14) | (rows > my + 4), :] = -1
        ty, tx = np.unravel_index(np.argmax(corr), corr.shape)
        score = corr[ty, tx] / tmpl.sum()
        found[r, c] = (bx0 + tx + off[0], by0 + ty + off[1], score)
    out = {}
    for r in range(nrows):
        cells = [(c, v) for (rr, c), v in found.items() if rr == r]
        good = [(v[0] - boxes[r, c][0], v[1] - boxes[r, c][1]) for c, v in cells if v[2] >= 0.55]
        med = np.median(good, axis=0) if good else None
        # Ground line. The generator stands every cell of a row on one baseline (G), but neither per-cell estimate
        # finds it alone: the template match runs up to its search limit on crouching or lunging poses (the frame
        # then sinks below the ground and loses its shadow), and the measured bottom line drops under effects below
        # the feet (rings, debris, summoned crabs). Where the two agree they are right: G is the first cell's ground
        # when it agrees (rows start from the neutral pose), else the median of the agreeing cells. Each cell keeps
        # its template ground within 2 px of G, else its measured bottom within 3 px of G, else takes G itself.
        rel = {c: (y - boxes[r, c][1], measure(fg, boxes[r, c])[1] - boxes[r, c][1]) for c, (_, y, _) in cells}
        agree = {c: t for c, (t, b) in rel.items() if abs(t - b) <= 3}
        g = agree[0] if 0 in agree else float(np.median(list(agree.values()))) if agree else \
            float(np.median([b for _, b in rel.values()])) if rel else None
        for c, (x, y, score) in cells:
            if score < 0.55 and med is not None:
                x, y = boxes[r, c][0] + med[0], boxes[r, c][1] + med[1]
            t, b = rel[c]
            if g is not None:
                y = boxes[r, c][1] + (t if abs(t - g) <= 2 else b if abs(b - g) <= 3 else g)
            out[r, c] = (float(x), float(y))
    out[ref] = (float(ax), float(ay))
    return out


# ---------- palette and sampling ----------

def fit_palette(rgb: np.ndarray, fg: np.ndarray, colours: int) -> np.ndarray:
    interior = erode(fg, 2)
    px = rgb[interior]
    rng = np.random.default_rng(0)
    if len(px) > 120_000:
        px = px[rng.choice(len(px), 120_000, replace=False)]
    strip = Image.fromarray(px.reshape(1, -1, 3).astype(np.uint8))
    q = strip.quantize(colors=colours, method=Image.Quantize.MEDIANCUT, kmeans=3)
    pal = np.array(q.getpalette()[:colours * 3]).reshape(-1, 3)
    return pal


def index_image(rgb: np.ndarray, fg: np.ndarray, pal: np.ndarray) -> np.ndarray:
    """Palette index per pixel, -1 for background."""
    out = np.full(fg.shape, -1, dtype=np.int16)
    flat = rgb.reshape(-1, 3).astype(np.int32)
    idx = np.full(len(flat), -1, dtype=np.int16)
    sel = np.nonzero(fg.reshape(-1))[0]
    p = pal.astype(np.int32)
    for i in range(0, len(sel), 200_000):
        chunk = flat[sel[i:i + 200_000]]
        d = ((chunk[:, None, :] - p[None, :, :]) ** 2).sum(-1)
        idx[sel[i:i + 200_000]] = d.argmin(1)
    out[:] = idx.reshape(fg.shape)
    return out


def sample(idx: np.ndarray, box, anchor, k: float, colours: int, ground: int) -> np.ndarray:
    """48x48 palette indices (-1 transparent): majority of 3x3 samples per output pixel (centre counted twice)."""
    x0, y0, x1, y1 = box
    ax, ay = anchor
    o = np.arange(FRAME)
    sub = np.array([1 / 6, 0.5, 5 / 6])
    sx = ax + ((o - ANCHOR_X)[:, None] + sub[None, :]) * k  # (48, 3)
    sy = ay + 1 + ((o - ground - 1)[:, None] + sub[None, :]) * k
    sxi, syi = np.floor(sx).astype(int), np.floor(sy).astype(int)
    gy = syi[:, None, :, None]
    gx = sxi[None, :, None, :]
    inside = (gx >= x0) & (gx < x1) & (gy >= y0) & (gy < y1)
    vals = idx[np.clip(gy, 0, idx.shape[0] - 1), np.clip(gx, 0, idx.shape[1] - 1)]
    vals = np.where(inside, vals, -1).reshape(FRAME, FRAME, 9)
    vals = np.concatenate([vals, vals[..., 4:5]], -1)  # centre sample twice: breaks ties toward the middle
    opaque = (vals >= 0).sum(-1) >= 5
    counts = np.zeros((FRAME, FRAME, colours), dtype=np.int16)
    for s in range(vals.shape[-1]):
        v = vals[..., s]
        yy, xx = np.nonzero(v >= 0)
        np.add.at(counts, (yy, xx, v[yy, xx]), 1)
    return np.where(opaque, counts.argmax(-1), -1)


def clean(frame: np.ndarray) -> np.ndarray:
    """Drop opaque pixels with no opaque 8-neighbour; fill single transparent holes with the neighbours' majority."""
    a = frame >= 0
    n = sum(shift(a, dy, dx).astype(int) for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dy or dx)
    out = np.where(a & (n == 0), -1, frame)
    a = out >= 0
    n4 = sum(shift(a, dy, dx).astype(int) for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)))
    for y, x in zip(*np.nonzero(~a & (n4 == 4))):
        neigh = [out[y + dy, x + dx] for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1))]
        out[y, x] = max(set(neigh), key=neigh.count)
    return out


def defringe(frame: np.ndarray, pal: np.ndarray, passes: int, min_luma: float = 140, max_sat: float = 0.40, lift: float = 28) -> np.ndarray:
    """Strip the pale background fringe off the silhouette: up to `passes` times, drop edge pixels (opaque, with a
    transparent 4-neighbour) that are light (luma >= min_luma), greyish (saturation <= max_sat) and at least `lift`
    luma lighter than the mean of their opaque 8-neighbours. Pixel-art silhouettes end in a dark outline, so a light edge pixel
    brighter than what is inside it is left-over white paper; light art inside the outline (armour, ice, eyes) and
    saturated light art (flames, gold) stay."""
    p = pal.astype(float)
    luma_pal = p @ np.array([0.299, 0.587, 0.114])
    hi, lo = p.max(1), p.min(1)
    sat_pal = (hi - lo) / np.maximum(hi, 1)
    out = frame.copy()
    for _ in range(passes):
        a = out >= 0
        luma = np.where(a, luma_pal[np.maximum(out, 0)], 0.0)
        sat = np.where(a, sat_pal[np.maximum(out, 0)], 1.0)
        n4 = sum(shift(a, dy, dx).astype(int) for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)))
        edge = a & (n4 < 4)
        nsum = np.zeros_like(luma)
        ncount = np.zeros_like(luma)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if dy or dx:
                    sa = shift(a, dy, dx)
                    nsum += np.where(sa, shift_f(luma, dy, dx), 0)
                    ncount += sa
        mean = nsum / np.maximum(ncount, 1)
        fringe = edge & (luma >= min_luma) & (sat <= max_sat) & (ncount > 0) & (luma >= mean + lift)
        if not fringe.any():
            break
        out = np.where(fringe, -1, out)
    return out


def shift_f(a: np.ndarray, dy: int, dx: int) -> np.ndarray:
    """Float array shifted by (dy, dx), padded with 0."""
    out = np.zeros_like(a)
    h, w = a.shape
    out[max(dy, 0):h + min(dy, 0), max(dx, 0):w + min(dx, 0)] = a[max(-dy, 0):h + min(-dy, 0), max(-dx, 0):w + min(-dx, 0)]
    return out


def to_rgba(frame: np.ndarray, pal: np.ndarray) -> np.ndarray:
    rgba = np.zeros((FRAME, FRAME, 4), dtype=np.uint8)
    on = frame >= 0
    rgba[on, :3] = pal[frame[on]]
    rgba[on, 3] = 255
    return rgba


# ---------- build ----------

def build(band: str, spec: dict, src_dir: Path) -> np.ndarray:
    src = src_dir / spec["src"]
    rgba = np.array(Image.open(src).convert("RGBA"))
    fg = foreground(rgba, spec.get("holes", 2), spec.get("peel", 0))
    nrows = spec["rows"]
    top, bottom = extent(fg.sum(1))
    ycut = cuts(fg.sum(1), nrows, top, bottom)
    width = rgba.shape[1]
    pitch = width / COLUMNS  # the generator spreads 6 columns over the full width
    boxes = {}
    for r in range(nrows):
        prof = np.convolve(fg[ycut[r]:ycut[r + 1]].sum(0), np.ones(3) / 3, mode="same")
        xcut = [0]
        for c in range(1, COLUMNS):
            guess = c * pitch
            a, b = int(guess - 0.25 * pitch), int(guess + 0.25 * pitch)
            win = prof[a:b]
            ok = np.nonzero(win <= win.min() + 0.5)[0] + a
            xcut.append(int(ok[np.argmin(np.abs(ok - guess))]))
        xcut.append(width)
        for c in range(IDLE_FRAMES if r == 0 else COLUMNS):
            boxes[r, c] = (xcut[c], ycut[r], xcut[c + 1], ycut[r + 1])
    k = pitch / FRAME
    pal = fit_palette(rgba[..., :3], fg, spec["colours"])
    idx = index_image(rgba[..., :3], fg, pal)
    anc = anchors(fg, boxes, nrows, spec.get("ref", (0, 0)))
    ground = spec.get("ground", GROUND_Y)

    frames = np.full((SHEET_ROWS, COLUMNS, FRAME, FRAME), -1, dtype=np.int16)
    for (r, c), a in anc.items():
        box = boxes[r, c]
        f = clean(defringe(clean(sample(idx, box, a, k, len(pal), ground)), pal, spec.get("defringe", 2), **spec.get("fringe", {})))
        frames[r, c] = f[:, ::-1] if spec["mirror"] else f

    death = spec["death"]
    yy, xx = np.mgrid[0:FRAME, 0:FRAME]
    bayer = BAYER4[yy % 4, xx % 4]
    if death[0] == "dissolve":
        base = frames[spec.get("ref", (0, 0))]
        for i in range(COLUMNS):
            frames[DEATH_ROW, i] = np.where(bayer >= i * 16 // COLUMNS, base, -1)
    else:
        cols = (death[2] or range(COLUMNS)) if death[0] == "row" else range(COLUMNS - 1, -1, -1)
        for i, c in enumerate(cols):
            frames[DEATH_ROW, i] = frames[death[1], c]
        for i, level in enumerate(DEATH_TAIL):  # whatever is left dissolves (Bayer, never alpha)
            frames[DEATH_ROW, i] = np.where(bayer >= level, frames[DEATH_ROW, i], -1)

    sheet = np.zeros((SHEET_ROWS * FRAME, COLUMNS * FRAME, 4), dtype=np.uint8)
    for r in range(SHEET_ROWS):
        for c in range(COLUMNS):
            sheet[r * FRAME:(r + 1) * FRAME, c * FRAME:(c + 1) * FRAME] = to_rgba(frames[r, c], pal)
    report(band, frames, nrows)
    return sheet


def report(band: str, frames: np.ndarray, nrows: int) -> None:
    """Warn about frames whose content touches the frame edge (likely cropped)."""
    for r in range(SHEET_ROWS):
        for c in range(COLUMNS):
            a = frames[r, c] >= 0
            if not a.any():
                continue
            edges = [name for name, e in (("top", a[0]), ("bottom", a[-1]), ("left", a[:, 0]), ("right", a[:, -1])) if e.sum() >= 3]
            if edges:
                print(f"  {band} r{r} c{c}: touches {', '.join(edges)}")


def preview(sheet: np.ndarray, path: Path, scale: int = 4) -> None:
    h, w = sheet.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    checker = np.where(((yy // 4 + xx // 4) % 2)[..., None] == 0, 200, 230).astype(np.uint8).repeat(3, -1)
    a = sheet[..., 3:4] / 255.0
    rgb = (sheet[..., :3] * a + checker * (1 - a)).astype(np.uint8)
    img = Image.fromarray(rgb).resize((w * scale, h * scale), Image.NEAREST)
    pad = 28
    out = Image.new("RGB", (img.width + pad, img.height), (40, 40, 40))
    out.paste(img, (pad, 0))
    d = ImageDraw.Draw(out)
    for r in range(h // FRAME):
        d.text((4, r * FRAME * scale + 4), str(r), fill=(255, 255, 0))
        d.line([(pad, r * FRAME * scale), (out.width, r * FRAME * scale)], fill=(90, 90, 90))
    for c in range(1, w // FRAME):
        d.line([(pad + c * FRAME * scale, 0), (pad + c * FRAME * scale, out.height)], fill=(90, 90, 90))
    out.save(path)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--src", type=Path, default=Path.home() / "Downloads", help="folder with the source images")
    ap.add_argument("--out", type=Path, default=ASSETS, help="folder for <band>.png (default assets/bosses)")
    ap.add_argument("--preview", type=Path, help="also write <band>_preview.png contact sheets here")
    ap.add_argument("--only", action="append", choices=list(BOSSES), help="one boss (repeatable)")
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    for band in args.only or list(BOSSES):
        spec = BOSSES[band]
        if not (args.src / spec["src"]).is_file():
            print(f"missing source {args.src / spec['src']}", file=sys.stderr)
            return 1
        sheet = build(band, spec, args.src)
        Image.fromarray(sheet).save(args.out / f"{band}.png", optimize=True)
        colours = len({tuple(p) for p in sheet[sheet[..., 3] > 0][:, :3]})
        print(f"{band}: {sheet.shape[1]}x{sheet.shape[0]}, {colours} colours -> {args.out / f'{band}.png'}")
        if args.preview:
            args.preview.mkdir(parents=True, exist_ok=True)
            preview(sheet, args.preview / f"{band}_preview.png")
    return 0


if __name__ == "__main__":
    sys.exit(main())
