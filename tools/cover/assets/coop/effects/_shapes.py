"""Helpers shared by the coop effects (not a manifest asset). Logical cells, 256x144."""


def disc(cx, cy, r):
    return [(i, j) for j in range(cy - r, cy + r + 1) for i in range(cx - r, cx + r + 1)
            if (i - cx) ** 2 + (j - cy) ** 2 <= r * r + r * 0.6]


def panel(cv, x, y, w, h, fill, edge, cut=2):
    """Filled box with a 1-cell outline and stepped (pixel-rounded) corners."""
    for j in range(h):
        for i in range(w):
            dx, dy = min(i, w - 1 - i), min(j, h - 1 - j)
            if dx + dy < cut:
                continue
            cv.px(x + i, y + j, edge if dx == 0 or dy == 0 or dx + dy == cut else fill)
