"""Look at geographic files before using them, and at results before reporting them. Reads only.

    PY=<a Python with the libraries>     (needs geopandas, shapely, pyproj, rasterio)
    $PY gis_check.py look FILE [FILE ...]                what each layer or raster is, and what is wrong with it
    $PY gis_check.py convert FROM_CRS TO_CRS LON LAT     which transformation would be used there, how good, what is missing
    $PY gis_check.py shift FILE_A FILE_B --id COLUMN --crs EPSG:N    how far B sits from A, feature by feature

`look` and `convert` exit 1 when something needs attention, so a script can stop on it.
A CRS is anything PROJ takes: EPSG:2154, or EPSG:2154+5720 for a plan grid with a height system.
"""
import argparse, math, sys, warnings
from pathlib import Path
import numpy as np

def qgis_grids():
    """QGIS ships many national height and datum grids: let PROJ see them, after its own data. Returns the folder."""
    import pyproj
    for d in sorted(Path("/Applications").glob("QGIS*.app/Contents/Resources/**/proj/proj.db")) + [Path("/usr/share/proj/proj.db")]:
        if d.exists():
            pyproj.datadir.append_data_dir(str(d.parent))
            return str(d.parent)


RASTER = {".tif", ".tiff", ".vrt", ".asc", ".img", ".jp2"}


def crs_words(crs):
    from pyproj import CRS
    if crs is None:
        return "NO CRS"
    c = CRS.from_user_input(crs)
    units = "/".join(dict.fromkeys(a.unit_name for a in c.axis_info)) or "?"
    kind = "geographic (degrees)" if c.is_geographic else "projected" if c.is_projected else c.type_name
    auth = c.to_authority()
    return f"{':'.join(auth) if auth else 'no code'} {c.name}, {kind}, {units}"


def crs_faults(crs, bounds):
    """Faults that the CRS and the coordinates show on their own. Bounds are left, bottom, right, top."""
    from pyproj import CRS, Transformer
    if crs is None:
        return ["no CRS stored: find it in the source's documents, do not guess from the numbers"]
    c, out = CRS.from_user_input(crs), []
    if not np.isfinite(bounds).all():
        return ["no usable extent"]
    if c.is_geographic and (min(bounds[0], bounds[2]) < -360 or max(abs(bounds[1]), abs(bounds[3])) > 90):
        out.append("labelled in degrees but the numbers are not degrees: wrong label")
        return out
    if c.to_authority() == ("EPSG", "3857"):
        out.append("Web Mercator: for display only, lengths are too long by 1/cos(latitude)")
    a = c.area_of_use
    if a:
        lon, lat = Transformer.from_crs(c, 4326, always_xy=True).transform((bounds[0] + bounds[2]) / 2, (bounds[1] + bounds[3]) / 2)
        in_lon = a.west - 1 <= lon <= a.east + 1 if a.west <= a.east else lon >= a.west - 1 or lon <= a.east + 1
        if not (math.isfinite(lon) and math.isfinite(lat) and in_lon and a.south - 1 <= lat <= a.north + 1):
            out.append(f"lands at {lat:.3f}, {lon:.3f}, outside this CRS's area of use ({a.name.rstrip('.')}): wrong label or swapped axes")
    return out


def where(crs, b):
    from pyproj import Transformer
    if crs is None:
        return None
    w = Transformer.from_crs(crs, 4326, always_xy=True).transform_bounds(*b)
    return w if np.isfinite(w).all() else None


