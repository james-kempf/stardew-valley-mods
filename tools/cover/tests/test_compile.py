"""Asset compile step: determinism, locality of edits, farmer provenance, check.sh exit codes."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from cover import validate                       # noqa: E402
from cover.canvas import CanvasError             # noqa: E402
from cover.compile import compile_cover          # noqa: E402

EXAMPLE = os.path.join(ROOT, "assets")


def cells(svg):
    """{(x, y): fill} in logical cells (5px), from the SVG's rects."""
    s = open(svg).read()
    out = {}
    for g in re.finditer(r'<g fill="(#\w+)">(.*?)</g>', s, re.S):
        for r in re.finditer(r'x="(\d+)" y="(\d+)" width="(\d+)" height="(\d+)"', g.group(2)):
            x, y, w, h = map(int, r.groups())
            for j in range(y // 5, (y + h) // 5):
                for i in range(x // 5, (x + w) // 5):
                    out[(i, j)] = g.group(1)
    return out


def tree():
    d = tempfile.mkdtemp()
    shutil.copytree(os.path.join(EXAMPLE, "_example"), os.path.join(d, "_example"))
    return d


class CompileTests(unittest.TestCase):
    def test_example_valid_and_deterministic(self):
        # catches: unseeded/unordered effects, untagged elements
        a, b = tempfile.mkdtemp(), tempfile.mkdtemp()
        svg_a, errs = compile_cover("_example", a)
        svg_b, _ = compile_cover("_example", b)
        self.assertEqual(errs, [])
        self.assertEqual(open(svg_a).read(), open(svg_b).read())
        self.assertIn('data-asset="farmer"', open(svg_a).read())
        self.assertEqual(validate.main([svg_a]), 0)

    def test_prop_edit_stays_in_bbox(self):
        # catches: asset edits leaking into the rest of the picture
        root = tree()
        base, _ = compile_cover("_example", tempfile.mkdtemp(), assets_root=root)
        p = os.path.join(root, "_example", "props", "crate.json")
        spec = json.load(open(p))
        spec["cmap"]["w"] = "wl"
        json.dump(spec, open(p, "w"))
        new, _ = compile_cover("_example", tempfile.mkdtemp(), assets_root=root)
        a, b = cells(base), cells(new)
        diff = {k for k in set(a) | set(b) if a.get(k) != b.get(k)}
        self.assertTrue(diff)
        m, w, h = spec["m"], len(spec["rows"][0]) + 2, len(spec["rows"]) + 2
        x0, y0 = spec["x"], spec["y"]
        for (x, y) in diff:
            self.assertTrue(x0 <= x < x0 + w * m and y0 <= y < y0 + h * m, (x, y))

    def test_farmer_matches_figure_and_rejects_rows(self):
        # catches: hand-drawn farmer rows sneaking into assets
        root = tree()
        p = os.path.join(root, "_example", "farmers", "farmer.json")
        spec = json.load(open(p))
        spec["rows"] = ["xx"]
        json.dump(spec, open(p, "w"))
        with self.assertRaises(CanvasError):
            compile_cover("_example", tempfile.mkdtemp(), assets_root=root)

    def test_check_sh_reports_validator_failure(self):
        # catches: check.sh ignoring a validator error when compile itself succeeds (no exception)
        root = tree()
        with open(os.path.join(root, "_example", "effects", "stars.py"), "a") as f:
            f.write("\n_draw = draw\n\ndef draw(cv, rng, params):\n    _draw(cv, rng, params)\n"
                    "    cv.scales.append(('sprite', 'sneaky', 0))\n")
        env = {**os.environ, "COVER_ASSETS": root}
        r = subprocess.run([os.path.join(ROOT, "check.sh"), "_example"], env=env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("sneaky", r.stdout)
        self.assertIn("_example: INVALID", r.stdout)

    def test_png_matches_svg_cells(self):
        # catches: render.sh resampling/blur or an off-by-one raster of the SVG
        if not (shutil.which("inkscape") and shutil.which("magick")):
            self.skipTest("inkscape/magick not installed")
        out = tempfile.mkdtemp()
        env = {**os.environ, "COVER_ASSETS": EXAMPLE}
        subprocess.run([os.path.join(ROOT, "render.sh"), out, "_example"], env=env, check=True, capture_output=True)
        from PIL import Image
        im = Image.open(os.path.join(out, "cover.png")).convert("RGB")
        self.assertEqual(im.size, (1280, 720))
        s = open(os.path.join(out, "cover.svg")).read()
        bg = re.search(r'<rect width="1280" height="720" fill="(#\w+)"', s).group(1)
        grid = cells(os.path.join(out, "cover.svg"))
        diffs = 0
        for j in range(144):
            for i in range(256):
                hexc = grid.get((i, j), bg).lstrip("#")
                rgb = tuple(int(hexc[k:k + 2], 16) for k in (0, 2, 4))
                for dx, dy in ((0, 0), (4, 4), (0, 4), (4, 0), (2, 2)):
                    if im.getpixel((i * 5 + dx, j * 5 + dy)) != rgb:
                        diffs += 1
        self.assertEqual(diffs, 0)

    def test_check_sh_fails_on_bad_cover(self):
        # catches: check.sh swallowing a broken cover
        root = tree()
        p = os.path.join(root, "_example", "layers", "sky.json")
        json.dump({"ops": [{"op": "nope"}]}, open(p, "w"))
        env = {**os.environ, "COVER_ASSETS": root}
        r = subprocess.run([os.path.join(ROOT, "check.sh"), "_example"], env=env, capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("INVALID", r.stdout)
        ok = subprocess.run([os.path.join(ROOT, "check.sh"), "_example"], capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout)


if __name__ == "__main__":
    unittest.main()
