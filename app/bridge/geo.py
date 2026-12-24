"""Real places, from open map data: where a place is, what stands there, and the shape
of the ground. Standard library only.

Three free sources, each fetched only with `online=True` (the CLI's `--online`), which
is given only once the person has said yes: this project otherwise contacts nothing
but Anthropic.

- **Nominatim** (OpenStreetMap's search): a place name to a point and a bounding box.
  At most one request a second.
- **Overpass API** (OpenStreetMap's data): buildings, building parts, roads, railways,
  water, land use and so on inside a bounding box, with their tags and outlines.
- **Terrain tiles** (Tilezen/Mapzen "terrarium" tiles on AWS Open Data): ground height
  in metres as PNG tiles, about 30 m per pixel or better in most of the world.

What is sent is the place name or the bounding box, with a generic user agent: never
the person's name, address or project. Everything fetched is kept in out/geo/, so a
place is fetched once.

Map data is © OpenStreetMap contributors (ODbL); terrain is from the Tilezen joerd
sources (SRTM, GMTED, ETOPO1, NED/3DEP and others). Say so wherever it is shown.

A `Frame` puts latitude and longitude into the world: one block is `scale` metres,
east is +x, north is −z, and the frame's centre lands on a chosen block.
"""

import hashlib
import json
import math
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

CACHE = Path("out/geo")
AGENT = "minecraft-build-helper/1.0 (map data for a private game world)"  # generic, nothing personal
NOMINATIM = "https://nominatim.openstreetmap.org/search"
# BRIDGE_OVERPASS points at another public Overpass server (same OpenStreetMap data) when the main one is down.
OVERPASS = os.environ.get("BRIDGE_OVERPASS", "https://overpass-api.de/api/interpreter")
TERRARIUM = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png"
M_PER_DEG = 111_320.0  # metres per degree of latitude (and of longitude at the equator)
LEVEL = 3.0  # metres per building storey when only `building:levels` is known
DEFAULT_HEIGHT = 6.0  # a building with no height and no levels
ATTRIBUTION = ("Map data © OpenStreetMap contributors (ODbL). "
               "Terrain: Tilezen joerd sources via AWS Open Data.")


class Offline(SystemExit):
    pass


_last = [0.0]


def fetch(url: str, data: bytes | None = None, online: bool = False, pause: float = 1.0) -> bytes:
    """GET (or POST `data`) once, kept in out/geo/. Refused unless `online`."""
    key = hashlib.sha256(url.encode() + (data or b"")).hexdigest()[:24]
    path = CACHE / key
    if path.exists():
        return path.read_bytes()
    if not online:
        raise Offline("Not fetched: this needs the person's go to contact "
                      f"{urllib.parse.urlparse(url).netloc}. Ask, then run again with --online.")
    wait = pause - (time.time() - _last[0])
    if wait > 0:
        time.sleep(wait)  # the services ask for at most one request a second
    request = urllib.request.Request(url, data=data, headers={"User-Agent": AGENT})
    for attempt in range(4):  # a slow or busy service: wait longer and try again
        try:
            with urllib.request.urlopen(request, timeout=180) as reply:
                body = reply.read()
            break
        except (OSError, urllib.error.URLError):
            if attempt == 3:
                raise
            time.sleep(5 * (attempt + 1))
    _last[0] = time.time()
    if data is not None and (wrong := overpass_error(body)):
        # never cache it, or every retry would read the error back instead of asking again
        raise OSError(f"{urllib.parse.urlparse(url).netloc} answered with an error: {wrong}")
    CACHE.mkdir(parents=True, exist_ok=True)
    path.write_bytes(body)
    return body


def overpass_error(body: bytes) -> str:
    """What is wrong with an Overpass JSON reply, or "". A query that ran out of time or
    memory still answers 200: the elements it had got to, then a "remark" at the very end."""
    try:
        reply = json.loads(body)
    except ValueError:  # an error page, or a reply that broke off
        return body[:300].decode("utf-8", "replace") or "an empty reply"
    remark = str(reply.get("remark", "")) if isinstance(reply, dict) else ""
    return remark if "error" in remark.lower() else ""


