# Cover generator

Makes a mod's Nexus cover, `<Mod>/nexus/cover.svg` and `cover.png` (1280x720). The art is Stardew Valley-style pixel art. Each cover is a set of asset files under `assets/<cover>/` that `compile.py` builds into an SVG, validates, and `render.sh` rasterises.

| Cover | Mod | Scene |
|---|---|---|
| `coop` (default) | AutoSplitScreenCoop | Wooden title sign with a ribbon, sky, hills, fence and a monitor split into P1 and P2 panes, each with a farmer. |
| `action` | DodgeRoll | Mine cavern after the game's brown levels (amber boulder wall under a dark void, timber frame, lanterns, ladder, barrel, vines, scratched dirt floor with a rocky lip); the farmer rolls as a ball away from a slime, with afterimages and dust. |
| `storm` | DeadlyLightning | Night thunderstorm; a bolt hits the raised hand of the farmer. Title stacked on the right. |
| `speed` | PerformanceBundle | Summer morning; the farmer sprints past a giant hourglass. Title stacked top-right. |

The farmers are built from `reference/default_farmer.py` through the anatomy `Figure` (see `reference/README.md`), not redrawn by hand.

These covers changed when the generator was refactored: the grid is now 256x144 cells of 5px (see "Grid and cell size"), the farmers and slime are larger, the coop cover keeps its original palette, layering and ribbon text `Player 2 joins automatically` (title scale 2, ribbon scale 1 via per-asset overrides), titles sit at integer scales, and every asset draws its randomness from its own `Random("<seed>:<asset id>")`. `--scene none` no longer applies to `coop` (the monitor scene is always drawn). The old `gen_cover.py` and its `--layout` option are gone.

## Requirements

- `python3` with Pillow (`PIL`), `inkscape` and ImageMagick 7 (`magick`).
- The "Stardew Valley" font by RRDome: https://fontstruct.com/fontstructions/show/1254619. Lookup order:
  1. `$COVER_FONT_PATH`
  2. `tools/cover/font/stardew-valley.otf` (gitignored)
  3. `~/.local/share/fonts/stardew-valley.otf`

  `COVER_FONT=bitmap` uses a built-in 5x7 font with only a few glyphs; the real covers need the font.

## Font license

FontStruct Non-Commercial license:

- Never commit the `.otf` (`.gitignore` covers `tools/cover/font/`, `*.otf` and `*.ttf`).
- Credit the font on every mod page that uses it: "Cover text uses the 'Stardew Valley' font by RRDome (https://fontstruct.com/fontstructions/show/1254619)."
- Don't enroll a mod with this cover in Nexus Donation Points unless the designer gives permission.

## Grid and cell size

- The logical grid is 256x144 cells (`GRID_W`, `GRID_H` in `cover/canvas.py`). One cell is exactly 5 output pixels (`CELL_PX`), so the output is 1280x720.
- The SVG viewBox is `0 0 1280 720` (1 user unit = 1 px) and every rect is a whole multiple of 5. `render.sh` rasterises it 1:1 with inkscape, so there is no resampling and no blur.
- Coordinates and scales must be integers (floats and bools are rejected). Sprite and text scales are integer multiples of a cell, so physical size is `scale * 5` px. Depth never changes pixel size.
- Converting old 160x90 coordinates: multiply by 1.6 and round (x 256/160, y 144/90). Sprite/text scales: old scale s becomes about `round(1.6 * s)`.
- `COVER_UNIT` no longer exists.

## Validator

`cover/validate.py` fails when the viewBox is not `0 0 1280 720`, when any rect has x, y, width or height that is not a multiple of 5 or lies outside 1280x720, when any element has a `transform` attribute, when any shape element other than `<rect>` appears, or when a recorded sprite/text scale is not an integer >= 1. Each violation names the element and its asset id (`data-asset`). `compile.py` runs it on every build. Text that would fall outside the canvas raises `CanvasError` when drawn.

```bash
python3 -I tools/cover/cover/validate.py some/cover.svg   # exit 1 on violations
```

## Compile, render, check

From the repo root:

```bash
# SVG only (validated); exit 1 if the validator fails
python3 -I tools/cover/compile.py coop --out-dir /tmp/coop

# SVG + 1280x720 PNG into the mod's nexus folder
tools/cover/render.sh AutoSplitScreenCoop/nexus coop
tools/cover/render.sh DodgeRoll/nexus action
tools/cover/render.sh DeadlyLightning/nexus storm
tools/cover/render.sh PerformanceBundle/nexus speed

# validate all four covers and compare each with its committed cover.svg
tools/cover/check.sh              # or: tools/cover/check.sh coop storm
```

`render.sh <out-dir> <cover> [options]` runs `compile.py`, then `inkscape` (1:1 raster) and `magick -filter point -resize 1280x720`.

`check.sh` prints `<cover>: valid|INVALID, UNCHANGED|CHANGED` and exits 1 only if a validator fails. `CHANGED` means the output differs from the committed SVG; that is expected after an intentional art change, then re-render and commit. Unit tests:

```bash
cd tools/cover && python3 -I -m unittest discover -s tests
```

## Options

| Option | Default | Meaning |
|---|---|---|
| `--out-dir DIR` | required | Writes `DIR/cover.svg`. |
| `--title LINE` | from the cover's `manifest.json` `params.title` | One title line; repeat for each line. A line too wide for its area is an error. |
| `--tagline TEXT` | none | `action`, `storm`, `speed`: line under the title. |
| `--ribbon TEXT` | coop: `Player 2 joins automatically` | coop ribbon text; too wide is an error. |
| `--scene S` | per cover | Passed to the cover's assets as `params.scene`. |
| `--name TEXT` | manifest `name` | SVG `<title>`. |

