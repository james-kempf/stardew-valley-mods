"""Cover component API for the pixel editor (stdlib + the repo's own tools/cover package).

A "component" is one asset of tools/cover/assets/<cover>/manifest.json:
  prop            native: rows + cmap character sprite
  layer           native: fill/rect/dither/px/disc ops (saved back as rect runs)
  effect/farmer/text   procedural: edited as pixels, saved by "baking" to a new layers/<id>.json and
                  re-pointing the manifest entry (the original .py/.json stays on disk, manifest is backed up)
All paths stay inside the assets root; every save is trial-compiled on a temp copy before anything is written.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
COVER_DIR = os.path.realpath(os.path.join(HERE, "..", "cover"))
sys.path.insert(0, COVER_DIR)

from cover import compile as cc   # noqa: E402
from cover import text as cover_text   # noqa: E402

GRID_W, GRID_H = 256, 144
NATIVE = {"prop", "layer"}
CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"
LOCK = threading.Lock()


class ApiError(Exception):
    def __init__(self, code, msg, log=""):
        super().__init__(msg)
        self.code, self.msg, self.log = code, msg, log


class Env:
    """Where things live; tests point this at a temp copy."""
    def __init__(self, repo_root=None, cover_dir=COVER_DIR):
        self.cover_dir = os.path.realpath(cover_dir)
        self.repo = os.path.realpath(repo_root or os.path.join(self.cover_dir, "..", ".."))
        self.assets = os.path.join(self.cover_dir, "assets")

    def covers(self):
        with open(os.path.join(self.cover_dir, "covers.json")) as f:
            return json.load(f)


def _json(path):
    with open(path) as f:
        return json.load(f)


def _inside(path, root):
    path, root = os.path.realpath(path), os.path.realpath(root)
    return os.path.commonpath([path, root]) == root


def manifest_of(env, cover):
    if cover not in env.covers():
        raise ApiError(404, f"unknown cover {cover!r}")
    return _json(os.path.join(env.assets, cover, "manifest.json"))


def asset_path(env, cover, a):
    p = os.path.realpath(os.path.join(env.assets, cover, a["file"]))
    if not _inside(p, env.assets):
        raise ApiError(400, "asset path escapes assets root")
    return p


def find_asset(env, cover, cid):
    man = manifest_of(env, cover)
    for a in man["assets"]:
        asset_path(env, cover, a)   # every referenced file must stay inside the assets root
    for a in man["assets"]:
        if a["id"] == cid:
            return man, a
    raise ApiError(404, f"no component {cover}/{cid}")


def affects(env, cover, a):
    """Covers whose manifests reference the same asset file (shared components)."""
    target = asset_path(env, cover, a)
    out = []
    for c in env.covers():
        try:
            man = _json(os.path.join(env.assets, c, "manifest.json"))
        except OSError:
            continue
        for b in man["assets"]:
            if os.path.realpath(os.path.join(env.assets, c, b["file"])) == target:
                out.append(c)
                break
    return out


def list_components(env):
    covers = env.covers()
    out = []
    for c, info in covers.items():
        man = manifest_of(env, c)
        for a in man["assets"]:
            out.append({"cover": c, "id": a["id"], "type": a["type"], "file": a["file"],
                        "native": a["type"] in NATIVE, "affects": affects(env, c, a),
                        "out": f"{info['mod']}/nexus"})
    return out


# ---------------- read ----------------

def get_component(env, cover, cid):
    man, a = find_asset(env, cover, cid)
    cv, pal, params, _ = cc.build_canvas(cover, None, env.assets)
    keys = list(pal)
    idx = {k: i for i, k in enumerate(keys)}
    base = {"cover": cover, "id": cid, "type": a["type"], "native": a["type"] in NATIVE,
            "affects": affects(env, cover, a), "out": f"{env.covers()[cover]['mod']}/nexus",
            "palette": [[k, pal[k]] for k in keys], "bg": man.get("bg", "s1")}
    if a["type"] == "prop":
        spec = _json(asset_path(env, cover, a))
        rows, cmap = spec["rows"], spec["cmap"]
        cells = [(-1 if ch == "." else idx[cmap[ch]]) for r in rows for ch in r]
        return {**base, "w": len(rows[0]), "h": len(rows), "cells": cells,
                "meta": {k: spec[k] for k in ("x", "y", "m", "outline") if k in spec}}
    cells = [(idx[cv.grid[y][x]] if cv.owner[y][x] == cid else -1)
             for y in range(GRID_H) for x in range(GRID_W)]
    context = [idx[cv.grid[y][x]] for y in range(GRID_H) for x in range(GRID_W)]
    return {**base, "w": GRID_W, "h": GRID_H, "cells": cells, "context": context}


# ---------------- validate / convert ----------------

def parse_data(env, cover, cid, data):
    """Validate the posted {w,h,cells:[key|null]} against the component; returns (w, h, grid of key|None)."""
    man, a = find_asset(env, cover, cid)
    if not isinstance(data, dict):
        raise ApiError(400, "body must be a JSON object")
    w, h, cells = data.get("w"), data.get("h"), data.get("cells")
    ints = all(isinstance(v, int) and not isinstance(v, bool) for v in (w, h))
    if not ints or not isinstance(cells, list):
        raise ApiError(400, "need integer w, h and a cells list")
    if a["type"] == "prop":
        if not (1 <= w <= GRID_W and 1 <= h <= GRID_H):
            raise ApiError(400, f"prop size {w}x{h} out of range")
    elif (w, h) != (GRID_W, GRID_H):
        raise ApiError(400, f"component canvas must be {GRID_W}x{GRID_H}")
    if len(cells) != w * h:
        raise ApiError(400, f"cells has {len(cells)} entries, expected {w * h}")
    pal = cc.build_canvas(cover, None, env.assets)[1]
    bad = sorted({c for c in cells if c is not None and (not isinstance(c, str) or c not in pal)}, key=str)
    if bad:
        raise ApiError(400, f"colours not in the cover palette: {bad[:8]}")
    return w, h, [cells[y * w:(y + 1) * w] for y in range(h)]


def grid_to_prop(grid, old):
    """rows + cmap, reusing the old sprite's characters for keys it already used."""
    cmap = {}
    used = {v: k for k, v in old.get("cmap", {}).items()}
    keys = sorted({c for r in grid for c in r if c}, key=lambda k: (k not in used, k))
    taken = set(used.values()) | {"."}
    free = iter(ch for ch in CHARS if ch not in taken)
    for k in keys:
        ch = used.get(k) or next(free)
        cmap[ch] = k
    inv = {v: k for k, v in cmap.items()}
    rows = ["".join(inv[c] if c else "." for c in r) for r in grid]
    return rows, cmap


