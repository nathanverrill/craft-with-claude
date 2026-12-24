"""Measure a road's gradient, crossfall and banking, and buildings' heights, from laser scan points or height rasters.

    PY=<a Python with the libraries>     (numpy, shapely, geopandas, rasterio; laspy only to read .las, .laz, .copc.laz; no PDAL)
    $PY surface.py look SCAN.laz [--box XMIN YMIN XMAX YMAX]              density, classes, strips, dates, and what is missing
    $PY surface.py road LINE HEIGHTS OUT --width 12 [--step 10] [--window 10] [--classes 2] [--swing 0.02]
    $PY surface.py buildings OUTLINES SURFACE GROUND OUT [--inset 1] [--ring 4] [--classes 6]

LINE, OUTLINES: any vector file with a coordinate system; --layer names a layer. The line runs in driving direction.
HEIGHTS, SURFACE, GROUND: a GeoTIFF (each cell is one height), or a scan (.las, .laz, .copc.laz). A scan can serve as both
SURFACE and GROUND. For a road use ground or road points, never a surface model. Metres in all three directions.
OUT: .csv, .gpkg or .geojson (kept in the metres of the heights, so it is a working layer, not web GeoJSON).
From Python: road(line, xyz, width), buildings(polygons, surface_xyz, ground_xyz), with xyz an N x 3 array.

Signs: gradient + climbs in the line's direction. rise_to_left + means the left side is higher. banking + means the
outside of the bend is higher; blank where the line is nearly straight. pm = plus or minus, about 95%.
"""
import argparse, math, sys
from pathlib import Path
import numpy as np
import shapely
from shapely.geometry import LineString, box
from shapely.ops import linemerge, substring

STRAIGHT = 1000.0          # a bend wider than this radius (m) is called straight
GOOD, WEAK = 0.5, 1.0      # crossfall plus or minus, in %, for the verdicts


def fit(A, z):
    """Least squares that drops points far from the fit (cars, kerbs, walls). Coefficients, covariance, kept, rms."""
    keep = np.ones(len(z), bool)
    for _ in range(6):
        k = np.linalg.lstsq(A[keep], z[keep], rcond=None)[0]
        r = z - A @ k
        mid = np.median(r[keep]); spread = 1.4826 * np.median(abs(r[keep] - mid))
        new = abs(r - mid) <= max(3 * spread, 0.03)
        if (new == keep).all() or new.sum() < A.shape[1] + 5: break
        keep = new
    k = np.linalg.lstsq(A[keep], z[keep], rcond=None)[0]
    r = z[keep] - A[keep] @ k
    s2 = (r ** 2).sum() / max(len(r) - A.shape[1], 1)
    return k, s2 * np.linalg.pinv(A[keep].T @ A[keep]), keep, math.sqrt(s2)


def bend(line, d, reach):
    """Curvature at distance d, 1/m, + for a left-hand bend."""
    a, b, c = (np.array(line.interpolate(v).coords[0][:2]) for v in (max(d - reach, 0), d, min(d + reach, line.length)))
    u, v = b - a, c - b
    if min(np.hypot(*u), np.hypot(*v)) < reach / 2: return 0.0
    turn = math.atan2(u[0] * v[1] - u[1] * v[0], u @ v)
    return turn / ((np.hypot(*u) + np.hypot(*v)) / 2)


