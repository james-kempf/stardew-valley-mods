"""Palette: ordered {key: "#rrggbb"}; order fixes SVG group order (deterministic output)."""
import re

_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


def make_palette(*dicts):
    pal = {}
    for d in dicts:
        pal.update(d)
    for k, v in pal.items():
        if not _HEX.match(v):
            raise ValueError(f"palette {k!r}: bad colour {v!r}")
    return pal
