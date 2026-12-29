"""Read the marks off the FIA's circuit map: finish line, sectors, speed trap, overtake and straight mode points.

    python fia_map.py circuits/<circuit>.toml [page, 2 by default]

The map in the race documents is a line drawing to scale. This fits its track to the measured lap (one shift, turn
and scale) and prints the lap metre of every mark drawn across the track, by colour. It changes no file. Trust it only
where the fit is a few metres and the sector marks land on the printed sector lengths.
"""
import json, sys
import numpy as np, pymupdf, shapely
from pyproj import Transformer
from scipy.optimize import least_squares
from scipy.spatial import cKDTree
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union
import common

COLOURS = {"black": (0, 0, 0), "red": (1, 0, 0), "blue": (0, .5, 1), "green": (.22, .87, 0)}
cfg = common.load(sys.argv[1])
src = next(s for s in cfg["source"] if s["id"].startswith("fia_") and s["path"].endswith(".pdf"))
page = pymupdf.open(common.REPO / src["path"])[int(sys.argv[2]) - 1 if sys.argv[2:] else 1]
to = Transformer.from_crs(4326, cfg["circuit"]["crs"], always_xy=True).transform
feats = json.loads((common.REPO / "mvp/data/circuits" / cfg["circuit"]["id"] / "circuit.geojson").read_text())["features"]
C = next(np.array([to(*c[:2]) for c in f["geometry"]["coordinates"]]) for f in feats if f["properties"]["layer"] == "centreline")
L = LineString(C)
true = cfg["circuit"]["official_length_m"]


def corners(path):
    out = []
    for it in path["items"]:
        out += {"l": lambda: [it[1], it[2]], "re": lambda: [it[1].tl, it[1].tr, it[1].br, it[1].bl],
                "qu": lambda: [it[1].ul, it[1].ur, it[1].lr, it[1].ll], "c": lambda: list(it[1:5])}[it[0]]()
    return [(p.x, -p.y) for p in out]


filled = [(p["fill"], Polygon(c).convex_hull) for p in page.get_drawings() if p.get("fill") and len(c := corners(p)) > 2]


def shapes(rgb):
    """The drawing's shapes of one colour, joined; it draws everything as small triangles."""
    return unary_union([g.buffer(.02) for f, g in filled if g.geom_type == "Polygon" and np.allclose(f, rgb, atol=.02)])


# the track is the biggest joined shape in light grey
greys = {tuple(np.round(f, 2)) for f, _ in filled if max(f) - min(f) < .02 and .6 < f[0] < .97}
drawn = max((g for c in greys for g in shapely.get_parts(shapes(c))), key=lambda g: g.envelope.area)
edge = np.vstack([np.array(r.segmentize(1).coords) for r in [drawn.exterior, *drawn.interiors]])
mid, tree = (edge.max(0) + edge.min(0)) / 2, cKDTree(C)
centre = (C.max(0) + C.min(0)) / 2
size = np.hypot(*np.ptp(C, axis=0)) / np.hypot(*np.ptp(edge, axis=0))


lap_pts, edge_tree = C[::5], cKDTree(edge)


def place(q, p):
    """Drawing to ground: q is turn, stretch (log), shift east and north (100 m), half the drawn track width (10 m)."""
    z = size * np.exp(q[1] + 1j * q[0]) * ((p[:, 0] - mid[0]) + 1j * (p[:, 1] - mid[1]))
    return np.c_[z.real + centre[0] + 100 * q[2], z.imag + centre[1] + 100 * q[3]]


def back(q, p):
    z = ((p[:, 0] - centre[0] - 100 * q[2]) + 1j * (p[:, 1] - centre[1] - 100 * q[3])) / (size * np.exp(q[1] + 1j * q[0]))
    return np.c_[z.real + mid[0], z.imag + mid[1]]


# each drawn edge lies half a drawn width from the lap, and the lap lies half a width from a drawn edge: both ways, so it cannot shrink away
miss = lambda q: tree.query(place(q, edge))[0] - 10 * q[4]
both = lambda q: np.r_[miss(q), (edge_tree.query(back(q, lap_pts))[0] * size * np.exp(q[1]) - 10 * q[4]) * np.sqrt(len(edge) / len(lap_pts))]
fits = [least_squares(both, [a, 0, 0, 0, .8], loss="soft_l1", f_scale=3, bounds=([-9, -.5, -9, -9, .2], [9, .5, 9, 9, 3])) for a in np.radians(range(-180, 180, 30))]
q = min(fits, key=lambda r: r.cost).x
half, e = 10 * q[4], abs(miss(q))
print(f"fit: drawn edges are a middle {np.median(e):.1f} m from the measured lap, 75% within {np.percentile(e, 75):.1f} m; "
      f"turned {np.degrees(q[0]):.1f} degrees, {size * np.exp(q[1]):.2f} m a point, track drawn {2 * half:.0f} m wide")

for name, rgb in COLOURS.items():
    ink = shapely.transform(shapes(rgb), lambda p: place(q, p))
    sides = []
    for sg in (1, -1):              # a mark across the track shows just outside both drawn edges
        hits = []
        for m in np.arange(-100, L.length - 100, .5):
            p, a, b = (np.array(L.interpolate((m + d) % L.length).coords[0]) for d in (0, -2, 2))
            n = np.array([a[1] - b[1], b[0] - a[0]]) / np.hypot(*(b - a)) * sg
            if ink.intersects(LineString([p + n * (half + 1.8), p + n * (half + 3)])):
                hits.append(m * true / L.length)
        groups = np.split(np.array(hits), np.flatnonzero(np.diff(hits) > 2) + 1) if hits else []
        sides.append([g.mean() for g in groups if np.ptp(g) < 12])
    print(f"{name}: lap", ", ".join(f"{(a + b) / 2:.0f}" for a in sides[0] for b in sides[1] if abs(a - b) < 9) or "none", "m")
