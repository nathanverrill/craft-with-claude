"""Step 5: measure, and say what was measured.

    python check.py circuits/<circuit>.toml

Writes report.md beside the GeoPackage, and into the GeoPackage:
  check_overlaps   where the track surface and a building footprint share ground, each one classed
  check_position   how far each mapped source sits from the laser scan (a shift east and north)
Nothing is moved or clipped to make a number look better.
"""
import sys, warnings
import geopandas as gpd
import numpy as np
import pandas as pd
import pyogrio
import rasterio
from scipy import ndimage as ndi
from shapely.geometry import Point
from shapely.ops import unary_union
import common, sources

warnings.filterwarnings("ignore")


def read(cfg, layer, **kw):
    try:
        return gpd.read_file(sources.gpkg(cfg), layer=layer, **kw)
    except Exception:
        return None


def shift_against(raster, transform, crs, lines, cfg, reach=3.0, step=0.1):
    """How far a set of mapped lines must be moved to sit best on the edges in a raster.
    Returns (east, north, sharpness, points): sharpness is how much better the best place is than
    the typical place nearby, so a flat answer (nothing to lock onto) is visible as such."""
    g = gpd.GeoSeries(lines, crs=cfg["circuit"]["crs"]).to_crs(crs)
    pts = np.array([ln.interpolate(s).coords[0][:2] for ln in g for s in np.arange(0, ln.length, 1.0)])
    if len(pts) < 200:
        return None
    inv = ~transform
    offs = np.arange(-reach, reach + step / 2, step)
    score = np.zeros((len(offs), len(offs)))
    for i, dn in enumerate(offs):
        for j, de in enumerate(offs):
            c, r = inv * (pts[:, 0] + de, pts[:, 1] + dn)
            score[i, j] = np.nanmean(ndi.map_coordinates(raster, [r - 0.5, c - 0.5], order=1, mode="constant", cval=0.0))
    i, j = np.unravel_index(score.argmax(), score.shape)
    return round(float(offs[j]), 2), round(float(offs[i]), 2), round(float(score.max() / max(np.median(score), 1e-9)), 2), len(pts)


