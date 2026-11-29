"""Blue afterimages of the rolling ball: the same Figure.redraw ball (farmers/ball.json), rotated and
tinted, thinned by a checker. They are what the slime lunges at (i-frames)."""
import json
import os

from cover.compile import HERE as TOOLS, _load_py   # the compile loader: finds reference/ wherever assets live

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # this cover's asset folder

# Afterimage tint by brightness of the reference colour: its outlines and darks, mids and lights.
GHOST_TINT = {"brow": "gh0", "strapd": "gh0", "ovo": "gh0", "hairo": "gh0", "sho": "gh0", "skino": "gh0",
              "shoeo": "gh0", "strap": "gh0", "ovd": "gh0", "shd": "gh0", "shoed": "gh0", "hair3": "gh0",
              "neck": "gh0", "iris": "gh0",
              "sh": "gh1", "shoem": "gh1", "ovm": "gh1", "hair2": "gh1", "ov": "gh1", "shoeh": "gh1",
              "skinf": "gh1", "hair1": "gh1",
              "hair": "gh2", "btn": "gh2", "skind": "gh2", "eyews": "gh2", "skin": "gh2", "eyew": "gh2"}


def ball_sprite(params):
    """Sprite of the farmer asset named by manifest params.ball.file (same Figure calls as the ball)."""
    with open(os.path.join(ROOT, params["ball"]["file"])) as f:
        spec = json.load(f)
    anatomy = _load_py(os.path.join(TOOLS, "reference", "farmer_anatomy.py"), "farmer_anatomy")
    fig = anatomy.Figure()
    for name, *args in spec["calls"]:
        getattr(fig, name)(*args)
    return fig.sprite(tuple(spec["frame"]))


def rot90(rows, turns=1):
    """Char grid turned clockwise by 90 degrees `turns` times (negative: counter-clockwise)."""
    for _ in range(turns % 4):
        rows = ["".join(r) for r in zip(*rows[::-1])]
    return list(rows)


def ghost(cv, rows, cmap, x0, y0, keep, M):
    cv.note_scale("sprite", "afterimage", M)
    for j, line in enumerate(rows):
        for i, v in enumerate(line):
            if v != ".":
                for dy in range(M):
                    for dx in range(M):
                        x, y = x0 + i * M + dx, y0 + j * M + dy
                        if keep(x, y):
                            cv.px(x, y, GHOST_TINT[cmap[v]])


def draw(cv, rng, params):
    M = params["ball"]["ghost_m"]
    ball, cmap = ball_sprite(params)
    ghost(cv, rot90(ball, 2), cmap, 80, 61, lambda x, y: (x + y) % 2 == 0, M)
    ghost(cv, rot90(ball, -1), cmap, 134, 64, lambda x, y: not (x % 2 == 0 and y % 2 == 0), M)
