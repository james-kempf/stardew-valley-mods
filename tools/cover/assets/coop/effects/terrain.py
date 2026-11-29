"""Far hill, banded meadow, grass tufts and flowers (logical cells, 256x144)."""
import math

W, H = 256, 144


def ground_y(x):
    return int(round(111 - 3.2 * math.sin(x / 30.0 + 0.6) - 1.6 * math.sin(x / 10.4)))


def draw(canvas, rng, params):
    for x in range(W):                      # far hill silhouette
        hy = int(round(102 - 5 * math.sin(x / 44.0 + 2.0)))
        canvas.px(x, hy, "g1" if (x + hy) % 2 else "s3")
        canvas.px(x, hy + 1, "g1" if (x + hy) % 2 else "g2")   # dithered ridge shading
        canvas.rect(x, hy + 2, 1, H - hy - 2, "g1")
    for x in range(W):                      # meadow bands by depth below the ridge
        gy = ground_y(x)
        canvas.px(x, gy - 1, "g3")
        for y in range(gy, H):
            d = y - gy
            if d < 3:
                c = "g1"
            elif d < 5:
                c = "g1" if (x + y) % 2 else "g2"
            elif d < 15:
                c = "g2"
            elif d < 17:
                c = "g2" if (x + y) % 2 else "g3"
            else:
                c = "g3"
            canvas.px(x, y, c)
    for _ in range(70):                     # tufts: 3 cells, as in the original
        x = rng.randrange(2, W - 2)
        y = rng.randrange(ground_y(x) + 3, H - 1)
        c = "g3" if y < 128 else "g2"
        for (dx, dy) in ((0, 0), (-1, 1), (1, 1)):
            canvas.px(x + dx, y + dy, c)
    for _ in range(18):                     # flowers: single cells
        x = rng.randrange(3, W - 3)
        y = rng.randrange(ground_y(x) + 5, H - 3)
        canvas.px(x, y, rng.choice(["cream", "gold", "red"]))