def run(cfg):
    C, d = cfg["circuit"], cfg["dir"] / "derived"
    out, rows = [], []
    spread = None
    say = out.append
    say(f"# {C['name']} {C['layout_year']}: pilot check\n")
    say("Private working report. Sources and their terms are in `sources.csv`; some may not be republished.\n")

    # ---- lengths ---------------------------------------------------------------------------------
    route, ways, notes = common.route(cfg)
    say("## Lap length\n")
    say(f"- Official centre line: **{C['official_length_m']} m**.")
    say(f"- OpenStreetMap relation, ways chained: {common.true_length(cfg, route):.0f} m ({'; '.join(notes) or 'no gaps'}). Used only to say which roads.")
    dc = read(cfg, "ref_drawing_centreline")
    if dc is not None:
        say(f"- Drawing, midway between its ribbon's edges after registration: {dc['length_m'].iloc[0]:.0f} m. {dc['registration'].iloc[0]}.")
    cl = read(cfg, "centreline")
    if cl is not None:
        for _, r in cl.iterrows():
            say(f"- Measured centre line, stretch \"{r['stretch']}\": {r['length_m']:.0f} m (a stretch, not a lap).")
    say("")

    # ---- do the sources agree on position? ---------------------------------------------------------
    say("## Do the sources sit in the same place?\n")
    say("Each mapped source is slid over the laser scan (IGN LiDAR HD) to find where its lines best meet the scan's edges. "
        "The shift found is the source's offset from the scan; sharpness says how definite the answer is (1 = no answer).\n")
    say("| Source | Compared with | Shift east (m) | Shift north (m) | Sharpness | Points |")
    say("|---|---|---:|---:|---:|---:|")
    with rasterio.open(d / "surface.vrt") as r:
        win = rasterio.windows.from_bounds(*gpd.GeoSeries([route.buffer(150)], crs=C["crs"]).to_crs("EPSG:2154").total_bounds, r.transform)
        mns = r.read(1, window=win); T = r.window_transform(win)
    mns[mns < -1000] = np.nan
    f = np.nan_to_num(mns, nan=np.nanmedian(mns))
    edge = np.hypot(ndi.sobel(f, 0), ndi.sobel(f, 1)); edge = np.minimum(edge, np.percentile(edge, 99))
    plan = C.get("plan_source")
    tests = [("OpenStreetMap buildings", "src_osm_buildings", "roof and wall edges in the 0.5 m surface model")]
    if plan:
        tests.insert(0, ("Survey map buildings", f"src_{plan}_bâtiments_monaco", "roof and wall edges in the 0.5 m surface model"))
    for label, layer, what in tests:
        g = read(cfg, layer, bbox=tuple(route.buffer(150).bounds))
        if g is None or not len(g): continue
        g = g[g.intersects(route.buffer(150))]
        res = shift_against(edge, T, "EPSG:2154", [b for b in g.boundary.explode(index_parts=False) if b.length > 8], cfg)
        if res:
            say(f"| {label} | {what} | {res[0]:+.2f} | {res[1]:+.2f} | {res[2]} | {res[3]} |")
            rows.append({"source": label, "against": what, "east_m": res[0], "north_m": res[1], "sharpness": res[2], "points": res[3]})
    try:
        with rasterio.open(d / "lidar_low.tif") as r:
            low = np.nan_to_num(r.read(1), nan=0.0); TL, crsL = r.transform, r.crs
        wall = ndi.gaussian_filter((low > 0.25).astype("float32"), 1.0)
        wa = read(cfg, "work_area")
        if plan and wa is not None:
            area = unary_union(wa.geometry)
            g = read(cfg, f"src_{plan}_topographie_principauté", bbox=tuple(area.bounds))
            g = g[(g["class"] != "Topographie sous-terraine") & g.intersects(area)]
            res = shift_against(wall, TL, crsL, [x.intersection(area.buffer(10)) for x in g.geometry if x.length > 5 and not x.intersection(area.buffer(10)).is_empty and x.intersection(area.buffer(10)).geom_type == "LineString"], cfg, reach=2.0, step=0.05)
            if res:
                say(f"| Survey map lines (walls, kerbs) | things standing 0.25-2.5 m high in the 0.25 m point-cloud raster, pilot stretches | {res[0]:+.2f} | {res[1]:+.2f} | {res[2]} | {res[3]} |")
                rows.append({"source": "Survey map lines", "against": "standing objects in the point cloud", "east_m": res[0], "north_m": res[1], "sharpness": res[2], "points": res[3]})
            # and how tightly: from each standing cell to the nearest survey line, where there is one within 1.5 m
            near_line = unary_union([x for x in g.geometry]).buffer(1.5)
            rr, cc = np.nonzero(low > 0.25)
            xs, ys = TL * (cc + 0.5, rr + 0.5)
            cells = gpd.GeoSeries(gpd.points_from_xy(xs, ys), crs=crsL).to_crs(C["crs"])
            cells = cells[cells.within(area)]
            lines_u = unary_union(list(g.geometry))
            dd = np.array([lines_u.distance(pt) for pt in cells.sample(min(len(cells), 6000), random_state=1)])
            close = dd[dd < 1.5]
            if len(close) > 100:
                spread = f"Of {len(dd)} standing cells sampled, {100 * len(close) / len(dd):.0f}% have a survey line within 1.5 m; for those the line is a middle {np.median(close):.2f} m away, 90% within {np.percentile(close, 90):.2f} m (cells are 0.25 m, so about 0.1 m of that is the raster)."
    except rasterio.errors.RasterioIOError:
        pass
    if spread: say("\n" + spread)
    say("\nHow to read it: the scan's own stated accuracy is about 0.1 m in height and a few decimetres in position, and the surface "
        "model has 0.5 m cells, so shifts under about 0.25 m are within what this test can see. Roof overhangs blur the answer but do not push it one way.\n")

    # ---- the measured track against the other sources ----------------------------------------------
    st, surf = read(cfg, "stations"), read(cfg, "track_surface")
    if st is not None and surf is not None:
        say("## The measured track\n")
        for name, g in st.groupby("stretch"):
            open_ = g[~g["covered"].astype(bool)]
            w = open_["width_m"][open_["width_m"] > 1]
            if len(w):
                say(f"- \"{name}\": width between first lines of protection, open air: 5% of stations under {w.quantile(0.05):.1f} m, middle {w.median():.1f} m, 5% over {w.quantile(0.95):.1f} m ({len(w)} stations).")
            cov = g[g["covered"].astype(bool)]
            if len(cov):
                say(f"  Roofed for {len(cov)} m: width there is the survey map's tunnel carriageway, middle {cov['width_m'].median():.1f} m; heights carried between the open ends.")
            z = g["z_m"]; say(f"  Height {z.min():.1f} to {z.max():.1f} m; {int((g['z_evidence'] != 'measured from the point cloud').sum())} of {len(g)} stations inferred.")
        dt = read(cfg, "ref_drawing_track")
        if dt is not None:
            se = read(cfg, "track_edges_smoothed")
            if se is not None and len(se):
                ring = dt.geometry.iloc[0].boundary
                dd = np.array([ring.distance(Point(c)) for ln in se.geometry for c in ln.coords])
                say(f"- Registered drawing's track edge against the measured edges: middle {np.median(dd):.1f} m apart, 95% within {np.percentile(dd, 95):.1f} m. "
                    "So the drawing, as registered, names and places things; it is not edge evidence at the 1 m level.")
            if cl is not None:
                dd = np.array([route.distance(Point(c[:2])) for ln in cl.geometry for c in ln.coords])
                say(f"- OpenStreetMap route against the measured centre line: middle {np.median(dd):.1f} m apart, 95% within {np.percentile(dd, 95):.1f} m.")
        say("")

    # ---- overlaps -----------------------------------------------------------------------------------
    if surf is not None:
        say("## Track surface against building footprints\n")
        S = unary_union(surf.geometry).buffer(0)
        cov = read(cfg, "covered"); cov_u = unary_union(cov.geometry).buffer(1.0) if cov is not None and len(cov) else None
        ov = []
        layers = [("OpenStreetMap", "src_osm_buildings")] + ([("Survey map", f"src_{plan}_bâtiments_monaco")] if plan else [])
        for label, layer in layers:
            b = read(cfg, layer, bbox=tuple(S.bounds))
            if b is None: continue
            for _, r in b[b.intersects(S)].iterrows():
                inter = r.geometry.buffer(0).intersection(S)
                if inter.area < 0.5: continue
                for piece in (inter.geoms if hasattr(inter, "geoms") else [inter]):
                    if piece.geom_type != "Polygon" or piece.area < 0.5: continue
                    roofed = cov_u is not None and piece.intersection(cov_u).area > 0.6 * piece.area
                    depth = 2 * piece.area / piece.length
                    kind = ("expected: a building over a roofed stretch" if roofed else
                            "edge sliver: footprint and track edge disagree by less than 1 m" if depth < 0.5 else
                            "to review: a footprint reaches onto ground measured as open track")
                    ov.append({"geometry": piece, "footprint_from": label, "footprint_id": r.get("source_id"), "name": r.get("name"),
                               "area_m2": round(piece.area, 1), "depth_m": round(depth, 2), "class": kind,
                               "tags": r.get("tags") if "tags" in b.columns else None})
        if ov:
            g = gpd.GeoDataFrame(ov, crs=C["crs"]); g.to_file(sources.gpkg(cfg), layer="check_overlaps", driver="GPKG")
            say("| Class | Footprints from | Count | Area (m2) |"); say("|---|---|---:|---:|")
            for (k, lab), grp in g.groupby(["class", "footprint_from"]):
                say(f"| {k} | {lab} | {len(grp)} | {grp['area_m2'].sum():.0f} |")
            big = g[g["class"].str.startswith("to review")].sort_values("area_m2", ascending=False).head(12)
            if len(big):
                say("\nLargest to review:\n")
                for _, r in big.iterrows():
                    say(f"- {r['footprint_from']} {r['footprint_id']} {r['name'] or ''}: {r['area_m2']} m2, about {r['depth_m']} m deep")
        else:
            say("No overlap of 0.5 m2 or more.")
        say("")

    # ---- what is not established ----------------------------------------------------------------------
    e = read(cfg, "track_edges")
    if e is not None:
        say("## What bounds the measured surface\n")
        tot = e.groupby("bounded_by")["length_m"].sum().sort_values(ascending=False)
        for k, v in tot.items():
            say(f"- {k}: {v:.0f} m")
        say("")
    say("## Not established\n")
    say("- Legal racing limits (the white lines): not derived. The point cloud shows bright paint (layer `paint`) but not reliably thin lines.")
    say("- Race barriers inside roofed stretches: the scanner cannot see them.")
    say("- Which standing objects were barriers and which were vehicles or equipment parked for the build-up: classed only by whether the survey map draws a line there.")
    say("- The point cloud is from the scan date in `sources.csv`, not the layout year; changes since are not known from it.")
    (cfg["dir"] / "report.md").write_text("\n".join(out) + "\n")
    if rows:
        pyogrio.write_dataframe(pd.DataFrame(rows), sources.gpkg(cfg), layer="check_position", driver="GPKG")
    print("\n".join(out))


if __name__ == "__main__":
    run(common.load(sys.argv[1]))