def look_vector(path):
    import geopandas as gpd, pyogrio
    for name, _ in pyogrio.list_layers(path):
        g = gpd.read_file(path, layer=name)
        if not isinstance(g, gpd.GeoDataFrame):
            print(f"\n{path} [{name}]: table without geometry, {len(g)} rows"); continue
        geo = g.geometry
        none, empty = int(geo.isna().sum()), int(geo.is_empty.sum())
        real = geo[geo.notna() & ~geo.is_empty]
        faults = crs_faults(g.crs, real.total_bounds) if len(real) else ["no geometry at all"]
        bad = real[~real.is_valid]
        if len(bad):
            faults.append(f"{len(bad)} invalid shapes at rows {list(bad.index[:8])}: " + "; ".join(dict.fromkeys(r.split("[")[0] for r in bad.is_valid_reason()[:8])))
        twin = real[real.normalize().to_wkb().duplicated()]
        if len(twin):
            faults.append(f"{len(twin)} exact duplicate shapes at rows {list(twin.index[:8])}: counts and sums will be too high")
        if none or empty:
            faults.append(f"{none} missing and {empty} empty geometries")
        import shapely
        again = int(shapely.get_num_coordinates(real.values).sum() - shapely.get_num_coordinates(shapely.remove_repeated_points(real.values)).sum()) if len(real) else 0
        if again:
            faults.append(f"note: {again} repeated points along the shapes")
        if g.crs is not None and g.crs.is_projected and len(real):
            bits = real.explode(index_parts=False); bits = bits[bits.geom_type == "Polygon"]
            specks = int((bits.area * g.crs.axis_info[0].unit_conversion_factor ** 2 < 1).sum())
            if specks:
                faults.append(f"note: {specks} polygon pieces under 1 square metre")
        for col in g.columns:
            if col.lower() in ("id", "fid", "osm_id", "source_id") and g[col].duplicated().any():
                faults.append(f"note: column {col} repeats {int(g[col].duplicated().sum())} values")
        print(f"\n{path} [{name}]")
        print(f"  {len(g)} features, {', '.join(f'{k} {n}' for k, n in real.geom_type.value_counts().items())}{', has z' if real.has_z.any() else ''}")
        print(f"  {crs_words(g.crs)}")
        print(f"  columns {[c for c in g.columns if c != geo.name]}")
        yield path, name, where(g.crs, real.total_bounds) if len(real) and not any("label" in f for f in faults) else None, faults


def look_raster(path):
    import rasterio
    with rasterio.open(path) as r:
        faults = crs_faults(r.crs, r.bounds)
        n = min(1.0, 2000 / max(r.width, r.height))
        a = r.read(1, out_shape=(max(1, int(r.height * n)), max(1, int(r.width * n)))).astype("float64")
        good = a[np.isfinite(a)] if r.nodata is None else a[np.isfinite(a) & (a != r.nodata)]
        print(f"\n{path}")
        print(f"  {r.width} x {r.height}, {r.count} band(s) {r.dtypes[0]}, cell {abs(r.res[0]):g} x {abs(r.res[1]):g}, nodata {r.nodata}")
        print(f"  {crs_words(r.crs)}")
        if len(good):
            print(f"  band 1: {good.min():g} to {good.max():g}, middle {np.median(good):g}")
        for v in (-9999, -32768, -32767, -99999, -3.4028234663852886e38, 1e20):
            k = int(np.isclose(good, v, rtol=1e-6).sum())
            if k and r.nodata is None or k and not np.isclose(v, r.nodata, rtol=1e-6):
                faults.append(f"{100 * k / a.size:.2f}% of cells hold {v:g}, not declared as nodata: they will spoil every average")
        if r.count == 1 and np.issubdtype(np.dtype(r.dtypes[0]), np.floating) and len(good):
            faults += ["note: if these are heights, the file must be shown to say above what (sea level system or ellipsoid)"] if r.crs and not getattr(r.crs, "is_vertical", False) and "VERT" not in r.crs.to_wkt().upper() else []
        b = where(r.crs, r.bounds) if r.crs else None
        yield path, "", b, faults


def look(files):
    seen, bad = [], False
    for f in files:
        for p, layer, box, faults in (look_raster(f) if Path(f).suffix.lower() in RASTER else look_vector(f)):
            if box:
                print("  covers west %.5f south %.5f east %.5f north %.5f" % box)
            for x in faults:
                print("  -", x if x.startswith("note") else f"FAULT {x}")
                bad |= not x.startswith("note")
            if not faults:
                print("  - no fault found by this check")
            seen.append((f, Path(p).name + (f"[{layer}]" if layer else ""), box))
    boxes = [x for x in seen if x[2]]
    for i, (f, n, b) in enumerate(boxes):
        for h, m, c in boxes[i + 1:]:
            if f != h and (b[2] < c[0] or c[2] < b[0] or b[3] < c[1] or c[3] < b[1]):
                print(f"\nnote: {n} and {m} do not overlap anywhere; if they should, one is in the wrong place")
    print("\nNot checked here: whether a CRS label is the right one when the place is plausible. Compare with a layer you trust (shift), or look at a picture.")
    return bad


