"""Shared by fetch, build and check: the settings file, the folders, and the lap's route."""
import json, pathlib, tomllib
from pyproj import Geod, Transformer
from shapely.geometry import LineString, Point
from shapely.ops import substring, transform

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent.parent
GEOD = Geod(ellps="GRS80")


def load(path):
    cfg = tomllib.loads(pathlib.Path(path).read_text())
    cfg["dir"] = REPO / "mvp" / "data" / "geopackage" / cfg["circuit"]["id"]
    return cfg


def to_crs(cfg, src="EPSG:4326"):
    t = Transformer.from_crs(src, cfg["circuit"]["crs"], always_xy=True)
    return lambda geom: transform(t.transform, geom)


def true_length(cfg, line):
    """Length in metres on the ellipsoid (grid coordinates stretch or shrink distances slightly)."""
    t = Transformer.from_crs(cfg["circuit"]["crs"], "EPSG:4326", always_xy=True)
    lon, lat = t.transform(*zip(*[c[:2] for c in line.coords]))
    return GEOD.line_length(lon, lat)


def osm(cfg):
    return json.loads((cfg["dir"] / "raw" / "osm" / "overpass.json").read_text())["elements"]


def route(cfg, elements=None):
    """The lap as one closed line in the circuit's grid, in running direction, from the start line.

    Taken from the OpenStreetMap circuit relation: its member ways are chained end to end.
    Returns (line, way ids in order, notes).
    """
    elements = elements or osm(cfg)
    rel = next(e for e in elements if e["type"] == "relation" and e["id"] == cfg["circuit"]["osm_relation"])
    proj = to_crs(cfg)
    ways = {m["ref"]: [(p["lon"], p["lat"]) for p in m["geometry"]]
            for m in rel["members"] if m["type"] == "way" and m["role"] == ""
            and m["ref"] not in cfg["circuit"].get("route_exclude_ways", [])}
    left = dict(ways)
    wid, pts = left.popitem()
    chain, order, notes = list(pts), [wid], []
    while left:
        end = Point(chain[-1])
        best = min(((min(end.distance(Point(p[0])), end.distance(Point(p[-1]))), w) for w, p in left.items()))
        gap, w = best
        p = left.pop(w)
        if end.distance(Point(p[-1])) < end.distance(Point(p[0])):
            p = p[::-1]
        if gap > 1e-6:
            notes.append(f"gap of {gap * 111000:.1f} m before way {w}")
        chain += p[1:] if gap < 1e-9 else p
        order.append(w)
    line = proj(LineString(chain))
    closing = Point(line.coords[0]).distance(Point(line.coords[-1]))
    if closing > 0.01:
        notes.append(f"loop does not close: {closing:.1f} m")
    ring = LineString(list(line.coords) + [line.coords[0]]) if closing > 0.01 else line
    # running direction
    from shapely.geometry import Polygon
    clockwise = not Polygon(ring.coords).exterior.is_ccw
    if clockwise != (cfg["circuit"]["direction"] == "clockwise"):
        ring, order = LineString(list(ring.coords)[::-1]), order[::-1]
    # start at the start line
    sf = next((m for m in rel["members"] if m["type"] == "node" and "start" in m["role"]), None)
    if sf:
        s0 = ring.project(proj(Point(sf["lon"], sf["lat"])))
        a, b = substring(ring, s0, ring.length), substring(ring, 0, s0)
        ring = LineString(list(a.coords) + list(b.coords)[1:])
    else:
        notes.append("no start-finish node in the relation")
    return ring, order, notes


def stretch(line, s0, s1):
    """The part of a closed line from distance s0 to s1, going round past the start if need be."""
    if s1 >= s0:
        return substring(line, s0, s1)
    a, b = substring(line, s0, line.length), substring(line, 0, s1)
    return LineString(list(a.coords) + list(b.coords)[1:])


def pilot(cfg, line):
    """The pilot stretches as [(name, s0, s1, line)]."""
    proj, out = to_crs(cfg), []
    for p in cfg.get("pilot", []):
        s0, s1 = (line.project(proj(Point(*p[k]))) for k in ("from", "to"))
        out.append((p["name"], s0, s1, stretch(line, s0, s1)))
    return out
