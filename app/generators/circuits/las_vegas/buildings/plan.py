"""Las Vegas buildings: the plan as data (keralis-las_vegas). Run from app/.

Purpose: the Las Vegas Strip round the street circuit, at real size, reading
at first sight as the Strip at night: a 2 km canyon of resort towers over
lit casino podiums, the Sphere glowing at the north-east, the Eiffel Tower
replica half way down the straight.

Space budget (placed before the housing): the Sphere, the resort towers and
their casino podiums (Wynn, Palazzo/Venetian, the LINQ, Harrah's, Flamingo,
Caesars, Horseshoe, Paris with its Eiffel Tower, Arc and balloon, Bellagio,
Cosmopolitan, Planet Hollywood, Aria/Vdara/Waldorf, Elara, MGM's towers),
the parking garages that feed them, the Grand Prix Plaza pit building and
paddock, the monorail viaduct behind the east side and the footbridges.
Housing and low commercial (motels, apartments, strip malls) fill the rest.

Approach: a grid (the real one): OSM footprints and heights. Street
hierarchy: the Strip (main route, the lap's long straight), the cross
boulevards (Sands, Flamingo, Harmon), Koval Lane and the service roads,
and the casino drives and passages. Height rises from the low city east of
Koval to the towers on the Strip; density rises north to south down the
Strip into the CityCenter cluster.

Focal point: the Sphere, the one round thing on a skyline of slabs, closing
the view east along Sands; down the Strip the Eiffel Tower closes the view
from the Bellagio fountains. No tower is raised: heights are the map's, and
seven too tall for the world are cut to a flat roof at y 316.

Everything in metres goes through geo.Frame and F["scale"].
"""
import json
import math
from pathlib import Path

from bridge import geo

HERE = Path(__file__).resolve().parent
APP = HERE.parents[2]
F = json.load(open(APP / "builds/las_vegas/frame.json"))
FRAME = geo.Frame(F["lat0"], F["lon0"], F["scale"], F["x0"], F["z0"], F["y0"], F["base"])
SCALE = F["scale"]
OSM = json.load(open(APP / "out/geo/las_vegas.osm.json"))["features"]
TERRAIN = json.load(open(APP / "out/geo/las_vegas.terrain.json"))
LAP_PTS = json.load(open(APP / "out/geo/las_vegas.lap_points.json"))
BY_ID = {(f["kind"], f["id"]): f for f in OSM}
BOX = F["world_box"]
TILE = F["tile"]
TX0, TZ0 = BOX[0], BOX[1]
CUT_Y = 316  # flat walkable roof at most here; air at 317 and 318
TOP_Y = CUT_Y
START = (F["main_straight_start"][0], F["main_straight_start"][2])


def blocks(metres):
    return metres / SCALE


def latlon(x, z):
    return (FRAME.lat0 - (z + 0.5 - FRAME.z0) * SCALE / geo.M_PER_DEG,
            FRAME.lon0 + (x + 0.5 - FRAME.x0) * SCALE / FRAME.east)


def in_box(x, z):
    return BOX[0] <= x <= BOX[2] and BOX[1] <= z <= BOX[3]


def tile_of(x, z):
    return (x - TX0) // TILE, (z - TZ0) // TILE


def ground_m(x, z):
    return geo.ground_at(TERRAIN, *latlon(x, z))


def ground_y(x, z):
    """Top block of the real ground (the frame's rule)."""
    return FRAME.y(ground_m(x, z))


def up(metres):
    """A height above the ground in whole blocks (unclamped, unlike FRAME.y)."""
    return int(round(metres / FRAME.vscale))


# -- the lap and the pit lane: the keep-out ------------------------------------------------

LAP_RADIUS = blocks(16.0)  # half the race road (8-10 m), its wall and fence, and 5 m more
PIT_RADIUS = blocks(9.0)
PIT_WAY = 1223479152


def _xz(lat, lon):
    return (FRAME.x0 + (lon - FRAME.lon0) * FRAME.east / SCALE, FRAME.z0 - (lat - FRAME.lat0) * geo.M_PER_DEG / SCALE)


def _dense(pts, closed):
    xs = [_xz(*p) for p in pts]
    if closed:
        xs.append(xs[0])
    out = []
    for (x1, z1), (x2, z2) in zip(xs, xs[1:]):
        n = max(1, int(math.hypot(x2 - x1, z2 - z1) * 2))
        for k in range(n):
            out.append((x1 + (x2 - x1) * k / n, z1 + (z2 - z1) * k / n))
    return out


LAP_LINE = _dense(LAP_PTS, True)


def _band(line, r):
    out = set()
    ri = math.ceil(r) + 1
    for x, z in line:
        for dx in range(-ri, ri + 1):
            for dz in range(-ri, ri + 1):
                cx, cz = math.floor(x) + dx, math.floor(z) + dz
                if (cx + 0.5 - x) ** 2 + (cz + 0.5 - z) ** 2 <= r * r:
                    out.add((cx, cz))
    return out


