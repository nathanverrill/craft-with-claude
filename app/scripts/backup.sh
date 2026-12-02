#!/usr/bin/env bash
# Flush the active world to disk and archive it, with its build list, to backups/.
# The active world is LEVEL in .env (see `python3 -m bridge world`).
set -euo pipefail
cd "$(dirname "$0")/.."

# Read only the LEVEL line. Never `source` .env: that would run it as shell.
level="${LEVEL:-}"
if [[ -z $level && -f .env ]]; then
  level="$(sed -n 's/^LEVEL=//p' .env | tail -1)"
  level="${level%\"}"; level="${level#\"}"
fi
level="${level:-world}"
[[ $level =~ ^[A-Za-z0-9_-]+$ ]] || { echo "LEVEL in .env is not a plain folder name" >&2; exit 1; }
[[ -d server/$level ]] || { echo "No world folder server/$level" >&2; exit 1; }

python3 -m bridge cmd "save-all flush" >/dev/null
mkdir -p backups
out="backups/$level-$(date +%Y%m%d-%H%M%S).tar.gz"
ledger="builds/.worlds/$level"
[[ $level == world && -f builds/index.json ]] && ledger="builds"
extra=()
for item in index.json .undo; do
  [[ -e $ledger/$item ]] && extra+=(-C "$PWD/$ledger" "$item")
done
tar -czf "$out" --exclude session.lock -C server "$level" "${extra[@]+"${extra[@]}"}"
python3 -m bridge log backup "file=app/$out" "bytes=$(wc -c < "$out" | tr -d ' ')" >/dev/null 2>&1 || true
echo "Backed up $level to app/$out"
