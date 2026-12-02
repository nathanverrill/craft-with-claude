#!/usr/bin/env bash
# Flush the world to disk and archive it to backups/.
set -euo pipefail
cd "$(dirname "$0")/.."

worlds=()
for dir in server/world*/; do
  [[ -d $dir ]] && worlds+=("$(basename "$dir")")
done
(( ${#worlds[@]} )) || { echo "No world folders found in server/" >&2; exit 1; }

python3 -m bridge cmd "save-all flush" >/dev/null
mkdir -p backups
out="backups/world-$(date +%Y%m%d-%H%M%S).tar.gz"
tar -czf "$out" -C server "${worlds[@]}"
echo "Backed up to app/$out"
