"""Shared geometry of the fog gate (not an asset itself; fog.py, veil.py, boss.py and frame.py load it).
Shape of the mod's gate sprite (MineBosses/assets/gate.png): straight jambs under a round top, a ring
of dark stone around a fog-filled opening. Opening centred on the canvas."""

X0, X1, Y1 = 79, 177, 96        # opening, inclusive (bottom row Y1 sits on the floor)
CX = (X0 + X1) / 2.0            # 128
TOP = 16                        # apex row of the opening
SPRING = 54                     # rows below this are straight jambs
RX = (X1 - X0) / 2.0 + 0.5
RY = SPRING - TOP + 0.5
RING = 9                        # stone ring thickness


def inside(x, y, grow=0):
    """Cell in the opening grown by `grow` cells (grow=RING: the outer edge of the stone ring)."""
    if y > Y1:
        return False
    rx, ry = RX + grow, RY + grow
    if y >= SPRING:
        return abs(x - CX) <= rx
    return ((x - CX) / rx) ** 2 + ((y - SPRING) / ry) ** 2 <= 1.0


def depth(x, y):
    """0 inside the opening, 1..RING in the stone ring (1 = inner edge), None outside."""
    for g in range(RING + 1):
        if inside(x, y, g):
            return g
    return None
