"""Marina Bay buildings: the plan as data (keralis). Run from app/.

Purpose: the city round the Marina Bay Street Circuit at real size, reading as
Singapore at first sight: a skyline of glass towers on the bay, the white
colonial Civic District, rows of shophouses, and the race's own buildings.

Space budget (placed before the housing): Marina Bay Sands (three towers and the
SkyPark), the Shoppes and the ArtScience Museum's lotus on the water, the
Singapore Flyer, the Esplanade's two domes, the Civic District (the Fullerton,
the old Parliament, City Hall and the Old Supreme Court that make the National
Gallery, Victoria Theatre), the Raffles Place towers, the pit building and
paddock, and the race-week grandstands. The housing is every other OSM footprint.

Approach: the plan is the real city (OSM footprints, `height`, `min_height`,
`building:levels` and `building:part`s), so the street hierarchy is the real
one: a grid in the CBD and Chinatown, broken by the river and the bay. The main
route is the lap: low and white along the Padang and the river (the Civic
District), rising to the Raffles Place towers across the water, and the open
bay front with Marina Bay Sands owning the skyline on the far shore.

Focal point: Marina Bay Sands' SkyPark, seen across the bay from the Fullerton
and down Raffles Avenue; the Flyer closes the view up the pit straight.

Ground: synn0's flat reclaimed ground (README: the terrain file is not
trusted); each building sits on the ground synn0 built, read from the world.
Everything in metres goes through geo.Frame and F["scale"].
"""
import json
import math
from pathlib import Path

from bridge import geo

HERE = Path(__file__).resolve().parent
APP = HERE.parents[2]
F = json.load(open(APP / "builds/marina_bay/frame.json"))
FRAME = geo.Frame(F["lat0"], F["lon0"], F["scale"], F["x0"], F["z0"], F["y0"], F["base"])
SCALE = F["scale"]
OSM = json.load(open(APP / "out/geo/marina_bay.osm.json"))["features"]
_seen = {(f["kind"], f["id"]) for f in OSM}
for _extra in F.get("extra_osm", []):  # the strip added south and east for Gardens by the Bay
    for _f in json.load(open(APP / _extra))["features"]:
        if (_f["kind"], _f["id"]) not in _seen:
            _seen.add((_f["kind"], _f["id"]))
            OSM.append(_f)
LAP_PTS = json.load(open(APP / "out/geo/marina_bay.lap_points.json"))
BY_ID = {(f["kind"], f["id"]): f for f in OSM}
BOX = F["world_box"]
TILE = F["tile"]
TX0, TZ0 = BOX[0], BOX[1]
TOP_Y = 316  # README: no roof above y 316; air at 317 and 318
START = (F["main_straight_start"][0], F["main_straight_start"][2])
GROUND_M = 4.0  # README: reclaimed land about 3 to 5 m; only a first guess, the survey decides


def blocks(metres):
    return metres / SCALE


def in_box(x, z):
    return BOX[0] <= x <= BOX[2] and BOX[1] <= z <= BOX[3]


def tile_of(x, z):
    return (x - TX0) // TILE, (z - TZ0) // TILE


# -- the lap and the pit lane: the keep-out ---------------------------------------------

LAP_RADIUS = blocks(13.0)  # the chained centre line of 10-20 m streets: half a carriageway plus 5 m
PIT_RADIUS = blocks(5.0)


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


def _way_line(wid):
    f = BY_ID.get(("way", wid))
    return _dense(f["points"], False) if f else []


PIT_LINE = _way_line(100484287)
STRAIGHT_LINE = _way_line(686335807)

_KEEP = None
_RAGE = None
_RAGE_MTIME = [None]
RAGE_PLAN = APP / "builds/marina_bay/track/plan.pickle"