def grid_to_ops(grid):
    """Rect runs: horizontal runs per row, merged down when the same (x, w, colour) repeats."""
    ops, open_ = [], {}
    for y, row in enumerate(grid + [[None] * len(grid[0])]):
        runs, x = {}, 0
        while x < len(row):
            if row[x] is None:
                x += 1
                continue
            e = x
            while e < len(row) and row[e] == row[x]:
                e += 1
            runs[(x, e - x, row[x])] = True
            x = e
        for key in [k for k in open_ if k not in runs]:
            ops.append(open_.pop(key))
        for key in runs:
            if key in open_:
                open_[key]["h"] += 1
            else:
                open_[key] = {"op": "rect", "x": key[0], "y": y, "w": key[1], "h": 1, "c": key[2]}
    return sorted(ops, key=lambda o: (o["y"], o["x"]))


def dump(obj):
    return json.dumps(obj, indent=1) + "\n"


def planned_writes(env, cover, cid, data):
    """{abs path: text} that saving would write (no I/O besides reads)."""
    man, a = find_asset(env, cover, cid)
    w, h, grid = parse_data(env, cover, cid, data)
    if a["type"] == "prop":
        path = asset_path(env, cover, a)
        old = _json(path)
        rows, cmap = grid_to_prop(grid, old)
        new = {**old, "rows": rows, "cmap": cmap}
        return {path: dump(new)}
    ops = grid_to_ops(grid)
    if a["type"] == "layer":
        return {asset_path(env, cover, a): dump({**_json(asset_path(env, cover, a)), "ops": ops})}
    # bake: new layers/<id>.json + manifest entry re-pointed
    rel = f"layers/{cid}.json"
    lay = os.path.join(env.assets, cover, rel)
    if not _inside(lay, env.assets):
        raise ApiError(400, "bad component id")
    man2 = json.loads(json.dumps(man))
    for b in man2["assets"]:
        if b["id"] == cid:
            b["type"], b["file"] = "layer", rel
    mpath = os.path.join(env.assets, cover, "manifest.json")
    return {lay: dump({"ops": ops}), mpath: json.dumps(man2, indent=2) + "\n"}


