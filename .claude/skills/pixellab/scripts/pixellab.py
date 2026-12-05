#!/usr/bin/env python3
"""PixelLab REST API v2 client (https://api.pixellab.ai/v2/docs).

Commands:
  balance                          show credits / generations left
  endpoints [FILTER]               list endpoints from the OpenAPI spec
  describe PATH [--method M]       show an endpoint's request fields and response
  call PATH [BODY] [options]       POST (or --method) an endpoint, wait for the job, save images
  job JOB_ID [-o DIR]              poll an existing background job and save its images

BODY is JSON (inline, or @file.json). Inside BODY, string values are expanded:
  "@image:path.png"   -> {"type": "base64", "base64": "<data>", "format": "png"}
  "@size:path.png"    -> {"width": W, "height": H} of that image
  "@width:path.png"   -> W   (integer)
  "@height:path.png"  -> H   (integer)
--set key.sub=value overrides fields (value parsed as JSON, else string).

The API key is read from $PIXEL_LAB_KEY (falling back to a login shell's value).
"""
from __future__ import annotations

import argparse
import base64
import io
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

BASE = "https://api.pixellab.ai/v2"
SPEC_URL = BASE + "/openapi.json"
CACHE = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "pixellab" / "openapi.json"
SPEC_MAX_AGE = 7 * 86400


# ---------------------------------------------------------------- auth / http

def api_key() -> str:
    key = os.environ.get("PIXEL_LAB_KEY", "").strip()
    if not key:
        try:
            key = subprocess.run(["bash", "-lc", 'printf %s "$PIXEL_LAB_KEY"'],
                                 capture_output=True, text=True, timeout=20).stdout.strip()
        except Exception:
            key = ""
    if not key:
        sys.exit("error: PIXEL_LAB_KEY is not set (export it, e.g. in ~/.bash_profile)")
    return key


def request(method: str, url: str, body=None, auth=True, raw=False):
    if not url.startswith("http"):
        url = BASE + ("" if url.startswith("/") else "/") + url
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("User-Agent", "pixellab-cli")
    if data is not None:
        req.add_header("Content-Type", "application/json")
    if auth:
        req.add_header("Authorization", "Bearer " + api_key())
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            payload = r.read()
            ctype = r.headers.get("Content-Type", "")
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")
        try:
            detail = json.dumps(json.loads(detail), indent=2)
        except ValueError:
            pass
        sys.exit(f"error: HTTP {e.code} {method} {url}\n{detail[:4000]}")
    if raw:
        return payload, ctype
    if "json" in ctype:
        return json.loads(payload)
    return payload, ctype


# ---------------------------------------------------------------- spec

def load_spec(refresh=False) -> dict:
    if refresh or not CACHE.exists() or time.time() - CACHE.stat().st_mtime > SPEC_MAX_AGE:
        payload, _ = request("GET", SPEC_URL, auth=False, raw=True)
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        CACHE.write_bytes(payload)
    return json.loads(CACHE.read_text())


def type_str(s: dict) -> str:
    if "$ref" in s:
        return s["$ref"].rsplit("/", 1)[-1]
    if "anyOf" in s:
        return " | ".join(type_str(x) for x in s["anyOf"])
    if "enum" in s:
        return "enum" + json.dumps(s["enum"])
    if "const" in s:
        return json.dumps(s["const"])
    if s.get("type") == "array":
        return f"[{type_str(s.get('items', {}))}]"
    return s.get("type", "any")


def refs_in(s: dict) -> list[str]:
    out = []
    if "$ref" in s:
        out.append(s["$ref"].rsplit("/", 1)[-1])
    for k in ("anyOf", "oneOf", "allOf"):
        for x in s.get(k, []):
            out += refs_in(x)
    if "items" in s:
        out += refs_in(s["items"])
    return out


