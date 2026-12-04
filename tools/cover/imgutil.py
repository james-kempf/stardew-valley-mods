"""Shared helpers for zoom.py / sheet.py / compare.py (Pillow only). Grid: 256x144 cells."""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

GRID_W, GRID_H = 256, 144
TICK = 8          # label every TICK cells


def font(size):
    try:
        return ImageFont.load_default(size=size)
    except TypeError:           # very old Pillow
        return ImageFont.load_default()


def load(path):
    return Image.open(path).convert("RGBA")


def src_cell_px(img):
    """Source pixels per grid cell (5 for a 1280x720 cover)."""
    return img.width / GRID_W


def crop_cells(img, x, y, w, h):
    c = src_cell_px(img)
    if w <= 0 or h <= 0 or x < 0 or y < 0 or x + w > GRID_W or y + h > GRID_H:
        sys.exit(f"region {x},{y},{w},{h} is outside the {GRID_W}x{GRID_H} grid")
    return img.crop((round(x * c), round(y * c), round((x + w) * c), round((y + h) * c)))


def upscale(img, w, h, cell):
    """Nearest-neighbour: each of w*h cells becomes cell x cell px."""
    return img.resize((w * cell, h * cell), Image.NEAREST)


def with_grid(img, x, y, w, h, cell, label_every=TICK):
    """Return img (already w*cell x h*cell) on a margin canvas with absolute-cell tick labels and grid lines."""
    f = font(max(11, min(16, cell + 4)))
    m = 30
    out = Image.new("RGBA", (img.width + m, img.height + m), (24, 24, 24, 255))
    out.paste(img, (m, m))
    d = ImageDraw.Draw(out, "RGBA")
    for i in range(w + 1):
        gx = x + i
        px = m + i * cell
        if cell >= 12:
            d.line([(px, m), (px, m + img.height)], fill=(255, 255, 255, 40))
        if gx % label_every == 0:
            d.line([(px, m - 6), (px, m + img.height)], fill=(255, 255, 0, 110))
            d.text((px + 2, 2), str(gx), fill=(255, 255, 0, 255), font=f)
    for j in range(h + 1):
        gy = y + j
        py = m + j * cell
        if cell >= 12:
            d.line([(m, py), (m + img.width, py)], fill=(255, 255, 255, 40))
        if gy % label_every == 0:
            d.line([(m - 6, py), (m + img.width, py)], fill=(0, 255, 255, 110))
            d.text((2, py + 2), str(gy), fill=(0, 255, 255, 255), font=f)
    return out


def default_out(prefix):
    base = os.environ.get("COVER_SCRATCH") or os.path.join(os.environ.get("TMPDIR", "/tmp"), "cover-scratch")
    os.makedirs(base, exist_ok=True)
    return os.path.join(base, prefix)


def flat(img, bg=(40, 40, 40)):
    """Composite RGBA over a solid colour (RGB result)."""
    b = Image.new("RGBA", img.size, bg + (255,))
    b.alpha_composite(img)
    return b.convert("RGB")
