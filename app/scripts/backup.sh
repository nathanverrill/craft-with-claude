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

mkdir -p backups
out="backups/$level-$(date +%Y%m%d-%H%M%S).tar.gz"
ledger="builds/.worlds/$level"
[[ $level == world && -f builds/index.json ]] && ledger="builds"
extra=()
for item in index.json .undo; do
  [[ -e $ledger/$item ]] && extra+=(-C "$PWD/$ledger" "$item")
done
# While the archive is written nothing may save: hold the bridge's flush lock (so builders'
# flushes wait), turn autosave off, flush once, archive, then turn autosave back on.
python3 - "$out" "$level" "${extra[@]+"${extra[@]}"}" <<'PY'
import fcntl, subprocess, sys
from pathlib import Path
from bridge.common import FLUSHED, connect, load_env
from bridge.rcon import RconError
load_env()
out, level, extra = sys.argv[1], sys.argv[2], sys.argv[3:]
FLUSHED.parent.mkdir(exist_ok=True)
def archive():
    subprocess.run(["tar", "-czf", out, "--exclude", "session.lock", "-C", "server", level, *extra], check=True)

with open(FLUSHED.with_suffix(".lock"), "w") as lock:
    fcntl.flock(lock, fcntl.LOCK_EX)
    try:
        rcon = connect().__enter__()
    except (OSError, RconError):
        rcon = None  # the server is stopped: its files are already complete and nothing is saving
    if rcon is None:
        archive()
    else:
        rcon.command("save-off")
        try:
            rcon.command("save-all flush")
            archive()
        finally:
            rcon.command("save-on")
PY
python3 -m bridge log backup "file=app/$out" "bytes=$(wc -c < "$out" | tr -d ' ')" >/dev/null 2>&1 || true
echo "Backed up $level to app/$out"
