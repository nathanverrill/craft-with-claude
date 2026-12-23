"""Step 1: put each source into the GeoPackage as it is, so the sources can be compared.

    python sources.py circuits/<circuit>.toml

Writes the `src_*` layers (nothing derived, nothing merged between sources) and, under derived/,
picture mosaics and virtual rasters that QGIS can show. Every feature keeps its source, its id in
that source, the date of the data and the terms it came under.
"""
import csv, gzip, json, subprocess, sys
import geopandas as gpd
import mapbox_vector_tile as mvt
import numpy as np
import rasterio
from rasterio.transform import from_origin
from shapely.geometry import LineString, Point, Polygon, MultiPolygon, box, shape
from shapely.affinity import affine_transform
from shapely.ops import polygonize, unary_union, linemerge
import common


def gpkg(cfg):
    return cfg["dir"] / f"{cfg['circuit']['id']}_{cfg['circuit']['layout_year']}.gpkg"


def write(cfg, layer, rows, crs=None):
    if not rows:
        print(f"  {layer}: nothing"); return
    g = gpd.GeoDataFrame(rows, crs=crs or cfg["circuit"]["crs"]).to_crs(cfg["circuit"]["crs"])
    g.to_file(gpkg(cfg), layer=layer, driver="GPKG")
    print(f"  {layer}: {len(g)}")


def source_row(cfg, sid):
    rows = [r for r in csv.DictReader((cfg["dir"] / "sources.csv").open()) if r["source"] == sid]
    return rows[0] if rows else {}


# ---- OpenStreetMap -------------------------------------------------------------------------

def osm_layers(cfg):
    els = common.osm(cfg)
    meta = source_row(cfg, "osm")
    w, s, e, n = cfg["circuit"]["bbox"]
    area = box(w, s, e, n)
    rel = next(x for x in els if x["type"] == "relation" and x["id"] == cfg["circuit"]["osm_relation"])
    role = {m["ref"]: m["role"] or "route" for m in rel["members"]}
    out = {k: [] for k in ("route_ways", "roads", "buildings", "barriers", "water", "motorsport")}

    def base(x, geom):
        t = x.get("tags", {})
        return {"geometry": geom, "source": "osm", "source_id": f"{x['type']}/{x['id']}", "version": x.get("version"),
                "edited": x.get("timestamp"), "data_date": meta.get("data_date"), "licence": meta.get("licence"),
                "name": t.get("name"), "tags": json.dumps(t, ensure_ascii=False)}

    for x in els:
        t = x.get("tags", {})
        if x["type"] == "way" and "geometry" in x:
            pts = [(p["lon"], p["lat"]) for p in x["geometry"]]
            if len(pts) < 2: continue
            line = LineString(pts)
            closed = len(pts) > 3 and pts[0] == pts[-1]
            if x["id"] in role:
                out["route_ways"].append(base(x, line) | {"role": role[x["id"]], "highway": t.get("highway"), "tunnel": t.get("tunnel"), "layer": t.get("layer"), "width": t.get("width")})
            if not line.intersects(area): continue
            if "building" in t or "building:part" in t:
                if closed: out["buildings"].append(base(x, Polygon(pts)) | {"levels": t.get("building:levels"), "height": t.get("height"), "layer": t.get("layer"), "part": "building:part" in t})
            elif "highway" in t and t.get("area") != "yes":
                out["roads"].append(base(x, line) | {"highway": t["highway"], "tunnel": t.get("tunnel"), "bridge": t.get("bridge"), "covered": t.get("covered"), "layer": t.get("layer")})
            elif "barrier" in t:
                out["barriers"].append(base(x, line) | {"barrier": t["barrier"]})
            elif t.get("natural") == "coastline":
                out["water"].append(base(x, line) | {"kind": "coastline"})
            if any(k.startswith(("raceway", "motorsport")) for k in t) or t.get("highway") == "raceway":
                out["motorsport"].append(base(x, line) | {"highway": t.get("highway")})
        elif x["type"] == "relation" and t.get("type") == "multipolygon" and ("building" in t or "building:part" in t):
            rings = {"outer": [], "inner": []}
            for m in x["members"]:
                if m["type"] == "way" and "geometry" in m:
                    rings["inner" if m["role"] == "inner" else "outer"].append(LineString([(p["lon"], p["lat"]) for p in m["geometry"]]))
            outer = unary_union(list(polygonize(unary_union(rings["outer"])))) if rings["outer"] else None
            if outer is None or outer.is_empty or not outer.intersects(area): continue
            inner = unary_union(list(polygonize(unary_union(rings["inner"])))) if rings["inner"] else None
            out["buildings"].append(base(x, outer.difference(inner) if inner else outer) | {"levels": t.get("building:levels"), "height": t.get("height"), "layer": t.get("layer"), "part": "building:part" in t})
        elif x["type"] == "node" and (x["id"] in role or any(k.startswith(("raceway", "motorsport")) for k in t)):
            out["motorsport"].append(base(x, Point(x["lon"], x["lat"])) | {"highway": t.get("highway")})
    for k, rows in out.items():
        if k == "motorsport":   # points and lines apart: a GeoPackage layer holds one kind of shape
            write(cfg, "src_osm_motorsport_points", [r for r in rows if r["geometry"].geom_type == "Point"], "EPSG:4326")
            write(cfg, "src_osm_motorsport_lines", [r for r in rows if r["geometry"].geom_type != "Point"], "EPSG:4326")
        else:
            write(cfg, "src_osm_" + k, rows, "EPSG:4326")


