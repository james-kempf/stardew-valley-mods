"""Run: python3 -I -m unittest discover -s tools/cover/tests  (from repo root, via run_tests.sh)."""
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from cover import text, validate                      # noqa: E402
from cover.canvas import CELL_PX, GRID_H, GRID_W, OUT_H, OUT_W, Canvas, CanvasError           # noqa: E402
from cover.emit import emit                            # noqa: E402

PAL = {k: "#%02x%02x%02x" % ((i * 37) % 256, (i * 91) % 256, (i * 53) % 256) for i, k in enumerate(
    ["s1", "ink", "wd", "cream", "ribd", "white", "gl1", "gl2", "glc", "yl0", "yl1", "el0", "el1"])}


def svg(rects, extra="", vb="0 0 1280 720"):
    body = "".join(f'<rect x="{x}" y="{y}" width="{w}" height="{h}"/>' for (x, y, w, h) in rects)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}">'
            f'<rect width="1280" height="720" fill="#000"/><g fill="#fff">{body}{extra}</g></svg>')


def write(content):
    f = tempfile.NamedTemporaryFile("w", suffix=".svg", delete=False)
    f.write(content)
    f.close()
    return f.name


class CanvasRejects(unittest.TestCase):
    def test_grid_constants(self):  # catches grid/cell drifting from the 256x144 @ 5px contract
        self.assertEqual((GRID_W, GRID_H, CELL_PX), (256, 144, 5))
        self.assertEqual((OUT_W, OUT_H), (1280, 720))
        cv = Canvas()
        self.assertEqual((cv.W, cv.H), (256, 144))

    def test_float_coordinate_raises(self):  # catches silent truncation of 1.5 to a half-cell
        with self.assertRaises(CanvasError):
            Canvas().px(1.5, 2, "ink")
        with self.assertRaises(CanvasError):
            Canvas().rect(0, 0, 3.0, 2, "ink")

    def test_bad_scale_raises(self):  # catches fractional / zero sprite+text scale
        cv = Canvas()
        for m in (1.5, 0, True):
            with self.assertRaises(CanvasError):
                cv.note_scale("sprite", "x", m)

    def test_emit_rects_are_cell_multiples(self):  # catches emit not multiplying by CELL_PX
        cv = Canvas()
        cv.rect(3, 4, 5, 6, "ink")
        p = tempfile.mktemp(suffix=".svg")
        emit(cv, p, PAL, "t")
        self.assertEqual(validate.validate_svg(p), [])
        with open(p) as f:
            body = f.read()
        self.assertIn('x="15" y="20" width="25" height="30"', body)
        self.assertIn('viewBox="0 0 1280 720"', body)


