#!/usr/bin/env bash
# Usage: see tools/cover/zoom.py --help
exec python3 -I "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/zoom.py" "$@"
