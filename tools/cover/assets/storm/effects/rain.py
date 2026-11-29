"""Rain streaks and ground splashes, whole-cell. Draw order: streaks then splashes."""
import math


def ground_y(x):
    return int(108 + 3 * math.sin(x / 49 + 2.2))


def draw(cv, rng, params):
    W, H = cv.W, cv.H
    for _ in range(300):
        x = rng.randrange(0, W + 10)
        y = rng.randrange(-4, H - 3)
        for s in range(3 if y > 112 else 5):
            cv.px(x - s // 2, y + s, "rain")
    for _ in range(26):
        x = rng.randrange(3, W - 3)
        y = rng.randrange(ground_y(x) + 4, H - 2)
        cv.px(x - 2, y, "rain")
        cv.px(x - 1, y, "rain")
        cv.px(x + 1, y, "rain")
        cv.px(x + 2, y, "rain")
        cv.px(x, y - 1, "rain")
