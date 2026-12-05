"""Component API tests. Everything runs on a temp copy of tools/cover; committed assets are never written
(a hash of the real assets tree is compared before/after)."""
import hashlib, http.client, json, os, shutil, sys, tempfile, threading, unittest
from http.server import ThreadingHTTPServer
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import components as comp
import serve

REAL = comp.COVER_DIR
REPO = os.path.realpath(os.path.join(REAL, "..", ".."))
HAVE_FONT = comp.font_status()["ok"]
HAVE_RASTER = bool(shutil.which("inkscape") and shutil.which("magick"))
if HAVE_FONT:
    os.environ["COVER_FONT_PATH"] = comp.cover_text.find_font()   # temp copies do not get the font file


def tree_hash(root):
    h = hashlib.sha256()
    for dp, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d != "__pycache__")
        for f in sorted(files):
            p = os.path.join(dp, f)
            h.update(p.encode())
            h.update(open(p, "rb").read())
    return h.hexdigest()


def make_env():
    tmp = os.path.realpath(tempfile.mkdtemp(prefix="pe-test-"))
    cdir = os.path.join(tmp, "tools", "cover")
    shutil.copytree(REAL, cdir, ignore=shutil.ignore_patterns("font", "__pycache__", "tests", "*.bak"))
    for c, info in comp.Env().covers().items():
        os.makedirs(os.path.join(tmp, info["mod"], "nexus"))
    return tmp, comp.Env(tmp, cdir)


def committed_svg(env, cover):
    return open(os.path.join(REPO, env.covers()[cover]["mod"], "nexus", "cover.svg")).read()


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.before = (tree_hash(os.path.join(REAL, "assets")), tree_hash(os.path.join(REPO, "DodgeRoll")))

    @classmethod
    def tearDownClass(cls):
        after = (tree_hash(os.path.join(REAL, "assets")), tree_hash(os.path.join(REPO, "DodgeRoll")))
        assert cls.before == after, "tests modified committed files"

    def setUp(self):
        self.tmp, self.env = make_env()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def post_data(self, cover, cid, mutate=None):
        d = comp.get_component(self.env, cover, cid)
        keys = [k for k, _ in d["palette"]]
        cells = [keys[i] if i >= 0 else None for i in d["cells"]]
        if mutate:
            mutate(cells, d)
        return {"w": d["w"], "h": d["h"], "cells": cells}


