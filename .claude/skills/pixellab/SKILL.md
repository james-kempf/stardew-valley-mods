---
name: pixellab
description: Generate or edit pixel art images with the PixelLab API (api.pixellab.ai/v2): text-to-image, edit an image by instruction or reference, inpaint a masked area, remove background, reduce colors, convert an image to pixel art. Use when the user asks to generate, create, edit, restyle, inpaint or clean up a pixel-art image/sprite with PixelLab or "the pixel API".
---

# PixelLab API

Client: `.claude/skills/pixellab/scripts/pixellab.py` (stdlib + Pillow). Key: `$PIXEL_LAB_KEY` (the script falls back to a login shell, since the key lives in `~/.bash_profile`). Never print or log the key.

```bash
P=".claude/skills/pixellab/scripts/pixellab.py"
python3 -I $P balance                       # credits + generations left (free)
python3 -I $P endpoints image               # list endpoints matching "image"
python3 -I $P describe /edit-image          # fields, enums, limits, defaults (from the live OpenAPI spec)
python3 -I $P call /create-image-pixflux '{"description":"...","image_size":{"width":64,"height":64}}' -o $S/out
python3 -I $P job <background_job_id> -o $S/out   # resume polling a job
```

`call` POSTs the body, polls `GET /background-jobs/{id}` if the reply is a background job (every 5s, `--timeout 600`), then saves every image found in the result (base64 fields or image URLs) to `-o DIR` plus `response.json` (base64 redacted), and prints each file with its size. Use `--prefix name_` to keep several results in one folder and `--dry-run` to check a body without spending anything.

Body helpers (string values in the JSON):
- `"@image:path.png"` becomes a Base64Image `{"type":"base64","base64":...,"format":"png"}`
- `"@size:path.png"` becomes `{"width":W,"height":H}`; `"@width:..."` / `"@height:..."` give single integers
- `--set a.b=value` sets a field (value parsed as JSON, else a string). A body can also be `@body.json`.

## Rules

- Every generation spends the user's PixelLab balance (it may be a 40-generation trial). Run `balance` first in a session. Ask before any batch of more than ~3 calls, or before Pro endpoints (they cost more generations; `usage` in each reply shows the charge).
- Run `describe <path>` before using an endpoint for the first time: take field names, enums and size limits from it, not from memory. The spec is cached for 7 days in `~/.cache/pixellab/`; add `--refresh` if a field is rejected.
- Write outputs to the session scratchpad (`$S`), then look at each PNG with the Read tool before reporting. Copy into the repo only where the user asks. Generated images are not covers: Nexus covers are still built with `tools/cover` (see the `pixel-artist` skill). Ask before using a PixelLab result in a cover asset or a released mod.
- Errors print the HTTP status and the API's validation detail. Fix the body and retry once; don't loop.

## Which endpoint

| Task | Default | Notes |
|---|---|---|
| Text to image, synchronous | `/create-image-pixflux` | 32x32 to 400x400 area. Style hints: `outline`, `shading`, `detail`, `view`, `direction`, `isometric`; `no_background`; `init_image` + `init_image_strength`; `color_image` forces a palette |
| Text to image, small with style image | `/create-image-bitforge` | max 200x200 area; `style_image` + `style_strength`, also `inpainting_image`/`mask_image` |
| Text to image, best quality (async, Pro) | `/generate-image-v2` | up to 4 `reference_images`, `style_image`, `target_palette` (hex colors) |
| Text to image, Pro Flash (async) | `/create-image-pro-flash` | native sizes only; check `GET /pro-flash/capabilities` and `GET /pro-flash/cost` |
| Edit by instruction (async) | `/edit-image` | `image`, `image_size` (of the input), `description`, target `width`/`height` 16-400 |
| Edit several images / match a reference (async, Pro) | `/edit-images-v2` | `method`: `edit_with_text` or `edit_with_reference`; `edit_images: [{image,width,height}]`, output `image_size` 32-512 |
| Edit, keep canvas (async) | `/edit-image-pro-flash` | `method`: `text` or `reference` |
| Inpaint a masked area | `/inpaint` (sync, max 200x200 area) or `/inpaint-v3` (async, Pro, 32-512) | mask: white = regenerate, black = keep, same size as the image. v3 wraps images as `{image, size}` |
| Remove background | `/remove-background` | `image`, `image_size`, optional `text` hint, `remove_complex_background` for detailed edges |
| Reduce colors / fix / resize | `/reduce-colors`, `/correct-pixelart`, `/unzoom`, `/resize` | `describe` each first |
| Photo or painting to pixel art | `/image-to-pixelart` (`-pro`, `-pro-flash`) | |
| Characters, animations, tilesets, UI, objects | `endpoints character`, `endpoints tileset`, ... | many are async and store assets server-side; export with the `GET .../spritesheet` or `/zip` endpoints (`call` saves non-JSON replies as files) |

## Recipes

Generate (sync):
```bash
python3 -I $P call /create-image-pixflux '{"description":"wooden barrel, stardew valley style","image_size":{"width":32,"height":32},"no_background":true,"view":"low top-down","outline":"selective outline"}' -o $S/barrel
```

Edit an existing PNG (async):
```bash
python3 -I $P call /edit-image '{"image":"@image:in.png","image_size":"@size:in.png","description":"add a green moss patch on the lid","width":"@width:in.png","height":"@height:in.png"}' -o $S/edit
```

Keep a palette: pass `"color_image":"@image:palette.png"` (pixflux, bitforge, inpaint, edit-image) or `"target_palette":{"colors":["#2b1d14","#5a3a22",...]}` (Pro endpoints). The cover palettes in `tools/cover/assets/<cover>/palette.json` can supply the hex colors.

Inpaint: build the mask with Pillow (`Image.new("L", size, 0)`, then draw white where it should change), save it to `$S/mask.png`, then
```bash
python3 -I $P call /inpaint '{"description":"a lantern hanging here","image_size":"@size:in.png","inpainting_image":"@image:in.png","mask_image":"@image:'$S'/mask.png","no_background":false}' -o $S/inpaint
```

Use a fixed `seed` to compare prompt changes; leave it out for variety.