def print_schema(schemas: dict, name: str, indent: str, depth: int, seen: set):
    s = schemas.get(name, {})
    if "enum" in s:
        print(f"{indent}enum: {json.dumps(s['enum'])}")
        return
    req = set(s.get("required", []))
    for k, v in s.get("properties", {}).items():
        extra = []
        for key in ("default", "minimum", "maximum", "exclusiveMinimum", "maxLength"):
            if key in v:
                extra.append(f"{key}={json.dumps(v[key])}")
        desc = " ".join((v.get("description") or "").split())
        print(f"{indent}{k}{' (required)' if k in req else ''}: {type_str(v)}"
              f"{'  [' + ', '.join(extra) + ']' if extra else ''}{'  -- ' + desc if desc else ''}")
        if depth > 0:
            for r in refs_in(v):
                if r not in seen and r not in ("Base64Image", "Usage"):
                    seen.add(r)
                    print_schema(schemas, r, indent + "    ", depth - 1, seen)


def cmd_endpoints(args):
    spec = load_spec(args.refresh)
    f = (args.filter or "").lower()
    for p, ops in spec["paths"].items():
        for m, o in ops.items():
            line = f"{m.upper():6} {p}  - {o.get('summary', '')}"
            if f in line.lower():
                print(line)


def cmd_describe(args):
    spec = load_spec(args.refresh)
    path = "/" + args.path.lstrip("/")
    ops = spec["paths"].get(path)
    if not ops:
        sys.exit(f"error: unknown path {path} (see `endpoints`)")
    schemas = spec["components"]["schemas"]
    for m, o in ops.items():
        if args.method and m.lower() != args.method.lower():
            continue
        print(f"=== {m.upper()} {path}  - {o.get('summary', '')}\n")
        print((o.get("description") or "").strip(), "\n")
        for prm in o.get("parameters", []):
            print(f"param ({prm.get('in')}) {prm['name']}: {type_str(prm.get('schema', {}))}")
        for ct, c in o.get("requestBody", {}).get("content", {}).items():
            ref = c["schema"].get("$ref")
            print(f"body ({ct}): {ref.rsplit('/', 1)[-1] if ref else type_str(c['schema'])}")
            if ref:
                print_schema(schemas, ref.rsplit("/", 1)[-1], "  ", 2, set())
        for code, r in o.get("responses", {}).items():
            for ct, c in r.get("content", {}).items():
                print(f"response {code} ({ct}): {type_str(c.get('schema', {}))}")
        print()


# ---------------------------------------------------------------- body building

def image_size(path: str) -> tuple[int, int]:
    from PIL import Image
    with Image.open(path) as im:
        return im.size


def image_b64(path: str) -> dict:
    p = Path(path)
    fmt = (p.suffix.lstrip(".").lower() or "png").replace("jpg", "jpeg")
    return {"type": "base64", "base64": base64.b64encode(p.read_bytes()).decode(), "format": fmt}


def expand(v):
    if isinstance(v, dict):
        return {k: expand(x) for k, x in v.items()}
    if isinstance(v, list):
        return [expand(x) for x in v]
    if isinstance(v, str):
        m = re.fullmatch(r"@(image|size|width|height):(.+)", v)
        if m:
            kind, path = m.groups()
            path = os.path.expanduser(path)
            if kind == "image":
                return image_b64(path)
            w, h = image_size(path)
            return {"size": {"width": w, "height": h}, "width": w, "height": h}[kind]
    return v


def set_path(body: dict, dotted: str, value):
    cur = body
    parts = dotted.split(".")
    for part in parts[:-1]:
        cur = cur.setdefault(part, {})
    cur[parts[-1]] = value


def build_body(args) -> dict | None:
    body = None
    if args.body:
        text = Path(args.body[1:]).read_text() if args.body.startswith("@") and not args.body.startswith("@image:") else args.body
        body = json.loads(text)
    for item in args.set or []:
        key, _, val = item.partition("=")
        try:
            parsed = json.loads(val)
        except ValueError:
            parsed = val
        if body is None:
            body = {}
        set_path(body, key, parsed)
    return expand(body) if body is not None else None


