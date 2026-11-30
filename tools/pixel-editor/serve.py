#!/usr/bin/env python3
"""Local pixel editor server (stdlib only, 127.0.0.1 only).

Run: python3 tools/pixel-editor/serve.py [--port N] [--no-open]
API:
  GET  /api/list            -> {"files": ["Mod/nexus/cover.png", ...]}
  GET  /api/file?path=REL   -> PNG bytes
  POST /api/file?path=REL   -> body = PNG bytes; writes REL.bak first if absent
Cover components (see components.py):
  GET  /api/components                      -> list of every asset of every cover (+ affected covers)
  GET  /api/component?cover=C&id=ID         -> palette indexes of the component (and context)
  POST /api/component?cover=C&id=ID         -> JSON {w,h,cells}: validate, trial-compile, write, regenerate svg+png
  POST /api/preview?cover=C&id=ID           -> same body; returns the candidate cover.svg, writes nothing
  POST /api/regenerate?cover=C              -> rebuild cover.svg + cover.png from the current assets
  GET  /api/layers?cover=C                  -> assets in draw order + what each paints alone (runs), palette
  POST /api/layers/preview?cover=C          -> {order,hidden}: candidate cover.svg, writes nothing
  POST /api/layers/order?cover=C            -> {order}: validate, trial-compile, write manifest order, regenerate
  GET  /api/cover?cover=C                   -> the cover's committed cover.png
  GET  /api/glyphs?text=T                   -> per-character bitmaps from the cover font (503 if font missing)
  GET  /api/presets, /api/font              -> cover text presets, font availability
"""
import argparse
import json
import os
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

import components as comp

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.realpath(os.path.join(HERE, "..", ".."))
EXCLUDE = {"node_modules", ".git", "bin", "obj", "dist", "__pycache__"}
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
MAX_BODY = 64 * 1024 * 1024


def list_pngs(root=ROOT):
    out = []
    for dirpath, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in EXCLUDE]
        rel_dir = os.path.relpath(dirpath, root).replace(os.sep, "/")
        parts = [] if rel_dir == "." else rel_dir.split("/")
        in_nexus = len(parts) == 2 and parts[1] == "nexus"
        in_cover = parts[:2] == ["tools", "cover"]
        if not (in_nexus or in_cover):
            continue
        for f in files:
            if f.lower().endswith(".png"):
                out.append("/".join(parts + [f]))
    return sorted(out)


def resolve(rel, root=ROOT):
    """Return absolute path inside root ending in .png, or None."""
    if not rel or "\0" in rel or not rel.lower().endswith(".png"):
        return None
    full = os.path.realpath(os.path.join(root, rel))
    if os.path.commonpath([full, root]) != root:
        return None
    if any(p in EXCLUDE for p in os.path.relpath(full, root).split(os.sep)):
        return None
    return full


def save_png(rel, data, root=ROOT):
    """Returns (status, message)."""
    full = resolve(rel, root)
    if full is None:
        return 400, "invalid path"
    if not data.startswith(PNG_MAGIC):
        return 400, "body is not a PNG"
    os.makedirs(os.path.dirname(full), exist_ok=True)
    bak = full + ".bak"
    if os.path.exists(full) and not os.path.exists(bak):
        with open(full, "rb") as s, open(bak, "wb") as d:
            d.write(s.read())
    tmp = full + ".tmp"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, full)
    return 200, "saved"


