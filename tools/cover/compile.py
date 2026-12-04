#!/usr/bin/env python3
"""Compile a cover from assets/<cover>/ into <out-dir>/cover.svg (validated).

  compile.py [cover] --out-dir DIR [--title L]... [--tagline T] [--ribbon R] [--scene S] [--name N]

cover = a directory name under assets/ (default coop). Exit 1 if the validator reports violations.
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from cover.compile import ASSETS, compile_cover   # noqa: E402


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cover", nargs="?")
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--title", action="append")
    ap.add_argument("--tagline")
    ap.add_argument("--ribbon")
    ap.add_argument("--scene")
    ap.add_argument("--name")
    ap.add_argument("--strict", action="store_true", help="treat style warnings as errors")
    ap.add_argument("--quiet", action="store_true", help="hide style warnings")
    a = ap.parse_args(argv)
    cover = a.cover or "coop"
    if not os.path.isdir(os.path.join(ASSETS, cover)):
        sys.exit(f"compile: no assets/{cover}")
    warns = []
    svg, errs = compile_cover(cover, a.out_dir, {"title": a.title, "tagline": a.tagline, "ribbon": a.ribbon,
                                                  "scene": a.scene, "name": a.name}, warnings=warns)
    if a.strict:
        errs = errs + warns
    elif not a.quiet:
        for w in warns:
            print("warning: " + w, file=sys.stderr)
    for e in errs:
        print(e)
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
