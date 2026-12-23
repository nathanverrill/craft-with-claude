"""Step 4: derive the circuit's own layers for the stretches being worked on.

    python build.py circuits/<circuit>.toml [--all]

Nothing here knows which circuit it is. What is derived, and from what:
  track_surface    the ground a car can reach between the first lines of protection, measured from
                   the point cloud flown with the race set up; under roofs, where the scanner is
                   blind, from the survey map's tunnel and carriageway areas
  track_edges      that surface's left and right edge, cut into pieces by what bounds each piece
  barriers         the edge pieces bounded by something standing 0.25 to 2.5 m high, marked
                   permanent if the survey map draws a line there, otherwise temporary
  paint            bright paint on the ground (kerbs, lines), from the laser's return strength
  carriageway      the permanent road area from the survey map
  covered          roofed stretches
  centreline, stations   midway between the edges; a point every metre with widths and height
  runoff_candidates      reachable ground well outside the drawn track ribbon
Legal racing limits (the white lines) are NOT derived here: nothing in hand shows them reliably.
"""
import sys, warnings
import geopandas as gpd
import numpy as np
import rasterio
from rasterio import features
from scipy import ndimage as ndi
from shapely.geometry import LineString, MultiLineString, Point, shape, box
from shapely.ops import unary_union, linemerge, substring
import common, sources

warnings.filterwarnings("ignore")
SEAL = 2          # cells: gaps in a barrier narrower than about 1 m are treated as closed
JOIN_M = 8        # metres along the track: returns from one barrier up to this far apart are joined into a line
PAINT = 1.35      # times brighter than the surrounding ground for it to count as paint
LOW_MIN = 0.25    # metres above ground for something to count as standing in the way


def read(cfg, layer, **kw):
    return gpd.read_file(sources.gpkg(cfg), layer=layer, **kw)


def lidar(cfg, name):
    with rasterio.open(cfg["dir"] / "derived" / f"lidar_{name}.tif") as r:
        return r.read(1), r.transform, r.crs


def polygons(mask, transform, crs, cfg, simplify=0.18):
    geoms = [shape(g) for g, v in features.shapes(mask.astype("uint8"), mask=mask, transform=transform) if v]
    g = gpd.GeoSeries(geoms, crs=crs).to_crs(cfg["circuit"]["crs"])
    return [p.simplify(simplify) for p in g if not p.is_empty]


