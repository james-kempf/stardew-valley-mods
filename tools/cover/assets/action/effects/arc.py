"""Curved motion swoosh (i-frame trail) from the slime to the farmer; thickens and brightens toward the farmer."""

P0, P1, P2 = (77, 80), (134, 54), (192, 86)


def bez(p0, p1, p2, t):
    a, b, c = (1 - t) ** 2, 2 * (1 - t) * t, t * t
    return (a * p0[0] + b * p1[0] + c * p2[0], a * p0[1] + b * p1[1] + c * p2[1])


def draw(cv, rng, params):
    for s in range(800):
        t = s / 799
        x, y = bez(P0, P1, P2, t)
        for dy in range(2 + int(4 * t)):
            cv.px(int(x), int(y) + dy, "white" if t > 0.7 else ("gh2" if t > 0.35 else "gh1"))