def convert(src, dst, lon, lat):
    from pyproj import CRS
    from pyproj.aoi import AreaOfInterest
    from pyproj.transformer import TransformerGroup
    grids = qgis_grids()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        t = TransformerGroup(src, dst, always_xy=True, area_of_interest=AreaOfInterest(lon - .01, lat - .01, lon + .01, lat + .01))
    bad = not t.best_available
    if grids and any(g.short_name and (Path(grids) / g.short_name).exists() for x in t.transformers[:1] for o in (x.operations or ()) for g in o.grids):
        print(f"uses a grid from QGIS: in your own script first call pyproj.datadir.append_data_dir({grids!r})")
    for i, x in enumerate(t.transformers[:3]):
        ball = "ballpark" in x.description.lower()
        acc = "accuracy unknown" if x.accuracy is None or x.accuracy < 0 else f"accuracy {x.accuracy:g} m"
        print(f"{'would use' if i == 0 else 'or       '}: {acc}{', BALLPARK (a shift is being skipped)' if ball else ''}\n           {x.description}")
        bad |= i == 0 and (ball or x.accuracy is None or x.accuracy < 0)
    for o in t.unavailable_operations[:3]:
        print(f"better but missing here: accuracy {o.accuracy:g} m, needs {', '.join(g.short_name for g in o.grids if not g.available)}")
    a, b = CRS.from_user_input(src), CRS.from_user_input(dst)
    if len(a.axis_info) == 3 and len(b.axis_info) == 2:
        print("FAULT the target has no height system: heights would pass through unchanged"); bad = True
    print("FAULT do not use the result where this matters: say so, or ask to fetch the grid" if bad else "fine to use at the accuracy shown")
    return bad


def shift(a, b, key, crs):
    import geopandas as gpd
    A, B = (gpd.read_file(f).to_crs(crs) for f in (a, b))
    for g, f in ((A, a), (B, b)):
        n = int(g[key].duplicated().sum())
        if n:
            print(f"note: {n} repeated {key} in {f}, first kept")
    A, B = (g[g.geometry.is_valid].drop_duplicates(key).set_index(key).geometry.centroid for g in (A, B))
    ids = A.index.intersection(B.index)
    if len(ids) < 3:
        print("fewer than 3 shared features: no answer"); return True
    d = np.column_stack([(B[ids].x - A[ids].x).values, (B[ids].y - A[ids].y).values])
    m, s = np.median(d, 0), np.std(d - np.median(d, 0), axis=0)
    print(f"B is {m[0]:+.3f} m east and {m[1]:+.3f} m north of A (middle of {len(ids)} matched centres; spread {s[0]:.3f}, {s[1]:.3f})")
    print(f"RMSE before removing the shift {np.sqrt((d ** 2).sum(1).mean()):.3f} m, after {np.sqrt(((d - m) ** 2).sum(1).mean()):.3f} m")
    return False


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = ap.add_subparsers(dest="do", required=True)
    s.add_parser("look").add_argument("files", nargs="+")
    c = s.add_parser("convert"); c.add_argument("src"); c.add_argument("dst"); c.add_argument("lon", type=float); c.add_argument("lat", type=float)
    h = s.add_parser("shift"); h.add_argument("a"); h.add_argument("b"); h.add_argument("--id", required=True); h.add_argument("--crs", required=True)
    v = ap.parse_args()
    bad = look(v.files) if v.do == "look" else convert(v.src, v.dst, v.lon, v.lat) if v.do == "convert" else shift(v.a, v.b, v.id, v.crs)
    sys.exit(1 if bad else 0)
