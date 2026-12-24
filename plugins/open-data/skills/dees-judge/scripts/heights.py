#!/usr/bin/env python3
"""Judge a saved patch of heights: what detail is in it, what is wrong with it, and what
a slope read from it is worth. Reads files only; never goes online.

  heights.py look FILE [--cell M]                  rounding, blocks, spikes, straight steps, finest shape
  heights.py slope --over M --rmse M --cell M      doubt on a slope between two points
  heights.py compare FILE BETTER_FILE              height and slope error against a better survey
  heights.py tile LAT LON [--zoom 15]              tile name, pixel size, and the header check to run

FILE: JSON {"bbox": [south, west, north, east], "size": [cols, rows], "heights": rows north to
south} with an optional "scale" in metres, a .npy array (give --cell), or a GeoTIFF in metres
(needs rasterio). numpy is the only other need.
"""
import argparse
import json
import math
import sys

import numpy as np

M_PER_DEG = 111_320.0


def load(path, cell=None):
    """(heights, cell in metres, bbox or None)"""
    if path.endswith(".npy"):
        if not cell:
            sys.exit("a .npy file needs --cell")
        return np.load(path, allow_pickle=False).astype(float), cell, None
    if path.lower().endswith((".tif", ".tiff")):
        import rasterio
        with rasterio.open(path) as src:
            if src.crs is None or src.crs.is_geographic or src.crs.to_epsg() == 3857:
                if not cell:
                    sys.exit("degrees, web Mercator or no grid: put it in true metres first, or give --cell")
            z = src.read(1, masked=True).astype(float).filled(np.nan)
            return z, cell or abs(src.transform.a), None
    with open(path) as f:
        d = json.load(f)
    z = np.array(d["heights"], float)
    s, w, n, e = d["bbox"]
    return z, cell or d.get("scale") or (n - s) * M_PER_DEG / z.shape[0], d["bbox"]


# -- one patch -------------------------------------------------------------------

def spikes(z, limit=10.0):
    """Cells further than `limit` from the median of their 7 x 7 neighbourhood."""
    p = np.pad(z, 3, mode="edge")
    view = np.lib.stride_tricks.sliding_window_view(p, (7, 7))
    med = np.vstack([np.nanmedian(view[i:i + 64].reshape(-1, z.shape[1], 49), axis=2)
                     for i in range(0, z.shape[0], 64)])
    return np.abs(z - med) > limit, med


def rounding(z):
    """The coarsest of the usual steps that nearly every height sits on."""
    v = z[np.isfinite(z)]
    for q in (1.0, 0.5, 0.1, 0.01, 1 / 256):
        if np.mean(np.abs(v / q - np.round(v / q)) < 1e-3) > 0.995:
            return q
    return 0.0


def blocks(z):
    """Cells per block when whole rows and columns repeat (nearest-neighbour enlargement), else 1."""
    got = []
    for a in (z, z.T):
        same = np.mean(a[:, 1:] == a[:, :-1], axis=0) > 0.99
        if same.all() or same.mean() < 0.3:
            return 1.0
        got.append(a.shape[1] / (np.sum(~same) + 1))
    return max(got)


def straight_steps(z, cell, least=0.5):
    """Dead straight steps running the full height or width: tile or source edges."""
    out = []
    for a, name in ((z, "column"), (z.T, "row")):
        d = np.diff(a, axis=1)
        if d.shape[1] < 8:
            continue
        extra = d[:, 1:-1] - (d[:, :-2] + d[:, 2:]) / 2
        mid = np.nanmedian(extra, axis=0)
        usual = np.nanpercentile(np.abs(mid), 90)  # terraces and ripple repeat; an edge stands alone
        agree = np.nanmean(np.sign(extra) == np.sign(mid), axis=0)
        for i in np.where((np.abs(mid) > max(least, 5 * usual)) & (agree > 0.9))[0]:
            out.append((name, int(i) + 2, round(float(mid[i]), 2)))
    return out