class ValidatorTests(unittest.TestCase):
    def test_offgrid_and_width1_fail(self):
        p = write(svg([(3, 5, 5, 5), (5, 5, 1, 5)]))
        errs = validate.validate_svg(p)
        self.assertTrue(any("x=3" in e for e in errs))
        self.assertTrue(any("width=1" in e for e in errs))
        self.assertEqual(validate.main([p]), 1)

    def test_conforming_passes(self):
        p = write(svg([(5, 10, 10, 10), (50, 50, 5, 5)]))
        self.assertEqual(validate.main([p]), 0)

    def test_outside_canvas_fails(self):
        self.assertTrue(validate.validate_svg(write(svg([(1275, 0, 10, 5)]))))

    def test_old_viewbox_fails(self):  # catches a stale 320x180 SVG passing as current
        self.assertTrue(any("viewBox" in e for e in validate.validate_svg(write(svg([(5, 5, 5, 5)], vb="0 0 320 180")))))

    def test_transform_rejected(self):  # catches a transform smuggling rects off-grid
        p = write(svg([(5, 5, 5, 5)], extra='<rect x="0" y="0" width="5" height="5" transform="translate(2,2)"/>'))
        self.assertTrue(any("transform" in e for e in validate.validate_svg(p)))
        p = write(svg([(5, 5, 5, 5)]).replace("<g ", '<g transform="scale(1.5)" '))
        self.assertTrue(any("transform" in e for e in validate.validate_svg(p)))

    def test_non_rect_shapes_rejected(self):  # catches circle/path art bypassing the pixel grid
        for el in ('<circle cx="5" cy="5" r="5"/>', '<path d="M0 0L5 5"/>', '<polygon points="0,0 5,5 0,5"/>',
                   '<image href="x.png"/>'):
            errs = validate.validate_svg(write(svg([(5, 5, 5, 5)], extra=el)))
            self.assertTrue(any("only <rect>" in e for e in errs), el)

    def test_cli_script_isolated(self):  # python3 -I script entry works and exits non-zero
        p = write(svg([(3, 5, 5, 5)]))
        r = subprocess.run([sys.executable, "-I", os.path.join(ROOT, "cover", "validate.py"), p],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn("rect#", r.stdout)

    def test_canvas_scales(self):
        cv = Canvas()
        cv.note_scale("text", "title:x", 3)
        self.assertEqual(validate.validate_canvas(cv), [])
        cv.scales.append(("text", "bad", 0))   # bypassing note_scale must still be caught
        self.assertTrue(validate.validate_canvas(cv))


class TextTests(unittest.TestCase):
    def test_required_presets(self):
        for k in ("title", "title_stack", "tagline", "ribbon", "badge"):
            self.assertIn(k, text.PRESETS)

    def test_every_preset_renders_valid(self):  # off-grid text effects would fail validate
        for name in text.PRESETS:
            cv = Canvas()
            text.render(cv, "Auto", 10, 10, name)
            p = tempfile.mktemp(suffix=".svg")
            emit(cv, p, PAL, name)
            self.assertEqual(validate.validate_svg(p), [], name)
            self.assertEqual(validate.validate_canvas(cv), [], name)

    def test_unknown_preset_and_field(self):
        with self.assertRaises(CanvasError):
            text.render(Canvas(), "Auto", 0, 0, "nope")
        with self.assertRaises(CanvasError):
            text.render(Canvas(), "Auto", 0, 0, "title", bogus=1)

    def test_text_out_of_bounds_raises(self):  # catches ribbon/title text silently clipped at the canvas edge
        with self.assertRaises(CanvasError):
            text.render(Canvas(), "Auto", 250, 10, "title")
        with self.assertRaises(CanvasError):
            text.render(Canvas(), "Auto", -1, 10, "tagline")
        with self.assertRaises(CanvasError):
            text.render(Canvas(), "Auto", 4, 143, "tagline")

    def test_override_does_not_mutate_presets(self):
        before = repr(text.PRESETS["title_stack"])
        text.render(Canvas(), "Auto", 4, 4, "title_stack", extrude={"depth": 1}, fill="ink")
        self.assertEqual(repr(text.PRESETS["title_stack"]), before)

    def test_non_integer_scale_override_raises(self):
        with self.assertRaises(CanvasError):
            text.render(Canvas(), "Auto", 4, 4, "title", scale=1.5)

    def test_bitmap_font_env(self):  # COVER_FONT=bitmap must bypass the TTF
        os.environ["COVER_FONT"] = "bitmap"
        try:
            pts, w = text.text_pts("Auto", 1)
            self.assertTrue(pts)
            self.assertFalse(text.use_ttf())
        finally:
            del os.environ["COVER_FONT"]

    def test_font_lookup_env_first(self):
        os.environ["COVER_FONT_PATH"] = "/x/y.otf"
        try:
            self.assertEqual(text.find_font(), "/x/y.otf")
        finally:
            del os.environ["COVER_FONT_PATH"]

    def test_no_layout_specific_code(self):  # text.py must not name layouts
        with open(os.path.join(ROOT, "cover", "text.py")) as f:
            src = f.read().lower()
        for bad in ("layout_", "storm_text", "chunky_text", "speed_text"):
            self.assertNotIn(bad, src)


if __name__ == "__main__":
    unittest.main()
