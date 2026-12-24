#!/usr/bin/env python3
"""Read a height raster across and along a circuit's centre line.

  track_sections.py SURFACE.tif CENTRELINE.gpkg --width 12 [--step 5] [--split 5]
                    [--noise 0.02] [--csv out.csv] [--png out.png]

Per station: height, grade, cross slope, crown, holes and spikes; for the lap:
how much of the bump signal stands above the noise of the data. Reads only.
Cross slope is positive when the left side, looking along the line, is higher.
Needs numpy, rasterio, GeoPandas and Shapely; matplotlib only for --png.
"""
import argparse
import csv
import math
import sys

import geopandas as gpd
import numpy as np
import rasterio
from shapely.geometry import LineString
from shapely.ops import linemerge


def sample(z, inv, x, y):
    """Bilinear heights at map positions; NaN outside, or beside nodata."""
    c, r = inv * (np.asarray(x, float), np.asarray(y, float))
    c, r = c - 0.5, r - 0.5
    c0, r0 = np.floor(c).astype(int), np.floor(r).astype(int)
    ok = (c0 >= 0) & (r0 >= 0) & (c0 < z.shape[1] - 1) & (r0 < z.shape[0] - 1)
    c0k, r0k = np.where(ok, c0, 0), np.where(ok, r0, 0)
    fc, fr = c - c0, r - r0
    v = ((z[r0k, c0k] * (1 - fc) + z[r0k, c0k + 1] * fc) * (1 - fr)
         + (z[r0k + 1, c0k] * (1 - fc) + z[r0k + 1, c0k + 1] * fc) * fr)
    return np.where(ok, v, np.nan)


def frame(line, s, reach=2.0):
    """Points on the line at distances s, and the unit normals to the left."""
    n, closed = line.length, line.is_ring
    wrap = (lambda d: d % n) if closed else (lambda d: min(max(d, 0), n))
    at = lambda d: line.interpolate(wrap(d)).coords[0][:2]
    p = np.array([at(d) for d in s])
    t = np.array([at(d + reach) for d in s]) - np.array([at(d - reach) for d in s])
    t /= np.linalg.norm(t, axis=1)[:, None]
    return p, np.column_stack([-t[:, 1], t[:, 0]])


def bends(line, s, reach=15.0):
    """Signed curvature (1/m), left positive, over 2 x reach metres."""
    lo, hi = np.asarray(s) - reach, np.asarray(s) + reach
    if not line.is_ring:
        lo, hi = np.clip(lo, 0, line.length), np.clip(hi, 0, line.length)
    (_, a), (_, b) = frame(line, lo), frame(line, hi)
    turn = np.arctan2(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0], (a * b).sum(1))
    return turn / (hi - lo)


def section(u, v, limit):
    """Cross slope %, crown (m, middle above the edges), and spikes in one row."""
    ok = np.isfinite(v)
    if ok.sum() < 5 or ok.mean() < 0.5:
        return math.nan, math.nan, []
    keep = ok.copy()
    for _ in range(3):  # refit without what stands out, so a spike cannot tilt it
        k = np.polyfit(u[keep], v[keep], 2)
        off = np.abs(v - np.polyval(k, u))
        new = ok & (off <= limit)
        if new.sum() < max(5, 0.5 * ok.sum()) or (new == keep).all():
            break
        keep = new
    half = (u[-1] - u[0]) / 2
    return 100 * k[1], -k[0] * half ** 2, list(np.flatnonzero(ok & (off > limit)))


def short_wave(z, step, split):
    """What is left of a profile after a local quadratic over `split` metres."""
    m = max(2, round(split / step / 2))
    x = np.arange(-m, m + 1)
    w = np.linalg.pinv(np.vander(x, 3))[2]
    out = np.full(len(z), math.nan)
    if len(z) > 2 * m:
        out[m:-m] = z[m:-m] - np.convolve(z, w[::-1], "valid")
    return out


def read_line(path, crs):
    g = gpd.read_file(path)
    if g.crs is None:
        sys.exit("FAULT: the line has no coordinate system")
    geom = g.to_crs(crs).union_all()
    if geom.geom_type == "MultiLineString":
        geom = linemerge(geom)
    if geom.geom_type != "LineString":
        sys.exit("FAULT: need one continuous line, got " + geom.geom_type)
    return LineString([c[:2] for c in geom.coords])