# -- where a place is ----------------------------------------------------------

def find(place: str, online: bool = False) -> list[dict]:
    """Places matching a name: [{"name", "lat", "lon", "bbox": [south, west, north, east], "osm"}]."""
    url = NOMINATIM + "?" + urllib.parse.urlencode({"q": place, "format": "jsonv2", "limit": 5})
    out = []
    for hit in json.loads(fetch(url, online=online)):
        s, n, w, e = (float(v) for v in hit["boundingbox"])
        out.append({"name": hit.get("display_name", ""), "lat": float(hit["lat"]), "lon": float(hit["lon"]),
                    "bbox": [s, w, n, e], "osm": f"{hit.get('osm_type', '')}/{hit.get('osm_id', '')}"})
    return out


def around(lat: float, lon: float, metres: float) -> list[float]:
    """A bounding box [south, west, north, east] `metres` across, centred on a point."""
    dlat = metres / 2 / M_PER_DEG
    dlon = metres / 2 / (M_PER_DEG * math.cos(math.radians(lat)))
    return [lat - dlat, lon - dlon, lat + dlat, lon + dlon]


# -- what stands there ----------------------------------------------------------

FEATURES = ('nwr["building"]', 'nwr["building:part"]', 'way["highway"]', 'way["railway"]',
            'nwr["waterway"]', 'nwr["natural"]', 'nwr["landuse"]', 'nwr["leisure"]', 'nwr["amenity"]',
            'nwr["man_made"]', 'nwr["bridge"]', 'nwr["barrier"]', 'node["natural"="tree"]')


def overpass_query(bbox, kinds=FEATURES, timeout: int = 60) -> str:
    s, w, n, e = bbox
    box = f"({s},{w},{n},{e})"
    body = "".join(f"{k}{box};" for k in kinds)
    return f"[out:json][timeout:{timeout}];({body});out geom;"


def features(bbox, kinds=FEATURES, online: bool = False) -> list[dict]:
    """What OpenStreetMap has inside the box: [{"kind": "way"|"node"|"relation", "id",
    "tags", "points": [[lat, lon], ...] or "rings": [[[lat, lon], ...], ...]}]."""
    data = urllib.parse.urlencode({"data": overpass_query(bbox, kinds)}).encode()
    return parse_overpass(json.loads(fetch(OVERPASS, data, online=online)))


def parse_overpass(reply: dict) -> list[dict]:
    out = []
    for el in reply.get("elements", []):
        item = {"kind": el["type"], "id": el["id"], "tags": el.get("tags", {})}
        if el["type"] == "node":
            item["points"] = [[el["lat"], el["lon"]]]
        elif el["type"] == "way":
            item["points"] = [[p["lat"], p["lon"]] for p in el.get("geometry", [])]
        elif el["type"] == "relation":  # a multipolygon: its outer and inner rings
            item["rings"] = [[[p["lat"], p["lon"]] for p in m.get("geometry", [])]
                             for m in el.get("members", []) if m.get("geometry")]
            item["roles"] = [m.get("role", "") for m in el.get("members", []) if m.get("geometry")]
        out.append(item)
    return out


def metres(value) -> float | None:
    """A length tag ("12", "12 m", "12.5m", "40'") in metres, or None."""
    if value is None:
        return None
    text = str(value).strip().lower().replace(",", ".")
    feet = re.fullmatch(r"([\d.]+)\s*(?:'|ft|feet)", text)
    if feet:
        return float(feet[1]) * 0.3048
    num = re.match(r"([\d.]+)", text)
    return float(num[1]) if num else None


def height(tags: dict) -> tuple[float, float]:
    """(bottom, top) of a building or part in metres above the ground, from `height`,
    `min_height`, `building:levels`, `building:min_level` and `roof:height`."""
    top = metres(tags.get("height"))
    levels = metres(tags.get("building:levels"))
    roof = metres(tags.get("roof:height")) or 0.0
    if top is None:
        top = levels * LEVEL + roof if levels is not None else DEFAULT_HEIGHT
    bottom = metres(tags.get("min_height"))
    if bottom is None:
        min_level = metres(tags.get("building:min_level"))
        bottom = min_level * LEVEL if min_level is not None else 0.0
    return bottom, max(top, bottom + 1)