def rage():
    """rage's track plan (surface {col: (y, ...)}) once it exists; reloaded when it changes."""
    global _RAGE, _KEEP
    try:
        m = RAGE_PLAN.stat().st_mtime
    except OSError:
        m = None
    if _RAGE is None or m != _RAGE_MTIME[0]:
        _RAGE_MTIME[0] = m
        _KEEP = None
        surf = {}
        if m is not None:
            import pickle
            import sys
            try:
                sys.path.insert(0, str(RAGE_PLAN.parent))
                import plan as _rp  # noqa: F401  (the pickle's class)
                p = pickle.loads(RAGE_PLAN.read_bytes())
                surf = getattr(p, "surf", {}) or {}
            except Exception as e:
                print("no track plan:", e)
            finally:
                if str(RAGE_PLAN.parent) in sys.path:
                    sys.path.remove(str(RAGE_PLAN.parent))
                sys.modules.pop("plan", None)
        _RAGE = (surf,)
    return _RAGE


def keepout():
    """Columns no building may use: the lap within 13 m of its centre line, the pit lane
    within 5 m, and rage's planned surfaces once they exist."""
    global _KEEP
    surf, = rage()
    if _KEEP is None:
        _KEEP = _band(LAP_LINE, LAP_RADIUS) | _band(PIT_LINE, PIT_RADIUS) | set(surf)
    return _KEEP


def tight_keepout():
    """For race pieces that stand against the barriers (grandstands, the pit building):
    5 m from the lap's surface edge as the photos show it (about 9 m from the line)."""
    surf, = rage()
    return _band(LAP_LINE, blocks(9.0)) | _band(PIT_LINE, PIT_RADIUS) | set(surf)


ROAD_KINDS = ("primary", "secondary", "tertiary", "unclassified", "residential", "service", "trunk",
              "living_street", "pedestrian", "primary_link", "secondary_link", "tertiary_link")
ROAD_LINES = [(f["tags"].get("highway"), _dense(f["points"], False)) for f in OSM
              if f["kind"] == "way" and f["tags"].get("highway") in ROAD_KINDS and "points" in f
              and f["tags"].get("tunnel") not in ("yes",)]
PASSAGES = [_dense(f["points"], False) for f in OSM if f["kind"] == "way" and "points" in f and
            (f["tags"].get("tunnel") == "building_passage" or
             (f["tags"].get("covered") == "yes" and "highway" in f["tags"]))]


def road_cells():
    out = set()
    for _, line in ROAD_LINES:
        for x, z in line[::2]:
            out.add((math.floor(x), math.floor(z)))
    return out


# -- heights ----------------------------------------------------------------------------

def num(v):
    try:
        return float(str(v).split(";")[0].replace("m", "").strip())
    except (TypeError, ValueError):
        return None


LEVEL_M = 3.6  # Singapore storeys, where only `building:levels` is given

