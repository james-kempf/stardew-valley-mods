"""Speed streaks off the left edge of each right-aligned title line (title_stack, scale 2)."""
from cover import text

LENGTHS = (14, 8, 21, 11, 6)


def draw(cv, rng, params):
    lines = [t for t in params.get("title", []) if t]
    for s, right, top in zip(lines, (250, 250), (4, 30)):
        left = right - text.measure(s, "title_stack", scale=2)
        for n, y in enumerate(range(top + 4, top + 22, 5)):
            length = LENGTHS[n % 5]
            for i in range(4, length + 2):
                if i < length // 2 or (left - i) % 6 < 3:
                    cv.rect(left - i, y, 1, 2, "white")
