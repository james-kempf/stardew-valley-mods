#!/usr/bin/env bash
# Render <out-dir>/cover.svg and <out-dir>/cover.png (1280x720, nearest-neighbour).
# Usage: tools/cover/render.sh <out-dir> <cover> [--title L]... [--tagline T] [--ribbon R] [--scene S] [--name N]
#   e.g. tools/cover/render.sh AutoSplitScreenCoop/nexus coop --ribbon "Player 2 joins"
set -euo pipefail

if [[ $# -lt 1 || "$1" == -h || "$1" == --help ]]; then
  sed -n '2,4p' "$0" | sed 's/^# \{0,1\}//'
  exit $([[ $# -lt 1 ]] && echo 2 || echo 0)
fi

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
out="$1"; shift
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT

python3 -I "$here/compile.py" --out-dir "$out" "$@"
# The SVG is already 1280x720 with every rect on a 5px cell: rasterise 1:1, no resampling
inkscape "$out/cover.svg" -w 1280 -h 720 -o "$tmp/cover.png" 2>/dev/null
magick "$tmp/cover.png" -strip "$out/cover.png"
echo "wrote $out/cover.svg and $out/cover.png"
