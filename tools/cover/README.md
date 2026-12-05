# Cover sources

This folder holds only this repo's Nexus cover sources:

- `covers.json`: each cover's mod folder (`<Mod>/nexus` is the output) and the CLI `args` its committed cover was rendered with.
- `assets/<cover>/`: the assets of each cover (`coop`, `action`, `storm`, `speed`, `abyss`).

The engine that builds them (compile, render, check, zoom, sheet, compare, reference farmer, font) and the pixel editor live in the user-level `pixel-artist` skill at `~/.claude/skills/pixel-artist/tools/`. Run them from the repo root, e.g.:

```bash
~/.claude/skills/pixel-artist/tools/cover/check.sh
~/.claude/skills/pixel-artist/tools/cover/render.sh DodgeRoll/nexus action
python3 ~/.claude/skills/pixel-artist/tools/pixel-editor/serve.py
```

Docs: `~/.claude/skills/pixel-artist/tools/cover/README.md` and its `assets/SCHEMA.md` (asset format).
