# Pixel editor

Zero-dependency browser pixel editor (Python 3 stdlib server plus one `index.html`, no network). Its main mode edits the **components** of a mod cover, the assets under `tools/cover/assets/<cover>/` that `tools/cover` composes into `<Mod>/nexus/cover.svg` and `cover.png`. Opening and saving a flat PNG is the secondary mode (see below).

Cover text uses the 'Stardew Valley' font by RRDome (https://fontstruct.com/fontstructions/show/1254619). The font is FontStruct non-commercial: it is never committed (`tools/cover/font/` is gitignored), the server reads it from the same place `tools/cover` does and the editor only receives glyph bitmaps at runtime.

## Run

```
python3 tools/pixel-editor/serve.py [--port 8765] [--no-open] [--repo DIR]
```

Opens http://localhost:8765 (127.0.0.1 only). `--repo DIR` edits a scratch copy of the repo (needs `DIR/tools/cover` and the `<Mod>/nexus` dirs) instead of this one. Needs the same tools as `tools/cover/render.sh` (Pillow, inkscape, ImageMagick) and the font.

## Component mode

- **Search**: `/` or Ctrl+K opens a fuzzy search over `cover/id type` (e.g. `strm ttl` finds `storm / title`); Up/Down + Enter, or click. The right panel also lists components grouped by cover.
- **Canvas**: all tools (pencil, eraser, fill, eyedropper, line, rect, ellipse, select/move, mirror, undo/redo, zoom, grid) work on the component canvas. Procedural components are drawn as pixels: only the cells that component paints are opaque, the rest of the cover is shown dimmed behind it (View > Context). The Palette panel is the cover's palette (keys on hover); only those colors can be saved.
- **Preview**: the right panel shows the cover composite, re-rendered by the server (`/api/preview`, nothing written) after each edit, and the regenerated `cover.png` after saving.
- **Save (Ctrl+S)**: writes the component, then regenerates `cover.svg` and `cover.png` through `tools/cover/render.sh` for every cover that references the asset file (shown under "affects"; a file shared by several covers via a relative `file` path regenerates all of them). A toast shows progress, the result and the build log. Before writing, the server validates the data and trial-compiles every affected cover on a temp copy; on any error nothing is written. The first write of each file also stores `<file>.bak` (gitignored).
- **Regenerate only** rebuilds svg and png from the saved sources.

### Component kinds

| Kind | In the editor | Saved as |
|---|---|---|
| `prop` | the sprite grid (`rows` + `cmap`), size can be changed with Resize | `rows`/`cmap` rewritten in place; `x`, `y`, `m`, `outline` kept; existing cmap characters reused |
| `layer` | full 256x144 canvas | `ops` rewritten as `rect` runs |
| `effect`, `farmer`, `text` | full 256x144 canvas holding the cells that asset paints | **baked**: new `layers/<id>.json`, the manifest entry becomes `type: layer`; the original `.py`/`.json` stays on disk and `manifest.json.bak` is written. A baked text asset no longer follows `--title`/`--ribbon`. The editor asks before baking. |

`tools/cover/covers.json` maps each cover to its mod (`<Mod>/nexus` is the output dir) and holds the CLI `args` (`title`, `tagline`, `ribbon`, `scene`, `name`) its committed cover was rendered with. All four are `{}` because the manifests' default params reproduce the committed `cover.svg` exactly (`tools/cover/check.sh` reports UNCHANGED).

## Layers panel (draw order)

The right panel's **Layers** fieldset lists every asset of the open cover in draw order, front first (top = drawn last, in front). Each row shows a thumbnail of what that component paints alone (`/api/layers`, same drawing code as `compile.py`, one fresh canvas per asset), its name, a kind badge (layer/prop/farmer/text/effect) and "(shared)" for asset files used by several covers.

- **Reorder**: drag a row, or focus a row and press Alt+Up / Alt+Down (Ctrl+Alt+Up/Down = to front/back), or use To front / Up / Down / To back. Up/Down arrows move focus between rows. Ctrl+Z / Ctrl+Y inside the panel undo/redo order changes; Revert discards them all.
- **Open**: click a row (or Enter) to edit that component.
- **Preview only**: Hide/Show and Solo change only the live preview (`/api/layers/preview`, server-rendered with the proposed order, nothing written); they are never saved. "Show all" resets them. Highlight overlays the cells the selected component paints on the preview.
- **Save order + regenerate** (or Ctrl+Shift+S): writes the new order to that cover's `manifest.json` (one-time `manifest.json.bak`), after trial-compiling on a temp copy, then regenerates `cover.svg` and `cover.png` like a component save. Only the order of the `assets` array elements changes; the file's other text (key order, indentation, params) is preserved byte for byte, and the result is re-parsed to prove it. The order is per cover: a component shared by several covers keeps its own position in each manifest.
- Leaving the page, or opening a component of another cover, warns while the order is unsaved.
- Server checks: the posted order must be an exact permutation of the manifest's ids (duplicates, missing, unknown ids are 400), cover must exist, foreign `Origin` is 403, and nothing is written on any error.

Note: effects that read earlier pixels can look different after a reorder; the preview is the real compile, so check it before saving.

## Text tool (T)

Uses the cover font, rasterised server-side by the same code path as `tools/cover` (`/api/glyphs`), so unstyled text matches the cover exactly on the 5px grid. Options: text, preset (the `cover/text.py` presets, including extrusion and glow), integer size, letter spacing, alignment (left/center/right of the click point), bold, italic (shear), wave, fill, two-tone (gradient with the cover's edge/band rule), outline (color, thickness), drop shadow (color, offset). Live preview follows the pointer; click or Enter places it as plain pixels (one undo step); Esc clears the text. If the font is missing the tool shows a message and cannot place text. Preset colors that are not in the open cover's palette are replaced by the current color (a warning is shown).

## Server API

`GET /api/list`, `GET|POST /api/file?path=REL` (flat PNGs), `GET /api/components`, `GET|POST /api/component?cover=C&id=ID`, `POST /api/preview?cover=C&id=ID`, `POST /api/regenerate?cover=C`, `GET /api/layers?cover=C`, `POST /api/layers/preview?cover=C` (`{order,hidden}`), `POST /api/layers/order?cover=C` (`{order}`), `GET /api/cover?cover=C`, `GET /api/glyphs?text=T`, `GET /api/presets`, `GET /api/font`. Cover and id must exist in `covers.json` / the manifest, every asset path must stay inside `tools/cover/assets`, POSTs with a foreign `Origin` are rejected.

## Flat PNG mode (secondary)

Expand "Flat PNG mode" in the right panel. Pick a repo PNG (`<Mod>/nexus/*.png`, `tools/cover/**/*.png`) and Load, or Open file / drag a PNG in. Saving a flat PNG does not touch `cover.svg` and the next cover render overwrites it; use it for one-off touch-ups only. Without the server, open `index.html` directly (Open file + Download; no components, no text tool). `POST /api/file` only writes inside the repo, to `.png`, with a PNG body, and writes `REL.bak` once.

## Agent + editor loop

1. The agent drafts the component (a `props/*.json` sprite or layer) and renders it with `tools/cover/render.sh`, then reviews with `tools/cover/zoom.sh`.
2. The user opens the same component in this editor (`python3 tools/pixel-editor/serve.py`, search `cover/id`), tweaks pixels and saves with Ctrl+S. Props are rewritten in place (`rows`/`cmap`); layers become `rect` runs; effect/farmer/text components are baked to a new layer (see Component kinds).
3. The user tells the agent it is saved. The agent re-reads the asset JSON (and `manifest.json` if baked), treats those edits as authoritative, and continues without overwriting them; further changes are small targeted edits, then re-render and `tools/cover/check.sh`. Never edit a file the user is mid-editing without asking.

## Grid cell size

Editing happens on a logical grid. Covers are 1280x720 drawn at 5px per pixel, so the editor works on 256x144 logical pixels; native sprites use 1. On load the finest uniform NxN block size (2..32) is auto-detected, else 1. Change it with "Grid cell" + Apply (re-reads the source; asks before discarding edits). Saving re-exports at full size with nearest-neighbor (no smoothing); unchanged pixels round-trip exactly. If the image is not uniform at the chosen cell size, the top-left pixel of each block is sampled and a warning is shown. Semi-transparent pixels can lose a bit of precision because browser canvases store premultiplied alpha.

## Shortcuts

| Key | Action |
|---|---|
| B / E / G / I | Pencil / Eraser / Fill / Eyedropper |
| L / R / O / M | Line / Rectangle / Ellipse / Select+move |
| [ and ] | Brush size 1-8 |
| Ctrl+Z, Ctrl+Y, Ctrl+Shift+Z | Undo, redo (500 steps, stored as diffs) |
| Ctrl+S | Save component + regenerate (flat mode: save PNG, or download) |
| Ctrl+Shift+S | Save layer order + regenerate |
| Alt+Up / Alt+Down (layer row) | Move layer toward front / back (Ctrl+Alt: to front / back) |
| / or Ctrl+K | Search components |
| T | Text tool (Enter places, Esc clears) |
| Hold C | Compare with the original |
| F / # | Fit to screen / toggle grid |
| Space+drag, middle mouse | Pan |
| Wheel | Zoom at cursor |
| Right click | Eyedropper |
| Delete, Esc | Clear selection contents, deselect |

Rectangle/ellipse use the "Filled" toggle. Mirror H/V mirrors every drawing tool across the image center. Select: drag to select, drag inside to move (transparent pixels do not overwrite); Flip/Rotate act on the selection, or the whole image when nothing is selected. "Replace color" swaps one RGBA value for another everywhere. Resize keeps content at top-left; New makes a blank image.

## Tests

```
python3 tools/pixel-editor/test_serve.py   # path traversal, non-PNG rejection, .bak, listing
python3 tools/pixel-editor/test_components.py  # component API on a temp copy: traversal, bad formats, save+regenerate round trip, glyphs
node tools/pixel-editor/test_core.js       # grid detect, round-trip, fill, shapes, transforms, text renderer parity with cover/text.py (needs the font)
```
