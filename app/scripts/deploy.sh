#!/usr/bin/env bash
# Upload the local world to Apex MC Hosting, encrypted only.
#   scripts/deploy.sh --dry-run        list what would change, upload nothing
#   scripts/deploy.sh                  back up the remote world, then upload
#   scripts/deploy.sh --as runway-v1   upload as a separate world folder of that
#                                      name; the live world is left alone
# Stop the Apex server from its panel before a real deploy, unless --as names
# a world the server is not running. To load a named world, put its name in
# the "World" field of the Apex panel and restart.
#
# APEX_PROTO must be sftp or ftps (explicit TLS, certificate checked).
# Plain ftp is refused: the password and the world would cross the network
# in the clear. If Apex offers neither, copy the world by hand instead.
set -euo pipefail
cd "$(dirname "$0")/.."

# The Apex login is in deploy.env; .env has only the APEX_GAMERTAG label.
# Read only the APEX_* lines. Never `source` a file: that would run it as shell.
for file in deploy.env .env; do
  [[ -f $file ]] || continue
  while IFS='=' read -r key value; do
    [[ $key == APEX_* ]] || continue
    value="${value%\"}"; value="${value#\"}"; value="${value%\'}"; value="${value#\'}"
    # A real environment variable wins, then deploy.env, then .env.
    [[ -n ${!key:-} ]] || export "$key=$value"
  done < "$file"
done

: "${APEX_HOST:?set APEX_HOST in app/deploy.env}" "${APEX_USER:?set APEX_USER in app/deploy.env}" "${APEX_PASS:?set APEX_PASS in app/deploy.env}"
command -v lftp >/dev/null || { echo "lftp not found: brew install lftp" >&2; exit 1; }

proto="${APEX_PROTO:-sftp}"
case "$proto" in
  sftp) url_proto=sftp; port="${APEX_PORT:-22}"
        tls="" ;;
  ftps) url_proto=ftp;  port="${APEX_PORT:-21}"
        tls="set ftp:ssl-force yes; set ftp:ssl-protect-data yes; set ftp:ssl-protect-list yes; set ssl:verify-certificate yes;" ;;
  *) echo "APEX_PROTO='$proto' refused: use sftp or ftps. Plain ftp is not encrypted." >&2; exit 1 ;;
esac

dry="" as=""
while (( $# )); do
  case "$1" in
    --dry-run) dry="--dry-run" ;;
    --as) as="${2:-}"; shift
          # The name goes into the lftp script and becomes a folder on Apex.
          [[ $as =~ ^[A-Za-z0-9_-]+$ ]] || { echo "--as needs a name of letters, digits, - and _" >&2; exit 1; } ;;
    *) echo "Unknown option: $1" >&2; exit 1 ;;
  esac
  shift
done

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
remotes=()
for w in "${worlds[@]}"; do
  # With --as, local "world" goes to the named folder (and "world_x" to "name_x").
  remote="${as:+$as${w#world}}"; remote="${remote:-$w}"
  remotes+=("$remote")
  if [[ -z "$dry" ]]; then
    mkdir -p "$backup"
    # The remote world may not exist yet; that's fine.
    script+=" set cmd:fail-exit no; mirror $remote $backup/$remote; set cmd:fail-exit yes;"
  fi
  script+=" mirror -R --delete --exclude session.lock $dry server/$w $remote;"
done

# The password goes in through the environment, not the command line.
export LFTP_PASSWORD="$APEX_PASS"
# lftp prints each transfer with the login and host in it: leave those out.
lftp --env-password -u "$APEX_USER" -p "$port" \
  -e "$script quit" "$url_proto://$APEX_HOST" 2>&1 |
  sed -E -e 's#(s?ftp)://[^/ ]*#\1://apex#g' -e "s#file:$PWD/#file:app/#g"

if [[ -n "$dry" ]]; then
  echo "Dry run only. Nothing was uploaded."
else
  echo "Deployed: ${remotes[*]}. Remote backup saved in app/$backup/"
  [[ -z $as ]] || echo "To load it, set the World field in the Apex panel to: $as"
fi
if [[ -n ${APEX_GAMERTAG:-} ]]; then
  echo "Production Xbox friend account: $APEX_GAMERTAG (console players add it as a friend to join)."
else
  echo "APEX_GAMERTAG is not set in app/.env: console players will not know which Xbox account to add."
fi
