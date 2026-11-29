"""Canvas -> SVG. Merged horizontal runs, then vertical merge; bg = largest colour.
Rect coordinates are logical cells multiplied by CELL_PX; viewBox is OUT_W x OUT_H (1 user unit = 1 px)."""
from xml.sax.saxutils import escape as xml_escape, quoteattr

from .canvas import CELL_PX, OUT_W, OUT_H


def xml_attr(v):
    return quoteattr(v)[1:-1]


def emit(canvas, path, pal, name):
    runs = {}
    for y in range(canvas.H):
        x = 0
        while x < canvas.W:
            c, who = canvas.grid[y][x], canvas.owner[y][x]
            x1 = x
            while x1 < canvas.W and canvas.grid[y][x1] == c and canvas.owner[y][x1] == who:
                x1 += 1
            runs.setdefault((x, x1, c, who), []).append(y)
            x = x1
    by_color = {}
    for (x0, x1, c, who), ys in runs.items():
        ys.sort()
        start = prev = ys[0]
        for y in ys[1:] + [None]:
            if y is not None and y == prev + 1:
                prev = y
                continue
            by_color.setdefault(c, []).append((x0, start, x1 - x0, prev - start + 1, who))
            if y is not None:
                start = prev = y
    bg = max(by_color, key=lambda c: sum(w * h for (_, _, w, h, _) in by_color[c]))
    u = CELL_PX
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="720" '
           f'viewBox="0 0 {OUT_W} {OUT_H}" shape-rendering="crispEdges">',
           f'  <title>{xml_escape(name)}</title>',
           f'  <!-- Pixel art on a {canvas.W}x{canvas.H} grid ({u}px cells); generated, original art. -->',
           f'  <rect width="{OUT_W}" height="{OUT_H}" fill="{pal[bg]}"/>']
    for c in sorted(by_color, key=lambda k: list(pal).index(k)):
        if c == bg:
            continue
        out.append(f'  <g fill="{pal[c]}">')
        rs = sorted(by_color[c], key=lambda r: (r[1], r[0], r[4] or ""))
        out.append("".join(
            f'<rect x="{x * u}" y="{y * u}" width="{w * u}" height="{h * u}"'
            + (f' data-asset="{xml_attr(who)}"' if who else "") + "/>"
            for (x, y, w, h, who) in rs))
        out.append("  </g>")
    out.append("</svg>")
    with open(path, "w") as f:
        f.write("\n".join(out) + "\n")
    return len({c for row in canvas.grid for c in row}), sum(len(v) for v in by_color.values())
