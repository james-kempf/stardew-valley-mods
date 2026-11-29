"""Floor shadows under the rolling farmer and the airborne slime."""


def shadow(cv, cx, cy, rx, ry):
    for y in range(cy - ry, cy + ry + 1):
        for x in range(cx - rx, cx + rx + 1):
            if ((x - cx) / rx) ** 2 + ((y - cy) / max(ry, 1)) ** 2 <= 1:
                cv.px(x, y, "fl0")


def draw(cv, rng, params):
    shadow(cv, 220, 136, 22, 3)    # under the ball (farmer asset at 192,82, 57x51)
    shadow(cv, 50, 130, 17, 2)     # slime is airborne: faint shadow