def spectrum(z, cell, seg=128):
    seg = min(seg, min(z.shape) // 2 * 2)
    if seg < 32:
        return None
    win, t = np.hanning(seg), np.arange(seg) - (seg - 1) / 2
    freq = np.fft.rfftfreq(seg, cell)[1:]
    total, n = 0.0, 0
    for a in (z, z.T):
        for i in range(0, a.shape[1] - seg + 1, seg // 2):
            p = a[:, i:i + seg]
            p = p - p.mean(axis=1, keepdims=True)
            p = p - np.outer(p @ t / (t @ t), t)
            total = total + np.median(np.abs(np.fft.rfft(p * win, axis=1)) ** 2, axis=0)[1:]
            n += 1
    return 1 / freq, total / n / (win @ win) * cell * 2


def finest_shape(z, cell, step):
    """Shortest bump-to-bump length (m) that stands above rounding, coming from long to short
    and stopping at the first gap. None: nothing does. (length, at_limit)"""
    got = spectrum(z, cell)
    if got is None:
        return None, False
    length, power = got
    floor = max(step, 1 / 256) ** 2 / 12 * 2 * cell
    edges = np.geomspace(2 * cell, length.max() / 3, 13)
    best = None
    for lo, hi in reversed(list(zip(edges[:-1], edges[1:]))):
        m = (length >= lo) & (length < hi * 1.0001)
        if not m.any():
            continue
        if power[m].mean() < 4 * floor:
            return best, False
        best = float(math.sqrt(lo * hi))
    return best, best is not None


def look(z, cell):
    holes = ~np.isfinite(z)
    filled = np.where(holes, np.nanmedian(z), z)
    bad, med = spikes(filled)
    clean = np.where(bad, med, filled)
    step = rounding(z)
    block = blocks(clean)
    shape, at_limit = finest_shape(clean, cell, step)
    return {"cell": cell, "low": float(np.nanmin(z)), "high": float(np.nanmax(z)),
            "clean_low": float(clean.min()), "clean_high": float(clean.max()),
            "holes": int(holes.sum()), "spikes": int(bad.sum()), "rounding": step,
            "block_m": block * cell if block > 1 else None,
            "steps": straight_steps(clean, cell), "finest_shape_m": shape, "at_limit": at_limit}


def tell(r):
    print(f"cells {r['cell']:g} m, heights {r['low']:.1f} to {r['high']:.1f} m, rounded to "
          f"{r['rounding']:.3g} m" + (f", {r['holes']} empty" if r["holes"] else ""))
    if r["spikes"]:
        print(f"SPIKES: {r['spikes']} cells more than 10 m off their neighbours; without them "
              f"{r['clean_low']:.1f} to {r['clean_high']:.1f} m. Cliffs and towers count too: look.")
    if r["block_m"]:
        print(f"BLOCKS: rows and columns repeat: enlarged from cells of about {r['block_m']:.0f} m")
    for name, i, h in r["steps"][:6]:
        print(f"STRAIGHT STEP: {h:+.2f} m before {name} {i}, all the way across: a tile or source edge")
    s = r["finest_shape_m"]
    if s is None:
        print("no shape stands above the rounding at any length tried: flat, or far too coarse")
    elif r["at_limit"]:
        print(f"shape goes down to the cell size (bumps {s:.0f} m apart). It may be ground, or "
              "buildings, trees, sensor noise or a ripple left by enlarging: this file cannot say")
    else:
        print(f"finest shape: bumps about {s:.0f} m from top to top. The next shorter lengths are empty: "
              "either the source is that coarse or the ground is that smooth. The source's name decides")


# -- what a slope is worth ---------------------------------------------------------

def slope_doubt(over, rmse, cell):
    """(about 95% doubt in per cent if the two heights err independently, can it be measured)"""
    return 1.96 * math.sqrt(2) * rmse / over * 100, over >= 2 * cell


def compare(z, cell, bbox, zb, cb, bboxb):
    """Height and slope error of the first patch against the second, on the first one's cells."""
    if not bbox or not bboxb:
        sys.exit("compare needs two JSON files with a bbox")
    k = max(1, round(cell / cb))
    s, w, n, e = bbox
    lat = n - (np.arange(z.shape[0]) + 0.5) * (n - s) / z.shape[0]
    lon = w + (np.arange(z.shape[1]) + 0.5) * (e - w) / z.shape[1]
    s2, w2, n2, e2 = bboxb
    r = ((n2 - lat) / (n2 - s2) * zb.shape[0] - k / 2).round().astype(int)
    c = ((lon - w2) / (e2 - w2) * zb.shape[1] - k / 2).round().astype(int)
    rows = np.where((r >= 0) & (r + k <= zb.shape[0]))[0]
    cols = np.where((c >= 0) & (c + k <= zb.shape[1]))[0]
    if not len(rows) or not len(cols):
        sys.exit("the two patches do not overlap")
    view = np.lib.stride_tricks.sliding_window_view(zb, (k, k)).mean(axis=(2, 3))
    better = view[np.ix_(r[rows], c[cols])]
    diff = z[np.ix_(rows, cols)] - better
    out = {"n": int(np.isfinite(diff).sum()), "mean": float(np.nanmean(diff)),
           "spread": float(np.nanstd(diff)), "slopes": []}
    for over in (12, 24, 50, 100, 200, 400):
        j = round(over / cell)
        if j < 1 or j >= min(diff.shape) / 2:
            continue
        d = np.concatenate([(diff[:, j:] - diff[:, :-j]).ravel(), (diff[j:] - diff[:-j]).ravel()])
        d = d[np.isfinite(d)] / (j * cell) * 100
        out["slopes"].append((j * cell, float(np.median(np.abs(d))), float(np.percentile(np.abs(d), 95))))
    return out


def tile(lat, lon, zoom):
    n = 2 ** zoom
    x = (lon + 180) / 360 * n
    y = (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n
    metres = math.cos(math.radians(lat)) * 2 * math.pi * 6378137 / 256 / n
    return int(x), int(y), int(x % 1 * 256), int(y % 1 * 256), metres


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("look")
    a.add_argument("file")
    a.add_argument("--cell", type=float)
    a = sub.add_parser("slope")
    for name in ("--over", "--rmse", "--cell"):
        a.add_argument(name, type=float, required=True)
    a = sub.add_parser("compare")
    a.add_argument("file")
    a.add_argument("better")
    a = sub.add_parser("tile")
    a.add_argument("lat", type=float)
    a.add_argument("lon", type=float)
    a.add_argument("--zoom", type=int, default=15)
    o = p.parse_args()
    if o.cmd == "look":
        z, cell, _ = load(o.file, o.cell)
        tell(look(z, cell))
    elif o.cmd == "slope":
        doubt, ok = slope_doubt(o.over, o.rmse, o.cell)
        if not ok:
            print(f"NOT MEASURED: {o.over:g} m is under two source cells of {o.cell:g} m; any slope read "
                  "there is interpolation")
            return
        print(f"over {o.over:g} m: plus or minus {doubt:.1f} percentage points (about 95%), if the two heights "
              "err independently. Neighbours share errors, so short distances are often better than this")
    elif o.cmd == "compare":
        r = compare(*load(o.file), *load(o.better))
        print(f"{r['n']} cells: mean difference {r['mean']:+.2f} m, spread {r['spread']:.2f} m")
        for over, mid, high in r["slopes"]:
            print(f"slope over {over:4.0f} m: usually {mid:.1f} points out, 1 in 20 worse than {high:.1f}")
    else:
        x, y, px, py, m = tile(o.lat, o.lon, o.zoom)
        print(f"terrarium/{o.zoom}/{x}/{y}.png, pixel column {px} row {py}, {m:.2f} m a pixel on the ground")
        print(f"curl -sI https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{o.zoom}/{x}/{y}.png "
              "| grep -i 'imagery-sources\\|last-modified'")


if __name__ == "__main__":
    main()
