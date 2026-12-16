#!/usr/bin/env bash
# Run lftp commands against the Apex server with the login in app/deploy.env,
# the same way scripts/deploy.sh does: the password goes in through the
# environment, and the host and user are left out of what is printed.
#
#   scripts/apex.sh "ls"
#   scripts/apex.sh "cd plugins; put downloads/apex/Geyser-Spigot.jar"
#
# Only for setting up the Apex server's files (plugins, configs) when asked.
# The world goes up with scripts/deploy.sh (/deploy).
set -euo pipefail
cd "$(dirname "$0")/.."

for file in deploy.env; do
  [[ -f $file ]] || continue
  while IFS='=' read -r key value; do
    [[ $key == APEX_* ]] || continue
    value="${value%\"}"; value="${value#\"}"; value="${value%\'}"; value="${value#\'}"
    [[ -n ${!key:-} ]] || export "$key=$value"
  done < "$file"
done

: "${APEX_HOST:?set APEX_HOST in app/deploy.env}" "${APEX_USER:?set APEX_USER in app/deploy.env}" "${APEX_PASS:?set APEX_PASS in app/deploy.env}"
command -v lftp >/dev/null || { echo "lftp not found: brew install lftp" >&2; exit 1; }
(( $# == 1 )) || { echo "usage: scripts/apex.sh \"<lftp commands>\"" >&2; exit 1; }

proto="${APEX_PROTO:-sftp}"
case "$proto" in
  sftp) url_proto=sftp; port="${APEX_PORT:-22}"; tls="" ;;
  ftps) url_proto=ftp;  port="${APEX_PORT:-21}"
        tls="set ftp:ssl-force yes; set ftp:ssl-protect-data yes; set ftp:ssl-protect-list yes; set ssl:verify-certificate yes;" ;;
  *) echo "APEX_PROTO='$proto' refused: use sftp or ftps. Plain ftp is not encrypted." >&2; exit 1 ;;
esac

export LFTP_PASSWORD="$APEX_PASS"
lftp --env-password -u "$APEX_USER" -p "$port" \
  -e "set cmd:fail-exit yes; set net:max-retries 2; $tls $1; quit" "$url_proto://$APEX_HOST" 2>&1 |
  sed -E -e 's#(s?ftp)://[^/ ]*#\1://apex#g' -e "s#$APEX_USER#<user>#g" -e "s#$APEX_HOST#<apex host>#g" \
        -e 's#[A-Za-z0-9.-]+\.apexhosting\.gdn#<apex host>#g' -e 's#mc[0-9]{4,}#<account>#g' -e "s#file:$PWD/#file:app/#g"
