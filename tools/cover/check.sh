#!/usr/bin/env bash
# Compile every cover (or the named ones) to a temp dir, validate, and compare with the committed
# <Mod>/nexus/cover.svg. Prints UNCHANGED/CHANGED per cover; exits 1 if any validator fails.
# Usage: tools/cover/check.sh [cover...]      (default: coop action storm speed)
set -uo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
repo="$(cd "$here/../.." && pwd)"
declare -A MOD=([coop]=AutoSplitScreenCoop [action]=DodgeRoll [storm]=DeadlyLightning [speed]=PerformanceBundle)
covers=("$@"); [[ ${#covers[@]} -eq 0 ]] && covers=(coop action storm speed)
tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
fail=0
for c in "${covers[@]}"; do
  if python3 -I "$here/compile.py" "$c" --out-dir "$tmp/$c" >"$tmp/$c.log" 2>&1; then
    status=valid
  else
    status=INVALID; fail=1; sed 's/^/    /' "$tmp/$c.log"
  fi
  mod="${MOD[$c]:-}"; cmpres="no committed cover"
  if [[ -n "$mod" && -f "$repo/$mod/nexus/cover.svg" && -f "$tmp/$c/cover.svg" ]]; then
    if cmp -s "$tmp/$c/cover.svg" "$repo/$mod/nexus/cover.svg"; then cmpres=UNCHANGED; else cmpres=CHANGED; fi
  fi
  echo "$c: $status, $cmpres"
done
exit $fail