def run(cfg, whole=False):
    C = cfg["circuit"]
    reach = C.get("reach_m", 14)
    ref = read(cfg, "ref_drawing_centreline").geometry.iloc[0]          # where to look, not what to believe
    ref_track = read(cfg, "ref_drawing_track").geometry.iloc[0]
    route = common.route(cfg)[0]
    parts = [("whole lap", 0, ref.length, ref)] if whole else [
        (n, *(ref.project(Point(l.coords[i])) for i in (0, -1)), None) for n, _, _, l in common.pilot(cfg, route)]
    parts = [(n, a, b, common.stretch(ref, a, b)) for n, a, b, _ in parts]
    work = unary_union([p[3] for p in parts])
    lidar_src = next(s for s in cfg["source"] if s["kind"] == "ign_lidar_hd")
    flown = sorted({r["data_date"] for r in __import__("csv").DictReader((cfg["dir"] / "sources.csv").open())
                    if r["source"] == lidar_src["id"] and r["file"].endswith(".laz")})
    plan_id = C.get("plan_source")
    meta = {"layout_year": C["layout_year"]}

    low, T, crs = lidar(cfg, "low"); dens, _, _ = lidar(cfg, "density"); inten, _, _ = lidar(cfg, "intensity"); ground, _, _ = lidar(cfg, "ground")
    to_grid = lambda g: gpd.GeoSeries([g], crs=C["crs"]).to_crs(crs).iloc[0]
    shape_hw = low.shape
    near = features.rasterize([(to_grid(work.buffer(reach)), 1)], out_shape=shape_hw, transform=T).astype(bool)
    seed = features.rasterize([(to_grid(work.buffer(1.0)), 1)], out_shape=shape_hw, transform=T).astype(bool)

    # --- covered stretches: the survey map's tunnel areas the lap runs through -------------------
    tun = read(cfg, f"src_{plan_id}_routes_tunnels_et_ponts") if plan_id else None
    car = read(cfg, f"src_{plan_id}_routes_emprises_de_circulations") if plan_id else None
    covered = []
    if tun is not None:
        # the drawn centre line can be many metres out under a roof (nobody can trace a tunnel from the
        # air), so a tunnel area counts if the lap runs along it within 12 m, and is taken whole
        for g in tun[tun["class"] == "T"].geometry:
            if work.intersection(g.buffer(3)).length > 30:        # the lap runs inside this tunnel area
                covered.append(g.buffer(0).intersection(work.buffer(reach + 6)))
    covered_u = unary_union(covered) if covered else None
    cov_mask = features.rasterize([(to_grid(covered_u), 1)], out_shape=shape_hw, transform=T).astype(bool) if covered_u else np.zeros(shape_hw, bool)

    # --- the reachable ground, from the point cloud ----------------------------------------------
    stand = np.nan_to_num(low, nan=0) >= LOW_MIN
    seen = dens > 0
    free = ndi.binary_closing(seen & ~stand, np.ones((3, 3))) & ~stand      # fill single-cell scan gaps
    # A steel rail returns the laser only here and there, so a barrier shows as a dotted line.
    # Join the dots ALONG the track: give every cell its distance along the drawn centre line (s)
    # and its offset from it (d), and close gaps of up to JOIN_M along s at the same offset.
    from scipy.spatial import cKDTree
    refg = to_grid(ref)
    samp = np.array([refg.interpolate(v).coords[0][:2] for v in np.arange(0, refg.length, 0.25)])
    rr, cc = np.nonzero(near)
    xs, ys = T * (cc + 0.5, rr + 0.5)
    dist, idx = cKDTree(samp).query(np.column_stack([xs, ys]))
    nxt = samp[np.minimum(idx + 1, len(samp) - 1)] - samp[np.maximum(idx - 1, 0)]
    sign = np.sign(nxt[:, 0] * (ys - samp[idx, 1]) - nxt[:, 1] * (xs - samp[idx, 0]))
    sb = (idx * 0.25 / 0.5).astype(int); db = np.round(sign * dist / 0.25).astype(int) + int(reach / 0.25) + 2
    H = np.zeros((sb.max() + 1, db.max() + 2), bool)
    H[sb[stand[rr, cc]], db[stand[rr, cc]]] = True
    k = int(JOIN_M / 0.5)
    Hc = ndi.binary_closing(np.pad(ndi.binary_dilation(H, np.ones((1, 3))), ((k, k), (0, 0))), np.ones((k, 1)))[k:-k]
    joined = stand.copy()
    joined[rr, cc] |= Hc[sb, db]
    wall = ndi.binary_dilation(joined, iterations=SEAL)                      # seal what is left
    open_ = free & ~wall & near & ~cov_mask
    lab, n = ndi.label(open_)
    counts = np.bincount(lab[seed & open_], minlength=n + 1); counts[0] = 0
    keep = np.isin(lab, np.flatnonzero(counts >= 40))                         # pieces the reference line runs along
    keep = ndi.binary_dilation(keep, iterations=SEAL) & free & ~joined & near  # give back what sealing took
    keep = ndi.binary_fill_holes(keep) & near                                 # cars and cones standing on the track
    keep = ndi.binary_opening(keep, np.ones((3, 3)))
    surf = [p for p in polygons(keep, T, crs, cfg) if p.area > 50]
    measured = unary_union(surf)
    rows = [meta | {"geometry": p, "evidence": "measured from the point cloud", "source": lidar_src["id"], "sources": lidar_src["id"],
                    "data_date": ",".join(flown), "permanence": "as set up for the race on the scan date",
                    "note": f"ground reachable from the lap without crossing anything {LOW_MIN}-2.5 m high, looked for up to {reach} m from the drawing's centre line"} for p in surf]
    if covered_u is not None and not covered_u.is_empty:
        under = covered_u
        for p in (under.geoms if hasattr(under, "geoms") else [under]):
            if p.area > 20:
                rows.append(meta | {"geometry": p, "evidence": "surveyed plan (accuracy as measured in the report)", "source": plan_id, "sources": plan_id,
                                    "data_date": next(s for s in cfg["source"] if s["id"] == plan_id).get("data_date"), "permanence": "permanent",
                                    "note": "roofed: the scanner cannot see the road here; the survey map's tunnel carriageway is used, race barriers inside are not known"})
        sources.write(cfg, "covered", [meta | {"geometry": p, "source": plan_id, "sources": plan_id, "evidence": "surveyed plan", "permanence": "permanent"}
                                       for p in (covered_u.geoms if hasattr(covered_u, "geoms") else [covered_u]) if p.area > 20])
    sources.write(cfg, "track_surface", rows)
    surface = unary_union([r["geometry"] for r in rows]).buffer(0)

    # --- edges, by what bounds them ----------------------------------------------------------------
    plan_lines = read(cfg, f"src_{plan_id}_topographie_principauté", bbox=surface.buffer(5).bounds) if plan_id else None
    plan_u = unary_union(plan_lines.geometry) if plan_lines is not None and len(plan_lines) else None
    inv = ~T
    def cell(p):
        gx, gy = to_grid(Point(p)).coords[0]; c, r = inv * (gx, gy); return int(r), int(c)
    edges, barriers = [], []
    limit = work.buffer(reach).boundary
    for poly in (surface.geoms if hasattr(surface, "geoms") else [surface]):
        for ring in [poly.exterior, *poly.interiors]:
            if ring.length < 30: continue
            pts = [ring.interpolate(s) for s in np.arange(0, ring.length, 0.5)]
            kinds = []
            for p in pts:
                r, c = cell((p.x, p.y))
                win = low[max(r - 3, 0):r + 4, max(c - 3, 0):c + 4]
                h = np.nanmax(win) if np.isfinite(win).any() else np.nan
                if covered_u is not None and p.distance(covered_u) < 0.3: k = "roofed: from the survey map"
                elif p.distance(limit) < 0.6: k = "search limit reached: edge not found"
                elif np.isfinite(h) and h >= LOW_MIN: k = "standing object"
                elif not seen[max(r - 2, 0):r + 3, max(c - 2, 0):c + 3].any(): k = "ground not seen by the scanner"
                else: k = "other"
                kinds.append((k, h))
            i = 0
            while i < len(pts):
                j = i
                while j + 1 < len(pts) and kinds[j + 1][0] == kinds[i][0]: j += 1
                if j > i:
                    line = LineString([(p.x, p.y) for p in pts[i:j + 1]])
                    hs = [h for _, h in kinds[i:j + 1] if np.isfinite(h)]
                    mid = line.interpolate(0.5, normalized=True)
                    s = ref.project(mid); a, b = ref.interpolate(s), ref.interpolate(min(s + 1, ref.length))
                    side = "left" if (b.x - a.x) * (mid.y - a.y) - (b.y - a.y) * (mid.x - a.x) > 0 else "right"
                    on_plan = plan_u is not None and np.median([Point(q).distance(plan_u) for q in line.coords[::4]]) < 0.6
                    row = meta | {"geometry": line, "side": side, "bounded_by": kinds[i][0], "height_m": round(float(np.median(hs)), 2) if hs else None,
                                  "length_m": round(line.length, 1), "on_survey_map": bool(on_plan),
                                  "source": plan_id if kinds[i][0].startswith("roofed") else lidar_src["id"],
                                  "sources": ",".join(filter(None, [lidar_src["id"], plan_id if plan_u is not None else None])),
                                  "evidence": "surveyed plan" if kinds[i][0].startswith("roofed") else "measured from the point cloud",
                                  "data_date": ",".join(flown)}
                    edges.append(row)
                    if kinds[i][0] == "standing object" and line.length >= 3:
                        barriers.append(row | {"permanence": "permanent: the survey map draws a line here (wall, kerb or building face)" if on_plan
                                               else "temporary or unmapped: standing on the scan date, not on the survey map"})
                i = j + 1
    sources.write(cfg, "track_edges", edges)
    sources.write(cfg, "barriers", barriers)

    # --- paint on the ground -----------------------------------------------------------------------
    on = features.rasterize([(to_grid(surface.buffer(1.5)), 1)], out_shape=shape_hw, transform=T).astype(bool) & np.isfinite(inten)
    filled = np.where(np.isfinite(inten), inten, 0); wsum = ndi.uniform_filter(filled, 3); wn = ndi.uniform_filter(np.isfinite(inten).astype(float), 3)
    smooth = np.where(wn > 0, wsum / np.maximum(wn, 1e-9), np.nan)
    # the usual brightness of the ground around each cell: a median over about 6 m, on a 0.5 m copy
    hh, ww = (shape_hw[0] // 2) * 2, (shape_hw[1] // 2) * 2
    with np.errstate(all="ignore"):
        half = np.nanmean(inten[:hh, :ww].reshape(hh // 2, 2, ww // 2, 2), axis=(1, 3))
    half = np.where(np.isfinite(half), half, np.nanmedian(inten))
    back = np.full(shape_hw, np.nan, "float32")
    back[:hh, :ww] = np.kron(ndi.median_filter(half, 13), np.ones((2, 2)))
    med = np.nanmedian(inten[on]); thr = PAINT
    bright = ndi.binary_opening((smooth > thr * back) & (smooth > med) & ndi.binary_dilation(on), np.ones((2, 2)))
    paint = []
    for p in polygons(bright, T, crs, cfg, 0.12):
        if p.area < 1.5 or not p.intersects(surface.buffer(1.5)): continue
        width = 2 * p.area / p.length
        paint.append(meta | {"geometry": p, "area_m2": round(p.area, 1), "mean_width_m": round(width, 2),
                             "guess": "kerb or wide marking" if width >= 0.45 and p.area >= 4 else "line or small marking",
                             "evidence": "measured from the point cloud (return strength)", "source": lidar_src["id"], "sources": lidar_src["id"],
                             "data_date": ",".join(flown), "permanence": "as painted on the scan date",
                             "note": f"ground returning the laser more than {thr} times as strongly as the ground around it; says where bright paint is, not what it is"})
    sources.write(cfg, "paint", paint)

    # --- the permanent carriageway, from the survey map --------------------------------------------
    if car is not None:
        clip = work.buffer(40)
        sources.write(cfg, "carriageway", [meta | {"geometry": g.intersection(clip), "class": c, "source": plan_id, "sources": plan_id,
                                                   "evidence": "surveyed plan (accuracy as measured in the report)", "permanence": "permanent",
                                                   "data_date": next(s for s in cfg["source"] if s["id"] == plan_id).get("data_date")}
                                           for g, c in zip(car.geometry, car["class"]) if g.intersects(clip) and g.intersection(clip).geom_type in ("Polygon", "MultiPolygon")])

    # --- run-off candidates --------------------------------------------------------------------------
    extra = measured.difference(ref_track.buffer(3.5)).buffer(-0.75).buffer(0.75)
    sources.write(cfg, "runoff_candidates", [meta | {"geometry": p, "area_m2": round(p.area), "evidence": "inferred", "source": lidar_src["id"],
                                                    "sources": f"{lidar_src['id']},{cfg['drawing']['source']}", "data_date": ",".join(flown),
                                                    "note": "reachable ground more than 3.5 m outside the drawn track ribbon: escape road, pit entry or exit, or open paving; to be named by eye"}
                                             for p in (extra.geoms if hasattr(extra, "geoms") else [extra]) if p.area > 25])

    # --- the track as a ribbon: one smooth centre line and a width that changes gently ---------------
    # The measured surface is ragged (parked vehicles, open paving, thin rails). The ribbon is fitted
    # to it: at each metre the measured edges give a middle and a width; places where the measured
    # width is not believable as a track are skipped and carried across; then both are smoothed.
    wmin, wmax = C.get("track_width_m", [6, 14])
    cl_rows, st_rows, sm_rows, rib_rows = [], [], [], []
    gauss = lambda v, sig: ndi.gaussian_filter1d(v, sig, mode="nearest")
    for name, a, b, part in parts:
        S, MX, MY, W = [], [], [], []
        for sdist in np.arange(0, part.length, 1.0):
            p, q = part.interpolate(sdist), part.interpolate(min(sdist + 0.5, part.length))
            dx, dy = q.x - p.x, q.y - p.y; L = np.hypot(dx, dy) or 1; nx, ny = -dy / L, dx / L
            cut = LineString([(p.x - nx * 2 * reach, p.y - ny * 2 * reach), (p.x + nx * 2 * reach, p.y + ny * 2 * reach)]).intersection(surface)
            segs = [g for g in (cut.geoms if hasattr(cut, "geoms") else [cut]) if g.geom_type == "LineString" and g.length > 2]
            seg = min(segs, key=lambda g: g.distance(p)) if segs else None
            S.append(sdist)
            if seg is not None and seg.distance(p) <= reach and wmin <= seg.length <= wmax:
                m = seg.interpolate(0.5, normalized=True); MX.append(m.x); MY.append(m.y); W.append(seg.length)
            else:
                MX.append(np.nan); MY.append(np.nan); W.append(np.nan)
        S, MX, MY, W = map(np.array, (S, MX, MY, W)); ok = np.isfinite(W)
        if ok.sum() < 20: continue
        fill = lambda v: np.interp(S, S[ok], v[ok])
        measured_here = ok.copy()
        MX, MY = gauss(ndi.median_filter(fill(MX), 7, mode="nearest"), 3), gauss(ndi.median_filter(fill(MY), 7, mode="nearest"), 3)
        W = gauss(ndi.median_filter(fill(W), 21, mode="nearest"), 6)
        cl = LineString(np.column_stack([MX, MY]))
        d = np.gradient(np.column_stack([MX, MY]), axis=0); d /= np.maximum(np.hypot(d[:, 0], d[:, 1]), 1e-9)[:, None]
        nrm = np.column_stack([-d[:, 1], d[:, 0]])
        left = np.column_stack([MX, MY]) + nrm * W[:, None] / 2; right = np.column_stack([MX, MY]) - nrm * W[:, None] / 2
        z = np.array([np.nanmedian(ground[max(r - 4, 0):r + 5, max(c - 4, 0):c + 5]) if np.isfinite(ground[max(r - 4, 0):r + 5, max(c - 4, 0):c + 5]).any() else np.nan
                      for r, c in (cell((x, y)) for x, y in zip(MX, MY))])
        cov = np.array([covered_u is not None and Point(x, y).within(covered_u) for x, y in zip(MX, MY)])
        zok = np.isfinite(z) & ~cov
        zi = gauss(np.interp(S, S[zok], z[zok]), 2) if zok.sum() > 1 else z
        srcs = ",".join(filter(None, [lidar_src["id"], plan_id]))
        common_cols = meta | {"stretch": name, "source": lidar_src["id"], "sources": srcs, "data_date": ",".join(flown)}
        for i in range(len(S)):
            st_rows.append(common_cols | {"geometry": Point(MX[i], MY[i], zi[i]), "s_stretch_m": float(S[i]), "z_m": round(float(zi[i]), 2),
                                          "z_evidence": "measured from the point cloud" if zok[i] else "inferred: carried between the open ends",
                                          "width_m": round(float(W[i]), 2), "left_m": round(float(W[i]) / 2, 2), "right_m": round(float(W[i]) / 2, 2),
                                          "width_evidence": "fitted to the measured edges" if measured_here[i] else "carried across: no believable measured width here",
                                          "covered": bool(cov[i])})
        cl_rows.append(common_cols | {"geometry": LineString([(x, y, zz) for x, y, zz in zip(MX, MY, zi)]), "length_m": round(common.true_length(cfg, cl), 1),
                                      "evidence": "fitted: smooth line through the middle of the measured surface",
                                      "note": f"{100 * measured_here.mean():.0f}% of its metres have a measured width between {wmin} and {wmax} m; the rest is carried across"})
        for side, pts2 in (("left", left), ("right", right)):
            sm_rows.append(common_cols | {"geometry": LineString(pts2).simplify(0.05), "side": side, "evidence": "fitted to the measured edges",
                                          "note": "first line of protection as it stood on the scan date (under a roof: the survey map's tunnel edge); not the white line"})
        rib_rows.append(common_cols | {"geometry": __import__("shapely").geometry.Polygon(np.vstack([left, right[::-1]])).buffer(0), "evidence": "fitted to the measured edges",
                                       "width_min_m": round(float(W.min()), 1), "width_max_m": round(float(W.max()), 1)})
    sources.write(cfg, "track_ribbon", rib_rows)
    sources.write(cfg, "centreline", cl_rows)
    sources.write(cfg, "stations", st_rows)
    sources.write(cfg, "track_edges_smoothed", sm_rows)
    sources.write(cfg, "work_area", [meta | {"geometry": p[3].buffer(reach), "stretch": p[0]} for p in parts])


if __name__ == "__main__":
    run(common.load(sys.argv[1]), "--all" in sys.argv)
