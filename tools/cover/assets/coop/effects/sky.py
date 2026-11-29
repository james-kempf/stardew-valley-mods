"""Three sky bands with stepped dither transitions, pale horizon fade (original coop cover, x0.8)."""
W, H = 256, 144


def draw(cv, rng, params):
    for y0, y1, c in ((0, 27, "s1"), (27, 56, "s2"), (56, H, "s3")):
        cv.rect(0, y0, W, y1 - y0, c)
    for y0, a, b in ((27, "s1", "s2"), (56, "s2", "s3")):
        cv.dither(0, y0 - 2, W, 2, a, b)
        for i in range(W):
            if i % 4 == 0:
                cv.px(i, y0 - 3, b)
            if i % 4 == 2:
                cv.px(i, y0, a)
    cv.dither(0, 90, W, 3, "s3", "white")
    for i in range(0, W, 4):
        cv.px(i, 89, "white")
