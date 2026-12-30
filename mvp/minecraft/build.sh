#!/bin/zsh
# Make every layer of Suzuka in order, join them and check them. Run from anywhere.
set -e
cd "${0:h}"
export VOL=${VOL:-main} PYTHONPATH=.
py=(../geopackage/.venv/bin/python -W ignore)
for s in ${@:-site track pits stands tunnels landmarks roads buildings land trees}; do echo "== $s"; $py suzuka/$s.py; done
$py compose.py
$py check.py