# Known heights where the map has none (or 0) and no parts carry them: public figures,
# rounded; each is also logged in f1_issues.md as taken from outside the map.
SKIP = {("way", 230082125)}  # the Flyer's second outline (the same terminal as 51761904)
KNOWN_H = {
    ("way", 51761904): 12,     # the Flyer's terminal: three storeys under the wheel
    ("way", 407941850): 222,   # Asia Square Tower 1
    ("way", 407941851): 210,   # Asia Square Tower 2
    ("way", 106193386): 165,   # Maybank Tower
    ("way", 106193390): 150,   # Bank of China Building
    ("way", 47300926): 85,     # Great Eastern Centre
    ("way", 47300930): 105,    # One George Street
    ("way", 171999282): 162,   # UOB Plaza 2
    ("way", 335167827): 162,   # UOB Plaza 1 (its parts carry the top)
    ("way", 986973996): 234,   # OUE Tower? (OUE Bayfront tower 'OUE Tower' is the round 1970s one)
    ("way", 627103707): 182,   # Fraser Tower
    ("way", 560240330): 186,   # Duo Tower
    ("way", 560240322): 30,    # Duo Galleria
    ("way", 560274700): 142,   # Parkview Square
    ("way", 427064883): 210,   # South Beach Residences
    ("way", 427064886): 152,   # South Beach Tower
    ("way", 742205653): 70,    # Parkroyal Collection Marina Bay
    ("way", 1077992827): 30,   # The Concourse podium
    ("way", 1077992828): 152,  # The Concourse office tower
    ("way", 1077992859): 75,   # Golden Mile Tower
    ("way", 612174812): 45,    # Grand Park City Hall
    ("way", 303311927): 30,    # Marina Square
    ("way", 393090489): 40,    # Suntec Convention Centre
    ("way", 46595145): 160,    # Suntec Tower 5
    ("way", 46595146): 160,    # Suntec Tower 1
    ("way", 46595147): 160,    # Suntec Tower 2
    ("way", 46595148): 160,    # Suntec Tower 3
    ("way", 102938119): 160,   # Suntec Tower 4
    ("way", 44414529): 90,     # Carlton Hotel
    ("way", 46594816): 80,     # Mandarin Oriental
    ("way", 46594832): 70,     # Peninsula Plaza
    ("way", 47134077): 40,     # Raffles Hospital
    ("way", 45098520): 12,     # Lau Pa Sat
    ("way", 155980025): 20,    # St Andrew's Cathedral (the spire is added by height of its parts if any)
    ("way", 172090787): 15,    # Orchard Road Presbyterian Church
    ("way", 1077992858): 100,  # City Gate Residences
    ("way", 694047464): 280,   # CapitaSpring (cut at y 316 like the others)
    ("way", 393100853): 242,   # CapitaGreen
    ("way", 725743263): 198,   # Guoco Midtown office tower
    ("way", 725743854): 120,   # Midtown Bay
    ("way", 1206694672): 200,  # IOI Central Boulevard Towers
    ("way", 463857949): 260,   # Marina One offices
    ("relation", 6985173): 22,  # Parliament House (1999)
    ("relation", 12633419): 25,  # Marina Bay Sands theatres
    ("relation", 13262097): 10,  # Clifford Pier
    ("relation", 13262095): 25,  # Fullerton Bay Hotel
    ("relation", 14347771): 65,  # Golden Mile Complex
    ("relation", 5901695): 130,  # Pan Pacific
}


def default_height(tags, area):
    b = tags.get("building", "yes")
    if b in ("roof",):
        return 6.0
    if b in ("church", "religious", "temple", "mosque", "synagogue"):
        return 14.0
    if b in ("kiosk", "toilets", "service"):
        return 4.0
    if area < 450:
        return 12.0  # shophouse rows: three storeys
    if area < 1500:
        return 16.0
    return 22.0


def heights(f, area):
    """(lo, hi, source) in metres above the ground."""
    t = f["tags"]
    hi = num(t.get("height")) or num(t.get("building:height"))
    if not hi or hi <= 0.5:
        lv = num(t.get("building:levels"))
        hi = lv * LEVEL_M + 1 if lv and lv > 0 else None
        src = "levels" if hi else None
    else:
        src = "height"
    if not hi and (f["kind"], f["id"]) in KNOWN_H:
        hi, src = float(KNOWN_H[f["kind"], f["id"]]), "known"
    if not hi:
        hi, src = default_height(t, area), "default"
    lo = num(t.get("min_height"))
    if lo is None:
        ml = num(t.get("building:min_level"))
        lo = ml * LEVEL_M if ml else 0.0
    if lo >= hi:
        lo = max(0.0, hi - 3)
    return lo, hi, src


# -- buildings --------------------------------------------------------------------------

