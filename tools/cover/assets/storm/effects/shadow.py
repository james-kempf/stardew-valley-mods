"""Shadow on the wet grass under the farmer's boots (feet end at y=125)."""


def draw(cv, rng, params):
    for y in range(121, 128):
        for x in range(50, 96):
            if ((x - 72) / 22) ** 2 + ((y - 124) / 2.6) ** 2 <= 1:
                cv.px(x, y, "gr0")
