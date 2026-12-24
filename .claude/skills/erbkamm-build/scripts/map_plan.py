"""Reads a `bridge geo osm` file and answers what has to be settled before any block is placed.

    python3 .claude/skills/erbkamm-build/scripts/map_plan.py audit app/out/geo/<name>.osm.json

`audit` says which facts are mapped and which would be guesses. Import the rest in a generator:
`rings_of`, `cells`, `claims`, `road_width`, `storeys`, `parts_cover`, `rng`. Standard library only;
it reads local files and contacts nothing.
"""
import hashlib, json, math, random, statistics, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "app"))
from bridge.geo import M_PER_DEG, Frame, metres  # noqa: E402

LANE = 3.25  # metres a lane; 3.5 on motorways and trunk roads
CLASS_WIDTH = {"motorway": 11, "trunk": 11, "motorway_link": 5, "trunk_link": 5, "primary": 8, "secondary": 7,
               "tertiary": 6.5, "footway": 3, "path": 3, "cycleway": 3, "steps": 3, "track": 3, "pedestrian": 3,
               "raceway": 12}  # metres, when neither `width` nor `lanes` is mapped; anything else 5
WATER_WIDTH = {"river": 8, "canal": 6, "stream": 3, "brook": 3, "ditch": 1, "drain": 1}
HOUSES = {"house", "detached", "semidetached_house", "terrace", "bungalow", "villa", "farm"}
FLATS = {"residential", "apartments", "dormitory"}
LOW = {"garage", "garages", "carport", "shed", "hut", "kiosk", "greenhouse", "roof"}
OFF = {None, "no"}


def rng(osm_id, purpose: str = "") -> random.Random:
    """Random choices that depend only on the map object and what is being chosen."""
    return random.Random(int.from_bytes(hashlib.blake2b(f"{osm_id}:{purpose}".encode(), digest_size=8).digest(), "big"))


# -- outlines -------------------------------------------------------------------

def _inside(ring, p) -> bool:
    hit, (py, px) = False, p
    for (y1, x1), (y2, x2) in zip(ring, ring[1:]):
        if (y1 > py) != (y2 > py) and px < x1 + (py - y1) * (x2 - x1) / (y2 - y1):
            hit = not hit
    return hit


def join(pieces) -> tuple[list, list]:
    """Pieces of a boundary joined end to end: (closed rings, leftovers that never close)."""
    todo, closed, loose = [[tuple(p) for p in piece] for piece in pieces if len(piece) > 1], [], []
    while todo:
        run = todo.pop(0)
        while run[0] != run[-1]:
            for i, other in enumerate(todo):
                if other[0] == other[-1]:
                    continue
                if other[0] == run[-1]:
                    run = run + todo.pop(i)[1:]
                elif other[-1] == run[-1]:
                    run = run + todo.pop(i)[-2::-1]
                elif other[-1] == run[0]:
                    run = todo.pop(i)[:-1] + run
                elif other[0] == run[0]:
                    run = todo.pop(i)[:0:-1] + run
                else:
                    continue
                break
            else:
                break
        (closed if run[0] == run[-1] and len(run) > 3 else loose).append(run)
    return closed, loose


def rings_of(feature) -> tuple[list, list, list]:
    """(outer rings, holes, loose pieces) of an area, each ring [(lat, lon), ...] and closed."""
    if "rings" not in feature:
        closed, loose = join([feature["points"]])
        return closed, [], loose
    by_role = {"outer": [], "inner": [], "": []}
    for ring, role in zip(feature["rings"], feature["roles"]):
        role = "outer" if role == "outline" else role
        if role in by_role:  # a building relation's `part` members are features of their own
            by_role[role].append(ring)
    outer, loose = join(by_role["outer"])
    holes, loose2 = join(by_role["inner"])
    blank, loose3 = join(by_role[""])
    for ring in blank:  # no role mapped: inside an odd number of the others is a hole
        around = sum(_inside(o, ring[0]) for o in outer + blank if o is not ring)
        (holes if around % 2 else outer).append(ring)
    return outer, holes, loose + loose2 + loose3


def xz(frame: Frame, lat: float, lon: float) -> tuple[float, float]:
    """World position before rounding, as `bridge.geo.footprint` measures it."""
    return ((lon - frame.lon0) * frame.east / frame.scale + frame.x0,
            frame.z0 - (lat - frame.lat0) * M_PER_DEG / frame.scale)