def _trial_env(env, writes):
    """Copy of the assets tree with `writes` applied; returns (tmpdir, assets path)."""
    tmp = tempfile.mkdtemp(prefix="pe-")
    dst = os.path.join(tmp, "assets")
    shutil.copytree(env.assets, dst, ignore=shutil.ignore_patterns("__pycache__", "*.bak"))
    for p, txt in writes.items():
        q = os.path.join(dst, os.path.relpath(p, env.assets))
        os.makedirs(os.path.dirname(q), exist_ok=True)
        with open(q, "w") as f:
            f.write(txt)
    return tmp, dst


def _args(info):
    a = info.get("args", {})
    out = []
    for t in a.get("title") or []:
        out += ["--title", t]
    for k in ("tagline", "ribbon", "scene", "name"):
        if a.get(k) is not None:
            out += [f"--{k}", a[k]]
    return out


def compile_svg(env, cover, assets_dir, out_dir):
    """Compile with the cover's recorded args; returns (ok, log)."""
    cmd = [sys.executable, "-I", os.path.join(env.cover_dir, "compile.py"), cover, "--out-dir", out_dir,
           *_args(env.covers()[cover])]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=120,
                       env={**os.environ, "COVER_ASSETS": assets_dir})
    return r.returncode == 0, (r.stdout + r.stderr).strip()


def preview(env, cover, cid, data):
    """SVG text for the cover with the candidate component; nothing is written to the repo."""
    writes = planned_writes(env, cover, cid, data)
    tmp, dst = _trial_env(env, writes)
    try:
        ok, log = compile_svg(env, cover, dst, os.path.join(tmp, "out"))
        if not ok:
            raise ApiError(422, "cover does not compile", log)
        with open(os.path.join(tmp, "out", "cover.svg")) as f:
            return f.read()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ---------------- write ----------------

def _write(path, txt):
    if os.path.isfile(path) and not os.path.exists(path + ".bak"):
        shutil.copyfile(path, path + ".bak")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        f.write(txt)
    os.replace(tmp, path)


def regenerate(env, cover, rasterize=True):
    """Compile cover.svg and rasterise cover.png into <Mod>/nexus via the cover's own pipeline."""
    info = env.covers()[cover]
    out = os.path.join(env.repo, info["mod"], "nexus")
    if not _inside(out, env.repo):
        raise ApiError(400, "bad output dir")
    if rasterize:
        cmd = [os.path.join(env.cover_dir, "render.sh"), out, cover, *_args(info)]
    else:
        cmd = [sys.executable, "-I", os.path.join(env.cover_dir, "compile.py"), cover, "--out-dir", out, *_args(info)]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=300,
                       env={**os.environ, "COVER_ASSETS": env.assets})
    return {"cover": cover, "ok": r.returncode == 0, "out": os.path.relpath(out, env.repo),
            "log": (r.stdout + r.stderr).strip()}


def save(env, cover, cid, data, rasterize=True):
    """Validate, trial-compile, write the component, regenerate every affected cover."""
    with LOCK:
        man, a = find_asset(env, cover, cid)
        writes = planned_writes(env, cover, cid, data)
        covers = affects(env, cover, a)   # before the write: a bake re-points this cover's manifest
        tmp, dst = _trial_env(env, writes)
        try:
            for c in covers:
                ok, log = compile_svg(env, c, dst, os.path.join(tmp, "out", c))
                if not ok:
                    raise ApiError(422, f"{c} would not compile; nothing written", log)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        for p, txt in writes.items():
            _write(p, txt)
        results = [regenerate(env, c, rasterize) for c in covers]
        return {"ok": all(r["ok"] for r in results), "written": [os.path.relpath(p, env.repo) for p in writes],
                "baked": a["type"] not in NATIVE, "regenerated": results}