# ---------------------------------------------------------------- output

def redact(v):
    """Copy of a response with base64 payloads shortened, for printing."""
    if isinstance(v, dict):
        return {k: (f"<{len(x)} chars base64>" if k == "base64" and isinstance(x, str) else redact(x))
                for k, x in v.items()}
    if isinstance(v, list):
        return [redact(x) for x in v]
    if isinstance(v, str) and len(v) > 300 and re.fullmatch(r"(data:[^,]+,)?[A-Za-z0-9+/=\s]+", v[:400]):
        return f"<{len(v)} chars base64>"
    return v


def decode_b64(s: str) -> bytes | None:
    if s.startswith("data:"):
        s = s.split(",", 1)[1]
    try:
        return base64.b64decode(s, validate=False)
    except Exception:
        return None


def ext_for(data: bytes) -> str | None:
    if data.startswith(b"\x89PNG"):
        return "png"
    if data.startswith(b"\xff\xd8"):
        return "jpg"
    if data.startswith(b"GIF8"):
        return "gif"
    if data.startswith(b"PK"):
        return "zip"
    if data[:4] == b"RIFF":
        return "wav" if data[8:12] == b"WAVE" else "webp"
    return None


def collect(v, trail="", found=None):
    """Find (name, bytes-or-url) for every image in a response."""
    if found is None:
        found = []
    if isinstance(v, dict):
        if isinstance(v.get("base64"), str):
            data = decode_b64(v["base64"])
            if data:
                found.append((trail or "image", data))
            return found
        for k, x in v.items():
            collect(x, f"{trail}.{k}" if trail else k, found)
    elif isinstance(v, list):
        for i, x in enumerate(v):
            collect(x, f"{trail}_{i}", found)
    elif isinstance(v, str):
        if re.match(r"https?://\S+\.(png|gif|jpe?g|webp|zip)(\?\S*)?$", v, re.I) or \
                (trail.split(".")[-1].endswith(("url", "_url")) and v.startswith("http")):
            found.append((trail, v))
        elif len(v) > 200:
            data = decode_b64(v)
            if data and ext_for(data):
                found.append((trail, data))
    return found


def save_outputs(resp, outdir: Path, prefix: str) -> list[Path]:
    outdir.mkdir(parents=True, exist_ok=True)
    saved, seen_urls = [], set()
    for name, item in collect(resp):
        if isinstance(item, str):
            if item in seen_urls:
                continue
            seen_urls.add(item)
            try:
                data, _ = request("GET", item, auth="pixellab.ai" in item, raw=True)
            except SystemExit as e:
                print(f"warning: could not download {item}: {e}", file=sys.stderr)
                continue
        else:
            data = item
        ext = ext_for(data) or "bin"
        safe = re.sub(r"[^A-Za-z0-9_.-]+", "_", name).strip("._") or "image"
        path = outdir / f"{prefix}{safe}.{ext}"
        n = 1
        while path.exists():
            path = outdir / f"{prefix}{safe}-{n}.{ext}"
            n += 1
        path.write_bytes(data)
        saved.append(path)
    # Same picture is often returned twice (base64 + url): drop byte-identical duplicates.
    uniq, hashes = [], {}
    for p in saved:
        b = p.read_bytes()
        if b in hashes:
            p.unlink()
        else:
            hashes[b] = p
            uniq.append(p)
    return uniq


def describe_image(p: Path) -> str:
    try:
        from PIL import Image
        with Image.open(p) as im:
            return f"{p}  ({im.size[0]}x{im.size[1]} {im.mode})"
    except Exception:
        return str(p)


def wait_job(job_id: str, interval: float, timeout: float) -> dict:
    start = time.time()
    while True:
        job = request("GET", f"/background-jobs/{job_id}")
        status = job.get("status")
        if status in ("completed", "failed"):
            return job
        if time.time() - start > timeout:
            sys.exit(f"error: job {job_id} still {status} after {timeout:.0f}s; resume with `job {job_id}`")
        lr = job.get("last_response") or {}
        extra = ""
        if lr.get("queue_position") is not None:
            extra = f" queue={lr['queue_position']} eta={lr.get('estimated_wait_seconds')}s"
        print(f"  job {job_id}: {status}{extra} ({time.time() - start:.0f}s)", file=sys.stderr)
        time.sleep(interval)