class Handler(BaseHTTPRequestHandler):
    server_version = "PixelEditor"

    def _send(self, code, body=b"", ctype="text/plain; charset=utf-8"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    env = comp.Env()

    def _path(self):
        u = urlparse(self.path)
        self.q = {k: v[0] for k, v in parse_qs(u.query).items()}
        return u.path, self.q.get("path", "")

    def _json(self, code, obj):
        self._send(code, json.dumps(obj).encode(), "application/json")

    def _api(self, fn):
        try:
            self._json(200, fn())
        except comp.ApiError as e:
            self._json(e.code, {"ok": False, "error": e.msg, "log": e.log})
        except (KeyError, ValueError, OSError) as e:
            self._json(400, {"ok": False, "error": f"{type(e).__name__}: {e}", "log": ""})

    def do_GET(self):
        route, rel = self._path()
        if route in ("/", "/index.html"):
            with open(os.path.join(HERE, "index.html"), "rb") as f:
                return self._send(200, f.read(), "text/html; charset=utf-8")
        if route == "/api/list":
            return self._send(200, json.dumps({"files": list_pngs()}).encode(), "application/json")
        if route == "/api/file":
            full = resolve(rel)
            if full is None or not os.path.isfile(full):
                return self._send(404, b"not found")
            with open(full, "rb") as f:
                return self._send(200, f.read(), "image/png")
        q, env = self.q, self.env
        if route == "/api/components":
            return self._api(lambda: {"components": comp.list_components(env), "font": comp.font_status()})
        if route == "/api/component":
            return self._api(lambda: comp.get_component(env, q.get("cover", ""), q.get("id", "")))
        if route == "/api/glyphs":
            return self._api(lambda: comp.glyphs(q.get("text", "")))
        if route == "/api/presets":
            return self._api(comp.presets)
        if route == "/api/font":
            return self._api(comp.font_status)
        if route == "/api/layers":
            return self._api(lambda: comp.layers_info(env, q.get("cover", "")))
        if route == "/api/cover":
            if q.get("cover", "") not in env.covers():
                return self._send(404, b"not found")
            p = os.path.join(env.repo, env.covers()[q["cover"]]["mod"], "nexus", "cover.png")
            if not os.path.isfile(p):
                return self._send(404, b"not found")
            with open(p, "rb") as f:
                return self._send(200, f.read(), "image/png")
        self._send(404, b"not found")

    def _body(self):
        try:
            n = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            n = -1
        if n <= 0 or n > MAX_BODY:
            return None
        return self.rfile.read(n)

    def do_POST(self):
        route, rel = self._path()
        q, env = self.q, self.env
        if route in ("/api/component", "/api/preview", "/api/regenerate", "/api/layers/preview", "/api/layers/order"):
            origin, host = self.headers.get("Origin"), self.headers.get("Host", "")
            if origin and urlparse(origin).netloc != host:
                return self._send(403, b"bad origin")
            if route == "/api/regenerate":
                def run():
                    if q.get("cover", "") not in env.covers():
                        raise comp.ApiError(404, "unknown cover")
                    return comp.regenerate(env, q["cover"])
                return self._api(run)
            raw = self._body()
            if raw is None:
                return self._json(400, {"ok": False, "error": "bad length", "log": ""})
            try:
                data = json.loads(raw)
            except ValueError:
                return self._json(400, {"ok": False, "error": "body is not JSON", "log": ""})
            if route == "/api/layers/preview":
                def lp():
                    if not isinstance(data, dict):
                        raise comp.ApiError(400, "body must be a JSON object")
                    return {"svg": comp.preview_order(env, q.get("cover", ""), data.get("order"), data.get("hidden") or [])}
                return self._api(lp)
            if route == "/api/layers/order":
                def lo():
                    if not isinstance(data, dict):
                        raise comp.ApiError(400, "body must be a JSON object")
                    return comp.save_order(env, q.get("cover", ""), data.get("order"))
                return self._api(lo)
            fn = comp.save if route == "/api/component" else None
            if fn:
                return self._api(lambda: fn(env, q.get("cover", ""), q.get("id", ""), data))
            return self._api(lambda: {"svg": comp.preview(env, q.get("cover", ""), q.get("id", ""), data)})
        if route != "/api/file":
            return self._send(404, b"not found")
        # Reject cross-site form posts: browsers send Origin on POST.
        origin = self.headers.get("Origin")
        host = self.headers.get("Host", "")
        if origin and urlparse(origin).netloc != host:
            return self._send(403, b"bad origin")
        try:
            n = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            n = -1
        if n <= 0 or n > MAX_BODY:
            return self._send(400, b"bad length")
        code, msg = save_png(rel, self.rfile.read(n))
        self._send(code, msg.encode())

    def log_message(self, fmt, *args):
        pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--no-open", action="store_true")
    ap.add_argument("--repo", help="repo root to serve/edit instead of this one (e.g. a scratch copy)")
    a = ap.parse_args()
    if a.repo:
        repo = os.path.realpath(a.repo)
        Handler.env = comp.Env(repo, os.path.join(repo, "tools", "cover"))
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), Handler)
    url = f"http://localhost:{srv.server_address[1]}"
    print(f"Pixel editor at {url} (Ctrl+C to stop)")
    if not a.no_open:
        threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