@unittest.skipUnless(HAVE_FONT, "cover font missing")
class Components(Base):
    def test_list_has_all_covers_and_native_flags(self):
        items = comp.list_components(self.env)
        self.assertEqual({i["cover"] for i in items}, {"coop", "action", "storm", "speed"})
        lantern = next(i for i in items if i["id"] == "lantern")
        self.assertTrue(lantern["native"]); self.assertEqual(lantern["affects"], ["action"])
        self.assertFalse(next(i for i in items if i["id"] == "wall")["native"])

    def test_unedited_prop_roundtrip_reproduces_committed_svg(self):
        r = comp.save(self.env, "action", "lantern", self.post_data("action", "lantern"), rasterize=False)
        self.assertTrue(r["ok"], r)
        svg = open(os.path.join(self.tmp, "DodgeRoll/nexus/cover.svg")).read()
        self.assertEqual(svg, committed_svg(self.env, "action"))

    def test_unedited_bake_of_effect_reproduces_committed_svg(self):
        r = comp.save(self.env, "action", "wall", self.post_data("action", "wall"), rasterize=False)
        self.assertTrue(r["ok"] and r["baked"] and [x["cover"] for x in r["regenerated"]] == ["action"], r)
        man = comp.manifest_of(self.env, "action")
        wall = next(a for a in man["assets"] if a["id"] == "wall")
        self.assertEqual((wall["type"], wall["file"]), ("layer", "layers/wall.json"))
        self.assertTrue(os.path.exists(os.path.join(self.env.assets, "action", "manifest.json.bak")))
        self.assertTrue(os.path.exists(os.path.join(self.env.assets, "action", "effects", "wall.py")))
        svg = open(os.path.join(self.tmp, "DodgeRoll/nexus/cover.svg")).read()
        self.assertEqual(svg, committed_svg(self.env, "action"))

    def test_edit_changes_svg_and_bak_is_one_time(self):
        def paint(cells, d): cells[next(n for n, c in enumerate(cells) if c not in (None, "white"))] = "white"
        spec_path = os.path.join(self.env.assets, "action/props/lantern.json")
        orig = open(spec_path).read()
        comp.save(self.env, "action", "lantern", self.post_data("action", "lantern", paint), rasterize=False)
        self.assertNotEqual(open(spec_path).read(), orig)
        self.assertEqual(open(spec_path + ".bak").read(), orig)
        comp.save(self.env, "action", "lantern", self.post_data("action", "lantern"), rasterize=False)
        self.assertEqual(open(spec_path + ".bak").read(), orig)
        self.assertNotEqual(open(os.path.join(self.tmp, "DodgeRoll/nexus/cover.svg")).read(), committed_svg(self.env, "action"))

    @unittest.skipUnless(HAVE_RASTER, "inkscape/magick missing")
    def test_save_writes_png_too(self):
        r = comp.save(self.env, "action", "lantern", self.post_data("action", "lantern"))
        self.assertTrue(r["ok"], r)
        png = open(os.path.join(self.tmp, "DodgeRoll/nexus/cover.png"), "rb").read()
        self.assertTrue(png.startswith(serve.PNG_MAGIC))

    def test_bad_formats_rejected_and_nothing_written(self):
        good = self.post_data("action", "lantern")
        before = tree_hash(self.env.assets)
        cases = [{**good, "cells": good["cells"][:-1]}, {**good, "w": good["w"] + 1},
                 {**good, "cells": ["nope"] + good["cells"][1:]}, {**good, "cells": [5] * len(good["cells"])},
                 {"w": "x", "h": 1, "cells": []}, [], {**good, "w": 0, "h": 0, "cells": []}]
        for bad in cases:
            with self.assertRaises(comp.ApiError) as cm:
                comp.save(self.env, "action", "lantern", bad, rasterize=False)
            self.assertEqual(cm.exception.code, 400)
        big = self.post_data("action", "wall")
        big = {**big, "w": 100, "h": 100, "cells": [None] * 10000}
        with self.assertRaises(comp.ApiError):
            comp.save(self.env, "action", "wall", big, rasterize=False)   # effect needs 256x144
        self.assertEqual(before, tree_hash(self.env.assets))

    def test_trial_compile_failure_writes_nothing(self):
        d = self.post_data("action", "lantern")
        wide = {"w": 250, "h": 10, "cells": ["ink"] * 2500}   # sprite would leave the canvas
        before = tree_hash(self.env.assets)
        with self.assertRaises(comp.ApiError) as cm:
            comp.save(self.env, "action", "lantern", wide, rasterize=False)
        self.assertEqual(cm.exception.code, 422)
        self.assertEqual(before, tree_hash(self.env.assets))

    def test_unknown_and_traversal_ids(self):
        for cover, cid in [("../x", "a"), ("action", "../../etc"), ("nope", "a"), ("action", "nope")]:
            with self.assertRaises(comp.ApiError) as cm:
                comp.get_component(self.env, cover, cid)
            self.assertEqual(cm.exception.code, 404)

    def test_manifest_file_escaping_assets_root_rejected(self):
        mp = os.path.join(self.env.assets, "action", "manifest.json")
        m = json.load(open(mp)); m["assets"][1]["file"] = "../../../../etc/passwd"
        json.dump(m, open(mp, "w"))
        with self.assertRaises(comp.ApiError) as cm:
            comp.get_component(self.env, "action", "lantern")
        self.assertEqual(cm.exception.code, 400)

    def test_preview_returns_svg_without_writing(self):
        before = tree_hash(self.tmp)
        svg = comp.preview(self.env, "action", "lantern", self.post_data("action", "lantern"))
        self.assertTrue(svg.startswith("<svg")); self.assertEqual(before, tree_hash(self.tmp))

    def test_shared_component_regenerates_all_affected(self):
        m2 = os.path.join(self.env.assets, "speed", "manifest.json")
        m = json.load(open(m2)); m["assets"].append({"id": "flame2", "type": "prop", "file": "../action/props/lantern.json"})
        json.dump(m, open(m2, "w"))
        self.assertEqual(sorted(comp.list_components(self.env)[0]["affects"]) and
                         next(i for i in comp.list_components(self.env) if i["id"] == "lantern" and i["cover"] == "action")["affects"],
                         ["action", "speed"])


