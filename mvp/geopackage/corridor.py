"""The racing corridor: left and right boundary at every metre of a given centre line.

    python corridor.py circuits/<circuit>.toml

The centre line (settings: [corridor] centreline, a GeoJSON) is only a ruler: distance along the lap.
At each metre a line is drawn square across it and cut against two independent things:
  - the measured track surface (point cloud flown with the race set up; survey map under roofs)
  - the registered FIA drawing's ribbon, used for its WIDTH only (its position is 2 m class)
Left and right are measured separately, so the corridor need not be centred on the ruler. Where the
measured width is not believable as a track, both sides are carried across from measured neighbours.
The drawing's width is reported beside it, not used: it is a drawn width. Both sides are then smoothed. Writes corridor_* layers, and a route file (s, east, north,
up, left, right in metres from the place's origin) for the replay.
"""
import csv, json, sys, warnings
import geopandas as gpd
import numpy as np
from pyproj import Transformer
from scipy import ndimage as ndi
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union
import common, sources

warnings.filterwarnings("ignore")


def cut(geom, p, n, reach):
    """Signed distances (left +) from p to the ends of the piece of geom that a square cross-line meets."""
    line = LineString([(p[0] - n[0] * reach, p[1] - n[1] * reach), (p[0] + n[0] * reach, p[1] + n[1] * reach)])
    x = line.intersection(geom)
    segs = [g for g in (x.geoms if hasattr(x, "geoms") else [x]) if g.geom_type == "LineString" and g.length > 1]
    if not segs:
        return None
    seg = min(segs, key=lambda g: g.distance(Point(p)))
    d = sorted(((c[0] - p[0]) * n[0] + (c[1] - p[1]) * n[1]) for c in (seg.coords[0], seg.coords[-1]))
    return d[1], -d[0], seg.distance(Point(p))       # left, right (each positive when the ruler is inside)


