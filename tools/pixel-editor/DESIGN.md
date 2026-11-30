# Pixel Editor design system

Product: a dense, local desktop tool for editing pixel-art cover components. Used for long sessions, mouse-first, on a dark canvas where artwork colour must stay the loudest thing on screen. Character: a warm "farmhouse workshop" (dark wood-brown surfaces, parchment text, one gold accent), matching the Stardew covers it produces.

All values live as CSS custom properties on `:root` in `index.html`. Do not hardcode values; add a token here first.

## Colour (dark only, `color-scheme: dark`)
| Token | Value | Use |
|---|---|---|
| `--bg` | #14110d | stage, deepest well, inputs |
| `--surface-1` | #1f1a14 | side panels, status bar |
| `--surface-2` | #2a241b | buttons, list rows |
| `--surface-3` | #382f23 | hover, selected row |
| `--line` | #3d3428 | hairlines (section dividers, control borders) |
| `--line-strong` | #5c4e3a | hovered control border, scrollbars |
| `--text` | #f1e9d8 | body (warm off-white, never pure white) |
| `--muted` | #b3a68e | labels, hints (>= 7:1 on surfaces) |
| `--accent` | #f2b84b | primary action, current tool/selection, focus ring only |
| `--accent-text` | #1d1405 | text on accent |
| `--danger` | #ff9a85 | errors |

Accent rule: solid accent = primary buttons + the active tool + selected list row/search hit. Other pressed toggles use `--surface-3` with an accent left bar. Status is never colour alone (errors also change the message text).

## Type
System UI stack (no webfont is loaded; do not claim one). Scale: 11 (section labels, chips) / 12 (labels, hints, status) / 13 (controls) / 14 (body). Weights: 400, 600. Numbers use `tabular-nums`; hex/coords use the monospace stack.

## Space (4px grid)
`--s1:4 --s2:8 --s3:12 --s4:16 --s5:24`. Inner control gap 8; between sections 16 + hairline. Panels pad 12.

## Finish
- Depth: surface steps + 1px hairlines. Shadows only for floating layers (toast, dialog).
- Radius: `--r1:2` (swatches, chips), `--r2:4` (controls), `--r3:8` (dialog, toast, previews, panels). Nested radius <= outer.
- Icons: one inline SVG set, 16px viewBox, 1.5 stroke, `currentColor`, round caps.
- Motion: `--dur:120ms`, `--ease:cubic-bezier(.2,0,0,1)`, colour/border/background only; disabled under `prefers-reduced-motion`.
- Focus: 2px accent outline, 2px offset, `:focus-visible` only. Hit size: controls >= 32px high.

## Component states
Buttons: rest / hover (surface-3, line-strong border) / active (translateY none, surface-1) / pressed (toggle) / disabled (.5) / focus-visible. Primary: accent fill, hover lighten. Inputs: rest / hover / focus (accent border) / invalid not used.
