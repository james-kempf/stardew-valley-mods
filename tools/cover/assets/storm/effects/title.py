"""Stacked right-aligned title (title_glow preset, scale 2 so both lines fit the 256-cell canvas) and
optional tagline. Right alignment needs the measured width, so this is an effect, not a text asset."""
from cover import text
from cover.canvas import CanvasError

SCALE = 2
LINE = 27   # cap-top to cap-top (cap height 12 rows * scale + gap)


def draw(cv, rng, params):
    title = [t for t in params.get("title", []) if t]
    if len(title) > 2:
        raise CanvasError("storm fits at most two title lines")
    tagline = params.get("tagline") or ""
    rights = (cv.W - 16, cv.W - 6) if len(title) == 2 else (cv.W - 6,)
    top = (6 if tagline else 10) if len(title) == 2 else 16
    for s, right in zip(title, rights):
        w = text.measure(s, "title_glow", scale=SCALE)
        if right - w < 5:
            raise CanvasError(f"title line {s!r} is too wide for the cover")
        text.render(cv, s, right - w, top, "title_glow", scale=SCALE)
        top += LINE
    if tagline:
        w = text.measure(tagline, "tagline")
        if cv.W - 8 - w < 96:
            raise CanvasError("tagline is too wide")
        text.render(cv, tagline, cv.W - 8 - w, top + 2, "tagline", fill="white")