# ---------------- layer order ----------------

def validate_order(env, cover, order, hidden=()):
    """order must be an exact permutation of the cover's asset ids; returns the ids."""
    ids = [a["id"] for a in manifest_of(env, cover)["assets"]]
    if not isinstance(order, list) or not all(isinstance(i, str) for i in order):
        raise ApiError(400, "order must be a list of asset ids")
    if len(set(order)) != len(order):
        dup = sorted({i for i in order if order.count(i) > 1})
        raise ApiError(400, f"duplicate ids in order: {dup}")
    if sorted(order) != sorted(ids):
        raise ApiError(400, "order is not a permutation of the cover's assets: "
                            f"missing {sorted(set(ids) - set(order))}, unknown {sorted(set(order) - set(ids))}")
    if not isinstance(hidden, (list, tuple)) or not all(h in ids for h in hidden):
        raise ApiError(400, "hidden must be a list of existing asset ids")
    return ids


def reorder_manifest_text(text, order):
    """Permute the elements of the manifest's top-level "assets" array textually, so every other byte
    (key order, indentation, separators) is preserved. Verified by re-parsing."""
    dec = json.JSONDecoder()
    m = None
    for m in re.finditer(r'"assets"\s*:\s*\[', text):
        break
    if not m:
        raise ApiError(400, "manifest has no assets array")
    pos, spans = m.end(), []
    while True:
        while text[pos].isspace():
            pos += 1
        if text[pos] == "]":
            break
        obj, end = dec.raw_decode(text, pos)
        spans.append((pos, end, obj))
        pos = end
        while text[pos].isspace():
            pos += 1
        if text[pos] == ",":
            pos += 1
    by_id = {o["id"]: text[a:b] for a, b, o in spans}
    if sorted(by_id) != sorted(order):
        raise ApiError(400, "order does not match the manifest's assets")
    out, last = [], spans[0][0] if spans else 0
    out.append(text[:last])
    for i, (a, b, _) in enumerate(spans):
        out.append(by_id[order[i]])
        out.append(text[b:spans[i + 1][0]] if i + 1 < len(spans) else "")
    out.append(text[spans[-1][1]:])
    new = "".join(out)
    old_j, new_j = json.loads(text), json.loads(new)
    if [a["id"] for a in new_j["assets"]] != list(order) or \
            {k: v for k, v in old_j.items() if k != "assets"} != {k: v for k, v in new_j.items() if k != "assets"} or \
            list(old_j) != list(new_j):
        raise ApiError(500, "reorder would change more than the asset order; aborted")
    return new


def _manifest_file(env, cover):
    return os.path.join(env.assets, cover, "manifest.json")


def _trial_with_manifest(env, cover, mtext):
    tmp = tempfile.mkdtemp(prefix="pe-")
    dst = os.path.join(tmp, "assets")
    shutil.copytree(env.assets, dst, ignore=shutil.ignore_patterns("__pycache__", "*.bak"))
    with open(os.path.join(dst, cover, "manifest.json"), "w") as f:
        f.write(mtext)
    return tmp, dst