# -- the shape of the ground ----------------------------------------------------

def tile_of(lat: float, lon: float, zoom: int) -> tuple[float, float]:
    """Web Mercator tile coordinates (fractional) of a point."""
    n = 2 ** zoom
    x = (lon + 180) / 360 * n
    y = (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n
    return x, y


def zoom_for(lat: float, scale: float) -> int:
    """The coarsest terrain zoom whose pixels are no bigger than `scale` metres (at most 15)."""
    for z in range(1, 16):
        if 156543.03 * math.cos(math.radians(lat)) / 2 ** z <= scale:
            return z
    return 15


def terrarium_height(rgb) -> float:
    """Metres above sea level from one terrarium pixel."""
    r, g, b = rgb
    return r * 256 + g + b / 256 - 32768


def elevation(bbox, scale: float, online: bool = False) -> dict:
    """Ground height over a box, one sample every `scale` metres: {"bbox", "scale",
    "size": [columns west to east, rows north to south], "heights": rows of metres}."""
    from .image import decode_png
    s, w, n, e = bbox
    lat0 = (s + n) / 2
    zoom = zoom_for(lat0, scale)
    cols = max(1, round((e - w) * M_PER_DEG * math.cos(math.radians(lat0)) / scale))
    rows = max(1, round((n - s) * M_PER_DEG / scale))
    tiles: dict = {}
    heights = []
    for j in range(rows):
        lat = n - (j + 0.5) * (n - s) / rows
        row = []
        for i in range(cols):
            lon = w + (i + 0.5) * (e - w) / cols
            tx, ty = tile_of(lat, lon, zoom)
            key = (int(tx), int(ty))
            if key not in tiles:
                url = TERRARIUM.format(z=zoom, x=key[0], y=key[1])
                tiles[key] = decode_png(fetch(url, online=online, pause=0.0))[2]
            px = min(255, int((tx - key[0]) * 256))
            py = min(255, int((ty - key[1]) * 256))
            row.append(round(terrarium_height(tiles[key][py][px]), 1))
        heights.append(row)
    return {"bbox": list(bbox), "scale": scale, "zoom": zoom, "size": [cols, rows], "heights": heights}


def ground_at(grid: dict, lat: float, lon: float) -> float:
    """Ground height (metres) at a point, smoothed between the four nearest samples of
    an `elevation` grid, so the ground has slopes, not steps the size of a sample."""
    s, w, n, e = grid["bbox"]
    cols, rows = grid["size"]
    h = grid["heights"]
    fx = min(max((lon - w) / (e - w) * cols - 0.5, 0), cols - 1)
    fy = min(max((n - lat) / (n - s) * rows - 0.5, 0), rows - 1)
    i, j = int(fx), int(fy)
    i2, j2 = min(i + 1, cols - 1), min(j + 1, rows - 1)
    tx, ty = fx - i, fy - j
    top = h[j][i] * (1 - tx) + h[j][i2] * tx
    bottom = h[j2][i] * (1 - tx) + h[j2][i2] * tx
    return top * (1 - ty) + bottom * ty


# -- into the world --------------------------------------------------------------

class Frame:
    """Latitude and longitude to world blocks: `scale` metres a block, the point
    (lat0, lon0) on block (x0, z0), east +x, north −z. Heights: `base` metres (the
    ground's reference, often the lowest point) lands on y0, `vscale` metres a block."""

    def __init__(self, lat0: float, lon0: float, scale: float = 1.0, x0: int = 0, z0: int = 0,
                 y0: int = 64, base: float = 0.0, vscale: float | None = None):
        self.lat0, self.lon0, self.scale = lat0, lon0, scale
        self.x0, self.z0, self.y0, self.base = x0, z0, y0, base
        self.vscale = vscale or scale
        self.east = M_PER_DEG * math.cos(math.radians(lat0))

    def block(self, lat: float, lon: float) -> tuple[int, int]:
        # The column that holds the point, as `footprint` counts them: column z holds z to z+1, so north
        # is negated before flooring. Until 23 December 2026 it was negated after, which put every point one
        # block too far south: side roads of circuits built before then lie there, so rebuild those whole,
        # not one tile. A hair is added so a point exactly on a block edge is not lost to rounding.
        return (self.x0 + math.floor((lon - self.lon0) * self.east / self.scale + 1e-6),
                self.z0 + math.floor((self.lat0 - lat) * M_PER_DEG / self.scale + 1e-6))

    def y(self, metres_above_sea: float) -> int:
        return max(-60, min(315, self.y0 + round((metres_above_sea - self.base) / self.vscale)))

    def blocks(self, length_m: float) -> int:
        return max(1, round(length_m / self.vscale))


def inside(ring: list[tuple[float, float]], x: float, z: float) -> bool:
    """Even-odd test: is (x, z) inside the polygon `ring` of (x, z) points?"""
    hit = False
    for (x1, z1), (x2, z2) in zip(ring, ring[1:] + ring[:1]):
        if (z1 > z) != (z2 > z) and x < x1 + (z - z1) * (x2 - x1) / (z2 - z1):
            hit = not hit
    return hit


def footprint(frame: Frame, points, holes=()) -> set[tuple[int, int]]:
    """The world columns (x, z) whose centres fall inside an outline of [lat, lon]
    points (less any `holes`, also outlines)."""
    def ring(pts):
        return [((lon - frame.lon0) * frame.east / frame.scale + frame.x0,
                 frame.z0 - (lat - frame.lat0) * M_PER_DEG / frame.scale) for lat, lon in pts]
    outer, cut = ring(points), [ring(h) for h in holes]
    xs, zs = [p[0] for p in outer], [p[1] for p in outer]
    cells = set()
    for x in range(math.floor(min(xs)), math.ceil(max(xs)) + 1):
        for z in range(math.floor(min(zs)), math.ceil(max(zs)) + 1):
            cx, cz = x + 0.5, z + 0.5
            if inside(outer, cx, cz) and not any(inside(h, cx, cz) for h in cut):
                cells.add((x, z))
    return cells


def line(frame: Frame, points) -> list[tuple[int, int]]:
    """The world columns along a path of [lat, lon] points (a road, a river), in order."""
    out: list[tuple[int, int]] = []
    pts = [frame.block(lat, lon) for lat, lon in points]
    for (x1, z1), (x2, z2) in zip(pts, pts[1:]):
        steps = max(abs(x2 - x1), abs(z2 - z1), 1)
        for k in range(steps + 1):
            cell = (round(x1 + (x2 - x1) * k / steps), round(z1 + (z2 - z1) * k / steps))
            if not out or out[-1] != cell:
                out.append(cell)
    return out


# -- the command ------------------------------------------------------------------

def cmd_geo(args) -> None:
    """`bridge geo find|osm|terrain`: fetch (with --online) and save under out/geo/."""
    CACHE.mkdir(parents=True, exist_ok=True)
    if args.what == "find":
        for hit in find(" ".join(args.place), online=args.online):
            print(f"{hit['lat']:.6f} {hit['lon']:.6f}  bbox {' '.join(f'{v:.6f}' for v in hit['bbox'])}"
                  f"  {hit['osm']}  {hit['name']}")
        print(ATTRIBUTION.split(" Terrain")[0])
        return
    if args.what == "sources":
        for key, src in SOURCES.items():
            print(f"{key:5} {src['what']} (zoom up to {src['max']}). {src['credit']}. Terms: {src['terms']}.")
        return
    if args.what == "pictures":
        from .common import START  # files are found from where the command was run

        def given(name):
            return Path(name) if Path(name).is_absolute() else START / name
        path = json.loads(given(args.path).read_text()) if args.path else None
        bbox = [float(v) for v in args.bbox] if args.bbox else None
        frame = None
        if args.frame:
            F = json.loads(given(args.frame).read_text())
            frame = Frame(F["lat0"], F["lon0"], F["scale"], F["x0"], F["z0"], F["y0"], F["base"])
        got = pictures(args.source, args.zoom, bbox, path, args.buffer, args.online, frame, args.name or "place")
        print(f"Wrote {got['index']}: {got['tiles']} tiles at zoom {got['zoom']}. "
              f"Credit: {SOURCES[args.source]['credit']}. Terms: {SOURCES[args.source]['terms']}.")
        return
    bbox = [float(v) for v in args.bbox] if args.bbox else None
    if args.what == "ign":
        if bbox is None:
            raise SystemExit("Give --bbox SOUTH WEST NORTH EAST")
        for kind in ("surface", "ground"):
            grid = ign_heights(bbox, kind, args.scale, online=args.online)
            out = CACHE / f"{args.name or 'place'}.ign_{kind}.json"
            out.write_text(json.dumps(grid))
            flat = [h for row in grid["heights"] for h in row if h is not None]
            print(f"Wrote {out}: {grid['size'][0]}x{grid['size'][1]} samples every {args.scale} m, "
                  f"{min(flat):.0f} to {max(flat):.0f} m ({kind})")
        print("Heights: " + IGN_CREDIT)
        return
    if bbox is None and args.at:
        bbox = around(float(args.at[0]), float(args.at[1]), args.size)
    if bbox is None:
        raise SystemExit("Give --bbox SOUTH WEST NORTH EAST, or --at LAT LON with --size METRES")
    name = args.name or "place"
    if args.what == "osm":
        found = features(bbox, online=args.online)
        out = CACHE / f"{name}.osm.json"
        out.write_text(json.dumps({"bbox": bbox, "attribution": ATTRIBUTION, "features": found}))
        kinds: dict[str, int] = {}
        for f in found:
            for key in ("building", "building:part", "highway", "railway", "waterway", "natural", "landuse"):
                if key in f["tags"]:
                    kinds[key] = kinds.get(key, 0) + 1
        print(f"Wrote {out}: {len(found)} features (" + ", ".join(f"{v} {k}" for k, v in kinds.items()) + ")")
    else:
        grid = elevation(bbox, args.scale, online=args.online)
        out = CACHE / f"{name}.terrain.json"
        grid["attribution"] = ATTRIBUTION
        out.write_text(json.dumps(grid))
        flat = [h for row in grid["heights"] for h in row]
        print(f"Wrote {out}: {grid['size'][0]}x{grid['size'][1]} samples every {args.scale} m, "
              f"{min(flat):.0f} to {max(flat):.0f} m above sea level")
    print(ATTRIBUTION)


# -- pictures from above ----------------------------------------------------------

# Tile sources: {z} zoom, {x} column, {y} row (Web Mercator, like every web map).
# Aerial photographs show kerbs, run-off, gravel, barriers, roofs and paint; the
# OpenStreetMap drawn map shows what the map data holds. Each has its own terms.
SOURCES = {
    "esri": {"url": "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
             "max": 19, "ext": "jpg", "what": "aerial photographs, worldwide",
             "credit": "Imagery © Esri, Maxar, Earthstar Geographics and the GIS user community",
             "terms": "Esri allows its World Imagery as a reference for tracing OpenStreetMap; keep it as a guide, "
                      "never published or put in the world as a picture"},
    "usgs": {"url": "https://basemap.nationalmap.gov/arcgis/rest/services/USGSImageryOnly/MapServer/tile/{z}/{y}/{x}",
             "max": 16, "ext": "jpg", "what": "aerial photographs, United States",
             "credit": "USGS The National Map", "terms": "US public domain"},
    "ign": {"url": "https://data.geopf.fr/wmts?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0"
                   "&LAYER=ORTHOIMAGERY.ORTHOPHOTOS&STYLE=normal&TILEMATRIXSET=PM&TILEMATRIX={z}"
                   "&TILEROW={y}&TILECOL={x}&FORMAT=image/jpeg",
            "max": 19, "ext": "jpg", "what": "aerial photographs, France",
            "credit": "IGN-F / Géoportail", "terms": "French open licence (Etalab), with credit"},
    "pdok": {"url": "https://service.pdok.nl/hwh/luchtfotorgb/wmts/v1_0/Actueel_orthoHR/EPSG:3857/{z}/{x}/{y}.jpeg",
             "max": 19, "ext": "jpg", "what": "aerial photographs, the Netherlands",
             "credit": "PDOK / Beeldmateriaal Nederland", "terms": "Dutch open data, with credit"},
    "gsi": {"url": "https://cyberjapandata.gsi.go.jp/xyz/seamlessphoto/{z}/{x}/{y}.jpg",
            "max": 18, "ext": "jpg", "what": "aerial photographs, Japan",
            "credit": "Geospatial Information Authority of Japan (国土地理院)", "terms": "free with credit"},
    "s2": {"url": "https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless-2020_3857/default/g/{z}/{y}/{x}.jpg",
           "max": 15, "ext": "jpg", "what": "satellite, worldwide, 10 m a pixel (too coarse for kerbs)",
           "credit": "Sentinel-2 cloudless by EOX (Copernicus data)", "terms": "CC BY-NC-SA 4.0"},
    "osm": {"url": "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
            "max": 19, "ext": "png", "what": "the OpenStreetMap drawn map (not a photograph)",
            "credit": "© OpenStreetMap contributors",
            "terms": "tile usage policy: light use only, no bulk downloading (at most a few dozen tiles)"},
}
MAX_TILES = 400  # a run never fetches more than this many tiles


def tile_bounds(z: int, x: int, y: int) -> list[float]:
    """[south, west, north, east] of a Web Mercator tile."""
    n = 2 ** z

    def lat(row):
        return math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * row / n))))
    return [lat(y + 1), x / n * 360 - 180, lat(y), (x + 1) / n * 360 - 180]