# ---- vector tiles (ArcGIS indexed vector tile service) --------------------------------------

def vector_tile_layers(cfg, sid):
    raw = cfg["dir"] / "raw" / sid
    svc = json.loads((raw / "service.json").read_text())
    style = json.loads((raw / "style.json").read_text())
    meta = source_row(cfg, sid)
    ti = svc["tileInfo"]
    crs = f"EPSG:{ti['spatialReference'].get('latestWkid') or ti['spatialReference']['wkid']}"
    res = {l["level"]: l["resolution"] for l in ti["lods"]}
    # the style says what each symbol number in each layer means
    meaning = {}
    for l in style["layers"]:
        f = l.get("filter")
        if l["type"] != "symbol" and f and f[1] == "_symbol":
            meaning.setdefault((l["source-layer"], f[2]), l["id"].split("/")[-1 if not l["id"].split("/")[-1].isdigit() else -2].split("_")[0])
    parts = {}
    for m in csv.DictReader((raw / "manifest.csv").open()):
        if not m["file"]: continue
        z, r, c = map(int, m["tile"].split("/"))
        span = ti["cols"] * res[z]
        x0, y0 = ti["origin"]["x"] + c * span, ti["origin"]["y"] - (r + 1) * span
        b = (raw / m["file"]).read_bytes()
        try: b = gzip.decompress(b)
        except OSError: pass
        tile = box(x0, y0, x0 + span, y0 + span)
        for name, lay in mvt.decode(b).items():
            k = span / lay["extent"]
            for f in lay["features"]:
                g = affine_transform(shape(f["geometry"]), [k, 0, 0, k, x0, y0])
                if not g.is_valid: g = g.buffer(0)
                g = g.intersection(tile)   # tiles overlap by a margin: keep each tile's own square
                if not g.is_empty:
                    parts.setdefault((name, f["properties"].get("_symbol"), f["properties"].get("_name")), []).append(g)
    layers = {}
    for (name, sym, label), geoms in parts.items():
        if name.endswith("/label"): continue
        u = unary_union(geoms)
        if u.geom_type in ("Polygon", "MultiPolygon"):
            u = u.buffer(0.01, join_style="mitre").buffer(-0.01, join_style="mitre")   # close the hairline seams between tiles
        if u.geom_type in ("MultiLineString", "LineString"):
            u = linemerge(u) if u.geom_type == "MultiLineString" else u
        pieces = list(u.geoms) if hasattr(u, "geoms") else [u]
        cls = meaning.get((name, sym), str(sym))
        for i, g in enumerate(p for p in pieces if p.geom_type in ("Polygon", "LineString") and not p.is_empty):
            layers.setdefault(name, []).append({"geometry": g, "class": cls, "source": sid, "source_id": f"{name}/{cls}/{i}",
                                                "data_date": meta.get("data_date"), "licence": meta.get("licence"), "terms": meta.get("terms")})
    for name, rows in layers.items():
        slug = "".join(ch if ch.isalnum() else "_" for ch in name.lower()).strip("_")
        while "__" in slug: slug = slug.replace("__", "_")
        write(cfg, f"src_{sid}_{slug}", rows, crs)


