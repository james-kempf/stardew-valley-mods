"""zoom/sheet/compare scripts on a synthetic 256x144-cell image (5px cells)."""
import os
import subprocess
import sys
import tempfile
import unittest

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run(*a):
    return subprocess.run([sys.executable, "-I", *a], capture_output=True, text=True)


class ImgTools(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.png = os.path.join(self.d.name, "c.png")
        im = Image.new("RGB", (1280, 720), (10, 10, 10))
        im.putpixel((5 * 10, 5 * 20), (255, 0, 0))      # red cell (10,20) top-left px
        im.paste((255, 0, 0), (50, 100, 55, 105))
        im.save(self.png)

    def tearDown(self):
        self.d.cleanup()

    def test_zoom_region_size_and_cells(self):           # region maths: 4x4 cells at cell=10 plus 30px margin
        out = os.path.join(self.d.name, "z.png")
        r = run(os.path.join(ROOT, "zoom.py"), self.png, "8", "16", "8", "8", "--cell", "10", "--out", out)
        self.assertEqual(r.returncode, 0, r.stderr)
        im = Image.open(out)
        self.assertEqual(im.size, (110, 110))
        self.assertEqual(im.getpixel((30 + 2 * 10 + 5, 30 + 4 * 10 + 5))[:3], (255, 0, 0))

    def test_zoom_rejects_out_of_grid(self):
        r = run(os.path.join(ROOT, "zoom.py"), self.png, "250", "0", "20", "5", "--out", os.path.join(self.d.name, "z.png"))
        self.assertNotEqual(r.returncode, 0)

    def test_sheet_and_compare(self):
        out = os.path.join(self.d.name, "s.png")
        r = run(os.path.join(ROOT, "sheet.py"), self.png, self.png, self.png, "--crop", "0", "0", "64", "36", "--out", out)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("C = ", r.stdout)
        out2 = os.path.join(self.d.name, "c2.png")
        r = run(os.path.join(ROOT, "compare.py"), self.png, self.png, "--out", out2)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("colors=2", r.stdout)


if __name__ == "__main__":
    unittest.main()
