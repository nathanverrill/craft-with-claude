#!/bin/sh
# Prove the phone page works with no internet: runs prove_offline.py inside a
# macOS sandbox that refuses every network connection except to this computer.
# --keep leaves the page running in the sandbox for a test from the phone.
set -e
cd "$(dirname "$0")/../.."
# The sandbox refuses even the route lookup the bridge uses to find this computer's
# address, so it is found here, outside, and passed in.
BRIDGE_LAN_IP=$(cd app && python3 -c 'from bridge.__main__ import lan_ip; print(lan_ip() or "")')
export BRIDGE_LAN_IP
pkill -f "bridge web" 2>/dev/null || true   # an unsandboxed page would hold the port
pkill -f "whisper-server" 2>/dev/null || true
sleep 1
exec sandbox-exec -f app/scripts/offline.sb python3 app/scripts/prove_offline.py "$@"
