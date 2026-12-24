"""Turn a traced outline or a mask into GeoJSON that follows RFC 7946, look at it over the image, and score it.

    PY=<a Python with the libraries>     (needs numpy, shapely, pyproj, rasterio, pillow; no GPU, no model)
    $PY outline.py ruler IMAGE OUT.png --box COL ROW WIDTH HEIGHT [--zoom 3] [--light 2]     a piece of the image, enlarged, with pixel numbers to read off
    $PY outline.py pixels TRACE.json OUT.geojson --image IMAGE [--gcps G]        pixel corners read off by eye -> GeoJSON
    $PY outline.py mask MASK.tif OUT.geojson [--threshold 0.5] [--min-area M2] [--fill-holes M2] [--simplify M] [--square]
    $PY outline.py draw IMAGE LAYER.geojson OUT.png [--gcps G] [--box COL ROW WIDTH HEIGHT] [--zoom 1]     outlines over the image
    $PY outline.py check FILE.geojson                                            is it correct GeoJSON?
    $PY outline.py score MADE.geojson TRUTH.geojson [--iou 0.5] [--near M]       polygons by overlap, lines by distance

TRACE.json: {"properties": {given to every feature}, "features": [{"kind": "polygon" | "line" | "point",
  "pixels": [[col, row], ...], "holes": [[[col, row], ...]], "square": true, "properties": {...}}]}
Pixels are column then row, decimals allowed; 0,0 is the top left corner of the image, so the first pixel's middle is 0.5,0.5.
IMAGE is a GeoTIFF, or any picture with --gcps G: a JSON list of [col, row, lon, lat], four or more, spread to the corners.
Lengths and areas are metres, worked out in the UTM zone of the place. `check` exits 1 when something needs fixing.
"""
import argparse, json, math, sys
from pathlib import Path
import numpy as np
import shapely
from shapely import affinity
from shapely.geometry import LineString, Point, Polygon, mapping, shape
from shapely.geometry.polygon import orient