LANDMARKS = {
    ("way", 116800998): "skypark",
    ("way", 116801004): "mbs", ("way", 172307472): "mbs", ("way", 172307471): "mbs",
    ("relation", 14314416): "artscience",
    ("way", 256163011): "esplanade", ("way", 256163012): "esplanade",
    ("way", 51761904): "flyer_base",
    ("way", 49890775): "pits",
    ("way", 46595395): "fullerton",
    ("way", 243427705): "artshouse",          # the old Parliament House (1827)
    ("way", 46595597): "cityhall",            # National Gallery (City Hall wing)
    ("way", 170960936): "supremecourt",       # National Gallery (Supreme Court wing, the dome)
    ("relation", 3899820): "victoria",        # Victoria Theatre and Concert Hall, the clock tower
    ("way", 171142595): "gardendome", ("way", 171142597): "gardendome",
}
COLONIAL_IDS = {("way", 46595394), ("way", 46595390), ("way", 243427888), ("way", 46594820),
                ("way", 46594819), ("way", 395113920), ("way", 172931401), ("relation", 13262097),
                ("way", 46594830), ("way", 103110147), ("way", 103110145), ("way", 155980025),
                ("way", 46594825), ("way", 474991675), ("way", 474991677), ("way", 474991678),
                ("way", 97666818), ("way", 97666817), ("way", 172596735), ("relation", 6955290),
                ("way", 380512068), ("way", 380512072), ("way", 380512074), ("way", 172368086)}
WATER_TAGS = ("water", "bay", "coastline")


def is_supertree(t):
    """The Supertrees are mapped as grass-clad building parts (#76c82e): landmarks.py builds them."""
    return t.get("building:material") == "grass" and t.get("building:colour") == "#76c82e"


def supertrees():
    """The grove from the map: [(x, z, height m, top part radius m, base radius m)], one per tree."""
    items = []
    for f in OSM:
        t = f["tags"]
        if is_supertree(t) and f.get("points"):
            pts = [_xz(*p) for p in f["points"]]
            cx = sum(a for a, _ in pts) / len(pts)
            cz = sum(b for _, b in pts) / len(pts)
            r = max(math.hypot(a - cx, b - cz) for a, b in pts)
            items.append((cx, cz, r, num(t.get("min_height")) or 0.0, num(t.get("height")) or 0.0))
    groups = []
    for it in items:
        for g in groups:
            if math.hypot(g[0][0] - it[0], g[0][1] - it[1]) < 8:
                g.append(it)
                break
        else:
            groups.append([it])
    out = []
    for g in groups:
        H = max(i[4] for i in g)
        top = max(g, key=lambda i: i[4])
        base = [i[2] for i in g if i[3] == 0 and i[4] > 5]
        out.append((sum(i[0] for i in g) / len(g), sum(i[1] for i in g) / len(g), H, top[2],
                    min(base) if base else 3.0))
    return out


class Building:
    """One mass: a footprint with one base and one top (metres above the ground). An
    outline without parts is one mass; each building:part is its own mass."""

    def __init__(self, f, cells, kind, lo, hi, src, parent=None):
        self.f, self.id, self.tags = f, f["id"], f["tags"]
        self.key = (f["kind"], f["id"])
        self.parent = parent or f
        pt = self.parent["tags"]
        self.name = self.tags.get("name") or pt.get("name", "")
        self.cells = cells
        self.kind = kind
        self.lo, self.hi, self.src = lo, hi, src
        xs = [c[0] for c in cells]
        zs = [c[1] for c in cells]
        self.bbox = (min(xs), min(zs), max(xs), max(zs))
        self.centre = (sum(xs) / len(xs), sum(zs) / len(zs))
        self.colour = self.tags.get("building:colour") or pt.get("building:colour")
        self.roof_colour = self.tags.get("roof:colour") or pt.get("roof:colour")
        self.roof_shape = self.tags.get("roof:shape") or pt.get("roof:shape")
        self.material = self.tags.get("building:material") or pt.get("building:material")
        self.btype = pt.get("building", "yes")
        sd = num((pt.get("start_date") or "")[:4])
        self.year = sd
        self.heritage = pt.get("heritage") is not None or (sd is not None and sd < 1946)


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


_ALL = None
CUT = []  # (name, ids, real height m, top y if on y 67) for the towers too tall for the world