# ---- pictures --------------------------------------------------------------------------------

def tile_mosaic(cfg, sid):
    """Join a tile service's pictures into one GeoTIFF in the service's own grid (no resampling)."""
    from PIL import Image
    raw = cfg["dir"] / "raw" / sid
    svc = json.loads((raw / "service.json").read_text())
    ti = svc["tileInfo"]
    tiles = [(tuple(map(int, m["tile"].split("/"))), m["file"]) for m in csv.DictReader((raw / "manifest.csv").open()) if m["file"]]
    z = tiles[0][0][0]
    res = next(l["resolution"] for l in ti["lods"] if l["level"] == z)
    n = ti["cols"]
    r0, r1 = min(t[0][1] for t in tiles), max(t[0][1] for t in tiles)
    c0, c1 = min(t[0][2] for t in tiles), max(t[0][2] for t in tiles)
    img = np.zeros((4, (r1 - r0 + 1) * n, (c1 - c0 + 1) * n), dtype="uint8")
    for (_, r, c), f in tiles:
        a = np.asarray(Image.open(raw / f).convert("RGBA")).transpose(2, 0, 1)
        img[:, (r - r0) * n:(r - r0 + 1) * n, (c - c0) * n:(c - c0 + 1) * n] = a
    out = cfg["dir"] / "derived" / f"{sid}.tif"
    out.parent.mkdir(exist_ok=True)
    wkid = ti["spatialReference"].get("latestWkid") or ti["spatialReference"]["wkid"]
    with rasterio.open(out, "w", driver="GTiff", width=img.shape[2], height=img.shape[1], count=4, dtype="uint8", crs=f"EPSG:{wkid}",
                       transform=from_origin(ti["origin"]["x"] + c0 * n * res, ti["origin"]["y"] - r0 * n * res, res, res),
                       compress="jpeg", photometric="rgb", tiled=True) as dst:
        dst.write(img)
    print(f"  derived/{out.name}: {img.shape[2]} x {img.shape[1]} at {res:.3f} m")


def vrt(cfg, sid, pattern, name):
    files = sorted(str(p) for p in (cfg["dir"] / "raw" / sid).glob(pattern))
    if not files:
        print(f"  {name}: no files yet"); return
    out = cfg["dir"] / "derived" / name
    out.parent.mkdir(exist_ok=True)
    subprocess.run(["gdalbuildvrt", "-q", "-overwrite", str(out), *files], check=True)
    print(f"  derived/{name}: {len(files)} files")


if __name__ == "__main__":
    cfg = common.load(sys.argv[1])
    if gpkg(cfg).exists() and "--keep" not in sys.argv:
        gpkg(cfg).unlink()
    osm_layers(cfg)
    for s in cfg["source"]:
        if s["kind"] != "arcgis_tiles": continue
        svc = json.loads((cfg["dir"] / "raw" / s["id"] / "service.json").read_text())
        vector_tile_layers(cfg, s["id"]) if svc.get("type") == "indexedVector" else tile_mosaic(cfg, s["id"])
    for s in cfg["source"]:
        if s["kind"] == "ign_lidar_hd":
            vrt(cfg, s["id"], "*MNT*.tif", "ground.vrt"); vrt(cfg, s["id"], "*MNS*.tif", "surface.vrt")
        if s["kind"] == "wms":
            vrt(cfg, s["id"], "*.tif", s["id"] + ".vrt")
    import pandas, pyogrio
    pyogrio.write_dataframe(pandas.read_csv(cfg["dir"] / "sources.csv"), gpkg(cfg), layer="sources", driver="GPKG")
