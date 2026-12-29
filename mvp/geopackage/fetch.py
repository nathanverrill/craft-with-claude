"""Fetch a circuit's source data, once, and keep it exactly as received.

    python fetch.py circuits/<circuit>.toml [source-id ...]

Each file lands in data/geopackage/<circuit>/raw/<source>/ and gets a row in sources.csv there:
where it came from, when, the date of the data, its licence and credit, and a checksum.
A file already on disk is never fetched again.
"""
import csv, datetime, hashlib, json, pathlib, shutil, sys, time, tomllib
import requests
from pyproj import Transformer

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent.parent
UA = {"User-Agent": "circuit-research-client"}
FIELDS = ["source", "file", "url", "fetched_utc", "data_date", "licence", "credit", "terms", "sha256", "bytes", "note"]


def data_dir(cfg):
    return REPO / "mvp" / "data" / "geopackage" / cfg["circuit"]["id"]


def record(cfg, src, path, url, data_date="", note="", fetched=None):
    out = data_dir(cfg) / "sources.csv"
    rows = list(csv.DictReader(out.open())) if out.exists() else []
    rel = str(path.relative_to(data_dir(cfg)))
    rows = [r for r in rows if r["file"] != rel]
    rows.append({
        "source": src["id"], "file": rel, "url": url,
        "fetched_utc": fetched or datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "data_date": data_date or src.get("data_date", ""), "licence": src["licence"], "credit": src["credit"],
        "terms": src.get("terms", ""), "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "bytes": path.stat().st_size, "note": note})
    with out.open("w", newline="") as f:
        w = csv.DictWriter(f, FIELDS); w.writeheader(); w.writerows(rows)


def recorded(cfg, path):
    out = data_dir(cfg) / "sources.csv"
    rel = str(path.relative_to(data_dir(cfg)))
    return out.exists() and any(r["file"] == rel for r in csv.DictReader(out.open()))


def get(url, path, **kw):
    """Download to path unless it is there already; a broken download is carried on from where
    it stopped. Returns True if fetched now."""
    if path.exists() and path.stat().st_size:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".part")
    have = tmp.stat().st_size if tmp.exists() else 0
    headers = UA | ({"Range": f"bytes={have}-"} if have else {})
    with requests.request(kw.pop("method", "GET"), url, headers=headers, stream=True, timeout=300, **kw) as r:
        r.raise_for_status()
        with tmp.open("ab" if r.status_code == 206 else "wb") as f:
            for chunk in r.iter_content(1 << 20):
                f.write(chunk)
    tmp.rename(path)
    time.sleep(1)
    return True


def overpass(cfg, src, raw):
    w, s, e, n = cfg["circuit"]["bbox"]
    rel = cfg["circuit"].get("osm_relation")
    q = (f"[out:json][timeout:180];(nwr({s},{w},{n},{e});" + (f"rel({rel});" if rel else "") + ");out meta geom;")
    p = raw / "overpass.json"
    if get("https://overpass-api.de/api/interpreter", p, method="POST", data={"data": q}):
        # Overpass answers 200 even when a query ran out of time or memory: the elements it had
        # got to, then a "remark" at the end. Such a file must not stay, or it is never fetched again.
        try:
            reply = json.loads(p.read_text())
            wrong = reply.get("remark", "")
        except ValueError:
            wrong = "not whole JSON"
        if "error" in wrong.lower() or wrong == "not whole JSON":
            p.unlink()
            raise SystemExit(f"Overpass reply refused: {wrong}")
        base = reply["osm3s"]["timestamp_osm_base"]
        record(cfg, src, p, "https://overpass-api.de/api/interpreter", data_date=base, note="query: " + q)


def ign_lidar_hd(cfg, src, raw):
    """IGN LiDAR HD: the tile index says which 1 km tiles cover the box, when each was flown,
    and where its files are."""
    w, s, e, n = cfg["circuit"]["bbox"]
    idx = raw / "tiles.json"
    url = ("https://data.geopf.fr/wfs/ows?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetFeature"
           "&TYPENAMES=IGNF_LIDAR-HD_METADONNEE:metadata&OUTPUTFORMAT=application/json"
           f"&BBOX={s},{w},{n},{e},urn:ogc:def:crs:EPSG::4326")
    if get(url, idx):
        record(cfg, src, idx, url, note="tile index")
    from concurrent.futures import ThreadPoolExecutor
    jobs = []
    import common
    from shapely.geometry import shape
    from shapely.ops import unary_union
    c = common.load(sys.argv[1])
    try:      # tiles under the pilot stretches first
        line = common.route(c)[0]
        back = Transformer.from_crs(cfg["circuit"]["crs"], 4326, always_xy=True)
        near = common.transform(back.transform, unary_union([p[3] for p in common.pilot(c, line)]).buffer(100))
    except Exception:
        near = None
    feats = sorted(json.loads(idx.read_text())["features"], key=lambda f: not (near and shape(f["geometry"]).intersects(near)))
    for prod in src["products"]:          # the small models first, the big point clouds last
        for f in feats:
            p = f["properties"]
            u = p["url_" + prod]
            name = u.split("FILENAME=")[-1] if "FILENAME=" in u else u.rsplit("/", 1)[-1]
            flown = p["date_debut_acquisition"][:10] + "/" + p["date_fin_acquisition"][:10]
            jobs.append((u, raw / name, flown, f"mission {p['code_mission']}"))
    import threading
    lock = threading.Lock()

    def one(job):
        u, path, flown, note = job
        new = get(u, path)
        with lock:      # written down as each file lands, so a stopped run loses nothing
            if new or not recorded(cfg, path):
                when = None if new else datetime.datetime.fromtimestamp(path.stat().st_mtime, datetime.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
                record(cfg, src, path, u, data_date=flown, note=note, fetched=when)
                print("  ", path.name)

    with ThreadPoolExecutor(int(__import__("os").environ.get("FETCH_PARALLEL", 3))) as pool:
        list(pool.map(one, jobs))


def wms(cfg, src, raw):
    """A raster from a WMS, in the service's own grid, cut into pieces of at most 2000 pixels."""
    w, s, e, n = cfg["circuit"]["bbox"]
    t = Transformer.from_crs(4326, src["crs"], always_xy=True)
    xs, ys = zip(*(t.transform(x, y) for x, y in ((w, s), (e, s), (w, n), (e, n))))
    res, step = src["resolution_m"], 2000 * src["resolution_m"]
    x0, y0 = min(xs) // step * step, min(ys) // step * step
    y = y0
    while y < max(ys):
        x = x0
        while x < max(xs):
            url = (f"{src['url']}?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&STYLES=&LAYERS={src['layer']}"
                   f"&CRS={src['crs']}&BBOX={x},{y},{x + step},{y + step}&WIDTH=2000&HEIGHT=2000&FORMAT=image/geotiff")
            p = raw / f"{src['layer']}_{int(x)}_{int(y)}.tif"
            if get(url, p):
                record(cfg, src, p, url)
            x += step
        y += step


def file(cfg, src, raw):
    p0 = REPO / src["path"]
    p = raw / p0.name
    if not p.exists():
        raw.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p0, p)
        when = datetime.datetime.fromtimestamp(p0.stat().st_mtime, datetime.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        record(cfg, src, p, src["url"], note="copied from " + src["path"], fetched=when)


def http(cfg, src, raw):
    p = raw / src["file"]
    if get(src["url"], p):
        record(cfg, src, p, src["url"])


def arcgis_tiles(cfg, src, raw):
    """Tiles from an ArcGIS tile service (pictures, or vector tiles), only where the lap runs.

    Keeps the service's own description and terms beside the tiles, each tile as received, and a
    manifest with a checksum per tile."""
    import common
    from shapely.geometry import box
    from shapely.ops import unary_union
    c = common.load(sys.argv[1])
    line, _, _ = common.route(c)
    parts = [p[3] for p in common.pilot(c, line)] if src.get("area") == "pilot" else [line]
    svc_p = raw / "service.json"
    if get(src["url"] + "?f=json", svc_p):
        record(cfg, src, svc_p, src["url"] + "?f=json", note="service description")
    svc = json.loads(svc_p.read_text())
    item_p = raw / "item.json"
    item_url = f"https://www.arcgis.com/sharing/rest/content/items/{svc['serviceItemId']}?f=json"
    if get(item_url, item_p):
        record(cfg, src, item_p, item_url, note="catalogue entry with the stated terms of use")
    if svc.get("type") == "indexedVector":   # the style names what each symbol number means
        style_url = src["url"] + "/resources/styles/root.json"
        if get(style_url, raw / "style.json"):
            record(cfg, src, raw / "style.json", style_url, note="style: the meaning of each symbol number")
    ti = svc["tileInfo"]
    wkid = ti["spatialReference"].get("latestWkid") or ti["spatialReference"]["wkid"]
    t = Transformer.from_crs(cfg["circuit"]["crs"], f"EPSG:{wkid}", always_xy=True)
    from shapely.ops import transform
    area = transform(t.transform, unary_union(parts).buffer(src["buffer_m"]))
    vector = svc.get("type") == "indexedVector"
    level = src["level"]
    res = next(l["resolution"] for l in ti["lods"] if l["level"] == level)
    span, ox, oy = ti["cols"] * res, ti["origin"]["x"], ti["origin"]["y"]
    x0, y0, x1, y1 = area.bounds
    want = [(level, r, col) for r in range(int((oy - y1) // span), int((oy - y0) // span) + 1)
            for col in range(int((x0 - ox) // span), int((x1 - ox) // span) + 1)
            if area.intersects(box(ox + col * span, oy - (r + 1) * span, ox + (col + 1) * span, oy - r * span))]
    man_p = raw / "manifest.csv"
    man = {r["tile"]: r for r in csv.DictReader(man_p.open())} if man_p.exists() else {}
    sess, new, seen = requests.Session(), 0, set()
    while want:
        z, r, col = want.pop()
        key = f"{z}/{r}/{col}"
        if key in seen or key in man:
            continue
        seen.add(key)
        url = f"{src['url']}/tile/{key}" + (".pbf" if vector else "")
        resp = sess.get(url, headers=UA, timeout=60)
        time.sleep(0.1)
        if resp.status_code == 404 and vector and z > 0:
            # an indexed vector service keeps sparse areas only in a coarser tile
            man[key] = {"tile": key, "file": "", "url": url, "sha256": "", "fetched_utc": "", "note": "absent: see parent"}
            want.append((z - 1, r // 2, col // 2))
            continue
        resp.raise_for_status()
        ext = "pbf" if vector else resp.headers.get("content-type", "image/jpeg").split("/")[-1].split(";")[0]
        f = raw / "tiles" / f"{z}_{r}_{col}.{ext}"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(resp.content)
        man[key] = {"tile": key, "file": f"tiles/{f.name}", "url": url, "sha256": hashlib.sha256(resp.content).hexdigest(),
                    "fetched_utc": datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%dT%H:%M:%SZ"), "note": ""}
        new += 1
    with man_p.open("w", newline="") as fh:
        w = csv.DictWriter(fh, ["tile", "file", "url", "sha256", "fetched_utc", "note"]); w.writeheader(); w.writerows(man.values())
    if new:
        record(cfg, src, man_p, src["url"], note=f"{sum(1 for m in man.values() if m['file'])} tiles, level {level}, "
               f"{src.get('area', 'route')} strip of {src['buffer_m']} m; one checksum per tile in this manifest")
    print(f"   {new} new tiles, {len(man)} listed")


def xyz(cfg, src, raw):
    """Picture or height tiles in the web map scheme, over the whole box: each tile kept as received,
    then joined into one GeoTIFF (raw/<source>/joined.tif, web mercator)."""
    import io, math
    from concurrent.futures import ThreadPoolExecutor
    import numpy as np, rasterio
    from PIL import Image
    w, s, e, n = cfg["circuit"]["bbox"]
    z, size, half = src["zoom"], src.get("tile_size", 256), 20037508.342789244
    count = 2 ** z
    col = lambda lon: int((lon + 180) / 360 * count)
    row = lambda lat: int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * count)
    cols, rows = range(col(w), col(e) + 1), range(row(n), row(s) + 1)
    man_p = raw / "manifest.csv"

    def one(rc):
        r, c = rc
        q = "".join(str((c >> i & 1) | (r >> i & 1) << 1) for i in range(z - 1, -1, -1))      # the same tile as one number ({q})
        url, p = src["url"].format(z=z, x=c, y=r, q=q), raw / "tiles" / f"{z}_{r}_{c}.img"
        if not p.exists():
            resp = requests.get(url, headers=UA, timeout=60)
            if resp.status_code == 404:
                return r, c, url, None
            resp.raise_for_status()
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(resp.content)
            time.sleep(0.1)
        return r, c, url, p

    with ThreadPoolExecutor(4) as pool:
        got = list(pool.map(one, [(r, c) for r in rows for c in cols]))
    heights = src.get("heights")
    out = np.full((1, len(rows) * size, len(cols) * size), np.nan, "float32") if heights else \
        np.zeros((3, len(rows) * size, len(cols) * size), "uint8")
    lines = ["tile,url,sha256"]
    for r, c, url, p in got:
        lines.append(f"{z}/{r}/{c},{url},{hashlib.sha256(p.read_bytes()).hexdigest() if p else 'absent'}")
        if not p:
            continue
        a = np.asarray(Image.open(io.BytesIO(p.read_bytes())).convert("RGB")).transpose(2, 0, 1)
        y, x = (r - rows[0]) * size, (c - cols[0]) * size
        if heights == "gsi":          # 24-bit signed centimetres; 2^23 means no data
            v = a[0].astype("int64") * 65536 + a[1].astype("int64") * 256 + a[2]
            h = np.where(v == 1 << 23, np.nan, np.where(v > 1 << 23, v - (1 << 24), v) * 0.01)
            out[0, y:y + size, x:x + size] = h
        elif heights == "terrarium":  # metres = R * 256 + G + B / 256 - 32768
            out[0, y:y + size, x:x + size] = a[0].astype("float64") * 256 + a[1] + a[2] / 256 - 32768
        else:
            out[:, y:y + size, x:x + size] = a
    res = 2 * half / count / size
    tf = rasterio.transform.from_origin(cols[0] * size * res - half, half - rows[0] * size * res, res, res)
    with rasterio.open(raw / "joined.tif", "w", driver="GTiff", width=out.shape[2], height=out.shape[1],
                       count=out.shape[0], dtype=out.dtype, crs="EPSG:3857", transform=tf, compress="deflate",
                       tiled=True, nodata=np.nan if heights else None) as d:
        d.write(out)
    man_p.write_text("\n".join(lines) + "\n")
    absent = sum(1 for g in got if not g[3])
    record(cfg, src, man_p, src["url"], note=f"{len(got) - absent} tiles at zoom {z}, {absent} absent; checksums in this manifest")
    print(f"   {len(got) - absent} tiles, {absent} absent")


def wcs(cfg, src, raw):
    """A height grid from a WCS over the box, in the service's own metre grid, as raw/<source>/joined.tif."""
    import numpy as np, rasterio
    w, s, e, n = cfg["circuit"]["bbox"]
    t = Transformer.from_crs(4326, src["crs"], always_xy=True)
    xs, ys = zip(*(t.transform(x, y) for x, y in ((w, s), (e, s), (w, n), (e, n))))
    url = (f"{src['url']}?SERVICE=WCS&VERSION=2.0.1&REQUEST=GetCoverage&COVERAGEID={src['layer']}&FORMAT=image/tiff"
           f"&SUBSET=E({int(min(xs)) - 5},{int(max(xs)) + 5})&SUBSET=N({int(min(ys)) - 5},{int(max(ys)) + 5})")
    p = raw / "coverage.tif"
    if get(url, p):
        record(cfg, src, p, url)
    with rasterio.open(p) as d:
        a, prof = d.read(1).astype("float32"), d.profile
        a[(a < -500) | (a > 9000) | (a == (d.nodata if d.nodata is not None else np.inf))] = np.nan
    prof.update(driver="GTiff", dtype="float32", nodata=np.nan, count=1, crs=src["crs"], compress="deflate", tiled=True, blockxsize=256, blockysize=256)
    with rasterio.open(raw / "joined.tif", "w", **prof) as o:
        o.write(a, 1)
    print("   heights", np.nanmin(a), "to", np.nanmax(a), "missing", f"{np.isnan(a).mean():.1%}")


KINDS = {"xyz": xyz, "wcs": wcs, "overpass": overpass, "ign_lidar_hd": ign_lidar_hd, "wms": wms, "file": file, "http": http, "arcgis_tiles": arcgis_tiles}

if __name__ == "__main__":
    cfg = tomllib.loads(pathlib.Path(sys.argv[1]).read_text())
    for src in cfg["source"]:
        if sys.argv[2:] and src["id"] not in sys.argv[2:]:
            continue
        print(src["id"])
        try:
            KINDS[src["kind"]](cfg, src, data_dir(cfg) / "raw" / src["id"])
        except Exception as ex:
            print("  FAILED:", ex)
