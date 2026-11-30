"""Prints reference renders from tools/cover/cover/text.py as JSON for test_core.js (exit 1 if font missing)."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import components as comp
from cover.canvas import Canvas

CASES = [
    ("title", "Dodge Roll", 6, 6, {}),
    ("tagline", "Player 2 joins", 20, 30, {}),
    ("title_stack", "Perf", 10, 12, {"scale": 3, "extrude": {"depth": 3}}),
    ("title_glow", "Hi!", 40, 40, {"scale": 3}),
    ("ribbon", "joins y", 11, 51, {"bold": 1, "outline": "ink"}),
    ("badge", "P1", 7, 9, {"gradient": {"edge": "a", "upper": "b", "lower": "c", "band": 2}}),
]
out = []
for i, (preset, s, x0, top, ov) in enumerate(CASES):
    cv = Canvas(bg="__")
    w = comp.cover_text.render(cv, s, x0, top, preset, **ov)
    cells = {f"{x},{y}": cv.grid[y][x] for y in range(cv.H) for x in range(cv.W) if cv.grid[y][x] != "__"}
    g = comp.glyphs(s)
    opts = comp.cover_text.resolve(preset, **ov)
    opts["shadow_offset"] = list(opts["shadow_offset"])
    opts["track"] = 0
    out.append({"name": f"{preset}:{s}", "glyphs": {"chars": g["chars"], "w": g["w"]}, "opts": opts,
                "x0": x0, "top": top, "w": w, "cells": cells})
print(json.dumps(out))
