import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import serve

PNG = serve.PNG_MAGIC + b"fake"


class T(unittest.TestCase):
    def setUp(self):
        self.d = os.path.realpath(tempfile.mkdtemp())
        os.makedirs(os.path.join(self.d, "M", "nexus"))
        self.rel = "M/nexus/cover.png"

    def test_traversal_rejected(self):
        for p in ["../x.png", "M/../../x.png", "/etc/passwd.png", "M/nexus/a.txt", "", "node_modules/a.png", "a\0.png"]:
            self.assertIsNone(serve.resolve(p, self.d), p)
        self.assertEqual(serve.save_png("../evil.png", PNG, self.d)[0], 400)

    def test_symlink_escape_rejected(self):
        os.symlink("/tmp", os.path.join(self.d, "link"))
        self.assertIsNone(serve.resolve("link/x.png", self.d))

    def test_non_png_body_rejected(self):
        self.assertEqual(serve.save_png(self.rel, b"hello", self.d)[0], 400)

    def test_save_roundtrip_and_bak_once(self):
        full = os.path.join(self.d, self.rel)
        open(full, "wb").write(serve.PNG_MAGIC + b"orig")
        self.assertEqual(serve.save_png(self.rel, PNG, self.d)[0], 200)
        self.assertEqual(open(full, "rb").read(), PNG)
        self.assertEqual(open(full + ".bak", "rb").read(), serve.PNG_MAGIC + b"orig")
        serve.save_png(self.rel, serve.PNG_MAGIC + b"v3", self.d)
        self.assertEqual(open(full + ".bak", "rb").read(), serve.PNG_MAGIC + b"orig")

    def test_list(self):
        open(os.path.join(self.d, self.rel), "wb").write(PNG)
        os.makedirs(os.path.join(self.d, "M", "bin"))
        open(os.path.join(self.d, "M", "bin", "z.png"), "wb").write(PNG)
        self.assertEqual(serve.list_pngs(self.d), [self.rel])


if __name__ == "__main__":
    unittest.main()