def cells(frame: Frame, feature, box=None) -> set[tuple[int, int]]:
    """Columns whose centres lie in an area, holes left out, cut to box (x1, z1, x2, z2) inclusive.
    Row by row, so a forest reaching far outside the tile costs little."""
    outer, holes, _ = rings_of(feature)
    rings = [[xz(frame, *p) for p in r] for r in outer + holes]
    if not rings:
        return set()
    zs, out = [z for r in rings for _, z in r], set()
    z1, z2 = math.floor(min(zs)), math.ceil(max(zs))
    if box:
        z1, z2 = max(z1, box[1]), min(z2, box[3])
    for z in range(z1, z2 + 1):
        cuts = sorted(ax + (z + 0.5 - az) * (bx - ax) / (bz - az) for r in rings
                      for (ax, az), (bx, bz) in zip(r, r[1:]) if (az > z + 0.5) != (bz > z + 0.5))
        for a, b in zip(cuts[::2], cuts[1::2]):
            x1, x2 = math.ceil(a - 0.5), math.ceil(b - 0.5) - 1
            if box:
                x1, x2 = max(x1, box[0]), min(x2, box[2])
            out.update((x, z) for x in range(x1, x2 + 1))
    return out


def ribbon(frame: Frame, feature, width_m: float, box=None) -> set[tuple[int, int]]:
    """Columns whose centres lie within half the width of a line; never thinner than one block."""
    half, out = max(width_m / frame.scale / 2, 0.71), set()
    pts = [xz(frame, *p) for p in feature["points"]]
    for (ax, az), (bx, bz) in zip(pts, pts[1:]):
        x1, x2 = math.floor(min(ax, bx) - half), math.ceil(max(ax, bx) + half)
        z1, z2 = math.floor(min(az, bz) - half), math.ceil(max(az, bz) + half)
        if box:
            x1, z1, x2, z2 = max(x1, box[0]), max(z1, box[1]), min(x2, box[2]), min(z2, box[3])
        dx, dz = bx - ax, bz - az
        long2 = dx * dx + dz * dz or 1e-9
        for z in range(z1, z2 + 1):
            for x in range(x1, x2 + 1):
                px, pz = x + 0.5 - ax, z + 0.5 - az
                t = min(1, max(0, (px * dx + pz * dz) / long2))
                if math.hypot(px - t * dx, pz - t * dz) <= half:
                    out.add((x, z))
    return out


# -- who gets a column -----------------------------------------------------------

def road_width(tags: dict) -> tuple[float, str]:
    """(metres, "mapped" | "lanes" | "class"): the tag, else the lanes, else the road's class."""
    kind = tags.get("highway", "")
    width = metres(tags.get("width:carriageway")) or metres(tags.get("width"))
    if width:
        return width, "mapped"
    usual = CLASS_WIDTH.get(kind, 5)
    lanes = metres(tags.get("lanes"))
    if lanes and kind not in ("raceway", "footway", "path", "cycleway", "steps", "pedestrian"):
        lane = 3.5 if kind in ("motorway", "trunk") else LANE
        return max(lanes * lane, usual), "lanes"
    return usual, "class"


def level_of(tags: dict) -> str:
    """"ground", "above" (bridges, raised layers) or "below" (tunnels, culverts): only ground claims."""
    layer = metres(str(tags.get("layer", "0")).lstrip("-")) or 0
    if tags.get("tunnel") not in OFF | {"building_passage"} or (layer and str(tags["layer"]).startswith("-")):
        return "below"
    return "above" if tags.get("bridge") not in OFF or layer else "ground"


def layer(tags: dict) -> str | None:
    if tags.get("building", "no") != "no":
        return "building"
    if "highway" in tags:
        return "highway"
    if tags.get("railway") in ("rail", "light_rail", "tram", "narrow_gauge", "subway", "funicular"):
        return "railway"
    if tags.get("natural") == "water" or "waterway" in tags:
        return "water"
    if tags.get("natural") == "coastline":
        return None  # a line with the sea on its right, not an area
    return "ground" if {"landuse", "natural", "leisure", "amenity"} & tags.keys() else None


def claims(features, frame: Frame, box) -> dict[tuple[int, int], tuple[str, int]]:
    """{column: (layer, OSM id)} for a tile: each column goes to the first that claims it.
    Buildings, roads, railways, water, then ground areas smallest first."""
    order, found = ["building", "highway", "railway", "water", "ground"], []
    for f in features:
        tags = f["tags"]
        what = layer(tags)
        if what is None or f["kind"] == "node" or level_of(tags) != "ground":
            continue
        loop = "rings" in f or (len(f["points"]) > 3 and f["points"][0] == f["points"][-1])
        area = loop and (what in ("building", "ground") or tags.get("natural") == "water"
                         or tags.get("area") == "yes" or tags.get("waterway") in ("riverbank", "dock"))
        if area:
            got = cells(frame, f, box)
        elif "points" not in f or what in ("building", "ground"):
            continue
        else:
            width = (road_width(tags)[0] if what == "highway" else 3 if what == "railway"
                     else metres(tags.get("width")) or WATER_WIDTH.get(tags.get("waterway"), 3))
            got = ribbon(frame, f, width, box)
        if got:
            found.append((order.index(what), _size(f) if area else 0, f["id"], what, got))
    out: dict = {}
    for _, _, osm_id, what, got in sorted(found, key=lambda r: r[:3]):
        for c in got:
            out.setdefault(c, (what, osm_id))
    return out


# -- buildings -------------------------------------------------------------------

