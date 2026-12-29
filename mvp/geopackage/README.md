# Circuit GeoPackage

> Craft with Claude · © 2026 Nathan Verrill · github.com/nathanverrill/craft-with-claude · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

A real circuit as measured geography, in one GeoPackage, read in QGIS. Nothing here knows about
Minecraft, LEGO or any other platform, and the scripts know nothing about any one circuit:
everything about Monaco is in `circuits/monaco.toml`.

```
circuits/<circuit>.toml   the circuit: box, relation, sources with their terms, pilot stretches
fetch.py      each source, once, kept as received, with a row in sources.csv   (needs the network)
sources.py    each source into the GeoPackage as it is                         (src_* layers)
lidar.py      fine rasters from the classified point cloud
drawing.py    a to-scale vector drawing registered to the ground               (ref_drawing_*)
build.py      the circuit's own layers, each feature with its sources and evidence
check.py      measurements and overlaps                                        (report.md, check_*)
qgis_project.py   a QGIS project over it all (run with QGIS's Python)
run.sh        the chain after fetching
```

Everything it reads and writes is under `mvp/data/geopackage/<circuit>/` (not in git):
`raw/` as fetched, `sources.csv`, `derived/` rasters, `<circuit>_<year>.gpkg`, `.qgz`, `report.md`.

Set up once: `uv venv --python 3.13 .venv && uv pip install --python .venv/bin/python geopandas pyogrio
rasterio pymupdf mapbox-vector-tile requests pillow scipy "laspy[lazrs]"`, and QGIS.

The annotated GeoJSON maps are made by a second chain in this folder (`align.py`, `lap.py`, `strips.py`, `edges.py`,
`look.py`, `circuit_geojson.py`, `fia_map.py`, `draw.py`), step by step in `docs/circuit-guide.md`.

## What the layers mean

| Layer | What it is | Lasting or race-day |
|---|---|---|
| `track_surface` | ground a car can reach between the first lines of protection, from the point cloud; under roofs, the survey map's tunnel area | as set up on the scan date |
| `track_edges`, `track_edges_smoothed` | that surface's edge, by what bounds each piece; and with a 9 m running median | as set up on the scan date |
| `barriers` | edge pieces bounded by something standing 0.25 to 2.5 m high | marked permanent where the survey map draws a line, else temporary or unmapped |
| `paint` | bright paint on the ground: kerbs and markings | as painted on the scan date |
| `carriageway` | the road area from the survey map | permanent |
| `covered` | roofed stretches | permanent |
| `centreline`, `stations` | midway between the edges; a point every metre with widths and height | derived |
| `runoff_candidates` | reachable ground well outside the drawn ribbon | to be named by eye |
| `ref_drawing_*` | the FIA drawing, registered; names and places things, not edge evidence | drawing of the layout year |
| `check_overlaps`, `check_position` | footprints on the track surface; each source's offset from the scan | |

**Legal racing limits (the white lines) are not derived.** Nothing in hand shows them reliably.

## Rights

`sources.csv` and the `terms` on each source in the settings file say what may be done with each.
The Monaco government's map services state that they are reserved for government use; they are used
here on Nathan's decision for private, non-commercial research. That is not a licence: nothing taken
or derived from them, nor from the FIA drawings, is to be published or passed on. An open-only copy
is the features whose `sources` are only `osm`, `ign_lidar` and `ign_ortho`.
