#!/usr/bin/env bash
# Flush the world to disk and archive it to backups/.
set -euo pipefail
cd "$(dirname "$0")/.."

python3 -m bridge cmd "save-all flush" >/dev/null
mkdir -p backups
out="backups/world-$(date +%Y%m%d-%H%M%S).tar.gz"
tar -czf "$out" -C server $(cd server && ls -d world*)
echo "Backed up to $out"
