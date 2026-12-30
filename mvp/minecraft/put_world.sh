#!/bin/zsh
# Stop the server, write the composed volume into the active world, start it again and ask it for a few blocks.
set -e
cd "${0:h}/../.."
export VOL=${VOL:-main} PYTHONPATH=app
want=${1:?name the world this is meant for, such as world-v13}
python3 -m bridge world list | grep -qx "Active world: $want" || { echo "the active world is not $want"; exit 1; }
if python3 -m bridge cmd list 2>/dev/null | grep -q "There are [1-9]"; then echo "players are online: ask them to leave first"; exit 1; fi
docker compose --project-directory app stop 2>&1 | tail -1
dir=$(cd app && python3 -c "from bridge.common import load_env; load_env(); from bridge.worlds import region_dir; print(region_dir())")
[[ $dir = /* ]] || dir=$PWD/app/$dir
(cd mvp/minecraft && PYTHONPATH=../../app ../geopackage/.venv/bin/python -W ignore world.py "$dir" --server-stopped)
docker compose --project-directory app start 2>&1 | tail -1
for i in {1..60}; do python3 -m bridge cmd difficulty 2>/dev/null | grep -q ifficulty && break; sleep 4; done
python3 -m bridge column 0 0 200 0 -740 1270