def road(line, xyz, width, step=10.0, window=10.0, margin=0.5, swing=0.02):
    """One dictionary for each station. swing: height error (m) from one edge to the other that more points do not cure."""
    line = shapely.force_2d(line); half = width / 2 - margin
    if half < 1: raise ValueError("the road is too narrow for this margin")
    xyz = np.asarray(xyz, float); xyz = xyz[np.isfinite(xyz).all(1)]
    pts = shapely.points(xyz[:, :2]); tree = shapely.STRtree(pts); out = []
    for d in np.arange(0, line.length + 1e-6, step):
        lo, hi = max(d - window / 2, 0), min(d + window / 2, line.length)
        piece = substring(line, max(lo - 1, 0), min(hi + 1, line.length))
        here = line.interpolate(d)
        i = tree.query(piece.buffer(half, cap_style="flat"), predicate="intersects")
        row = dict(distance_m=round(float(d), 2), x=here.x, y=here.y, points=len(i), verdict="none", why="")
        out.append(row)
        s = shapely.line_locate_point(piece, pts[i]) + max(lo - 1, 0)
        foot = shapely.get_coordinates(shapely.line_interpolate_point(line, s))
        ahead = shapely.get_coordinates(shapely.line_interpolate_point(line, np.minimum(s + .5, line.length)))
        back = shapely.get_coordinates(shapely.line_interpolate_point(line, np.maximum(s - .5, 0)))
        dirn = ahead - back; off = xyz[i, :2] - foot
        t = np.sign(dirn[:, 0] * off[:, 1] - dirn[:, 1] * off[:, 0]) * np.hypot(*off.T)        # + to the left
        ok = (s >= lo) & (s <= hi); s, t, z = s[ok] - d, t[ok], xyz[i[ok], 2]
        # did the scan see the whole width? count the filled 1 m strips across it
        lanes = np.arange(-half, half + 1e-9, 1.0) if half > 1 else np.array([-half, half])
        seen = float(np.mean(np.histogram(t, lanes)[0] >= 3)) if len(t) else 0.0
        row.update(points=len(z), width_seen=round(seen, 2))
        if len(z) < 20: row["why"] = "too few points"; continue
        z0 = np.median(z)
        A = np.c_[np.ones_like(s), s, t, s * s, s * t]
        k, cov, keep, rms = fit(A, z - z0)
        # Neighbouring points share their errors, so also ask how much the answer differs from slice to slice
        cut = np.clip(((s - s.min()) / max(np.ptp(s), 1e-9) * 5).astype(int), 0, 4); parts = []
        for c in range(5):
            m = keep & (cut == c)
            if m.sum() >= 6 and np.ptp(t[m]) > half:
                parts.append(np.polyfit(t[m], (z[m] - z0) - A[m][:, [1, 3, 4]] @ k[[1, 3, 4]], 1)[0])
        slices = np.std(parts, ddof=1) / math.sqrt(len(parts)) if len(parts) >= 3 else 0.0
        cross_pm = 100 * math.hypot(2 * max(math.sqrt(cov[2, 2]), slices), swing / (2 * half))
        grade_pm = 100 * math.hypot(2 * math.sqrt(cov[1, 1]), swing / max(hi - lo, 1))
        kap = bend(line, d, max(window, 10))
        row.update(z=round(float(k[0] + z0), 3), gradient_pct=round(100 * k[1], 2), gradient_pm=round(grade_pm, 2),
                   rise_to_left_pct=round(100 * k[2], 2), crossfall_pm=round(cross_pm, 2),
                   radius_m=round(1 / abs(kap), 1) if abs(kap) > 1 / STRAIGHT else None,
                   bend="left" if kap > 1 / STRAIGHT else "right" if kap < -1 / STRAIGHT else "straight",
                   rough_m=round(rms, 3), dropped=round(1 - keep.mean(), 2))
        if row["radius_m"]:
            b = -k[2] if kap > 0 else k[2]
            row.update(banking_pct=round(100 * b, 2), banking_deg=round(math.degrees(math.atan(b)), 2))
        # a crown (or a gully) is two slopes: fit each side of the line and see whether they differ by more than the doubt
        B = np.c_[np.ones_like(s), s, np.maximum(t, 0), np.minimum(t, 0), s * s][keep]
        kb, *_ = np.linalg.lstsq(B, (z - z0)[keep], rcond=None)
        r = (z - z0)[keep] - B @ kb; cb = (r @ r / max(len(r) - 5, 1)) * np.linalg.pinv(B.T @ B)
        gap = 100 * (kb[2] - kb[3]); gap_pm = 100 * math.hypot(2 * math.sqrt(max(cb[2, 2] + cb[3, 3] - 2 * cb[2, 3], 0)), swing / half)
        row.update(left_half_pct=round(100 * kb[2], 2), right_half_pct=round(100 * kb[3], 2),
                   shape="flat across" if abs(gap) <= max(gap_pm, 0.5) else "crown" if gap < 0 else "dished")
        why = []
        if seen < 0.8: why.append("part of the width not seen")
        if rms > 0.08: why.append("surface too rough for a road: kerbs, a wall, two levels, or a wrong line")
        if 1 - keep.mean() > 0.2: why.append("many points dropped")
        row["verdict"] = "none" if seen < 0.5 or cross_pm > WEAK or rms > 0.15 else "weak" if why or cross_pm > GOOD else "good"
        if cross_pm > GOOD: why.append("crossfall uncertain")
        row["why"] = "; ".join(why)
    return out