def metres_per_pixel(lat: float, z: int) -> float:
    return 156543.03 * math.cos(math.radians(lat)) / 2 ** z


def tiles_for(z: int, bbox=None, path=None, buffer: float = 60.0) -> list[tuple[int, int]]:
    """The tiles covering a box, or only those within `buffer` metres of a path of
    [lat, lon] points (a track: far fewer tiles than its whole box)."""
    if path:
        found = set()
        for (la1, lo1), (la2, lo2) in zip(path, path[1:] or path):
            steps = max(1, int(math.hypot((la2 - la1) * M_PER_DEG,
                                          (lo2 - lo1) * M_PER_DEG * math.cos(math.radians(la1))) // 20))
            for k in range(steps + 1):
                la, lo = la1 + (la2 - la1) * k / steps, lo1 + (lo2 - lo1) * k / steps
                s, w, n, e = around(la, lo, 2 * buffer)
                for corner in ((s, w), (n, e), (s, e), (n, w), (la, lo)):
                    tx, ty = tile_of(*corner, z)
                    found.add((int(tx), int(ty)))
        return sorted(found)
    s, w, n, e = bbox
    x1, y1 = tile_of(n, w, z)
    x2, y2 = tile_of(s, e, z)
    return [(x, y) for x in range(int(x1), int(x2) + 1) for y in range(int(y1), int(y2) + 1)]


def pictures(source: str, z: int, bbox=None, path=None, buffer: float = 60.0, online: bool = False,
             frame: "Frame | None" = None, name: str = "place") -> dict:
    """Fetch the tiles (kept in out/geo/), and write out/geo/<name>.<source>.z<z>.json: each
    tile's file, its [south, west, north, east] and, with a frame, its world box."""
    src = SOURCES[source]
    z = min(z, src["max"])
    want = tiles_for(z, bbox, path, buffer)
    if len(want) > MAX_TILES:
        raise SystemExit(f"{len(want)} tiles at zoom {z}: more than {MAX_TILES}. Use a path, a smaller box or zoom {z - 1}.")
    folder = CACHE / "tiles" / source / str(z)
    folder.mkdir(parents=True, exist_ok=True)
    index = []
    for x, y in want:
        path_out = folder / f"{x}_{y}.{src['ext']}"
        if not path_out.exists():
            path_out.write_bytes(fetch(src["url"].format(z=z, x=x, y=y), online=online))
        b = tile_bounds(z, x, y)
        item = {"file": str(path_out), "z": z, "x": x, "y": y, "bbox": b}
        if frame:
            (wx, nz), (ex, sz) = frame.block(b[2], b[1]), frame.block(b[0], b[3])
            item["world"] = [wx, nz, ex, sz]  # west x, north z, east x, south z
        index.append(item)
    out = CACHE / f"{name}.{source}.z{z}.json"
    lat = (bbox[0] + bbox[2]) / 2 if bbox else path[0][0]
    out.write_text(json.dumps({"source": source, "credit": src["credit"], "terms": src["terms"], "zoom": z,
                               "metres_per_pixel": round(metres_per_pixel(lat, z), 2), "tiles": index}))
    return {"index": str(out), "tiles": len(index), "zoom": z}


def picture_at(index_file: str, lat: float | None = None, lon: float | None = None,
               x: int | None = None, z: int | None = None) -> list[str]:
    """The tile files showing a point, by [lat, lon] or by world (x, z)."""
    index = json.loads(Path(index_file).read_text())
    out = []
    for t in index["tiles"]:
        if lat is not None:
            s, w, n, e = t["bbox"]
            if s <= lat <= n and w <= lon <= e:
                out.append(t["file"])
        elif "world" in t:
            wx, nz, ex, sz = t["world"]
            if wx <= x <= ex and nz <= z <= sz:
                out.append(t["file"])
    return out


# -- laser-scan height maps (France and Monaco) -----------------------------------

IGN_WMS = ("https://data.geopf.fr/wms-r/wms?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&STYLES="
           "&LAYERS={layer}&CRS=EPSG:4326&BBOX={s},{w},{n},{e}&WIDTH={cols}&HEIGHT={rows}"
           "&FORMAT=image%2Fx-bil%3Bbits%3D32")
IGN_LAYERS = {  # IGN LiDAR HD, 50 cm, flown 2021 (covers all of France and Monaco); Etalab Open Licence 2.0
    "surface": "IGNF_LIDAR-HD_MNS_ELEVATION.ELEVATIONGRIDCOVERAGE.LAMB93",  # tops: roofs, trees, bridges
    "ground": "IGNF_LIDAR-HD_MNT_ELEVATION.ELEVATIONGRIDCOVERAGE.LAMB93",  # bare ground
}
IGN_CREDIT = "IGN LiDAR HD (Etalab Open Licence 2.0)"
PIECE = 250  # samples a side per request (a bigger piece can time out)


def ign_heights(bbox, kind: str = "surface", scale: float = 1.0, online: bool = False) -> dict:
    """A laser-scan height map over a box, one sample every `scale` metres, in the same
    shape as `elevation`: {"bbox", "scale", "size", "heights" (rows north to south)}.
    "surface" is the top of everything (so roofs and trees); "ground" is the bare
    ground; their difference is each building's or tree's height."""
    import struct
    s, w, n, e = bbox
    lat0 = (s + n) / 2
    cols = max(1, round((e - w) * M_PER_DEG * math.cos(math.radians(lat0)) / scale))
    rows = max(1, round((n - s) * M_PER_DEG / scale))
    heights = [[0.0] * cols for _ in range(rows)]
    for r0 in range(0, rows, PIECE):
        for c0 in range(0, cols, PIECE):
            r1, c1 = min(rows, r0 + PIECE), min(cols, c0 + PIECE)
            pn, ps = n - r0 * (n - s) / rows, n - r1 * (n - s) / rows
            pw, pe = w + c0 * (e - w) / cols, w + c1 * (e - w) / cols
            url = IGN_WMS.format(layer=IGN_LAYERS[kind], s=ps, w=pw, n=pn, e=pe, cols=c1 - c0, rows=r1 - r0)
            raw = fetch(url, online=online)
            values = struct.unpack(f"<{(r1 - r0) * (c1 - c0)}f", raw[:4 * (r1 - r0) * (c1 - c0)])
            for j in range(r1 - r0):
                row = heights[r0 + j]
                for i in range(c1 - c0):
                    v = values[j * (c1 - c0) + i]
                    row[c0 + i] = round(v, 2) if -100 < v < 9000 else None  # no data
    return {"bbox": list(bbox), "scale": scale, "size": [cols, rows], "heights": heights,
            "source": IGN_CREDIT, "kind": kind}
