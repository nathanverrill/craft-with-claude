"""Step 2: fine rasters from the classified LiDAR point cloud, along the stretches being worked on.

    python lidar.py circuits/<circuit>.toml [--all]

For each cell (0.25 m, in the point cloud's own grid) under the corridor it writes, to derived/:
  lidar_ground.tif     road and ground height (median of ground-class points)
  lidar_low.tif        tallest thing between 0.3 m and 2.5 m above the ground: barriers, walls, cars, fences
  lidar_over.tif       lowest thing more than 2.5 m above the ground: roofs, canopies, bridges, trees
  lidar_intensity.tif  how brightly the ground returned the laser: paint shows up
  lidar_density.tif    ground points per cell (0 means the scanner did not see the ground there)
The date the points were flown is in sources.csv; nothing here knows which circuit it is.
"""
import json, sys
import laspy
import numpy as np
import rasterio
from rasterio.transform import from_origin
from pyproj import Transformer
from shapely.geometry import box, shape
from shapely.ops import transform, unary_union
import common

CELL, LOW, HIGH = 0.25, 0.3, 2.5


def run(cfg, whole=False):
    line = common.route(cfg)[0]
    parts = [line] if whole else [p[3] for p in common.pilot(cfg, line)]
    src = next(s for s in cfg["source"] if s["kind"] == "ign_lidar_hd")
    raw, out = cfg["dir"] / "raw" / src["id"], cfg["dir"] / "derived"
    files = sorted(raw.glob("*.copc.laz"))
    with laspy.open(files[0]) as f:
        crs = f.header.parse_crs()
    crs = crs.to_epsg() and f"EPSG:{crs.to_epsg()}" or "EPSG:2154"
    t = Transformer.from_crs(cfg["circuit"]["crs"], crs, always_xy=True)
    area = transform(t.transform, unary_union(parts).buffer(cfg["circuit"].get("corridor_m", 60)))
    x0, y0, x1, y1 = [np.floor(v / CELL) * CELL for v in area.bounds]
    w, h = int((x1 - x0) / CELL) + 1, int((y1 - y0) / CELL) + 1
    with rasterio.open(out / "ground.vrt") as g:      # IGN's own 0.5 m ground model, to measure heights from
        win = rasterio.windows.from_bounds(x0, y0, x0 + w * CELL, y0 + h * CELL, g.transform)
        base = g.read(1, window=win, out_shape=(h, w), resampling=rasterio.enums.Resampling.bilinear, boundless=True, fill_value=np.nan)
        base[base < -1000] = np.nan
    zsum = np.full((h, w), np.nan, "float32"); low = np.full((h, w), np.nan, "float32"); over = np.full((h, w), np.nan, "float32")
    isum = np.zeros((h, w), "float64"); n = np.zeros((h, w), "uint16")
    ground_z = [[] for _ in range(1)]
    gz, gi = [], []
    for f in files:
        with laspy.CopcReader.open(f) as r:
            hb = box(*r.header.mins[:2], *r.header.maxs[:2])
            if not hb.intersects(area): continue
            for geom in (area.geoms if hasattr(area, "geoms") else [area]):
                bx0, by0, bx1, by1 = geom.intersection(hb).bounds if geom.intersects(hb) else (0, 0, 0, 0)
                if bx1 <= bx0: continue
                p = r.query(laspy.copc.Bounds(mins=np.array([bx0, by0]), maxs=np.array([bx1, by1])))
                x, y, z, c, inten = np.asarray(p.x), np.asarray(p.y), np.asarray(p.z), np.asarray(p.classification), np.asarray(p.intensity)
                col, row = ((x - x0) / CELL).astype(int), ((y0 + h * CELL - y) / CELL).astype(int)
                ok = (col >= 0) & (col < w) & (row >= 0) & (row < h) & (c != 65) & (c != 66)   # 65 artefacts, 66 virtual points
                col, row, z, c, inten = col[ok], row[ok], z[ok], c[ok], inten[ok]
                above = z - base[row, col]
                g = c == 2
                gz.append((row[g], col[g], z[g], inten[g]))
                m = (~g) & (above > LOW) & (above <= HIGH)
                np.fmax.at(low, (row[m], col[m]), above[m].astype("float32"))
                m = (~g) & (above > HIGH)
                np.fmin.at(over, (row[m], col[m]), above[m].astype("float32"))
                print(f"  {f.name}: {ok.sum():,} points")
    row, col, z, inten = (np.concatenate(a) for a in zip(*gz))
    np.add.at(n, (row, col), 1); np.add.at(isum, (row, col), inten)
    zs = np.zeros((h, w), "float64"); np.add.at(zs, (row, col), z)
    ground = np.where(n > 0, zs / np.maximum(n, 1), np.nan).astype("float32")
    inten_mean = np.where(n > 0, isum / np.maximum(n, 1), np.nan).astype("float32")
    prof = dict(driver="GTiff", width=w, height=h, count=1, crs=crs, transform=from_origin(x0, y0 + h * CELL, CELL, CELL), compress="deflate", tiled=True)
    for name, a, dt in (("ground", ground, "float32"), ("low", low, "float32"), ("over", over, "float32"), ("intensity", inten_mean, "float32"), ("density", n, "uint16")):
        with rasterio.open(out / f"lidar_{name}.tif", "w", dtype=dt, nodata=(None if dt == "uint16" else np.nan), **prof) as d:
            d.write(a.astype(dt), 1)
    print(f"  derived/lidar_*.tif: {w} x {h} cells of {CELL} m; ground seen in {100 * (n > 0).mean():.0f}% of the box")


if __name__ == "__main__":
    run(common.load(sys.argv[1]), "--all" in sys.argv)
