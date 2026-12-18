"""What a landmark's builder starts from: the scan, the map's outline, the track and the photos.

    PYTHONPATH=app python3 app/generators/circuit/landmark_scan.py <slug> <key> --osm app/out/geo/monaco.osm.json \
        --ids <osm id> [<osm id> ...] [--margin 15] [--name "<what it is>"]

Writes app/out/circuit/<slug>/landmarks/<key>_scan.json, row by row (z from z1, north) and column by
column (x from x1, west), all in blocks:
  ground_y, surface_y  the scan's bare ground and top surface (roofs, towers, trees) as a block y
  footprint            1 inside the map's outline of the named ways or relations
  track                1 where the track strip owns the column; 2 where it is a tunnel (build only above
                       track_top_y there); 0 elsewhere
  track_top_y          the strip's top y in its columns (the tunnel roof in a tunnel), else null
  photo_tiles          the aerial photo tiles (256 px, north up) over the box, each with the blocks it covers
  missing_tiles        tiles over the box that were never fetched (fetching needs the person's go)
The box is the outline's bounds plus --margin metres. One line is printed; the file holds the rest.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP), str(APP / "generators")]
from generators.circuit.common import Frame, Raster, out_dir, say  # noqa: E402
from generators.circuit.rasterize import features, fill, ring_xz, rings_of  # noqa: E402
from generators.circuit.strip import load_mask  # noqa: E402

TILES = APP / "out/geo/tiles/ign/19"
Z = 19


def tile_of(lat: float, lon: float) -> tuple[int, int]:
    n = 2 ** Z
    x = int((lon + 180) / 360 * n)
    y = int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n)
    return x, y


def tile_corner(tx: int, ty: int) -> tuple[float, float]:
    """(lat, lon) of a tile's north-west corner."""
    n = 2 ** Z
    lon = tx / n * 360 - 180
    lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * ty / n))))
    return lat, lon


def scan(slug: str, key: str, osm: Path, ids: list[int], margin_m: float, name: str) -> dict:
    f = Frame.load(slug)
    feats = [ft for ft in features(osm) if ft.get("id") in ids]
    if not feats:
        raise SystemExit(f"none of {ids} is in {osm}")
    rings = [ring_xz(f, r) for ft in feats for r in rings_of(ft)]
    if not rings:
        raise SystemExit(f"{ids}: no closed outline")
    inside = fill(rings)
    xs = [p[0] for r in rings for p in r]
    zs = [p[1] for r in rings for p in r]
    m = f.blocks(margin_m)
    x1, x2 = math.floor(min(xs) - m), math.ceil(max(xs) + m)
    z1, z2 = math.floor(min(zs) - m), math.ceil(max(zs) + m)
    G, S = Raster.load(f, "ground"), Raster.load(f, "surface")
    mask = load_mask(slug)

    def yy(v):
        return None if math.isnan(v) else f.y(v)
    ground, surface, foot, track, top = [], [], [], [], []
    for z in range(z1, z2 + 1):
        ground.append([yy(G.at(x, z)) for x in range(x1, x2 + 1)])
        surface.append([yy(S.at(x, z)) for x in range(x1, x2 + 1)])
        foot.append([1 if (x, z) in inside else 0 for x in range(x1, x2 + 1)])
        row_t, row_y = [], []
        for x in range(x1, x2 + 1):
            c = mask.get((x, z))
            row_t.append(0 if c is None else 2 if c[2] else 1)
            row_y.append(None if c is None else c[1])
        track.append(row_t)
        top.append(row_y)
    have, missing = [], []
    (la, lo), (lb, lb_lon) = f.latlon(x1, z1), f.latlon(x2, z2)
    tx1, ty1 = tile_of(la, lo)
    tx2, ty2 = tile_of(lb, lb_lon)
    for tx in range(tx1, tx2 + 1):
        for ty in range(ty1, ty2 + 1):
            p = TILES / f"{tx}_{ty}.jpg"
            nw, se = tile_corner(tx, ty), tile_corner(tx + 1, ty + 1)
            bx1, bz1 = f.xz(*nw)
            bx2, bz2 = f.xz(*se)
            entry = {"file": str(p.relative_to(APP)), "blocks_x": [round(bx1, 1), round(bx2, 1)],
                     "blocks_z": [round(bz1, 1), round(bz2, 1)]}
            (have if p.exists() else missing).append(entry)
    return {
        "about": (f"{name} (OSM {ids}) at {f.scale} m a block across and up. Rows are z from z1 (north) to "
                  "z2, columns x from x1 (west) to x2. track: 1 strip (never build in that column), 2 tunnel "
                  "(build only above track_top_y). A photo tile is 256 px north up; blocks_x/blocks_z give "
                  "the blocks its left/right and top/bottom edges fall on. Sources: IGN LiDAR HD (Etalab "
                  "Open Licence 2.0), IGN aerial photos (IGN-F / Geoportail, Etalab), OpenStreetMap (ODbL)."),
        "key": key, "name": name, "osm_ids": ids, "sea_y": f.sea_y, "metres_a_block": f.scale,
        "x1": x1, "z1": z1, "x2": x2, "z2": z2,
        "ground_y": ground, "surface_y": surface, "footprint": foot, "track": track, "track_top_y": top,
        "outline_blocks": [[[round(x, 1), round(z, 1)] for x, z in r] for r in rings],
        "tags": {k: v for ft in feats for k, v in ft.get("tags", {}).items()},
        "photo_tiles": have, "missing_tiles": missing,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("slug")
    ap.add_argument("key")
    ap.add_argument("--osm", required=True)
    ap.add_argument("--ids", type=int, nargs="+", required=True)
    ap.add_argument("--margin", type=float, default=15.0)
    ap.add_argument("--name", default="")
    a = ap.parse_args()
    d = scan(a.slug, a.key, Path(a.osm), a.ids, a.margin, a.name or a.key)
    p = out_dir(a.slug) / "landmarks" / f"{a.key}_scan.json"
    p.parent.mkdir(exist_ok=True)
    p.write_text(json.dumps(d, separators=(",", ":")) + "\n")
    n_foot = sum(map(sum, d["footprint"]))
    n_track = sum(1 for r in d["track"] for v in r if v)
    say(f"{a.key}: box x {d['x1']}..{d['x2']}, z {d['z1']}..{d['z2']}; {n_foot:,} columns inside the outline, "
        f"{n_track:,} track columns; {len(d['photo_tiles'])} photo tiles, {len(d['missing_tiles'])} missing -> {p}")


if __name__ == "__main__":
    main()
