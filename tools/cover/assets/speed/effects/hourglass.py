"""Giant wooden hourglass on the meadow, last sand trickling through the neck."""
import math

HX0, HX1 = 11, 63
HCX = (HX0 + HX1) // 2
TOPCAP, BOTCAP = 27, 112
NECK = (TOPCAP + 8 + BOTCAP) // 2
TOP, BOT = TOPCAP + 8, BOTCAP - 1


def bulb_half(y):
    t = (y - TOP) / (NECK - TOP) if y <= NECK else (BOT - y) / (BOT - NECK)
    return int(2.4 + 15.6 * math.sin(math.pi * min(1.0, t * 0.9 + 0.1) / 1.6) ** 1.2 * (1 - t ** 6))


def ortho_outline(pts):
    return {q for (x, y) in pts for q in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)) if q not in pts}


def draw(cv, rng, params):
    px, rect = cv.px, cv.rect
    sy = BOTCAP + 8
    for y in range(sy - 2, sy + 3):        # shadow on the meadow
        for x in range(HX0 - 5, HX1 + 6):
            if ((x - HCX - 1) / 32) ** 2 + ((y - sy) / 2.1) ** 2 <= 1:
                px(x, y, "gr0")
    glass = set()
    for y in range(TOP, BOTCAP):
        hw = bulb_half(y)
        glass |= {(x, y) for x in range(HCX - hw, HCX + hw + 1)}
    sand = set()
    for (x, y) in glass:
        if NECK - 10 <= y < NECK and abs(x - HCX) <= (NECK - y) * 1.3 - 1:
            sand.add((x, y))
        if y > NECK and y >= BOT - max(0, 17 - abs(x - HCX)) * 0.9:
            sand.add((x, y))
    stream = {(HCX, y) for y in range(NECK - 1, BOTCAP - 14)}
    for (x, y) in glass:
        p = abs(x - HCX) / max(1, bulb_half(y))
        px(x, y, "gs1" if p > 0.55 and x < HCX else ("gs0" if (x + y) % 2 == 0 or p > 0.7 else "gs1"))
    for (x, y) in sand:
        top_row = (x, y - 1) not in sand
        px(x, y, "sd2" if top_row else ("sd1" if (x, y + 1) in sand or y > NECK else "sd0"))
    for (x, y) in stream:
        px(x, y, "sd1" if y % 3 else "sd2")
    for y in range(TOPCAP + 12, NECK - 11):  # glint on the left of each bulb
        rect(HCX - bulb_half(y) + 3, y, 2, 1, "white")
    for y in range(NECK + 8, BOTCAP - 21):
        rect(HCX - bulb_half(y) + 3, y, 2, 1, "white")
    for (x, y) in ortho_outline(glass):
        if TOP <= y < BOTCAP:
            px(x, y, "ink")
    for (x0, light) in ((HX0 + 3, True), (HX1 - 9, False)):   # turned posts, lit from the left
        for y in range(TOP, BOTCAP):
            bump = 2 if (y - TOPCAP) % 14 in (0, 1, 2) else 0
            rect(x0 - bump - 1, y, 7 + 2 * bump, 1, "ink")
            rect(x0 - bump, y, 5 + 2 * bump, 1, "wm")
            rect(x0 - bump, y, 2, 1, "wl" if light else "wm")
            rect(x0 + 3 + bump, y, 2, 1, "wd")
    for top in (TOPCAP, BOTCAP):           # caps: planks with a lit top edge
        rect(HX0 - 1, top - 1, HX1 - HX0 + 2, 11, "ink")
        rect(HX0, top, HX1 - HX0, 9, "wm")
        rect(HX0, top, HX1 - HX0, 2, "wl")
        rect(HX0, top + 7, HX1 - HX0, 2, "wd")
        for x in range(HX0 + 5, HX1 - 3, 11):
            rect(x, top + 2, 1, 5, "wd")
