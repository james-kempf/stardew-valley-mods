"""Green ribbon with notched swallowtails behind its ends (original coop cover, x0.8)."""
import importlib.util
import os

_s = importlib.util.spec_from_file_location("coop_shapes", os.path.join(os.path.dirname(__file__), "_shapes.py"))
shapes = importlib.util.module_from_spec(_s)
_s.loader.exec_module(shapes)

RX, RY, RW, RH = 5, 91, 156, 18


def ortho_outline(pts):
    return {q for (x, y) in pts for q in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)) if q not in pts}


def draw(cv, rng, params):
    th = RH - 4
    for side in (0, 1):
        tail = {((RX - 3 + i) if side == 0 else (RX + RW - 3 + i), RY + 3 + j) for j in range(th) for i in range(6)}
        mid = RY + 3 + th // 2
        for j in range(-2, 3):
            for i in range(3 - abs(j)):
                tail.discard(((RX - 3 + i) if side == 0 else (RX + RW + 2 - i), mid + j))
        for (x, y) in ortho_outline(tail):
            cv.px(x, y, "ink")
        for (x, y) in tail:
            cv.px(x, y, "ribd")
    shapes.panel(cv, RX, RY, RW, RH, "rib", "ink", cut=2)
    cv.rect(RX + 2, RY + 1, RW - 4, 1, "g2")
    cv.rect(RX + 2, RY + RH - 2, RW - 4, 1, "ribd")