## Text presets

Defined only in `cover/text.py` (`PRESETS`); assets name a preset and may override fields. `scale` is cells, so physical size is `scale * 5` px.

| Preset | scale | fill | outline | shadow (offset) | extrusion | glow | Used for |
|---|---|---|---|---|---|---|---|
| `title` | 3 | `wd` | none | `ink` (1,1) | none | none | plain title |
| `title_stack` | 5 | `gl1`, gradient | `ink` | none | depth 5, `wd` / `ink` edge | none | stacked titles (action, speed) |
| `title_glow` | 5 | `yl1`, gradient | `ink` | none | none | `el1` / `el0`, halo | storm title |
| `tagline` | 2 | `cream` | none | `ink` (1,1) | none | none | taglines |
| `ribbon` | 2 | `cream` | none | `ribd` (1,1) | none | none | coop ribbon |
| `badge` | 2 | `white` | none | none | none | none | P1/P2 badges |

All presets use tracking 1 and bold 0. Override fields (`scale`, `fill`, `gradient`, `outline`, `shadow`, `shadow_offset`, `extrude`, `glow`, `bold`, `track`) in a text asset's `overrides`; unknown fields are an error.

## Asset tree

```
assets/<cover>/
  manifest.json    # name, seed, palette file, bg, default params, draw-ordered asset list
  palette.json     # key -> #rrggbb (needs s1 and ink)
  layers/*.json    # fill/rect/dither/px/disc ops
  props/*.json     # character-map sprites
  farmers/*.json   # Figure pose calls on the reference farmer
  text/*.json      # preset + text + anchor (left|center|right)
  effects/*.py     # draw(canvas, rng, params) for procedural parts
```

The full field reference is `assets/SCHEMA.md`; `assets/_example/` is a minimal working cover.

## Authoring and review tools

All take grid-cell coordinates (256x144 grid, 5px per cell) and need only Pillow (`python3 -I`). Outputs default to `$COVER_SCRATCH` or `/tmp/cover-scratch/`; pass `--out FILE` to choose. Each prints the output path. Keep outputs out of the repo.

```bash
tools/cover/zoom.sh <png> 100 50 48 32 [--cell 20]   # crop + nearest-neighbour upscale + grid labelled every 8 cells (yellow x, cyan y)
tools/cover/zoom.sh <png>                            # whole image with grid labels
tools/cover/sheet.sh a.png b.png c.png [--crop x y w h] [--cols N]   # labelled A, B, C... contact sheet for best-of-N
tools/cover/compare.sh <png> <ref.png>               # side by side + size and unique colour counts; refs go in reference-local/ (gitignored)
```

`compile.py` also prints style warnings (`warning: style: ...` on stderr; `--quiet` hides them, `--strict` makes them errors). They never change the SVG and never fail `check.sh`:

| Check | Level | Meaning |
|---|---|---|
| colour key not in palette | error | also rejected by the compiler |
| near-duplicate colours | warning | two used palette entries within 6 per channel (accidental shade); the fixed reference farmer is exempt |
| more than 8 colours in one asset | warning | aim for 4-6 ramp shades; farmer assets exempt |
| orphan single pixel | warning | a non-`ink` cell in a `prop` sprite with no same-colour 8-neighbour |

Implemented in `cover/style.py`; thresholds are constants at its top.

### Transforms

`cover/transforms.py` has pure helpers on the prop representation (`rows` + `cmap`): `mirror(rows, "h"|"v")`, `recolor(cmap, {old: new})`, `add_outline(rows, cmap, key, sides="udlr", diagonal=False)` (selective outline in a dark non-black palette key), `drop_shadow(rows, cmap, key, dx, dy)`, `dither_fill(w, h, a, b, level 0..16)` (Bayer 4x4). CLI: `python3 -I tools/cover/cover/transforms.py mirror|recolor|outline|shadow <prop.json> [args]` prints the new prop JSON to stdout.

### Text-grid sprites

Props are already ASCII grids: `rows` of characters (`.` transparent) plus a `cmap` legend (`char -> palette key`), see `assets/SCHEMA.md`. No separate format exists or is needed.

### Pixel-editor loop

Agent drafts assets and renders; the user tweaks them in `tools/pixel-editor`; the agent re-reads the saved asset JSON. See `tools/pixel-editor/README.md`.

The project skill `.claude/skills/pixel-artist/SKILL.md` ties these into a style guide and a review loop.

## Adding a cover

1. Copy `assets/_example/` to `assets/<name>/`, edit `manifest.json` (name, seed, params, asset order) and `palette.json`.
2. Add layers, props, farmers, text and effects; every asset has an `id` that the validator reports.
3. `python3 -I tools/cover/compile.py <name> --out-dir /tmp/<name>`; fix any validator output.
4. Add the cover to the `MOD` map in `check.sh`, to `tools/cover/covers.json` (cover -> mod and the CLI `args` its committed cover was rendered with; used by the pixel editor) and to the covers list in this README.
5. `tools/cover/render.sh <Mod>/nexus <name>` to write `cover.svg` and `cover.png`.
6. Reuse the shared look: the same text presets and the reference farmer; don't copy another mod's composition.