def utm(lon, lat):
    zone = min(60, int((lon + 180) // 6) + 1)
    return f"EPSG:{(32600 if lat >= 0 else 32700) + zone}"


def mover(a, b):
    from pyproj import Transformer
    t = Transformer.from_crs(a, b, always_xy=True)
    return lambda g: shapely.transform(g, lambda c: np.column_stack(t.transform(c[:, 0], c[:, 1])))


class Frame:
    """Where the pixels of an image are: an affine from column, row to a CRS."""
    def __init__(self, image=None, gcps=None):
        import rasterio
        from affine import Affine
        self.note = None
        if gcps:
            from pyproj import Transformer
            p = np.array(json.loads(Path(gcps).read_text()), float)
            if len(p) < 3:
                sys.exit("needs at least 3 control points, better 6")
            self.crs = utm(p[:, 2].mean(), p[:, 3].mean())
            xy = np.column_stack(Transformer.from_crs(4326, self.crs, always_xy=True).transform(p[:, 2], p[:, 3]))
            A = np.column_stack([p[:, :2], np.ones(len(p))])
            k, _, rank, _ = np.linalg.lstsq(A, xy, rcond=None)
            if rank < 3:
                sys.exit("the control points lie on one line: spread them")
            self.at = Affine(k[0, 0], k[1, 0], k[2, 0], k[0, 1], k[1, 1], k[2, 1])
            off = np.hypot(*(A @ k - xy).T)
            self.note = ("3 control points fit exactly, so nothing shows how good the fit is: add more" if len(p) == 3 else
                         f"control points: RMS {math.sqrt((off ** 2).mean()):.2f} m, worst {off.max():.2f} m (number {off.argmax() + 1})")
        else:
            with rasterio.open(image) as r:
                if r.crs is None or r.transform.is_identity:
                    sys.exit(f"{image} has no position: give --gcps, or a GeoTIFF")
                self.crs, self.at = r.crs.to_wkt(), r.transform
        x, y = self.at * (0, 0)
        self.metric = utm(*mover(self.crs, 4326)(Point(x, y)).coords[0])
        self.to_metric = mover(self.crs, self.metric)

    def ground(self, g):
        a = self.at
        return self.to_metric(affinity.affine_transform(g, [a.a, a.b, a.d, a.e, a.c, a.f]))

    def pixel(self, g4326):
        a = ~self.at
        return affinity.affine_transform(mover(4326, self.crs)(g4326), [a.a, a.b, a.d, a.e, a.c, a.f])

    def pixel_size(self):
        return math.sqrt(self.ground(shapely.box(0, 0, 100, 100)).area) / 100


# ---- shapes, always in metres ----

def main_direction(ring):
    """Length-weighted direction of the edges, a quarter turn counting as the same, in radians; and how far they agree, 0 to 1."""
    d = np.diff(np.asarray(ring.coords)[:, :2], axis=0)
    size = np.hypot(*d.T)
    v = (size * np.exp(4j * np.arctan2(d[:, 1], d[:, 0]))).sum()
    return np.angle(v) / 4, abs(v) / size.sum()


def square_ring(ring, turn, keep=20.0):
    """Edges within `keep` degrees of the main direction or its perpendicular go onto it; other edges stay slanted."""
    c, s = math.cos(-turn), math.sin(-turn)
    p = np.asarray(ring.coords)[:-1, :2] @ np.array([[c, s], [-s, c]])
    lines = []                                             # [kind, offset, length, a point, a direction]
    for a, b in zip(p, np.roll(p, -1, axis=0)):
        d = b - a; n = float(np.hypot(*d))
        if n < 1e-6:
            continue
        deg = math.degrees(math.atan2(d[1], d[0])) % 180
        kind = "h" if min(deg, 180 - deg) <= keep else "v" if abs(deg - 90) <= keep else "d"
        m = (a + b) / 2
        lines.append([kind, m[1] if kind == "h" else m[0], n, m, d / n])
    whole = sum(L[2] for L in lines)                       # a short slant between a wall and its perpendicular is a cut corner
    lines = [L for i, L in enumerate(lines) if not (L[0] == "d" and L[2] < 0.08 * whole and {lines[i - 1][0], lines[(i + 1) % len(lines)][0]} == {"h", "v"})]
    k = 0                                                  # start at a change of direction, so runs do not wrap
    while k < len(lines) and lines[k][0] == lines[k - 1][0]:
        k += 1
    joined = []
    for L in lines[k:] + lines[:k]:
        if joined and L[0] != "d" and joined[-1][0] == L[0]:
            q = joined[-1]; w = q[2] + L[2]
            q[1], q[2] = (q[1] * q[2] + L[1] * L[2]) / w, w
        else:
            joined.append(list(L))
    if len(joined) < 4 and not any(x[0] == "d" for x in joined):
        return None

    def as_line(L):
        return ((np.array([0.0, L[1]]), np.array([1.0, 0.0])) if L[0] == "h" else
                (np.array([L[1], 0.0]), np.array([0.0, 1.0])) if L[0] == "v" else (L[3], L[4]))
    out = []
    for A, B in zip(joined, joined[1:] + joined[:1]):
        (p0, d0), (p1, d1) = as_line(A), as_line(B)
        det = d0[0] * d1[1] - d0[1] * d1[0]
        if abs(det) < 0.05:
            return None
        t = ((p1 - p0)[0] * d1[1] - (p1 - p0)[1] * d1[0]) / det
        out.append(p0 + t * d0)
    return np.array(out) @ np.array([[c, -s], [s, c]])


def square(poly, lowest_iou=0.85):
    """The outline with right angles, or None when that would change the shape too much (round or irregular)."""
    turn, agree = main_direction(poly.exterior)
    if agree < 0.35:
        return None
    rings = [square_ring(r, turn) for r in (poly.exterior, *poly.interiors)]
    if any(r is None or len(r) < 3 for r in rings):
        return None
    new = Polygon(rings[0], rings[1:])
    if not new.is_valid or new.area == 0 or new.intersection(poly).area / new.union(poly).area < lowest_iou:
        return None
    return new


def parts(g, kind="Polygon"):
    return [p for p in getattr(g, "geoms", [g]) if p.geom_type == kind and not p.is_empty]


# ---- writing ----

def feature(g, props, metric, digits=7):
    g = shapely.set_precision(mover(metric, 4326)(g), 10.0 ** -digits)
    if g.is_empty:
        return None
    if g.geom_type == "Polygon":
        g = orient(g, 1.0)                                  # outside anticlockwise, holes clockwise
    elif g.geom_type == "MultiPolygon":
        g = shapely.MultiPolygon([orient(p, 1.0) for p in g.geoms])
    trim = lambda c: [trim(x) for x in c] if isinstance(c[0], (list, tuple)) else [round(float(v), digits) for v in c]
    m = mapping(g)
    return {"type": "Feature", "properties": props, "geometry": {"type": m["type"], "coordinates": trim(m["coordinates"])}}


def write(path, feats):
    feats = [f for f in feats if f]
    Path(path).write_text(json.dumps({"type": "FeatureCollection", "features": feats}, ensure_ascii=False) + "\n")
    print(f"wrote {len(feats)} features to {path}")
    for line in faults(json.loads(Path(path).read_text())):
        print("  -", line)


def from_pixels(trace, out, frame):
    t, feats = json.loads(Path(trace).read_text()), []
    for i, f in enumerate(t["features"]):
        kind, px = f["kind"], f["pixels"]
        g = Polygon(px, f.get("holes", [])) if kind == "polygon" else LineString(px) if kind == "line" else Point(px[0])
        if not g.is_valid:
            sys.exit(f"feature {i}: {shapely.is_valid_reason(g)} (column, row): fix the trace")
        g = frame.ground(g)
        if f.get("square"):
            sq = square(g)
            if sq is None:
                print(f"feature {i}: left as traced, squaring would change it too much")
            else:
                g = sq
        feats.append(feature(g, {**t.get("properties", {}), **f.get("properties", {})}, frame.metric))
    print(f"one pixel is {frame.pixel_size():.2f} m" + (f"; {frame.note}" if frame.note else ""))
    write(out, feats)


def from_mask(mask, out, threshold=None, min_area=0.0, fill_holes=0.0, simplify=0.0, squared=False, props=None):
    import rasterio
    from rasterio.features import shapes
    frame = Frame(mask)
    with rasterio.open(mask) as r:
        a, ok = r.read(1), r.dataset_mask() > 0
    on = ((a > threshold) if threshold is not None else (a != 0)) & ok
    found = [frame.ground(shape(g)) for g, _ in shapes(on.astype("uint8"), mask=on, transform=frame_identity(), connectivity=4)]
    n = {"found": len(found), "too small": 0, "holes filled": 0, "squared": 0, "left unsquared": 0}
    feats = []
    for g in found:
        holes = [h for h in g.interiors if Polygon(h).area >= fill_holes]
        n["holes filled"] += len(g.interiors) - len(holes)
        g = Polygon(g.exterior, holes)
        if g.area < min_area:
            n["too small"] += 1; continue
        if simplify:
            g = g.simplify(simplify)
        if squared:
            sq = square(g); n["squared" if sq else "left unsquared"] += 1; g = sq or g
        feats.append(feature(g, {**(props or {}), "area_m2": round(g.area, 1)}, frame.metric))
    print(f"one pixel is {frame.pixel_size():.2f} m; " + ", ".join(f"{v} {k}" for k, v in n.items()))
    write(out, feats)


def frame_identity():
    from affine import Affine
    return Affine.identity()


# ---- checking against RFC 7946 ----

def positions(c):
    if c and isinstance(c[0], (int, float)):
        yield c
    else:
        for x in c:
            yield from positions(x)


def signed_area(ring):
    p = np.array([q[:2] for q in ring], float); p -= p[0]
    return ((p[:-1, 0] * p[1:, 1] - p[1:, 0] * p[:-1, 1]).sum()) / 2


def faults(d):
    """What is wrong with a GeoJSON object, in words. Lines starting 'note' are not errors."""
    out = []
    if not isinstance(d, dict) or d.get("type") not in ("FeatureCollection", "Feature"):
        return ["FAULT not a FeatureCollection or Feature"]
    if "crs" in d:
        out.append("FAULT has a 'crs' member: RFC 7946 removed it, coordinates are always WGS 84 longitude, latitude")
    count, longest, seen = {}, 0, set()
    def add(k, i):
        count.setdefault(k, []).append(i)
    for i, f in enumerate(d["features"] if d["type"] == "FeatureCollection" else [d]):
        if f.get("type") != "Feature" or "properties" not in f or "geometry" not in f:
            add("FAULT not a Feature with 'geometry' and 'properties'", i); continue
        g = f["geometry"]
        if g is None:
            add("note: no geometry", i); continue
        for g in (g["geometries"] if g["type"] == "GeometryCollection" else [g]):
            pts = list(positions(g["coordinates"]))
            if not pts:
                add("note: empty geometry", i); continue
            if any(len(p) < 2 or not all(math.isfinite(v) for v in p) for p in pts):
                add("FAULT a position is not two or more real numbers", i); continue
            lon, lat = [p[0] for p in pts], [p[1] for p in pts]
            if max(map(abs, lon)) > 180 or max(map(abs, lat)) > 90:
                add("FAULT outside longitude 180 or latitude 90: metres, or latitude written first", i); continue
            if max(lon) - min(lon) > 180:
                add("FAULT spans more than 180 degrees: cut it at the antimeridian", i)
            longest = max(longest, max(len(repr(float(v)).partition(".")[2]) for p in pts for v in p[:2]))
            rings = g["coordinates"] if g["type"] == "Polygon" else sum(g["coordinates"], []) if g["type"] == "MultiPolygon" else []
            if any(len(r) < 4 or r[0] != r[-1] for r in rings):
                add("FAULT ring not closed, or under four positions", i); continue
            for poly in [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"] if g["type"] == "MultiPolygon" else []:
                if signed_area(poly[0]) < 0 or any(signed_area(h) > 0 for h in poly[1:]):
                    add("FAULT ring direction: outside must run anticlockwise, holes clockwise", i)
            s = shape(g)
            if not s.is_valid:
                add(f"FAULT {shapely.is_valid_reason(s).split('[')[0]}", i)
            key = s.normalize().wkb
            if key in seen:
                add("FAULT exact duplicate of an earlier shape", i)
            seen.add(key)
    out += [f"{k} ({len(v)}: features {v[:6]}{'...' if len(v) > 6 else ''})" for k, v in count.items()]
    if longest > 8:
        out.append(f"note: up to {longest} decimals; 7 is about a centimetre, more only makes the file bigger")
    return out


def overlaps(d, least=0.5):
    """Pairs of polygons sharing more than `least` square metres, as notes: buildings should not, some layers may."""
    fs = d["features"] if d.get("type") == "FeatureCollection" else [d]
    P = [(i, shape(f["geometry"])) for i, f in enumerate(fs) if (f.get("geometry") or {}).get("type") in ("Polygon", "MultiPolygon")]
    if len(P) < 2:
        return []
    go = mover(4326, utm(*P[0][1].representative_point().coords[0])); P = [(i, go(g)) for i, g in P]
    tree = shapely.STRtree([g for _, g in P])
    pairs = [(P[a][0], P[b][0], P[a][1].intersection(P[b][1]).area) for a, b in tree.query([g for _, g in P], predicate="intersects").T if a < b]
    pairs = sorted((p for p in pairs if p[2] > least), key=lambda p: -p[2])
    return [f"note: {len(pairs)} pairs overlap; most: " + ", ".join(f"{a} and {b} by {m:.1f} m2" for a, b, m in pairs[:5])] if pairs else []


# ---- scoring ----

def load(path):
    d = json.loads(Path(path).read_text())
    return [shape(f["geometry"]) for f in d["features"] if f.get("geometry")]


def score(made, truth, iou=0.5, near=2.0):
    A, B = load(made), load(truth)
    if not A or not B:
        print(f"nothing to compare: {len(A)} made, {len(B)} in truth"); return {}
    go = mover(4326, utm(*shapely.unary_union(B).centroid.coords[0]))
    A, B = [go(g) for g in A], [go(g) for g in B]
    lines = [[p for g in L for p in parts(g, "LineString")] for L in (A, B)]
    if lines[0] and lines[1]:
        a, b = (shapely.union_all(L) for L in lines)
        r = {"correct": a.intersection(b.buffer(near)).length / a.length, "complete": b.intersection(a.buffer(near)).length / b.length}
        at = [a.interpolate(x) for x in np.arange(0, a.length, 1.0)] if a.geom_type == "LineString" else [p for L in parts(a, "LineString") for p in (L.interpolate(x) for x in np.arange(0, L.length, 1.0))]
        d = np.array([p.distance(b) for p in at]); d = d[d <= near]
        r["rms_m"] = float(np.sqrt((d ** 2).mean())) if len(d) else None
        print(f"lines, within {near:g} m: {r['correct']:.1%} of what was made is right, {r['complete']:.1%} of the truth was found"
              + (f"; matched parts lie {r['rms_m']:.2f} m off (RMS)" if len(d) else ""))
        return r
    A, B = ([shapely.make_valid(g) for g in L if g.area > 0] for L in (A, B))
    if not A or not B:
        print("score compares polygons with polygons or lines with lines"); return {}
    tree, pairs, hit_a, hit_b = shapely.STRtree(B), [], {}, {}
    for i, g in enumerate(A):
        for j in tree.query(g, predicate="intersects"):
            both = g.intersection(B[j]).area
            if both >= 0.1 * min(g.area, B[j].area) and both > 0:
                hit_a.setdefault(i, []).append(j); hit_b.setdefault(int(j), []).append(i)
            v = both / (g.area + B[j].area - both)
            if v >= iou:
                pairs.append((v, i, int(j)))
    used_a, used_b, m = set(), set(), []
    for v, i, j in sorted(pairs, reverse=True):
        if i not in used_a and j not in used_b:
            used_a.add(i); used_b.add(j); m.append((v, i, j))
    p, r = len(m) / len(A), len(m) / len(B)
    ua, ub = shapely.union_all(A), shapely.union_all(B)
    res = {"matched": len(m), "made": len(A), "truth": len(B), "precision": p, "recall": r, "f1": 2 * p * r / (p + r) if m else 0.0,
           "area_iou": ua.intersection(ub).area / ua.union(ub).area,
           "split": sum(len(v) > 1 for v in hit_b.values()), "merged": sum(len(v) > 1 for v in hit_a.values()),
           "extra": sorted(set(range(len(A))) - used_a), "missed": sorted(set(range(len(B))) - used_b)}
    print(f"{len(m)} of {len(A)} made match one of {len(B)} in truth at IoU {iou:g}: precision {p:.1%}, recall {r:.1%}, F1 {res['f1']:.1%}")
    print(f"all area together: IoU {res['area_iou']:.3f}; {res['split']} true shapes split, {res['merged']} made shapes cover several")
    if m:
        d = np.array([[A[i].centroid.x - B[j].centroid.x, A[i].centroid.y - B[j].centroid.y] for _, i, j in m])
        edge = [A[i].exterior.hausdorff_distance(B[j].exterior) if A[i].geom_type == B[j].geom_type == "Polygon" else A[i].hausdorff_distance(B[j]) for _, i, j in m]
        res.update(mean_iou=float(np.mean([x[0] for x in m])), east_m=float(np.median(d[:, 0])), north_m=float(np.median(d[:, 1])),
                   rmse_m=float(np.sqrt((d ** 2).sum(1).mean())), edge_m=float(np.median(edge)))
        print(f"matched only: mean IoU {res['mean_iou']:.3f}; centres {res['east_m']:+.2f} m east, {res['north_m']:+.2f} m north (middle), RMSE {res['rmse_m']:.2f} m; furthest edge gap {res['edge_m']:.2f} m (middle)")
    if res["extra"]:
        print("made, matching nothing:", res["extra"][:20])
    if res["missed"]:
        print("in truth, not found:", res["missed"][:20])
    return res


# ---- pictures ----

def picture(path, box=None, zoom=1):
    """The image, or a piece of it, as 8 bit RGB, and the column, row of its top left corner."""
    from PIL import Image
    import rasterio
    if Path(path).suffix.lower() in (".tif", ".tiff", ".vrt", ".jp2"):
        from rasterio.windows import Window
        with rasterio.open(path) as r:
            c, w0, w, h = *map(int, (box or (0, 0))[:2]), *map(int, (box or (0, 0, r.width, r.height))[2:])
            a = r.read([1, 2, 3] if r.count >= 3 else [1, 1, 1], window=Window(c, w0, w, h).intersection(Window(0, 0, r.width, r.height)))
        if a.dtype != np.uint8:
            lo, hi = np.percentile(a, [2, 98]); a = (np.clip((a.astype(float) - lo) / max(hi - lo, 1e-9), 0, 1) * 255).astype("uint8")
        im, at = Image.fromarray(np.moveaxis(a, 0, -1)), (c, w0)
    else:
        im = Image.open(path).convert("RGB"); at = tuple(box[:2]) if box else (0, 0)
        if box:
            im = im.crop((box[0], box[1], min(im.width, box[0] + box[2]), min(im.height, box[1] + box[3])))
    return im.resize((round(im.width * zoom), round(im.height * zoom)), Image.Resampling.LANCZOS), at


def lighter(im, light):
    """Open up the shadows for looking: 1 leaves the picture alone, 2 shows most of what a shadow hides."""
    return im if light == 1 else im.point([round(255 * (i / 255) ** (1 / light)) for i in range(256)] * 3)


def ruler(image, out, box, zoom=3.0, light=1.0):
    from PIL import ImageDraw
    im, (c0, r0) = picture(image, box, zoom); im = lighter(im, light)
    d = ImageDraw.Draw(im)
    step = next(s for s in (5, 10, 20, 25, 50, 100, 200, 500, 1000, 5000) if s * zoom >= 60)
    for axis, start, size in ((0, c0, im.width), (1, r0, im.height)):
        for v in range(-(-start // step) * step, int(start + size / zoom) + 1, step):
            q = (v - start) * zoom
            d.line([(q, 0), (q, im.height)] if axis == 0 else [(0, q), (im.width, q)], fill=(255, 255, 0), width=1)
            at, word = ((q + 2, 1), f"c{v}") if axis == 0 else ((2, q + 1 + 14 * (q < 14)), f"r{v}")
            d.rectangle(d.textbbox(at, word), fill=(0, 0, 0)); d.text(at, word, fill=(255, 255, 0))
    im.save(out); print(f"{out}: columns {c0} to {c0 + im.width / zoom:.0f}, rows {r0} to {r0 + im.height / zoom:.0f}, a line every {step} pixels, c = column, r = row")


def draw(image, layer, out, frame, box=None, zoom=1.0, light=1.0):
    from PIL import ImageDraw
    im, (c0, r0) = picture(image, box, zoom); im = lighter(im, light); d = ImageDraw.Draw(im); n = 0
    seen = shapely.box(c0, r0, c0 + im.width / zoom, r0 + im.height / zoom)
    for g in load(layer):
        g = frame.pixel(g); n += g.intersects(seen)
        for p in getattr(g, "geoms", [g]):
            for ring in ([p.exterior, *p.interiors] if p.geom_type == "Polygon" else [p]):
                xy = [((x - c0) * zoom, (y - r0) * zoom) for x, y, *_ in ring.coords]
                if len(xy) == 1:
                    x, y = xy[0]; d.ellipse((x - 4, y - 4, x + 4, y + 4), outline=(255, 0, 80), width=2)
                else:
                    d.line(xy, fill=(255, 0, 80), width=2)
    im.save(out); print(f"{out}: {n} features fall in the picture")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = ap.add_subparsers(dest="do", required=True)
    def cmd(name, *names):
        p = s.add_parser(name)
        for n in names:
            p.add_argument(n)
        return p
    box = dict(nargs=4, type=int, metavar=("COL", "ROW", "WIDTH", "HEIGHT"))
    p = cmd("ruler", "image", "out"); p.add_argument("--box", required=True, **box); p.add_argument("--zoom", type=float, default=3); p.add_argument("--light", type=float, default=1)
    p = cmd("pixels", "trace", "out"); p.add_argument("--image"); p.add_argument("--gcps")
    p = cmd("mask", "mask", "out"); p.add_argument("--threshold", type=float); p.add_argument("--square", action="store_true")
    for n in ("--min-area", "--fill-holes", "--simplify"):
        p.add_argument(n, type=float, default=0.0)
    p = cmd("draw", "image", "layer", "out"); p.add_argument("--gcps"); p.add_argument("--box", **box); p.add_argument("--zoom", type=float, default=1); p.add_argument("--light", type=float, default=1)
    cmd("check", "file")
    p = cmd("score", "made", "truth"); p.add_argument("--iou", type=float, default=0.5); p.add_argument("--near", type=float, default=2.0)
    v = ap.parse_args(argv)
    if v.do == "ruler":
        ruler(v.image, v.out, v.box, v.zoom, v.light)
    elif v.do == "pixels":
        if not (v.image or v.gcps):
            ap.error("pixels needs --image (a GeoTIFF) or --gcps")
        from_pixels(v.trace, v.out, Frame(v.image, v.gcps))
    elif v.do == "mask":
        from_mask(v.mask, v.out, v.threshold, v.min_area, v.fill_holes, v.simplify, v.square)
    elif v.do == "draw":
        draw(v.image, v.layer, v.out, Frame(v.image, v.gcps), v.box, v.zoom, v.light)
    elif v.do == "check":
        d = json.loads(Path(v.file).read_text()); f = faults(d)
        if not any(x.startswith("FAULT") for x in f):
            f += overlaps(d)
        print("\n".join(f) or "correct GeoJSON, as far as this check sees")
        return any(x.startswith("FAULT") for x in f)
    else:
        score(v.made, v.truth, v.iou, v.near)
    return False


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
