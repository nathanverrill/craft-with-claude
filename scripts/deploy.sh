#!/usr/bin/env bash
# Upload the local world to Apex MC Hosting, encrypted only.
#   scripts/deploy.sh --dry-run   list what would change, upload nothing
#   scripts/deploy.sh             back up the remote world, then upload
# Stop the Apex server from its panel before a real deploy.
#
# APEX_PROTO must be sftp or ftps (explicit TLS, certificate checked).
# Plain ftp is refused: the password and the world would cross the network
# in the clear. If Apex offers neither, copy the world by hand instead.
set -euo pipefail
cd "$(dirname "$0")/.."

# Read only the APEX_* lines of .env. Never `source` it: that would run it as shell.
if [[ -f .env ]]; then
  while IFS='=' read -r key value; do
    [[ $key == APEX_* ]] || continue
    value="${value%\"}"; value="${value#\"}"; value="${value%\'}"; value="${value#\'}"
    # Like the bridge: a real environment variable beats .env.
    [[ -n ${!key:-} ]] || export "$key=$value"
  done < .env
fi

: "${APEX_HOST:?set APEX_HOST in .env}" "${APEX_USER:?set APEX_USER in .env}" "${APEX_PASS:?set APEX_PASS in .env}"
command -v lftp >/dev/null || { echo "lftp not found: brew install lftp" >&2; exit 1; }

proto="${APEX_PROTO:-sftp}"
case "$proto" in
  sftp) url_proto=sftp; port="${APEX_PORT:-22}"
        tls="" ;;
  ftps) url_proto=ftp;  port="${APEX_PORT:-21}"
        tls="set ftp:ssl-force yes; set ftp:ssl-protect-data yes; set ftp:ssl-protect-list yes; set ssl:verify-certificate yes;" ;;
  *) echo "APEX_PROTO='$proto' refused: use sftp or ftps. Plain ftp is not encrypted." >&2; exit 1 ;;
esac

dry=""
[[ "${1:-}" == "--dry-run" ]] && dry="--dry-run"

worlds=()
for dir in server/world*/; do
  [[ -d $dir ]] || continue
  name="$(basename "$dir")"
  # World names go into the lftp script, so keep them to plain characters.
  [[ $name =~ ^[A-Za-z0-9_.-]+$ ]] || { echo "Unsafe world folder name: $name" >&2; exit 1; }
  worlds+=("$name")
done
(( ${#worlds[@]} )) || { echo "No world folders found in server/" >&2; exit 1; }

python3 -m bridge cmd "save-all flush" >/dev/null
backup="backups/apex-$(date +%Y%m%d-%H%M%S)"

script="set cmd:fail-exit yes; set net:max-retries 2; $tls"
for w in "${worlds[@]}"; do
  if [[ -z "$dry" ]]; then
    mkdir -p "$backup"
    # The remote world may not exist yet on a fresh server; that's fine.
    script+=" set cmd:fail-exit no; mirror $w $backup/$w; set cmd:fail-exit yes;"
  fi
  script+=" mirror -R --delete --exclude session.lock $dry server/$w $w;"
done

# The password goes in through the environment, not the command line.
export LFTP_PASSWORD="$APEX_PASS"
lftp --env-password -u "$APEX_USER" -p "$port" \
  -e "$script quit" "$url_proto://$APEX_HOST"

if [[ -n "$dry" ]]; then
  echo "Dry run only. Nothing was uploaded."
else
  echo "Deployed: ${worlds[*]}. Remote backup saved in $backup/"
fi