def way_line(wid):
    f = BY_ID.get(("way", wid))
    return _dense(f["points"], False) if f and f.get("points") else []


PIT_LINE = way_line(PIT_WAY)
_KEEP = None
RAGE_PLAN = APP / "builds/las_vegas/track/plan.pickle"
_RAGE = None
_RAGE_MTIME = [None]


class _Rage:
    surf = frozenset()  # rage's corridor columns (race road, walls, run-off, pit lane, sidewalks it lays)
    above = frozenset()  # columns where rage builds over the lap (footbridges, monorail, gantry, posts)
    decks = {}  # way id -> (road y, deck y) of rage's footbridges and monorail
    surf_y = {}  # (x, z) -> rage's surface y there (for what must clear it)


def rage():
    """rage's track plan, reloaded when it changes (empty before it exists)."""
    global _RAGE, _KEEP
    try:
        m = RAGE_PLAN.stat().st_mtime
    except OSError:
        m = None
    if _RAGE is None or m != _RAGE_MTIME[0]:
        _RAGE_MTIME[0] = m
        _KEEP = None
        r = _Rage()
        if m is not None:
            import pickle
            import sys
            d = str(HERE.parent / "track")  # the pickle's class lives in the track folder
            saved = sys.modules.pop("plan", None)
            try:
                sys.path.insert(0, d)
                import plan as _rp  # noqa: F401  (the pickle's class)
                p = pickle.loads(RAGE_PLAN.read_bytes())
                r.surf = frozenset(p.surf)
                r.surf_y = {c: v[0] for c, v in p.surf.items()}
                r.above = frozenset((x, z) for (x, y, z) in p.above)
                r.decks = {w: (road, deck) for (w, road, deck, n) in p.decks}
            except Exception as e:  # noqa: BLE001
                print("no track plan:", e)
            finally:
                if d in sys.path:
                    sys.path.remove(d)
                sys.modules.pop("plan", None)
                if saved is not None:
                    sys.modules["plan"] = saved
        _RAGE = r
    return _RAGE


def keepout():
    """Nothing of ours stands here from the ground up: the lap and pit lane with 5 m to
    spare, and rage's whole corridor."""
    global _KEEP
    r = rage()
    if _KEEP is None:
        _KEEP = _band(LAP_LINE, LAP_RADIUS) | _band(PIT_LINE, PIT_RADIUS) | set(r.surf)
    return _KEEP


ROAD_KINDS = ("motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential", "service",
              "living_street", "primary_link", "secondary_link", "tertiary_link", "motorway_link", "trunk_link")
ROAD_LINES = [(f["tags"].get("highway"), _dense(f["points"], False)) for f in OSM
              if f["kind"] == "way" and f["tags"].get("highway") in ROAD_KINDS and f.get("points")
              and f["tags"].get("tunnel") not in ("yes",) and f["tags"].get("bridge") is None]
_ROADS = None


def road_cells():
    global _ROADS
    if _ROADS is None:
        _ROADS = set()
        for kind, line in ROAD_LINES:
            for x, z in line[::2]:
                _ROADS.add((math.floor(x), math.floor(z)))
    return _ROADS


MAIN = ("primary", "trunk", "secondary")
_MAIN = None


def main_road_cells():
    """The boulevards (the Strip, Flamingo, Sands, Harmon, Koval...): where the neon faces."""
    global _MAIN
    if _MAIN is None:
        _MAIN = set()
        for kind, line in ROAD_LINES:
            if kind in MAIN or kind == "tertiary":
                for x, z in line[::2]:
                    _MAIN.add((math.floor(x), math.floor(z)))
        for x, z in LAP_LINE[::2]:
            _MAIN.add((math.floor(x), math.floor(z)))
    return _MAIN


# -- buildings -----------------------------------------------------------------------------

LANDMARKS = {
    ("way", 976405284): "sphere",
    ("way", 27831699): "eiffel",
    ("way", 1198427833): "gpp",
    ("way", 43875964): "campanile",
    ("way", 114697074): "arc",
    ("way", 364846544): "balloon",
}

# Real heights for the seven cut towers (README), so each is recorded.
CUT = {("way", 27897905), ("way", 134795273), ("way", 134930092), ("way", 30424125),
       ("relation", 5342155), ("way", 1582512320), ("way", 52175577), ("way", 205501268)}

