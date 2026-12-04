# reference-local

Local-only reference images for style comparison (for example a native-size crop of an official Stardew Valley sprite, or an unpacked game asset). Everything here except this README is gitignored: never commit game assets. Compare a cover with one:

```bash
tools/cover/compare.sh <Mod>/nexus/cover.png tools/cover/reference-local/<ref>.png
```
