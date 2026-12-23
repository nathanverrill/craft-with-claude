#!/bin/sh
# The whole chain for one circuit, in order. Fetching is separate (fetch.py) because it needs the network.
#   ./run.sh circuits/monaco.toml          the pilot stretches
set -e
cd "$(dirname "$0")"
PY=.venv/bin/python
$PY sources.py "$1"     # each source into the GeoPackage as it is
$PY lidar.py "$1"       # fine rasters from the point cloud
$PY drawing.py "$1"     # the to-scale drawing, registered
$PY build.py "$1"       # the circuit's own layers
$PY check.py "$1" > /dev/null   # report.md and the check layers
QGIS_PY=$(ls -d /Applications/QGIS*.app/Contents/MacOS/python* 2>/dev/null | head -1)
[ -n "$QGIS_PY" ] && "$QGIS_PY" qgis_project.py "$1" || echo "QGIS's Python not found: project file not written"
