# Cover asset schema

`tools/cover/compile.py <cover> --out-dir DIR` builds `assets/<cover>/` into `DIR/cover.svg` and validates it
(`check.sh [cover...]` does that for every cover and compares with the committed `<Mod>/nexus/cover.svg`;
exit 1 on any failure). `render.sh` runs compile.py, then rasterises.

All coordinates are logical cells on a 256x144 grid (`GRID_W`/`GRID_H` in `cover/canvas.py`); one cell is
5 output px (`CELL_PX`), and emit writes rects in px (cell * 5) into a `0 0 1280 720` viewBox. Integers only.
Sprite/text scale `m` is an integer cell multiple (m=1 is one 5px cell). To convert old 160x90 coordinates
multiply by 1.6 and round; old scale s becomes about round(1.6 * s). Text outside the canvas raises an error.
The validator also rejects any `transform` attribute and any non-`<rect>` shape.

```
assets/<cover>/manifest.json   palette.json   layers/*.json  props/*.json  farmers/*.json  text/*.json  effects/*.py
```

## manifest.json
| field | meaning |
|---|---|
| `name` | SVG `<title>` (overridden by `--name`) |
| `seed` | int; effects get `random.Random(f"{seed}:{asset id}")` |
| `palette` | palette file (default `palette.json`); ordered `{key: "#rrggbb"}`, must hold `s1` (bg) and `ink` (sprite outlines) |
| `bg` | initial fill key (default `s1`) |
| `params` | defaults for CLI overrides: `title` (list), `tagline`, `ribbon`, `scene`, `name` |
| `assets` | draw-ordered list of `{id, type, file}`; `type` = layer, prop, farmer, text, effect |

Each cell is stamped with its asset id and emitted as `data-asset="<id>"` on the SVG rect, so the validator
names the offender. Farmer palette keys (from `reference/default_farmer.py`) are added automatically when a
farmer asset exists.

## Asset files
- layer: `{"ops": [...]}`; ops `fill{c}`, `rect{x,y,w,h,c}`, `dither{x,y,w,h,a,b,phase?}`, `px{x,y,c}`, `disc{cx,cy,r,c}`.
- prop (already a text grid: ASCII `rows` + `cmap` legend, no separate grid format): `{x, y, m, outline?, rows: [...], cmap: {char: key}}`; `.` is transparent, `m` integer scale, outline is `ink`.
- farmer: `{x, y, m, frame: null|[x0,y0,w,h], calls: [[method, args...], ...]}`; built from
  `reference/default_farmer.py` via `farmer_anatomy.Figure`; methods move, mirror, swap, shear, drop_rows, hide,
  recolor, draw (trailing dict = kwargs, e.g. `{"replace": true}`), redraw. A `rows` key is rejected.
- text: `{preset, text, x, top, anchor: left|center|right (x = left edge / centre / right edge), overrides?}`; `text` may use `{title.N}`, `{tagline}`,
  `{ribbon}`, ... from params; an empty result draws nothing. Presets live in `cover/text.py` (`PRESETS`).
- effect (`.py`): `draw(canvas, rng, params)` using Canvas ops (`px`, `rect`, `dither`, ...) in logical cells;
  use only `rng` for randomness and a fixed call order.

CLI mapping: `--title` (repeatable) -> `params.title`; `--tagline`, `--ribbon`, `--scene`, `--name` likewise.
See `assets/_example/`.