def buildings(polygons, surface, ground, inset=1.0, ring=4.0):
    """Roof percentiles inside each outline drawn in by `inset`; ground from a ring outside, clear of other buildings."""
    S, G = np.asarray(surface, float), np.asarray(ground, float)
    S, G = S[np.isfinite(S).all(1)], G[np.isfinite(G).all(1)]
    ts, tg = shapely.STRtree(shapely.points(S[:, :2])), shapely.STRtree(shapely.points(G[:, :2]))
    all_, near = shapely.STRtree(polygons), []
    for n, p in enumerate(polygons):
        inner, why = p.buffer(-inset), []
        if inner.area < 4: inner = p; why.append("too small to draw in, edges included")
        roof = S[ts.query(inner, predicate="intersects"), 2]
        others = shapely.union_all([polygons[j].buffer(0.5) for j in all_.query(p.buffer(ring + 1)) if j != n] or [box(0, 0, 0, 0)])
        area = p.buffer(ring).difference(p.buffer(0.5)).difference(others)
        g = G[tg.query(area, predicate="intersects"), 2]
        row = dict(index=n, roof_points=len(roof), ground_points=len(g), verdict="none"); near.append(row)
        if len(roof) < 5 or len(g) < 5:
            row["why"] = "too few roof points" if len(roof) < 5 else "no open ground beside it"; continue
        p50, p70, p90, top = (float(v) for v in np.percentile(roof, [50, 70, 90, 100]))
        low, mid, high = (float(v) for v in np.percentile(g, [5, 50, 95]))
        dense = len(roof) / inner.area
        if dense < 0.5: why.append("few roof points: is it a scan of this building at all?")
        if high - low > 1.5: why.append("sloping ground: say which side the height is from")
        if top - p90 > 3: why.append("something stands on the roof, or it has a tower: the maximum is not the roof")
        if p90 - p50 > 2: why.append("pitched or stepped roof: one number does not describe it")
        if p50 - mid < 2: why.append("under 2 m tall: demolished, not built yet, a courtyard, or a wrong outline")
        row.update(ground_low=round(low, 2), ground_mid=round(mid, 2), ground_high=round(high, 2),
                   roof_p50=round(p50, 2), roof_p70=round(p70, 2), roof_p90=round(p90, 2), roof_max=round(top, 2),
                   height_p50=round(p50 - low, 2), height_p70=round(p70 - low, 2), height_p90=round(p90 - low, 2),
                   verdict="weak" if why else "good", why="; ".join(why))
    return near


# ---- files ----

def is_scan(f): return str(f).lower().endswith((".las", ".laz"))


def scan(f, area=None, classes=None):
    """Points of a scan; only the octree boxes that touch `area` when the file is COPC."""
    try: import laspy
    except ImportError: sys.exit("reading a scan needs laspy; without it, give a height raster instead")
    b = area.bounds if area is not None else None
    if str(f).lower().endswith(".copc.laz") and b:
        with laspy.CopcReader.open(str(f)) as r:
            h = r.header; pts = r.query(laspy.copc.Bounds(mins=np.array(b[:2]), maxs=np.array(b[2:])))
    else:
        las = laspy.read(str(f)); h, pts = las.header, las.points
        if b: pts = pts[(pts.x >= b[0]) & (pts.x <= b[2]) & (pts.y >= b[1]) & (pts.y <= b[3])]
    if classes: pts = pts[np.isin(np.asarray(pts.classification), classes)]
    return pts, h


def crs_of(f):
    from pyproj import CRS
    if is_scan(f):
        import laspy
        with laspy.open(str(f)) as r: c = r.header.parse_crs()
    else:
        import rasterio
        with rasterio.open(f) as r: c = r.crs and CRS.from_user_input(r.crs)
    if c is None: sys.exit(f"{f}: no coordinate system in the file. Find it out before measuring")
    flat = c.sub_crs_list[0] if c.is_compound else c
    if not flat.is_projected or any(abs(a.unit_conversion_factor - 1) > 1e-9 for a in c.axis_info):
        sys.exit(f"{f}: not in metres ({c.name}). Convert it first, height too")
    return flat


def heights(f, area, classes=None):
    if is_scan(f):
        p, _ = scan(f, area, classes); return np.c_[p.x, p.y, p.z]
    import rasterio
    from rasterio.windows import Window, from_bounds
    with rasterio.open(f) as r:
        try: w = from_bounds(*area.bounds, r.transform).round_offsets(op="floor").round_lengths(op="ceil").intersection(Window(0, 0, r.width, r.height))
        except rasterio.errors.WindowError: return np.empty((0, 3))
        z = r.read(1, window=w, masked=True).astype(float).filled(np.nan); t = r.window_transform(w)
    row, col = np.mgrid[0:z.shape[0], 0:z.shape[1]]
    x, y = t * (col + .5, row + .5); a = np.c_[x.ravel(), y.ravel(), z.ravel()]
    return a[np.isfinite(a[:, 2]) & (a[:, 2] > -1000)]


def vector(f, layer, crs):
    import geopandas as gpd
    g = gpd.read_file(f, layer=layer) if layer else gpd.read_file(f)
    if g.crs is None: sys.exit(f"{f}: no coordinate system")
    return g.to_crs(crs)