def finish(resp, args, prefix: str):
    outdir = Path(args.out)
    (outdir).mkdir(parents=True, exist_ok=True)
    (outdir / f"{prefix}response.json").write_text(json.dumps(redact(resp), indent=2))
    files = save_outputs(resp, outdir, prefix)
    printable = redact(resp)
    print(json.dumps(printable, indent=2)[:3000])
    if files:
        print("\nsaved:")
        for f in files:
            print("  " + describe_image(f))
    else:
        print(f"\n(no images in response; JSON saved to {outdir / (prefix + 'response.json')})")
    if isinstance(resp, dict) and resp.get("status") == "failed":
        sys.exit(1)


def cmd_call(args):
    path = "/" + args.path.lstrip("/")
    body = build_body(args)
    method = (args.method or ("POST" if body is not None else "GET")).upper()
    if args.dry_run:
        print(method, BASE + path)
        print(json.dumps(redact(body), indent=2))
        return
    resp = request(method, path, body)
    if isinstance(resp, tuple):  # non-JSON (e.g. a zip or png export)
        data, ctype = resp
        out = Path(args.out)
        out.mkdir(parents=True, exist_ok=True)
        f = out / (re.sub(r"[^A-Za-z0-9_.-]+", "_", path.strip("/")) + "." + (ext_for(data) or "bin"))
        f.write_bytes(data)
        print(f"saved {ctype}: {describe_image(f)}")
        return
    job_id = isinstance(resp, dict) and resp.get("background_job_id")
    if job_id and not args.no_wait:
        print(json.dumps(redact(resp), indent=2), file=sys.stderr)
        job = wait_job(job_id, args.interval, args.timeout)
        finish(job, args, args.prefix)
    else:
        finish(resp, args, args.prefix)


def cmd_job(args):
    job = wait_job(args.job_id, args.interval, args.timeout) if not args.no_wait \
        else request("GET", f"/background-jobs/{args.job_id}")
    finish(job, args, args.prefix)


def cmd_balance(args):
    print(json.dumps(request("GET", "/balance"), indent=2))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("balance").set_defaults(fn=cmd_balance)

    p = sub.add_parser("endpoints")
    p.add_argument("filter", nargs="?")
    p.add_argument("--refresh", action="store_true", help="re-download the OpenAPI spec")
    p.set_defaults(fn=cmd_endpoints)

    p = sub.add_parser("describe")
    p.add_argument("path")
    p.add_argument("--method")
    p.add_argument("--refresh", action="store_true")
    p.set_defaults(fn=cmd_describe)

    def out_opts(p):
        p.add_argument("-o", "--out", default="pixellab-out", help="output directory (default ./pixellab-out)")
        p.add_argument("--prefix", default="", help="filename prefix for saved files")
        p.add_argument("--interval", type=float, default=5, help="job poll interval seconds")
        p.add_argument("--timeout", type=float, default=600, help="max seconds to wait for a job")
        p.add_argument("--no-wait", action="store_true", help="don't poll background jobs")

    p = sub.add_parser("call")
    p.add_argument("path")
    p.add_argument("body", nargs="?", help="JSON body, or @file.json")
    p.add_argument("--set", action="append", metavar="KEY=VALUE")
    p.add_argument("--method", help="HTTP method (default POST with a body, GET without)")
    p.add_argument("--dry-run", action="store_true", help="print the request instead of sending it")
    out_opts(p)
    p.set_defaults(fn=cmd_call)

    p = sub.add_parser("job")
    p.add_argument("job_id")
    out_opts(p)
    p.set_defaults(fn=cmd_job)

    args = ap.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
