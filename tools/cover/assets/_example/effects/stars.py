"""Procedural effect: a few star pixels. rng is seeded per asset; call order is fixed."""


def draw(canvas, rng, params):
    for _ in range(12):
        x, y = rng.randrange(0, 256), rng.randrange(0, 48)
        canvas.px(x, y, "white")