def save(rows, geoms, crs, out):
    import geopandas as gpd
    g = gpd.GeoDataFrame(rows, geometry=geoms, crs=crs)
    if out.endswith(".csv"): g.drop(columns="geometry").to_csv(out, index=False)
    else: g.to_file(out)
    n = g["verdict"].value_counts()
    print(f"{out}: {len(g)} rows; good {n.get('good', 0)}, weak {n.get('weak', 0)}, none {n.get('none', 0)}")
    return g


def look(f, b=None):
    area = box(*b) if b else None
    p, h = scan(f, area); x, y, z = (np.asarray(v) for v in (p.x, p.y, p.z))
    if not len(x): sys.exit("no points there")
    c, ret, num = np.asarray(p.classification), np.asarray(p.return_number), np.asarray(p.number_of_returns)
    crs = h.parse_crs(); print(f"{f}\n  coordinates: {crs.name if crs else 'NOT STATED'}\n  height system: {'stated' if crs and crs.is_compound else 'NOT STATED: find it out'}")
    ij = np.unique(np.c_[np.floor(x), np.floor(y)].astype(int), axis=0)
    print(f"  points: {len(x):,}; height {z.min():.2f} to {z.max():.2f}")
    print(f"  density: {len(x) / len(ij):.1f} points, {(ret == num).sum() / len(ij):.1f} last returns in each square metre that holds any")
    for k, n in zip(*np.unique(c, return_counts=True)): print(f"  class {k}: {n:,} ({100 * n / len(c):.1f}%)")
    if (c == 2).any():
        gx = np.unique(np.c_[np.floor(x[c == 2]), np.floor(y[c == 2])].astype(int), axis=0)
        print(f"  ground: {(c == 2).sum() / len(gx):.1f} points a square metre where seen; seen in {100 * len(gx) / len(ij):.0f}% of the squares")
    else: print("  ground: NOT CLASSIFIED")
    print(f"  strips: {len(np.unique(np.asarray(p.point_source_id)))}")
    t = np.asarray(p.gps_time) if "gps_time" in p.point_format.dimension_names else np.zeros(1)
    if t.max() > 604800:           # too big for seconds of a week, so standard GPS time less 1e9, whatever the header says
        d = np.datetime64("1980-01-06") + ((np.array([t.min(), t.max()]) + 1e9) // 86400).astype(int)
        print(f"  flown: {d[0]} to {d[1]} (from the points' GPS time" + ("" if h.global_encoding.gps_time_type.value == 1 else "; the header says another kind of time, so check") + ")")
    else: print(f"  flown: not readable from the points; the file was written {h.creation_date}")


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = a.add_subparsers(dest="do", required=True)
    p = s.add_parser("look"); p.add_argument("scan"); p.add_argument("--box", type=float, nargs=4)
    p = s.add_parser("road"); [p.add_argument(v) for v in ("line", "heights", "out")]
    p.add_argument("--width", type=float, required=True); p.add_argument("--layer"); p.add_argument("--classes", type=int, nargs="*", default=[2])
    for k, v in (("step", 10), ("window", 10), ("margin", .5), ("swing", .02)): p.add_argument("--" + k, type=float, default=v)
    p = s.add_parser("buildings"); [p.add_argument(v) for v in ("outlines", "surface", "ground", "out")]
    p.add_argument("--layer"); p.add_argument("--classes", type=int, nargs="*", default=[6])
    p.add_argument("--inset", type=float, default=1); p.add_argument("--ring", type=float, default=4)
    o = a.parse_args()
    if o.do == "look": return look(o.scan, o.box)
    if o.do == "road":
        crs = crs_of(o.heights); g = vector(o.line, o.layer, crs)
        line = shapely.force_2d(g.geometry.union_all() if len(g) > 1 else g.geometry.iloc[0])
        if line.geom_type == "MultiLineString": line = linemerge(line)
        if line.geom_type != "LineString": sys.exit("the line is in separate pieces: join it, in driving order, first")
        xyz = heights(o.heights, line.buffer(o.width), o.classes)
        rows = road(line, xyz, o.width, o.step, o.window, o.margin, o.swing)
        save(rows, shapely.points([(r["x"], r["y"]) for r in rows]), crs, o.out)
    else:
        crs = crs_of(o.surface)
        if crs_of(o.ground) != crs: sys.exit("surface and ground are in different coordinate systems")
        g = vector(o.outlines, o.layer, crs); g = g[g.geom_type.isin(["Polygon", "MultiPolygon"])]
        polys = list(shapely.make_valid(shapely.force_2d(g.geometry.values)))
        area = box(*shapely.total_bounds(polys)).buffer(o.ring + 2)
        save(buildings(polys, heights(o.surface, area, o.classes), heights(o.ground, area, [2]), o.inset, o.ring), polys, crs, o.out)


if __name__ == "__main__":
    main()
