---
name: pixel-artist
description: Create or refine Stardew Valley-style pixel art for mod covers (props, layers, scenes) with the tools/cover generator. Use when drawing or improving cover sprites/scenes, reviewing cover art quality, comparing variants, or fixing style warnings.
---

# Pixel artist (mod covers)

Covers are built from assets by `tools/cover`; never hand-draw `cover.svg`/`cover.png`. Render only with `tools/cover/render.sh` (scratch dirs while iterating; `<Mod>/nexus` only for the final cover). Read first: `tools/cover/README.md` ("Authoring and review tools"), `tools/cover/assets/SCHEMA.md`, `tools/cover/reference/README.md` (farmers come from `reference/default_farmer.py`, never redrawn).

## Style guide

- Grid: 256x144 cells, 5px each. Integer coordinates and scales only.
- Colour ramps of 4-6 shades per material (shadow / base / light plus one accent); max about 8 colours per component. Reuse the cover's `palette.json` keys; add a key only for a new ramp step.
- One fixed light direction per cover (top-left by default): light shades on top/left edges, shadow shades bottom/right, cast shadows fall away from the light.
- Selective outline: dark, non-black colour (a dark shade of the material or `ink`), applied mainly on the shadow side and silhouette; no outline between touching parts of the same material. No pure black, no anti-aliasing, no stray single pixels.
- Props default to `outline: true` (a full one-cell `ink` ring on every side). For a selective outline add `"outline": false` to the prop JSON and draw the outline cells in `rows` as a `cmap` char mapped to `ink` or a dark material key, or run `add_outline` with chosen sides and set `"outline": false`.
- Small composable sprites (16-48 cells) as `props/*.json` (ASCII `rows` + `cmap`, `.` transparent); compose a scene from layers, props and effects. Use dither only for gradients and texture.
- Shared look: same text presets and font as the other covers, but a new composition per mod. For a new cover, follow `tools/cover/README.md` "Adding a cover", including the `check.sh` `MOD` map, `tools/cover/covers.json`, and the README covers list.

## Loop (max 3 rounds)

1. Author: edit/add an asset under `tools/cover/assets/<cover>/` (helpers: `cover/transforms.py` mirror, recolor, add_outline, drop_shadow, dither_fill). CLI: `python3 -I tools/cover/cover/transforms.py mirror|recolor|outline|shadow <prop.json> [args] > $S/new.json`, then copy into place; never redirect onto the input file. `outline` pads one cell on every side (even with `sides`); then set `"outline": false` in the output, or the canvas still adds a full ink ring. Keep `x`/`y` if the input prop used the default `outline: true` (the padded cell takes the canvas ring's place). Subtract `m` from `x`/`y` only if the input already had `"outline": false`. After `shadow` (negative dx/dy also shift the content) check where the sprite sits and adjust `x`/`y`.
2. Compile: `python3 -I tools/cover/compile.py <cover> --out-dir $S/x` (style warnings print on stderr; fix real ones). Render to a scratch dir with `tools/cover/render.sh $S/x <cover>` for review; write the final to `<Mod>/nexus` only when done.
3. Zoom: `tools/cover/zoom.sh $S/x/cover.png x y w h` (cell coordinates, grid labelled every 8 cells) and look at the image.
4. Critique against the style guide: ramps, light direction, outline, silhouette readability at 1x, orphan pixels, off-palette shades.
5. Fix the specific cells found and repeat. Stop after 3 rounds; report what remains.

Set `S=${COVER_SCRATCH:-$(mktemp -d)}` once (or use the session scratchpad) and `export COVER_SCRATCH=$S` so zoom/sheet/compare outputs land there too.

## Best-of-N

For a risky sprite or composition, make 3-4 variants without touching the real assets: copy `tools/cover/assets` to `$S/varA/assets`, edit there, render with `COVER_ASSETS=$S/varA/assets tools/cover/render.sh $S/varA <cover>`; then `tools/cover/sheet.sh $S/varA/cover.png $S/varB/cover.png ... [--crop x y w h]` and pick by letter. State the criteria used; copy only the winner back into `tools/cover/assets/<cover>/`.

## Reference check

Put a reference crop (e.g. an official sprite, local only) in `tools/cover/reference-local/` (gitignored, never commit game assets) and run `tools/cover/compare.sh <png> <ref.png>` for side-by-side and colour-count comparison.

## Editor loop

Draft and render; the user tweaks the component in `python3 tools/pixel-editor/serve.py` and saves (Ctrl+S); then re-read the saved asset JSON (and `manifest.json` if baked) and build on it without overwriting. Editor saves rewrite the committed `<Mod>/nexus` cover directly (use `serve.py --repo DIR` on a scratch copy to avoid this). For a scratch copy (`cp -r` keeps the gitignored font; a worktree/clone would not): `mkdir -p $S/repo/tools && cp -r tools/cover $S/repo/tools/ && for m in AutoSplitScreenCoop DodgeRoll DeadlyLightning PerformanceBundle; do mkdir -p $S/repo/$m && cp -r $m/nexus $S/repo/$m/; done; python3 tools/pixel-editor/serve.py --repo $S/repo`. Saved assets are then in `$S/repo/tools/cover/assets/<cover>/`: read them there, and copy the changed files (excluding `*.bak`) back into `tools/cover/assets/<cover>/`. Baking makes a text asset ignore `--title`/`--ribbon`, so confirm with the user before baking text. See `tools/pixel-editor/README.md` "Agent + editor loop".

## Done checklist

`tools/cover/check.sh` valid (`tools/cover/check.sh <cover>` for a new cover); only intended covers CHANGED (re-render only those); unit tests pass (`cd tools/cover && python3 -I -m unittest discover -s tests`); no font file or game asset staged; do not commit unless asked.