# The look of each resort (keralis-modern palettes, Vegas colours): by OSM name words.
# wall, glass, trim; neon is the casino front's colour field (light.py).
IDENTITY = [
    (("wynn", "encore"), dict(wall="brown_terracotta", glass="brown_stained_glass", trim="waxed_cut_copper", neon="gold")),
    (("palazzo",), dict(wall="smooth_sandstone", glass="light_gray_stained_glass", trim="cut_sandstone", neon="gold")),
    (("venetian", "venezia", "campanile"), dict(wall="smooth_sandstone", glass="light_gray_stained_glass", trim="white_terracotta", neon="gold")),
    (("bellagio",), dict(wall="white_terracotta", glass="light_blue_stained_glass", trim="smooth_sandstone", neon="warm")),
    (("linq", "harrah"), dict(wall="white_concrete", glass="cyan_stained_glass", trim="light_gray_concrete", neon="cyan")),
    (("horseshoe", "bally"), dict(wall="light_gray_concrete", glass="blue_stained_glass", trim="white_concrete", neon="red")),
    (("caesar", "augustus", "octavius", "palace tower", "julius", "forum tower", "nobu"),
     dict(wall="white_concrete", glass="light_blue_stained_glass", trim="smooth_quartz", neon="caesars")),
    (("cosmopolitan",), dict(wall="black_concrete", glass="gray_stained_glass", trim="polished_blackstone", neon="led")),
    (("aria", "vdara", "waldorf", "crystals"), dict(wall="light_gray_concrete", glass="light_blue_stained_glass", trim="white_concrete", neon="white")),
    (("flamingo",), dict(wall="white_concrete", glass="pink_stained_glass", trim="pink_concrete", neon="pink")),
    (("paris", "boulevard"), dict(wall="smooth_sandstone", glass="glass", trim="sandstone", neon="paris")),
    (("planet hollywood", "miracle mile", "ph live"), dict(wall="gray_concrete", glass="light_gray_stained_glass", trim="black_concrete", neon="multi")),
    (("treasure island",), dict(wall="orange_terracotta", glass="brown_stained_glass", trim="red_terracotta", neon="amber")),
    (("hard rock", "mirage"), dict(wall="white_concrete", glass="yellow_stained_glass", trim="light_gray_concrete", neon="multi")),
    (("elara",), dict(wall="light_blue_terracotta", glass="light_blue_stained_glass", trim="white_concrete", neon="blue")),
    (("veer",), dict(wall="white_concrete", glass="yellow_stained_glass", trim="light_gray_concrete", neon="gold")),
    (("signature", "mgm", "chateau", "park mgm"), dict(wall="white_concrete", glass="glass", trim="light_gray_concrete", neon="gold")),
    (("cromwell", "vanderpump"), dict(wall="smooth_sandstone", glass="brown_stained_glass", trim="black_concrete", neon="magenta")),
    (("sphere", "venetian expo"), dict(wall="gray_concrete", glass="gray_stained_glass", trim="light_gray_concrete", neon="white")),
]
# Unnamed parts and towers that belong to a resort: the resort whose outline holds them,
# or by id where the map gives no outline (read from the map's positions).
BY_KEY = {("way", 115766957): "flamingo", ("way", 115766962): "flamingo", ("way", 115766969): "flamingo",
          ("way", 27897921): "horseshoe", ("way", 1582510992): "horseshoe", ("way", 1582510990): "horseshoe",
          ("way", 114723872): "horseshoe", ("way", 543423252): "westin", ("way", 543423254): "platinum"}


class Building:
    def __init__(self, f, cells, kind):
        self.f, self.id, self.tags = f, f["id"], f["tags"]
        self.key = (f["kind"], f["id"])
        self.name = self.tags.get("name", "")
        self.cells = cells
        self.kind = kind
        xs = [c[0] for c in cells]
        zs = [c[1] for c in cells]
        self.bbox = (min(xs), min(zs), max(xs), max(zs))
        self.centre = (sum(xs) / len(xs), sum(zs) / len(zs))
        self.bottom_m, self.top_m = 0.0, 6.0
        self.real_m = None  # the real height of a tower cut at y 316
        self.parent = None  # the resort outline this sits in
        self.ident = None

    def __repr__(self):
        return f"<{self.key} {self.kind} {self.name!r} {len(self.cells)} {self.top_m:.0f}m>"


def _cells(f):
    if f["kind"] == "way":
        if not f.get("points") or f["points"][0] != f["points"][-1]:
            return set()
        return geo.footprint(FRAME, f["points"])
    if f["kind"] == "relation" and f.get("rings"):
        outer = [r for r, role in zip(f["rings"], f["roles"]) if role != "inner"]
        inner = [r for r, role in zip(f["rings"], f["roles"]) if role == "inner"]
        cells = set()
        for r in outer:
            if len(r) > 2:
                cells |= geo.footprint(FRAME, r, holes=inner)
        return cells
    return set()