def layers_info(env, cover):
    """Assets in draw order, each with the cells it paints when drawn alone on an empty canvas
    (runs [y, x, len, palette index]) plus the cover palette."""
    man = manifest_of(env, cover)
    for a in man["assets"]:
        asset_path(env, cover, a)
    _, pal, params, _ = cc.build_canvas(cover, None, env.assets)
    keys = list(pal)
    idx = {k: i for i, k in enumerate(keys)}
    root = os.path.join(env.assets, cover)
    out = []
    for a in man["assets"]:
        aid, kind = a["id"], a["type"]
        runs, err = [], ""
        try:
            cv = cc.Canvas(bg=man.get("bg", "s1"))
            cv.asset = aid
            path = os.path.join(root, a["file"])
            if kind == "effect":
                cc.draw_effect(cv, path, aid, man.get("seed", 0), params)
            else:
                spec = _json(path)
                {"layer": lambda: cc.draw_layer(cv, spec, aid), "prop": lambda: cc.draw_prop(cv, spec, aid),
                 "farmer": lambda: cc.draw_farmer(cv, spec, aid),
                 "text": lambda: cc.draw_text(cv, spec, aid, params)}[kind]()
            for y in range(GRID_H):
                x = 0
                while x < GRID_W:
                    if cv.owner[y][x] != aid or cv.grid[y][x] not in idx:
                        x += 1
                        continue
                    k, e = cv.grid[y][x], x
                    while e < GRID_W and cv.owner[y][e] == aid and cv.grid[y][e] == k:
                        e += 1
                    runs.append([y, x, e - x, idx[k]])
                    x = e
        except Exception as e:   # one broken asset must not hide the others
            runs, err = [], f"{type(e).__name__}: {e}"
        out.append({"id": aid, "type": kind, "file": a["file"], "runs": runs, "error": err,
                    "shared": len(affects(env, cover, a)) > 1})
    return {"cover": cover, "assets": out, "bg": man.get("bg", "s1"), "palette": [[k, pal[k]] for k in keys],
            "out": f"{env.covers()[cover]['mod']}/nexus"}


def preview_order(env, cover, order, hidden=()):
    """SVG of the cover drawn in `order` without the `hidden` assets; nothing written to the repo."""
    ids = validate_order(env, cover, order, list(hidden))
    mtext = open(_manifest_file(env, cover)).read()
    man = json.loads(reorder_manifest_text(mtext, order))
    if hidden:
        man["assets"] = [a for a in man["assets"] if a["id"] not in hidden]
    tmp, dst = _trial_with_manifest(env, cover, json.dumps(man, indent=1))
    try:
        ok, log = compile_svg(env, cover, dst, os.path.join(tmp, "out"))
        if not ok:
            raise ApiError(422, "cover does not compile in this order", log)
        with open(os.path.join(tmp, "out", "cover.svg")) as f:
            return f.read()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def save_order(env, cover, order, rasterize=True):
    """Validate, trial-compile, write only this cover's manifest.json (one-time .bak), regenerate this cover."""
    with LOCK:
        validate_order(env, cover, order)
        mpath = _manifest_file(env, cover)
        old = open(mpath).read()
        new = reorder_manifest_text(old, order)
        if new == old:
            return {"ok": True, "changed": False, "written": [], "regenerated": []}
        tmp, dst = _trial_with_manifest(env, cover, new)
        try:
            ok, log = compile_svg(env, cover, dst, os.path.join(tmp, "out"))
            if not ok:
                raise ApiError(422, "cover would not compile in this order; nothing written", log)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        _write(mpath, new)
        res = regenerate(env, cover, rasterize)
        return {"ok": res["ok"], "changed": True, "written": [os.path.relpath(mpath, env.repo)],
                "regenerated": [res]}


# ---------------- text ----------------

def glyphs(s):
    """Per-character native-size bitmaps from the cover font (same raster path as cover/text.py)."""
    if not s or len(s) > 80:
        raise ApiError(400, "text must be 1..80 characters")
    try:
        font_path = cover_text.find_font()
    except SystemExit as e:
        raise ApiError(503, str(e))
    from PIL import ImageFont
    ft = ImageFont.truetype(font_path, cover_text.TTF_NATIVE)
    chars = []
    for i, ch in enumerate(s):
        pts, _ = cover_text.ttf_pts(ch, 1)
        chars.append({"ch": ch, "dx": int(ft.getlength(s[:i]) + 0.5), "pts": [[x, y] for x, y in pts]})
    whole, w = cover_text.ttf_pts(s, 1)
    return {"chars": chars, "w": w, "whole": sorted([x, y] for x, y in whole)}


def presets():
    return {k: v for k, v in cover_text.PRESETS.items()}


def font_status():
    try:
        return {"ok": True, "path": os.path.basename(cover_text.find_font())}
    except SystemExit as e:
        return {"ok": False, "error": str(e)}
