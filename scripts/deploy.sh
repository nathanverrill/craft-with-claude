#!/usr/bin/env bash
# Upload the local world to Apex MC Hosting.
#   scripts/deploy.sh --dry-run   list what would change, upload nothing
#   scripts/deploy.sh             back up the remote world, then upload
# Stop the Apex server from its panel before a real deploy.
set -euo pipefail
cd "$(dirname "$0")/.."

set -a; source .env; set +a
: "${APEX_HOST:?set APEX_HOST in .env}" "${APEX_USER:?set APEX_USER in .env}" "${APEX_PASS:?set APEX_PASS in .env}"
command -v lftp >/dev/null || { echo "lftp not found: brew install lftp" >&2; exit 1; }

dry=""
[[ "${1:-}" == "--dry-run" ]] && dry="--dry-run"

python3 -m bridge cmd "save-all flush" >/dev/null
worlds=$(cd server && ls -d world*)
backup="backups/apex-$(date +%Y%m%d-%H%M%S)"

script="set cmd:fail-exit yes; set net:max-retries 2;"
for w in $worlds; do
  if [[ -z "$dry" ]]; then
    mkdir -p "$backup"
    # The remote world may not exist yet on a fresh server; that's fine.
    script+=" set cmd:fail-exit no; mirror $w $backup/$w; set cmd:fail-exit yes;"
  fi
  script+=" mirror -R --delete --exclude session.lock $dry server/$w $w;"
done

export LFTP_PASSWORD="$APEX_PASS"
lftp --env-password -u "$APEX_USER" -p "${APEX_PORT:-21}" \
  -e "$script quit" "${APEX_PROTO:-ftp}://$APEX_HOST"

if [[ -n "$dry" ]]; then
  echo "Dry run only. Nothing was uploaded."
else
  echo "Deployed: $worlds. Remote backup saved in $backup/"
fi