def load():
    """Every mass inside the area. Parts are matched to the outline they lie in; outline
    cells no part covers keep the outline's own height."""
    global _ALL
    if _ALL is not None:
        return _ALL
    outlines, parts = [], []
    for f in OSM:
        t = f["tags"]
        key = (f["kind"], f["id"])
        if is_supertree(t):
            continue
        if "building:part" in t and "building" not in t:
            if t["building:part"] in ("no",):
                continue
            c = {c for c in _cells(f) if in_box(*c)}
            if len(c) >= 2:
                parts.append((f, c))
            continue
        if key in SKIP or is_supertree(t):
            continue
        if "building" not in t or t.get("building") in ("no", "bridge") or t.get("location") == "underground":
            continue
        if t.get("building") == "construction" and key not in LANDMARKS:
            continue
        c = {c for c in _cells(f) if in_box(*c)}
        if len(c) >= 4:
            outlines.append((f, c))
    # parts -> outline (the outline holding most of the part's cells)
    owner = {}
    for (pf, pc) in parts:
        best, bn = None, 0
        for k, (of, oc) in enumerate(outlines):
            n = len(pc & oc)
            if n > bn:
                best, bn = k, n
        owner[pf["id"]] = best
    out = []
    for k, (of, oc) in enumerate(outlines):
        key = (of["kind"], of["id"])
        kind = LANDMARKS.get(key, "colonial" if key in COLONIAL_IDS else "building")
        my = [(pf, pc) for (pf, pc) in parts if owner[pf["id"]] == k]
        lo, hi, src = heights(of, len(oc))
        if my and kind in ("building", "colonial", "fullerton", "cityhall", "supremecourt", "victoria", "artshouse"):
            covered = set()
            for pf, pc in my:
                if pf["tags"].get("building:part") == "roof":
                    continue
                plo, phi, psrc = heights(pf, len(pc))
                out.append(Building(pf, pc, kind, plo, phi, psrc, parent=of))
                if plo < 3:
                    covered |= pc
            rest = oc - covered
            # under a part that starts in the air (a tower on its podium), the podium rises to meet it
            under = {}
            for pf, pc in my:
                plo, phi, _ = heights(pf, len(pc))
                if plo >= 3 and pf["tags"].get("building:part") != "roof":
                    for c in pc & rest:
                        under[c] = max(under.get(c, 0.0), plo)
            for lv in sorted(set(under.values())):
                cs = {c for c, v in under.items() if v == lv}
                if len(cs) >= 4:
                    out.append(Building(of, cs, kind, 0.0, lv, src))
            rest = rest - set(under)
            if len(rest) >= 12 and src != "default":
                # the outline's own height may be the tallest part's: only a low podium for the rest
                out.append(Building(of, rest, kind, 0.0, min(hi, 24.0), src))
            continue
        if kind in ("pits", "flyer_base") or kind in ("mbs", "skypark", "artscience", "esplanade", "gardendome"):
            out.append(Building(of, oc, kind, lo, hi, src))
            continue
        out.append(Building(of, oc, kind, lo, hi, src))
    # parts with no outline (free-standing parts)
    for (pf, pc) in parts:
        if owner[pf["id"]] is None and pf["tags"].get("building:part") != "roof":
            lo, hi, src = heights(pf, len(pc))
            out.append(Building(pf, pc, "building", lo, hi, src))
    # a mass wholly inside a taller one that spans its whole height adds nothing
    _ALL = out
    return out


def top_y(g, hi):
    """Roof block y for a mass `hi` metres tall on ground block g (y = 63 + metres)."""
    return g + max(1, round(blocks(hi)))


if __name__ == "__main__":
    from collections import Counter
    bs = load()
    print(len(bs), Counter(b.kind for b in bs), Counter(b.src for b in bs), sum(len(b.cells) for b in bs), "cells")
    keep = keepout()
    for b in bs:
        n = len(b.cells & keep)
        if b.kind != "building" or b.hi > 200 or (n > len(b.cells) * 0.3 and len(b.cells) > 100):
            print(b.key, b.kind, b.name, len(b.cells), b.bbox, round(b.lo), round(b.hi), b.src, "keepout", n)