@unittest.skipUnless(HAVE_FONT, "cover font missing")
class Glyphs(unittest.TestCase):
    def test_per_char_bitmaps_equal_whole_string_raster(self):
        for s in ["Player 2 joins", "Dodge Roll", "Go! ,.y"]:
            g = comp.glyphs(s)
            union = sorted([x + c["dx"], y] for c in g["chars"] for x, y in c["pts"])
            self.assertEqual(union, g["whole"], s)

    def test_missing_font_is_graceful(self):
        old = os.environ.get("COVER_FONT_PATH"), os.environ.get("HOME")
        try:
            os.environ["COVER_FONT_PATH"] = ""
            real_find = comp.cover_text.HERE
            comp.cover_text.HERE = "/nonexistent"
            os.environ["HOME"] = "/nonexistent"
            self.assertFalse(comp.font_status()["ok"])
            with self.assertRaises(comp.ApiError) as cm:
                comp.glyphs("a")
            self.assertEqual(cm.exception.code, 503)
        finally:
            comp.cover_text.HERE = real_find
            os.environ["COVER_FONT_PATH"] = old[0] or ""
            if old[0] is None: del os.environ["COVER_FONT_PATH"]
            os.environ["HOME"] = old[1]


@unittest.skipUnless(HAVE_FONT, "cover font missing")
class Http(Base):
    def setUp(self):
        super().setUp()
        serve.Handler.env = self.env
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), serve.Handler)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.addCleanup(self.srv.shutdown)

    def req(self, method, path, body=None, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", self.srv.server_address[1])
        c.request(method, path, body=json.dumps(body) if body is not None else None, headers=headers or {})
        r = c.getresponse()
        return r.status, r.read()

    def test_http_traversal_and_bad_origin(self):
        self.assertEqual(self.req("GET", "/api/component?cover=../..&id=x")[0], 404)
        self.assertEqual(self.req("GET", "/api/component?cover=action&id=../../x")[0], 404)
        self.assertEqual(self.req("GET", "/api/cover?cover=../..")[0], 404)
        d = self.post_data("action", "lantern")
        self.assertEqual(self.req("POST", "/api/component?cover=action&id=lantern", d, {"Origin": "http://evil.example"})[0], 403)
        self.assertEqual(self.req("POST", "/api/component?cover=action&id=lantern", {"w": 1})[0], 400)

    def test_http_save_roundtrip_and_glyphs(self):
        d = self.post_data("action", "lantern")
        st, body = self.req("POST", "/api/component?cover=action&id=lantern", d)
        self.assertEqual(st, 200, body)
        self.assertTrue(json.loads(body)["ok"] or not HAVE_RASTER)
        st, body = self.req("GET", "/api/glyphs?text=Hi")
        self.assertEqual(st, 200); self.assertEqual(len(json.loads(body)["chars"]), 2)
        self.assertEqual(self.req("GET", "/api/glyphs?text=")[0], 400)


@unittest.skipUnless(HAVE_FONT, "cover font missing")
class LayerOrder(Base):
    def ids(self, cover="action"):
        return [a["id"] for a in comp.manifest_of(self.env, cover)["assets"]]

    def mtext(self, cover="action"):
        return open(os.path.join(self.env.assets, cover, "manifest.json")).read()

    def test_bad_orders_rejected_and_nothing_written(self):
        ids = self.ids()
        before = tree_hash(self.tmp)
        bad = [ids[:-1], ids + [ids[0]], ids[:-1] + [ids[0]], ids[:-1] + ["nope"], [], "x", None,
               ids[:-1] + [1], ids[:-1] + ["../../x"]]
        for order in bad:
            with self.assertRaises(comp.ApiError, msg=str(order)) as cm:
                comp.save_order(self.env, "action", order, rasterize=False)
            self.assertEqual(cm.exception.code, 400)
        with self.assertRaises(comp.ApiError):
            comp.preview_order(self.env, "action", ids, ["nope"])
        with self.assertRaises(comp.ApiError) as cm:
            comp.save_order(self.env, "../x", ids, rasterize=False)
        self.assertEqual(cm.exception.code, 404)
        self.assertEqual(before, tree_hash(self.tmp))

    def test_save_changes_only_order_and_backs_up_once(self):
        old_text = self.mtext()
        old = json.loads(old_text)
        order = self.ids()[::-1]
        before_other = {p: open(p, "rb").read() for p in
                        (os.path.join(dp, f) for dp, _, fs in os.walk(self.env.assets) for f in fs)
                        if not p.endswith("action/manifest.json")}
        r = comp.save_order(self.env, "action", order, rasterize=False)
        self.assertTrue(r["ok"] and r["changed"], r)
        new = json.loads(self.mtext())
        self.assertEqual([a["id"] for a in new["assets"]], order)
        self.assertEqual({k: v for k, v in new.items() if k != "assets"}, {k: v for k, v in old.items() if k != "assets"})
        self.assertEqual(list(new), list(old))
        self.assertEqual(sorted(json.dumps(a, sort_keys=True) for a in new["assets"]),
                         sorted(json.dumps(a, sort_keys=True) for a in old["assets"]))
        self.assertEqual(len(self.mtext()), len(old_text))      # formatting kept: only elements moved
        bak = os.path.join(self.env.assets, "action", "manifest.json.bak")
        self.assertEqual(open(bak).read(), old_text)
        comp.save_order(self.env, "action", self.ids()[::-1], rasterize=False)
        self.assertEqual(open(bak).read(), old_text)             # .bak is one-time
        for p, data in before_other.items():                    # nothing else under assets changed (besides new .bak)
            if os.path.exists(p):
                self.assertEqual(open(p, "rb").read(), data, p)

    def test_reorder_and_back_reproduces_committed_svg_and_manifest(self):
        for cover in ("action", "storm"):
            orig = self.mtext(cover)
            order = self.ids(cover)
            swapped = [order[-1]] + order[1:-1] + [order[0]]   # first and last always overlap
            comp.save_order(self.env, cover, swapped, rasterize=False)
            mod = self.env.covers()[cover]["mod"]
            self.assertNotEqual(open(os.path.join(self.tmp, mod, "nexus/cover.svg")).read(), committed_svg(self.env, cover))
            comp.save_order(self.env, cover, order, rasterize=False)
            self.assertEqual(self.mtext(cover), orig)
            self.assertEqual(open(os.path.join(self.tmp, mod, "nexus/cover.svg")).read(), committed_svg(self.env, cover))

    def test_order_is_per_cover(self):
        other = self.mtext("storm")
        comp.save_order(self.env, "action", self.ids()[::-1], rasterize=False)
        self.assertEqual(self.mtext("storm"), other)

    def test_unchanged_order_writes_nothing(self):
        before = tree_hash(self.tmp)
        r = comp.save_order(self.env, "action", self.ids(), rasterize=False)
        self.assertFalse(r["changed"]); self.assertEqual(before, tree_hash(self.tmp))

    def test_compile_failure_writes_nothing(self):
        # an effect that reads pixels placed by an earlier asset can fail in a new order; simulate with a broken asset
        mp = os.path.join(self.env.assets, "action", "layers")
        mpath = os.path.join(self.env.assets, "action", "manifest.json")
        m = json.load(open(mpath)); m["assets"].append({"id": "bad", "type": "layer", "file": "layers/bad.json"})
        json.dump(m, open(mpath, "w"), indent=1)
        os.makedirs(mp, exist_ok=True)
        json.dump({"ops": [{"op": "rect", "x": 0, "y": 0, "w": 1, "h": 1, "c": "no_such_colour"}]}, open(os.path.join(mp, "bad.json"), "w"))
        before = tree_hash(self.tmp)
        with self.assertRaises(comp.ApiError) as cm:
            comp.save_order(self.env, "action", [self.ids()[1], self.ids()[0]] + self.ids()[2:], rasterize=False)
        self.assertEqual(cm.exception.code, 422)
        self.assertEqual(before, tree_hash(self.tmp))

    def test_preview_order_and_hidden_write_nothing(self):
        before = tree_hash(self.tmp)
        ids = self.ids()
        svg = comp.preview_order(self.env, "action", ids)
        self.assertEqual(svg, committed_svg(self.env, "action"))
        hid = comp.preview_order(self.env, "action", ids, [ids[1]])
        self.assertNotEqual(hid, svg)
        self.assertNotEqual(comp.preview_order(self.env, "action", ids[::-1]), svg)
        self.assertEqual(before, tree_hash(self.tmp))

    def test_layers_info_runs_cover_each_asset_alone(self):
        d = comp.layers_info(self.env, "action")
        self.assertEqual([a["id"] for a in d["assets"]], self.ids())
        lantern = next(a for a in d["assets"] if a["id"] == "lantern")
        got = comp.get_component(self.env, "action", "lantern")
        n = sum(1 for c in got["cells"] if c >= 0)
        self.assertGreaterEqual(sum(r[2] for r in lantern["runs"]), n)   # alone paints at least what survives in the composite
        self.assertTrue(all(not a["error"] for a in d["assets"]), [a["error"] for a in d["assets"]])

    def test_reorder_text_preserves_hand_formatting(self):
        t = '{"name":"x",\n "assets": [ {"id":"a","type":"prop"},\n\t{"id": "b", "type": "x"} ,{"id":"c"}], "z": 1}'
        n = comp.reorder_manifest_text(t, ["c", "a", "b"])
        self.assertEqual(n, '{"name":"x",\n "assets": [ {"id":"c"},\n\t{"id":"a","type":"prop"} ,{"id": "b", "type": "x"}], "z": 1}')


@unittest.skipUnless(HAVE_FONT, "cover font missing")
class LayerHttp(Base):
    def setUp(self):
        super().setUp()
        serve.Handler.env = self.env
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), serve.Handler)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.addCleanup(self.srv.shutdown)

    def req(self, method, path, body=None, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", self.srv.server_address[1])
        c.request(method, path, body=json.dumps(body) if body is not None else None, headers=headers or {})
        r = c.getresponse()
        return r.status, r.read()

    def test_endpoints_origin_and_validation(self):
        ids = [a["id"] for a in comp.manifest_of(self.env, "action")["assets"]]
        st, body = self.req("GET", "/api/layers?cover=action")
        self.assertEqual(st, 200); self.assertEqual([a["id"] for a in json.loads(body)["assets"]], ids)
        self.assertEqual(self.req("GET", "/api/layers?cover=../..")[0], 404)
        before = tree_hash(self.tmp)
        for route in ("/api/layers/order", "/api/layers/preview"):
            self.assertEqual(self.req("POST", route + "?cover=action", {"order": ids[::-1]}, {"Origin": "http://evil.example"})[0], 403)
            self.assertEqual(self.req("POST", route + "?cover=action", {"order": ids[:-1]})[0], 400)
            self.assertEqual(self.req("POST", route + "?cover=action", {"order": ids + ids})[0], 400)
            self.assertEqual(self.req("POST", route + "?cover=action", [])[0], 400)
            self.assertEqual(self.req("POST", route + "?cover=nope", {"order": ids})[0], 404)
        self.assertEqual(before, tree_hash(self.tmp))
        st, body = self.req("POST", "/api/layers/preview?cover=action", {"order": ids[::-1], "hidden": [ids[0]]})
        self.assertEqual(st, 200); self.assertTrue(json.loads(body)["svg"].startswith("<svg"))
        self.assertEqual(before, tree_hash(self.tmp))
        st, body = self.req("POST", "/api/layers/order?cover=action", {"order": ids[::-1]})
        self.assertEqual(st, 200, body)
        self.assertEqual([a["id"] for a in comp.manifest_of(self.env, "action")["assets"]], ids[::-1])


if __name__ == "__main__":
    unittest.main()