def survey(z, transform, line, width, step=5.0, split=5.0, limit=0.05):
    inv, px = ~transform, abs(transform.a)
    s = np.arange(0, line.length, step)
    p, nrm = frame(line, s)
    u = np.arange(-width / 2, width / 2 + 1e-9, max(px, 0.1))
    grid = sample(z, inv, p[:, :1] + nrm[:, :1] * u, p[:, 1:] + nrm[:, 1:] * u)
    centre = sample(z, inv, p[:, 0], p[:, 1])
    grade = 100 * np.gradient(centre, step) if len(s) > 1 else np.zeros(len(s))
    rows = []
    for i, (d, curve) in enumerate(zip(s, bends(line, s))):
        slope, crown, spikes = section(u, grid[i], limit)
        lean = ""
        if abs(curve) > 1 / 300 and abs(slope) >= 0.5:
            lean = "banked" if slope * curve < 0 else "off-camber"
        rows.append(dict(
            distance=round(float(d), 1), x=round(p[i, 0], 2), y=round(p[i, 1], 2),
            height=round(float(centre[i]), 3), grade_pct=round(float(grade[i]), 2),
            cross_slope_pct=round(slope, 2), crown_m=round(crown, 3), corner=lean,
            hole_pct=round(100 * float(np.isnan(grid[i]).mean())),
            spikes=" ".join(f"{u[j]:+.1f}" for j in spikes)))
    fine = max(px, 0.1)
    fs = np.arange(0, line.length, fine)
    q, _ = frame(line, fs)
    bump = short_wave(sample(z, inv, q[:, 0], q[:, 1]), fine, split)
    return rows, u, grid, bump


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("surface")
    a.add_argument("line")
    a.add_argument("--width", type=float, required=True, help="metres of road to read")
    a.add_argument("--step", type=float, default=5.0)
    a.add_argument("--split", type=float, default=5.0, help="bumps are shorter than this")
    a.add_argument("--spike", type=float, default=0.05, help="metres off the fitted section")
    a.add_argument("--noise", type=float, help="known height noise of the data, metres")
    a.add_argument("--csv")
    a.add_argument("--png", help="sections drawn with height x20")
    o = a.parse_args(argv)
    with rasterio.open(o.surface) as r:
        if r.crs is None or not r.crs.is_projected:
            sys.exit("FAULT: the surface needs a projected coordinate system in metres")
        if abs(r.crs.linear_units_factor[1] - 1) > 1e-6:
            sys.exit("FAULT: the surface's units are not metres")
        if r.transform.b or r.transform.d:
            sys.exit("FAULT: the surface is rotated; warp it first")
        z = r.read(1, masked=True).astype(float).filled(np.nan)
        transform, px, crs = r.transform, abs(r.transform.a), r.crs
    line = read_line(o.line, crs)
    rows, u, grid, bump = survey(z, transform, line, o.width, o.step, o.split, o.spike)
    slopes = np.array([r["cross_slope_pct"] for r in rows])
    if not np.isfinite(slopes).any():
        sys.exit("FAULT: no section has enough heights; do the line and surface overlap?")
    print(f"{len(rows)} sections over {line.length:.0f} m, cell {px:g} m")
    print(f"cross slope {np.nanmin(slopes):+.2f} to {np.nanmax(slopes):+.2f} %, "
          f"median {np.nanmedian(slopes):+.2f} (left side higher is +)")
    off = [r["distance"] for r in rows if r["corner"] == "off-camber"]
    print(f"off-camber in a corner at {len(off)} sections" +
          (": " + ", ".join(map(str, off[:8])) if off else ""))
    print(f"sections with holes: {sum(r['hole_pct'] > 0 for r in rows)}; "
          f"with spikes over {o.spike:g} m: {sum(bool(r['spikes']) for r in rows)}")
    good = bump[np.isfinite(bump)]
    if len(good):
        rms = float(np.sqrt((good ** 2).mean()))
        print(f"short-wave height (under {o.split:g} m): RMS {rms * 1000:.1f} mm", end="")
        if o.noise:
            print(" - no more than the data's noise: these are not bumps"
                  if rms < 1.5 * o.noise else " - above the data's noise", end="")
        else:
            print(" - give --noise to know whether it is road or scanner", end="")
        print()
    if px > 0.25:
        print("NOTE: cells over 0.25 m cannot show kerb shapes or short bumps")
    if o.csv:
        with open(o.csv, "w", newline="") as f:
            w = csv.DictWriter(f, rows[0])
            w.writeheader()
            w.writerows(rows)
    if o.png:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        pick = np.linspace(0, len(rows) - 1, min(12, len(rows))).astype(int)
        fig, ax = plt.subplots(len(pick), 1, figsize=(8, 1.4 * len(pick)), squeeze=False)
        for x, i in zip(ax[:, 0], pick):
            x.plot(-u, grid[i] - np.nanmean(grid[i]) if np.isfinite(grid[i]).any() else grid[i])
            x.set_aspect(20)
            x.set_ylabel(f"{rows[i]['distance']:g} m", rotation=0, ha="right")
        fig.suptitle("Left to right as driven, height x20")
        fig.savefig(o.png, dpi=110, bbox_inches="tight")


if __name__ == "__main__":
    main()
