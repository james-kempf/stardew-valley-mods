"""Compile an asset-decomposed cover (assets/<cover>/) into cover.svg.

See assets/SCHEMA.md. Assets draw in manifest order onto one Canvas; every cell is
stamped with the drawing asset's id (emitted as data-asset) so the validator can
name the offender. Python effect assets get a Random seeded from manifest seed + id,
so editing one asset never shifts another's randomness.
"""
import importlib.util
import json
import os
import random
import re

from . import text
from .canvas import Canvas, CanvasError
from .emit import emit
from .palette import make_palette
from . import style, validate

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.environ.get("COVER_ASSETS") or os.path.join(HERE, "assets")
FIGURE_CALLS = ("move", "mirror", "swap", "shear", "drop_rows", "hide", "recolor", "draw", "redraw")


def _load_py(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _json(path):
    with open(path) as f:
        return json.load(f)


def _subst(s, params):
    """{key} or {key.N} from params (str or list); a missing value yields None."""
    def one(m):
        v = params.get(m.group(1))
        if m.group(2) is not None:
            v = v[int(m.group(2))] if isinstance(v, list) and int(m.group(2)) < len(v) else None
        return "" if v is None else str(v)
    return re.sub(r"\{(\w+)(?:\.(\d+))?\}", one, s)


def draw_layer(cv, spec, aid):
    for op in spec["ops"]:
        k = op["op"]
        if k == "fill":
            cv.rect(0, 0, cv.W, cv.H, op["c"])
        elif k == "rect":
            cv.rect(op["x"], op["y"], op["w"], op["h"], op["c"])
        elif k == "dither":
            cv.dither(op["x"], op["y"], op["w"], op["h"], op["a"], op["b"], op.get("phase", 0))
        elif k == "px":
            cv.px(op["x"], op["y"], op["c"])
        elif k == "disc":
            cx, cy, r = op["cx"], op["cy"], op["r"]
            for j in range(cy - r, cy + r + 1):
                for i in range(cx - r, cx + r + 1):
                    if (i - cx) ** 2 + (j - cy) ** 2 <= r * r + r * 0.6:
                        cv.px(i, j, op["c"])
        else:
            raise CanvasError(f"{aid}: unknown layer op {k!r}")


def draw_prop(cv, spec, aid):
    cv.sprite(spec["rows"], spec["x"], spec["y"], spec["cmap"], m=spec.get("m", 1),
              outline=spec.get("outline", True), asset=aid)


def draw_farmer(cv, spec, aid):
    if "rows" in spec:
        raise CanvasError(f"{aid}: farmer assets are built from reference/default_farmer.py; no 'rows'")
    anatomy = _load_py(os.path.join(HERE, "reference", "farmer_anatomy.py"), "farmer_anatomy")
    fig = anatomy.Figure()
    for call in spec.get("calls", []):
        name, args = call[0], list(call[1:])
        if name not in FIGURE_CALLS:
            raise CanvasError(f"{aid}: unknown figure call {name!r}")
        if name == "shear":     # JSON object keys are strings; rows are ints
            args[1] = {int(r): d for r, d in args[1].items()}
        kw = args.pop() if name == "draw" and args and isinstance(args[-1], dict) else {}
        getattr(fig, name)(*args, **kw)
    rows, cmap = fig.sprite(tuple(spec["frame"]) if spec.get("frame") else None)
    cv.sprite(rows, spec["x"], spec["y"], cmap, m=spec.get("m", 1), outline=False, asset=aid)


def draw_text(cv, spec, aid, params):
    s = _subst(spec["text"], params)
    if not s:
        return
    ov = dict(spec.get("overrides", {}))
    for k in ("shadow_offset",):
        if k in ov:
            ov[k] = tuple(ov[k])
    x = spec["x"]
    anchor = spec.get("anchor", "left")
    if anchor == "center":
        x -= text.measure(s, spec["preset"], **ov) // 2
    elif anchor == "right":     # x is the right edge
        x -= text.measure(s, spec["preset"], **ov)
    text.render(cv, s, x, spec["top"], spec["preset"], **ov)


def draw_effect(cv, path, aid, seed, params):
    mod = _load_py(path, f"effect_{aid}")
    mod.draw(cv, random.Random(f"{seed}:{aid}"), params)


def farmer_palette_keys():
    anatomy = _load_py(os.path.join(HERE, "reference", "farmer_anatomy.py"), "farmer_anatomy")
    return {k: h for k, h in anatomy.load_farmer().PALETTE.values()}


def build_canvas(cover, overrides=None, assets_root=None):
    """Draw every asset of a cover; returns (canvas, palette, params, manifest). Cells carry asset ids in cv.owner."""
    root = os.path.join(assets_root or ASSETS, cover)
    man = _json(os.path.join(root, "manifest.json"))
    params = {**man.get("params", {}), **{k: v for k, v in (overrides or {}).items() if v is not None}}
    pal_src = [_json(os.path.join(root, man.get("palette", "palette.json")))]
    # always merged: a farmer baked to a layer by the pixel editor still paints with farmer colour keys
    if True:
        pal_src.append({k: v for k, v in farmer_palette_keys().items() if k not in pal_src[0]})
    pal = make_palette(*pal_src)
    cv = Canvas(bg=man.get("bg", "s1"))
    for a in man["assets"]:
        aid, kind = a["id"], a["type"]
        cv.asset = aid
        path = os.path.join(root, a["file"])
        if kind == "effect":
            draw_effect(cv, path, aid, man.get("seed", 0), params)
            continue
        spec = _json(path)
        if kind == "layer":
            draw_layer(cv, spec, aid)
        elif kind == "prop":
            draw_prop(cv, spec, aid)
        elif kind == "farmer":
            draw_farmer(cv, spec, aid)
        elif kind == "text":
            draw_text(cv, spec, aid, params)
        else:
            raise CanvasError(f"{aid}: unknown asset type {kind!r}")
    cv.asset = None
    missing = {c for row in cv.grid for c in row} - set(pal)
    if missing:
        raise CanvasError(f"palette lacks colours {sorted(missing)}")
    return cv, pal, params, man


def compile_cover(cover, out_dir, overrides=None, assets_root=None, warnings=None):
    """Write out_dir/cover.svg; returns (svg path, list of validator errors).
    Style warnings (cover/style.py) are appended to `warnings` when a list is given; they never fail the build."""
    cv, pal, params, man = build_canvas(cover, overrides, assets_root)
    s_err, s_warn = style.check(cv, pal, {a["id"]: a["type"] for a in man["assets"]})
    if warnings is not None:
        warnings.extend(s_warn)
    os.makedirs(out_dir, exist_ok=True)
    svg = os.path.join(out_dir, "cover.svg")
    emit(cv, svg, pal, params.get("name") or " ".join(params.get("title", [])) or cover)
    return svg, validate.validate_canvas(cv) + validate.validate_svg(svg) + s_err
