"""Style lint and transform helpers. Run: cd tools/cover && python3 -I -m unittest discover -s tests"""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from cover import style, transforms as t          # noqa: E402
from cover.canvas import Canvas                    # noqa: E402
from cover.compile import compile_cover            # noqa: E402

PAL = {"s1": "#000010", "ink": "#101010", "a": "#808080", "b": "#c0c0c0", "a2": "#808282"}


class StyleTests(unittest.TestCase):
    def canvas(self):
        cv = Canvas(bg="s1")
        cv.asset = "spr"
        return cv

    def test_unknown_key_is_error(self):               # catches a colour that bypassed the palette
        cv = self.canvas()
        cv.px(1, 1, "nope")
        errs, _ = style.check(cv, PAL)
        self.assertTrue(any("nope" in e for e in errs))

    def test_near_duplicate_warns_only_when_used(self):  # accidental anti-aliasing shade
        cv = self.canvas()
        cv.px(1, 1, "a")
        self.assertEqual(style.check(cv, PAL)[1], [])
        cv.px(2, 1, "a2")
        self.assertTrue(any("near-duplicate" in w for w in style.check(cv, PAL)[1]))

    def test_color_limit(self):
        pal = {f"c{i}": "#%02x0000" % (i * 20) for i in range(10)}
        cv = self.canvas()
        for i in range(10):
            cv.px(i, 0, f"c{i}")
        self.assertTrue(any("10 colours" in w for w in style.check(cv, pal)[1]))
        self.assertEqual([w for w in style.check(cv, pal, {"spr": "farmer"})[1] if "colours" in w], [])

    def test_orphan_pixel_only_for_props(self):         # stray pixel in a sprite, but not dither/effects
        cv = self.canvas()
        cv.rect(0, 0, 3, 3, "a")
        cv.px(10, 10, "b")
        w = style.check(cv, PAL, {"spr": "prop"})[1]
        self.assertEqual(len([x for x in w if "orphan" in x]), 1)
        self.assertEqual([x for x in w if "orphan" in x][0].count("(10,10)"), 1)
        self.assertEqual([x for x in style.check(cv, PAL, {"spr": "effect"})[1] if "orphan" in x], [])

    def test_existing_covers_have_no_style_errors(self):  # style must never break committed covers
        import tempfile
        for c in ("coop", "action", "storm", "speed", "_example"):
            with tempfile.TemporaryDirectory() as d:
                _, errs = compile_cover(c, d, warnings=[])
                self.assertEqual(errs, [], c)


class TransformTests(unittest.TestCase):
    ROWS = ["ab.", "cd."]
    CM = {"a": "k1", "b": "k2", "c": "k3", "d": "k4"}

    def test_mirror(self):
        self.assertEqual(t.mirror(self.ROWS, "h"), [".ba", ".dc"])
        self.assertEqual(t.mirror(self.ROWS, "v"), ["cd.", "ab."])
        with self.assertRaises(ValueError):
            t.mirror(self.ROWS, "x")

    def test_recolor_leaves_input(self):
        out = t.recolor(self.CM, {"k1": "z"})
        self.assertEqual(out["a"], "z")
        self.assertEqual(self.CM["a"], "k1")

    def test_outline_all_and_selective(self):
        rows, cm = t.add_outline(["a"], {"a": "k"}, "dk")
        ch = [c for c in cm if c != "a"][0]
        self.assertEqual(rows, [f".{ch}.", f"{ch}a{ch}", f".{ch}."])
        rows, cm = t.add_outline(["a"], {"a": "k"}, "dk", sides="d")
        ch = [c for c in cm if c != "a"][0]
        self.assertEqual(rows, ["...", ".a.", f".{ch}."])
        self.assertEqual(cm[ch], "dk")

    def test_outline_never_overwrites_sprite(self):
        rows, _ = t.add_outline(["aa", "a."], {"a": "k"}, "dk")
        self.assertEqual(sum(r.count("a") for r in rows), 3)

    def test_shadow_behind_sprite(self):
        rows, cm = t.drop_shadow(["a"], {"a": "k"}, "sh", 1, 1)
        ch = [c for c in cm if c != "a"][0]
        self.assertEqual(rows, ["a.", f".{ch}"])

    def test_dither_levels(self):
        r0, _ = t.dither_fill(4, 4, "x", "y", 0)
        r16, _ = t.dither_fill(4, 4, "x", "y", 16)
        r8, cm = t.dither_fill(4, 4, "x", "y", 8)
        self.assertTrue(all(set(r) == {"a"} for r in r0))
        self.assertTrue(all(set(r) == {"b"} for r in r16))
        self.assertEqual(sum(r.count("b") for r in r8), 8)
        self.assertEqual(cm, {"a": "x", "b": "y"})
        with self.assertRaises(ValueError):
            t.dither_fill(4, 4, "x", "y", 17)


if __name__ == "__main__":
    unittest.main()