def _height(t, n):
    """(bottom, top) in metres above the ground: the map's, else a guess by kind and size."""
    if t.get("height") or t.get("building:levels"):
        b, top = geo.height(t)
    else:
        b = geo.metres(t.get("min_height")) or 0.0
        kind = t.get("building") or t.get("building:part")
        if kind in ("roof",):
            top = 7.0
        elif n > 20000:
            top = 18.0  # a casino podium or a mall
        elif n > 4000:
            top = 14.0
        elif n > 600:
            top = 9.0
        else:
            top = 5.0
    if (t.get("building") or t.get("building:part")) in ("bridge",):
        b = max(b, 6.0)
        top = max(top, b + 5.0)
    return b, max(top, b + 3)


def identity(name):
    n = name.lower()
    for words, ident in IDENTITY:
        if any(w in n for w in words):
            return ident
    return None


_ALL = None


def load():
    """Every building and building part in the area, each with its own cells (a taller
    piece takes the cells it shares with a lower one), heights and identity."""
    global _ALL
    if _ALL is not None:
        return _ALL
    out = []
    for f in OSM:
        t = f["tags"]
        key = (f["kind"], f["id"])
        if "building" not in t and "building:part" not in t and key not in LANDMARKS:
            continue
        if t.get("building") in ("no",):
            continue
        cells = {c for c in _cells(f) if in_box(*c)}
        if len(cells) < 4:
            continue
        b = Building(f, cells, LANDMARKS.get(key, "building"))
        b.bottom_m, b.top_m = _height(t, len(cells))
        b.is_part = "building:part" in t and "building" not in t
        out.append(b)
    # outlines that hold parts: the parts carry the shape; what the parts leave is a low podium
    parts = [b for b in out if b.is_part]
    for b in out:
        if b.is_part:
            continue
        inside = [p for p in parts if len(p.cells & b.cells) > 0.8 * len(p.cells)]
        if inside:
            b.top_m = min(b.top_m, 20.0)
    # resort membership: the biggest outline that holds most of a piece names it
    big = sorted((b for b in out if len(b.cells) > 3000 and b.name), key=lambda b: -len(b.cells))
    for b in out:
        for p in big:
            if p is not b and len(p.cells & b.cells) > 0.6 * len(b.cells):
                b.parent = p
                break
    for b in out:
        b.ident = identity(b.name) or (identity(b.parent.name) if b.parent else None) or identity(BY_KEY.get(b.key, ""))
    # a resort's casino podium stands 15 m at least, room for its colour fields over the doors
    for b in out:
        if b.ident and len(b.cells) > 2500 and b.top_m < 15 and b.bottom_m < 4 and \
                (b.tags.get("building") or b.tags.get("building:part")) not in ("roof", "bridge", "parking", "garage") \
                and "parking" not in b.name.lower():
            b.top_m = 15.0
    # each cell belongs to the tallest piece standing on it (elevated bridges and canopies apart)
    owner = {}
    ground_pieces = [b for b in out if b.bottom_m < 4]
    for b in sorted(ground_pieces, key=lambda b: (b.top_m, -len(b.cells))):
        for c in b.cells:
            owner[c] = b
    for b in ground_pieces:
        b.cells = {c for c in b.cells if owner[c] is b}
    # an unnamed casino podium takes the colours of the resort tower it touches
    at = {}
    for b in out:
        if b.ident and b.top_m >= 40:
            for c in b.cells:
                at[c] = b
    for b in out:
        if b.ident or len(b.cells) < 2500:
            continue
        near = {}
        for (x, z) in b.cells:
            for dx, dz in ((3, 0), (-3, 0), (0, 3), (0, -3)):
                o = at.get((x + dx, z + dz))
                if o is not None:
                    near[o.key] = o
        if near:
            b.ident = max(near.values(), key=lambda o: o.top_m).ident
    # the Eiffel Tower stands on its own cells and over Paris's roof: nothing else there
    eiffel = [b for b in out if b.kind == "eiffel"]
    if eiffel:
        e = eiffel[0]
        e.cells = {c for c in _cells(e.f) if in_box(*c)}
        for b in out:
            if b is not e:
                b.cells -= e.cells
    out = [b for b in out if len(b.cells) >= 4]
    for b in out:
        xs = [c[0] for c in b.cells]
        zs = [c[1] for c in b.cells]
        b.bbox = (min(xs), min(zs), max(xs), max(zs))
        b.centre = (sum(xs) / len(xs), sum(zs) / len(zs))
        if b.key in CUT or b.top_m > 150:
            b.real_m = b.top_m
    _ALL = out
    return out


if __name__ == "__main__":
    from collections import Counter
    bs = load()
    print(len(bs), Counter(b.kind for b in bs), sum(len(b.cells) for b in bs), "cells")
    for b in sorted(bs, key=lambda b: -b.top_m)[:60]:
        gy = ground_y(*b.centre)
        print(b, "parent", b.parent.name if b.parent else "-", "ident", bool(b.ident), "roof y", gy + up(b.top_m))