def run(cfg):
    C, K = cfg["circuit"], cfg["corridor"]
    wmin, wmax = C.get("track_width_m", [6, 14])
    gj = json.loads((common.HERE / K["centreline"]).read_text())
    f = next(x for x in gj["features"] if x["properties"].get("feature_type") == "centreline")
    line = common.to_crs(cfg)(LineString(f["geometry"]["coordinates"]))
    S = np.arange(0, line.length, 1.0)
    P = np.array([line.interpolate(s).coords[0][:2] for s in S])
    d = np.roll(P, -2, 0) - np.roll(P, 2, 0); d /= np.hypot(d[:, 0], d[:, 1])[:, None]
    N = np.column_stack([-d[:, 1], d[:, 0]])
    read = lambda layer: gpd.read_file(sources.gpkg(cfg), layer=layer)
    surface = unary_union(read("track_surface").geometry).buffer(0)
    drawing = read("ref_drawing_track").geometry.iloc[0]
    try:
        cov = unary_union(read("covered").geometry)
    except Exception:
        cov = None
    n = len(S)
    Lm, Rm, Wf = np.full(n, np.nan), np.full(n, np.nan), np.full(n, np.nan)
    for i in range(n):
        m = cut(surface, P[i], N[i], 30)
        if m and m[2] <= 12 and wmin <= m[0] + m[1] <= wmax:
            Lm[i], Rm[i] = m[0], m[1]
        q = cut(drawing, P[i], N[i], 30)
        if q and q[2] <= 12 and 5 <= q[0] + q[1] <= 20:
            Wf[i] = q[0] + q[1]
    ok = np.isfinite(Lm)
    wrap = lambda v, fn: fn(np.concatenate([v[-60:], v, v[:60]]))[60:-60]      # the lap is a loop
    def fill(v, good):
        idx = np.flatnonzero(good)
        return np.interp(np.arange(n), np.concatenate([idx - n, idx, idx + n]), np.tile(v[idx], 3))
    Wf = wrap(fill(Wf, np.isfinite(Wf)), lambda v: ndi.gaussian_filter1d(ndi.median_filter(v, 15), 5))
    mid = fill((Lm - Rm) / 2, ok)                     # where the corridor's middle sits, relative to the ruler
    width = fill(Lm + Rm, ok)                         # measured where believable, else carried across from either side
    # (the drawing's ribbon turned out some 3 m wider than the measured track all round: a drawn width, so it is only reported)
    smooth = lambda v: wrap(v, lambda u: ndi.gaussian_filter1d(ndi.median_filter(u, 21), 5))
    mid, width = smooth(mid), smooth(width)
    left, right = width / 2 + mid, width / 2 - mid
    evid = np.where(ok, "measured surface", "carried across from measured neighbours")
    is_cov = np.array([cov is not None and Point(p).within(cov) for p in P])
    evid = np.where(ok & is_cov, "survey map (roofed)", evid)

    LP, RP = P + N * left[:, None], P - N * right[:, None]
    srcs = ",".join(dict.fromkeys(["osm", "ign_lidar", C.get("plan_source", ""), cfg["drawing"]["source"]]))
    base = {"layout_year": C["layout_year"], "sources": srcs, "evidence": "derived: square cross-sections of the centre line against the measured surface; smoothed"}
    ring = lambda a: LineString(np.vstack([a, a[:1]]))
    sources.write(cfg, "corridor_centreline", [base | {"geometry": ring(P), "source": "osm", "note": f["properties"].get("smoothing_method"),
                                                       "evidence": "derived, not surveyed: a ruler for distance along the lap", "length_m": round(common.true_length(cfg, ring(P)), 1)}])
    sources.write(cfg, "corridor_boundaries", [base | {"geometry": ring(LP), "side": "left"}, base | {"geometry": ring(RP), "side": "right"}])
    sources.write(cfg, "corridor", [base | {"geometry": Polygon(LP, [RP[::-1]]).buffer(0) if Polygon(LP).contains(Polygon(RP)) else Polygon(RP, [LP[::-1]]).buffer(0),
                                            "measured_share": round(float(ok.mean()), 3)}])
    sources.write(cfg, "corridor_sections", [base | {"geometry": LineString([RP[i], LP[i]]), "s_m": float(S[i]), "left_m": round(float(left[i]), 2), "right_m": round(float(right[i]), 2),
                                                     "width_m": round(float(width[i]), 2), "drawing_width_m": round(float(Wf[i]), 2), "evidence": str(evid[i]), "covered": bool(is_cov[i])}
                                             for i in range(0, n, 5)])
    # the route file for the replay: metres east and north of the place's origin, as the replay's place step reads it
    lat0, lon0 = K["origin"]
    t = Transformer.from_crs(C["crs"], 4326, always_xy=True)
    lon, lat = t.transform(P[:, 0], P[:, 1])
    k = np.cos(np.radians(lat0)); M = 111_320.0
    out = common.REPO / K["route_file"]
    with out.open("w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n"); w.writerow(["s", "east", "north", "up", "left", "right", "evidence"])
        for i in range(n):
            w.writerow([int(S[i]), round((lon[i] - lon0) * M * k, 2), round((lat[i] - lat0) * M, 2), "", round(float(left[i]), 2), round(float(right[i]), 2), evid[i]])
    both = np.isfinite(Lm) & ~is_cov
    print(f"  ruler {common.true_length(cfg, ring(P)):.0f} m; width measured on {100 * ok.mean():.0f}% of the lap, carried across on the rest")
    print(f"  width: 5% under {np.percentile(width, 5):.1f} m, middle {np.median(width):.1f} m, 5% over {np.percentile(width, 95):.1f} m; left {np.median(left):.1f} m, right {np.median(right):.1f} m (middles)")
    print(f"  ruler off the corridor's middle: middle {np.median(np.abs(mid)):.1f} m, 95% within {np.percentile(np.abs(mid), 95):.1f} m; ruler outside the corridor on {100 * ((left < 0) | (right < 0)).mean():.1f}% of the lap")
    print(f"  measured width against the drawing's width where both exist: middle difference {np.median((Lm + Rm - Wf)[both]):+.1f} m, middle size {np.median(np.abs(Lm + Rm - Wf)[both]):.1f} m")
    print(f"  wrote {out.relative_to(common.REPO)}")


if __name__ == "__main__":
    run(common.load(sys.argv[1]))