def _size(feature) -> float:
    """Footprint in square metres, holes taken off."""
    def area(r):
        lat0, lon0 = r[0]
        k = math.cos(math.radians(lat0))
        p = [((lo - lon0) * M_PER_DEG * k, (la - lat0) * M_PER_DEG) for la, lo in r]
        return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(p, p[1:]))) / 2
    outer, holes, _ = rings_of(feature)
    return max(0.0, sum(map(area, outer)) - sum(map(area, holes)))


def _middle(feature):
    pts = feature.get("points") or [p for r in feature["rings"] for p in r]
    return sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)


def _group(tags) -> str:
    kind = tags.get("building", "yes")
    return ("house" if kind in HOUSES else "flats" if kind in FLATS else "plain" if kind == "yes"
            else "low" if kind in LOW else kind)


def storeys(building, features) -> tuple[int | None, str]:
    """(storeys, where from): "mapped", "height" (None: use the height), "around" (like buildings
    within 70, then 150 m) or "guess" (by kind and size). The same answer on every run."""
    tags = building["tags"]
    if metres(tags.get("height")):
        return None, "height"
    if metres(tags.get("building:levels")):
        return max(1, round(metres(tags["building:levels"]))), "mapped"
    kind, size, (lat, lon) = _group(tags), _size(building), _middle(building)
    if kind == "low":
        return 1, "guess"
    like = []
    for f in features:
        n = metres(f["tags"].get("building:levels"))
        if f is building or f["kind"] == "node" or not n or f["tags"].get("building", "no") == "no" \
                or _group(f["tags"]) != kind:
            continue
        la, lo = _middle(f)
        away = math.hypot((la - lat) * M_PER_DEG, (lo - lon) * M_PER_DEG * math.cos(math.radians(lat)))
        if away <= 150 and 0.4 * size <= _size(f) <= size / 0.4:
            like.append((away, n))
    for reach in (70, 150):
        near = [n for away, n in like if away <= reach]
        if len(near) >= 3:
            return max(1, round(statistics.median_low(near))), "around"
    choice = {"house": (1, 2, 2, 3), "flats": (3, 4, 4, 5)}.get(
        kind, (1, 2, 2) if size < 150 else (2, 3, 3, 4) if size < 600 else (2, 3, 4))
    return rng(building["id"], "storeys").choice(choice), "guess"


def parts_cover(outline, features, frame: Frame) -> float:
    """Share of a building's outline its `building:part` areas cover. From one half up, build the
    parts and leave the outline out."""
    whole = cells(frame, outline)
    if not whole:
        return 0.0
    xs, zs = [c[0] for c in whole], [c[1] for c in whole]
    box, got = (min(xs), min(zs), max(xs), max(zs)), set()
    for f in features:
        if f["tags"].get("building:part", "no") != "no" and f["kind"] != "node":
            got |= cells(frame, f, box)
    return len(got & whole) / len(whole)


# -- the report -------------------------------------------------------------------

def audit(data) -> list[str]:
    fs = data["features"]

    def share(group, *keys):
        n = sum(any(k in f["tags"] for k in keys) for f in group)
        return f"{n}/{len(group)}"
    s, w, n, e = data["bbox"]
    wide = (e - w) * M_PER_DEG * math.cos(math.radians((s + n) / 2))
    b = [f for f in fs if f["kind"] != "node" and f["tags"].get("building", "no") != "no"]
    roads = [f for f in fs if f["kind"] == "way" and "highway" in f["tags"]]
    out = [f"Area {wide:.0f} x {(n - s) * M_PER_DEG:.0f} m, {len(fs)} features",
           f"Buildings: height or levels {share(b, 'height', 'building:levels')}, roof shape {share(b, 'roof:shape')}, "
           f"wall colour or material {share(b, 'building:colour', 'building:material')}; "
           f"{sum('building:part' in f['tags'] for f in fs)} parts",
           f"Roads: width {share(roads, 'width')}, lanes {share(roads, 'lanes')}, surface {share(roads, 'surface')}; "
           f"{sum(level_of(f['tags']) == 'above' for f in roads)} raised, "
           f"{sum(level_of(f['tags']) == 'below' for f in roads)} below ground"]
    broken = [f["id"] for f in fs if f["kind"] == "relation" and layer(f["tags"]) in ("building", "water", "ground")
              and rings_of(f)[2]]
    if broken:
        out.append(f"Areas with an outline that does not close, look at them: {', '.join(map(str, broken[:12]))}"
                   + (f" and {len(broken) - 12} more" if len(broken) > 12 else ""))
    if any(f["tags"].get("natural") == "coastline" for f in fs):
        out.append("Coastline in the area: the sea is not mapped as an area, take it from heights or photographs")
    if not any(f["tags"].get("highway") in ("street_lamp", "crossing", "traffic_signals") for f in fs):
        out.append("No lamp, crossing or signal points in the file (`geo osm` does not ask for them); do not read "
                   "that as none there")
    return out


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] != "audit":
        raise SystemExit(__doc__)
    print("\n".join(audit(json.loads(Path(sys.argv[2]).read_text()))))
