"""Fog spilling out of the centred stone gate and creeping out to both sides across the floor: low rounded
puffs, tall at the threshold and shrinking away from it (rng: puff placement). Lit on top (fg2), shaded
underneath (fg0)."""


def draw(cv, rng, params):
    cells = set()
    for k in range(22):
        cx = rng.randrange(73, 184)
        s = max(0.25, min(1.0, 1.0 - (abs(cx - 128) - 49) / 70.0))
        rx = rng.randrange(5, 10) * s + 2
        ry = rng.randrange(2, 4) * s + 1
        cy = 98 - ry * 0.4 + rng.randrange(0, 4) * (1 - s)
        for y in range(int(cy - ry) - 1, int(cy + ry) + 2):
            for x in range(int(cx - rx) - 1, int(cx + rx) + 2):
                if ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1.0 and y >= 90:
                    cells.add((x, y))
    for (x, y) in cells:
        if (x, y - 1) not in cells:
            c = "fg2"
        elif (x, y + 1) not in cells:
            c = "fg0"
        else:
            c = "fg1"
        if abs(x - 128) > 59 and (x, y - 1) not in cells and (x + y) % 2:
            c = "fg1"
        cv.px(x, y, c)
