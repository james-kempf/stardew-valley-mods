"""Two rails and posts every 26 cells, clear of the sign legs (original coop cover, x0.8)."""
W = 256


def bar(cv, y):
    cv.rect(0, y, W, 3, "wl")
    cv.rect(0, y, W, 1, "wh")
    cv.rect(0, y + 2, W, 1, "wm")
    cv.rect(0, y - 1, W, 1, "ink")
    cv.rect(0, y + 3, W, 1, "ink")


def draw(cv, rng, params):
    bar(cv, 120)
    bar(cv, 126)
    for x in range(4, W - 5, 26):
        cv.rect(x - 1, 115, 6, 19, "ink")
        cv.rect(x, 116, 4, 17, "wl")
        cv.rect(x, 116, 1, 17, "wh")
        cv.rect(x + 3, 116, 1, 17, "wm")
        cv.px(x, 116, "ink")
        cv.px(x + 3, 116, "ink")
        cv.px(x + 1, 121, "wm")
        cv.px(x + 1, 129, "wm")
        cv.rect(x - 1, 133, 6, 1, "g3")
