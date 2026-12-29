"""The annotated map of one circuit: circuit.geojson, surroundings.geojson, sources.json, report.md.

    python circuit_geojson.py circuits/<circuit>.toml

Reads what the other scripts made (edges.npz, reference.npz), the hand trace (data/circuits/<circuit>/trace.json),
the placing of facts (notes/<circuit>.json) and the facts (plugins/circuits/data/<circuit>.json).
Everything is worked out in the circuit's metre grid; only the last step turns it into longitude and latitude.
"""
import csv, json, math, sys
import numpy as np, rasterio
from pyproj import Transformer
from scipy.ndimage import gaussian_filter1d, map_coordinates
from shapely import concave_hull, make_valid
from shapely.geometry import LineString, MultiPolygon, Point, Polygon, mapping
from shapely.geometry.polygon import orient
from shapely.ops import transform as ops_transform, unary_union
import common, edges, lap


cfg = common.load(sys.argv[1])
cid, C, D = cfg["circuit"]["id"], cfg["circuit"], cfg["dir"] / "derived"
folder = common.REPO / "mvp" / "data" / "circuits" / cid
trace = json.loads((folder / "trace.json").read_text())        # private: drawn over a licensed picture
notes = json.loads((common.HERE / "notes" / f"{cid}.json").read_text())
ref = json.loads((common.REPO / "plugins/circuits/data" / f"{cid.replace('_', '-')}.json").read_text())
facts = {f["id"]: f for f in ref["facts"]}
R = np.load(D / "reference.npz")
P, RIGHT = R["p"], R["right"]
N = len(P)
words = notes.get("text", {})                       # sentences that are true of this circuit only
used, report = set(), []

# ---- edges -------------------------------------------------------------------------------------

measured, move, E, BASE, PIC = edges.settled(cfg, trace)


def at(s, off):
    """Grid position of a point off metres right of the reference line at metre s (both may be arrays)."""
    s, off = np.asarray(s, float), np.asarray(off, float)
    i = np.floor(s).astype(int)
    f = (s - i)[..., None]
    p = P[i % N] * (1 - f) + P[(i + 1) % N] * f
    r = RIGHT[i % N] * (1 - f) + RIGHT[(i + 1) % N] * f
    return p + r * off[..., None]


def dense(pts, closed=False):
    pts = list(pts) + ([pts[0]] if closed else [])
    out = []
    for (s0, o0), (s1, o1) in zip(pts, pts[1:]):
        k = max(1, int(max(abs(s1 - s0), abs(o1 - o0)) / 2))
        out += [(s0 + (s1 - s0) * i / k, o0 + (o1 - o0) * i / k) for i in range(k)]
    return np.array(out + [pts[-1]], float)


def is_grid(pts):
    """Points given as metres on the circuit's grid, read off the best-placed picture seen from above."""
    return abs(pts[0][0]) > 4 * N


def rows_of(pts):
    """The least and greatest metre along the lap that a traced shape lies beside."""
    if is_grid(pts):
        s_ = [int(np.hypot(*(P - p).T).argmin()) for p in pts]
        return min(s_), max(s_)
    return min(p[0] for p in pts), max(p[0] for p in pts)


def seen(s0, s1):
    """Which picture a shape between two metres was read from: the older one where cloud hides the newer."""
    m = (s0 + s1) / 2
    return ([BASE], {"as_of": trace["position_date"]}) if any(a <= m <= b for a, b in trace.get("hidden", [])) else ([PIC], {})


def traced(pts, closed=False):
    if is_grid(pts):
        return np.array(list(pts) + ([pts[0]] if closed else []), float)
    d = dense(pts, closed)
    return at(d[:, 0], d[:, 1] + move[np.round(d[:, 0]).astype(int) % N])


def clean(g, least=4.0):
    g = make_valid(g)
    parts = [p for p in getattr(g, "geoms", [g]) if p.geom_type in ("Polygon", "MultiPolygon")]
    parts = [q for p in parts for q in getattr(p, "geoms", [p]) if q.area >= least]
    return None if not parts else parts[0] if len(parts) == 1 else MultiPolygon(parts)


rows = np.arange(N)
left, right = at(rows, measured["left"]), at(rows, measured["right"])
centre = (left + right) / 2
start = trace["finish_s"]
roll = lambda a: np.roll(a, -start, axis=0)
ring = np.vstack([roll(centre), roll(centre)[:1]])
true = common.true_length(cfg, LineString(ring))
step = np.hypot(*np.diff(ring, axis=0).T)
dist = np.concatenate([[0], np.cumsum(step)]) * true / step.sum()      # lap distance of row start+i


def lapm(s):
    """Lap distance, in metres from the finish line, of reference metre s."""
    return float(np.interp((s - start) % N, np.arange(N + 1), dist))


def rowof(d):
    return (start + float(np.interp(d % true, dist, np.arange(N + 1)))) % N


band = lambda s0, s1, a, b: Polygon(np.vstack([at(np.arange(s0, s1 + 1), a), at(np.arange(s0, s1 + 1), b)[::-1]]))
rng = lambda s0, s1: np.arange(s0, s1 + 1) % N

# ---- heights -----------------------------------------------------------------------------------

hsrc = next(s for s in cfg["source"] if s.get("heights"))
with rasterio.open(D / f"{hsrc['id']}.tif") as r:
    H, tf = r.read(1), r.transform


def height(xy):
    c, r = ~tf * (xy[:, 0], xy[:, 1])
    return map_coordinates(H, [r - .5, c - .5], order=1)


z = height(centre)
over = notes.get("crossover", {}).get("over")
under = notes.get("crossover", {}).get("under")
inferred, carried = np.zeros(N, bool), []
for span in [over, under] + notes.get("passes_under", []):       # the ground scan cannot tell bridge from road below: carry between the ends
    if span:
        a, b = span[0] - 8, span[1] + 8
        z[rng(a, b)] = np.interp(np.arange(a, b + 1), [a, b], [z[a % N], z[b % N]])
        inferred[rng(a, b)] = True
        carried.append((lapm(a), lapm(b)))
carried.sort()
z = gaussian_filter1d(z, 6, mode="wrap")
grad = (np.roll(z, -15) - np.roll(z, 15)) / 30 * 100

# ---- corners -----------------------------------------------------------------------------------

q = gaussian_filter1d(centre, 5, axis=0, mode="wrap")
d1, d2 = np.gradient(np.pad(q, ((5, 5), (0, 0)), "wrap"), axis=0)[5:-5], None
d2 = np.gradient(np.pad(d1, ((5, 5), (0, 0)), "wrap"), axis=0)[5:-5]
curv = (d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]) / np.hypot(*d1.T) ** 3      # positive turns left
order, els = lap.chain(cfg)
s, where = 0.0, {}
tot = sum(lap.line(cfg, [i], els).length for i in order)
for i in order:
    n = lap.line(cfg, [i], els).length * N / tot
    c = els[i]["tags"].get("raceway:corner_number")
    if c:
        a, b = where.get(c, (s, s + n))
        where[c] = (min(a, s), max(b, s + n))
    s += n
from scipy.ndimage import uniform_filter1d
bend = uniform_filter1d(curv, 20, mode="wrap")       # the average over 20 m, so one kink does not set a radius
apex, tight = {}, {}
for c, w in notes["corners"].items():              # where the map does not number the corners, the notes say between which metres
    if "span" in w:
        where[c] = tuple(w["span"])
for c, (a, b) in where.items():
    want = -1 if notes["corners"][c]["direction"] == "right" else 1
    r_ = np.arange(int(a), int(b) + 1)
    apex[int(c)] = int(r_[(curv[r_ % N] * want).argmax()])
    tight[int(c)] = float((bend[r_ % N] * want).max())
for c, (s_, why) in notes.get("apex", {}).items():
    apex[int(c)] = s_
ordered = sorted(apex, key=lambda c: lapm(apex[c]))


def near(s0, s1=None):
    """The corner a stretch belongs to: the nearest apex by lap distance."""
    m = lapm(s0 if s1 is None else (s0 + s1) / 2)
    gap = lambda c: min(abs(lapm(apex[c]) - m), true - abs(lapm(apex[c]) - m))
    c = min(apex, key=gap)
    return f"T{c}" if gap(c) < 200 else None


# ---- features ----------------------------------------------------------------------------------

out, around = [], []
back = Transformer.from_crs(C["crs"], 4326, always_xy=True)


def add(layer, geom, name, note="", sources=(), evidence="", accuracy=None, fact=(), to=out, **more):
    if geom is None or geom.is_empty:
        return
    for f in fact:
        used.add(f)
    fact = [f for f in fact]
    said = " ".join(facts[f]["fact"] + (" (Sources disagree.)" if facts[f]["sure"] == "disputed" else "") for f in fact
                    if not (layer == "corner" and f in notes.get("cite_only", [])))
    g = ops_transform(back.transform, geom)
    if g.geom_type == "Polygon":
        g = orient(g)
    elif g.geom_type == "MultiPolygon":
        g = MultiPolygon([orient(p) for p in g.geoms])
    rounded = json.loads(json.dumps(mapping(g)), parse_float=lambda v: round(float(v), 7))
    n = sum(1 for f in to if f["properties"]["layer"] == layer) + 1
    more = {k: (round(v, 1) if isinstance(v, float) else v) for k, v in more.items() if v not in (None, "")}
    dated = next((notes.get("source_dates", {})[x] for x in sources if x in notes.get("source_dates", {})), None)
    cv = notes.get("caveat")
    if cv and layer in ("kerb", "track_surface", "track_edge", "centreline"):
        a_, b_ = more.get("lap_from_m"), more.get("lap_to_m")
        if a_ is None or (a_ < cv["to"] and b_ > cv["from"]):
            more["caveat"] = cv["text"]
    note = " ".join(x for x in (note, notes.get("say", {}).get(more.get("osm"), "")) if x)
    p = {"id": f"{layer}-{n}", "layer": layer, "name": name, "note": " ".join(x for x in (note, said) if x), **more,
         "sources": ", ".join(sources), "facts": ", ".join(fact), "evidence": evidence, "accuracy_m": accuracy,
         "as_of": more.pop("as_of", None) or dated or trace["picture_date"], "status": more.get("status", "permanent")}       # permanent, race weekend or year-specific; the last two carry a season
    if not p["facts"]:
        p.pop("facts")
    to.append({"type": "Feature", "id": p["id"], "properties": p, "geometry": rounded})


pl = lambda k: notes["place"].get(k, [])
pics = [BASE, PIC]
measured_on = {"as_of": trace["position_date"]} if "position_date" in trace else {}      # the edges are measured in the best-placed picture
wide = measured["right"] - measured["left"]
other = E[f"{PIC}_right"] - E[f"{PIC}_left"]
fixed = np.zeros(N, bool)
for fixes in trace.get("edge_fixes", {}).values():
    for pts in fixes:
        fixed[rng(pts[0][0], pts[-1][0])] = True
agree = np.abs(wide - other)[~fixed]
edge_acc = round(float(np.percentile(agree, 90)), 1)

if over:
    parts = [("over the crossover", over[0], over[1], 1), ("from the crossover bridge round to the underpass", over[1], under[1] + N, 0),
             ("from the underpass round to the crossover bridge", under[1], over[0], 0)]
else:
    parts = [("first half", 0, N // 2, 0), ("second half", N // 2, N, 0)]
surface = {}
for name, a, b, level in parts:
    surface[name] = clean(band(a, b, measured["left"][rng(a, b)], measured["right"][rng(a, b)]))
track = unary_union(list(surface.values()))
site = concave_hull(unary_union([track.buffer(60)]), 0.4)
add("circuit", site, ref["name"], ref["summary"], ["facts"], "inferred", None, pl("circuit"), place=ref["place"],
    official_length_m=C["official_length_m"], measured_length_m=float(true), corners=C["official_corners"], layout_year=C["layout_year"],
    outline_use="Shows where the circuit is, nothing more: a loose outline about 60 m round the track. Not a construction reservation.",
    vertical_datum=C.get("vertical_datum"), height_accuracy=C.get("height_accuracy"),
    height_inferred_lap_m="; ".join(f"{a:.0f} to {b:.0f}" for a, b in carried))
add("centreline", LineString(ring), "Centre line", "Midway between the white lines, starting at the finish line, in race direction.", pics,
    "traced from a photograph", edge_acc, pl("centreline"), **measured_on, measured_length_m=float(true), official_length_m=C["official_length_m"])
for name, a, b, level in parts:
    add("track_surface", surface[name], f"Track, {name}", "Asphalt between the white lines.", pics, "traced from a photograph", edge_acc,
        pl("crossover") if level else (), **measured_on, level=level, surface="asphalt", area_m2=float(surface[name].area))
for side in ("left", "right"):
    l = roll({"left": left, "right": right}[side])
    add("track_edge", LineString(np.vstack([l, l[:1]])), f"{side.title()} edge",
        words.get(f"{side}_edge", "The white line."),
        pics, "traced from a photograph", edge_acc, **measured_on, side=side)
event = {"status": "race weekend", "season": notes["event_season"]}
for i, (a, b) in enumerate(zip(np.cumsum([0] + C["sector_lengths_m"][:-1]), np.cumsum(C["sector_lengths_m"]))):
    k0, k1 = rowof(float(a)), rowof(float(b)) if i < 2 else start
    k0, k1 = int(round(k0)), int(round(k1))
    k1 += N if k1 <= k0 else 0
    add("sector", LineString(centre[rng(k0, k1)]), f"Sector {i + 1}", "Between the FIA's timing lines, by their stated lengths.", notes["sector_source"],
        "taken from a drawing", None, length_m=C["sector_lengths_m"][i], **event)
within = lambda k, span: bool(span) and span[0] <= k <= span[1]
for d in range(0, int(true), 10):
    k = int(round(rowof(float(d)))) % N
    add("station", Point(centre[k]), f"{d} m", "", pics + [hsrc["id"]], "traced from a photograph", None,
        level=1 if within(k, over) else 0, crossover="upper road, on the bridge" if within(k, over) else "lower road, under the bridge" if within(k, under) else None,
        height_evidence="inferred: carried across from the ground either side" if inferred[k] else "measured", lap_m=d, height_m=float(z[k]), gradient_pct=float(grad[k]), width_m=float(wide[k]))
for c in ordered:
    k, w = apex[c] % N, notes["corners"][str(c)]
    add("corner", Point(centre[k]), f"T{c} {w['name']}", f"A {w['direction']}-hander{', printed radius ' + w['radius'] if w.get('radius') else ''}. {notes.get('apex', {}).get(str(c), ['', ''])[1]}".strip(), pics + ["facts"],
        "traced from a photograph", 10, w["facts"], number=c, also_called=w.get("names"), direction=w["direction"], printed_radius=w.get("radius"),
        tightest_20m_radius_m=1 / tight[c], lap_m=float(lapm(k)), height_m=float(z[k]))

carved = track
kerb_shapes = []
for side, a, b, w, *colour in trace.get("kerbs", []):
    pic_, more_ = seen(a, b)
    e, sg = measured[side][rng(a, b)], -1 if side == "left" else 1
    g = clean(band(a, b, e, e + sg * w).difference(track), 1)
    kerb_shapes.append(g)
    add("kerb", g, f"Kerb, {side}, {near(a, b) or 'straight'}", "Width is approximate: the picture shows it as a few pixels.", pic_, "traced from a photograph", 1.0, **more_,
        corner=near(a, b), side=side, width_m=w, length_m=float(lapm(b) - lapm(a)) % true, colour=colour[0] if colour else "red and white" if w < 1.5 else "alternating blocks; colours not clear in the picture",
        lap_from_m=lapm(a), lap_to_m=lapm(b))
taken = unary_union([track] + [k for k in kerb_shapes if k])
for kind, colour, side, a, b, w in trace.get("beside", []):
    pic_, more_ = seen(a, b)
    e, sg = measured[side][rng(a, b)], -1 if side == "left" else 1
    g = clean(band(a, b, e, e + sg * w).difference(taken))
    taken = taken.union(g)
    add("runoff", g, f"{colour.capitalize()} strip, {side}, {near(a, b)}", "Painted or green-coated strip against the white line.", pic_, "traced from a photograph", 1.0, **more_,
        surface=kind, colour=colour, corner=near(a, b), side=side, area_m2=float(g.area))
pit = clean(Polygon(traced(trace["pit_lane_area"], True)).buffer(0).difference(track))
taken = taken.union(pit)
beds = [(k, n, clean(Polygon(traced(p, not rest)).buffer(0))) for k, n, p, *rest in trace["runoff"]]
for kind, name, g in sorted(beds, key=lambda b: b[0] == "gravel"):        # hard surfaces first, gravel fills what is left
    g = clean(g.difference(taken), 8)
    taken = taken.union(g)
    ends = [rows_of(p_) for k, n, p_, *_ in trace["runoff"] if n == name]
    ends = min(a for a, _ in ends), max(b for _, b in ends)
    pic_, more_ = seen(*ends)
    add("runoff", g, f"{kind.capitalize()} {name}", "", pic_, "traced from a photograph", 1.5, pl(f"runoff:{name}"), **more_, surface=kind,
        corner=near(*ends), area_m2=float(g.area))
def pieces(pts):
    """A barrier cut where it runs over the crossover, so that its bridge part can carry its level."""
    if not over or is_grid(pts) or not (pts[0][0] < over[0] and pts[-1][0] > over[1]):
        return [(pts, 0)]
    at_ = lambda s_: [s_, float(np.interp(s_, [p[0] for p in pts], [p[1] for p in pts]))]
    a, b = at_(over[0]), at_(over[1])
    return [([p for p in pts if p[0] < a[0]] + [a], 0), ([a] + [p for p in pts if a[0] < p[0] < b[0]] + [b], 1), ([b] + [p for p in pts if p[0] > b[0]], 0)]


for name, pts, *colour in trace.get("kerb_lines", []):
    add("kerb", LineString(traced(pts)).buffer(0.6, cap_style="flat"), name, words.get("kerb_lines", "Width is approximate."), [PIC], "traced from a photograph", 1.5,
        width_m=1.2, colour=colour[0] if colour else "red and white", lap_from_m=lapm(rows_of(pts)[0]), lap_to_m=lapm(rows_of(pts)[1]))
for name, pts, note, *more_ in trace.get("stands", []):         # stands the map does not have; the last entry can say that they are for one race
    add("stand", Polygon(traced(pts, True)), name, note, [PIC], "traced from a photograph", 2.0, **(more_[0] if more_ else {}))
for name, pts, note in trace.get("markings", []):
    d_ = dense(pts)
    add("marking", LineString(at(d_[:, 0], d_[:, 1])), name, note, pics, "traced from a photograph" if "Probably" not in note else "inferred", 1.0, lap_from_m=lapm(pts[0][0]))
for kind, side, pts, level, placed in [(k, s_, q_, l_, pic) for k, s_, p_, *pic in trace.get("barriers", []) for q_, l_ in pieces(p_)]:
    ends = rows_of(pts) if is_grid(pts) else (pts[0][0], pts[-1][0])
    pic_, more_ = seen(*ends)
    if placed and placed != [PIC]:                   # read in the best-placed picture, so it is as old as that
        pic_, more_ = [BASE, PIC], more_ or measured_on
    elif placed:                                     # said to be from the newer picture, seen through haze
        pic_, more_ = [PIC], {}
    placed = [] if is_grid(pts) else placed
    d_ = None if is_grid(pts) else dense(pts)        # a fourth entry names the well-placed picture: read there, so not moved
    l = LineString(at(d_[:, 0], d_[:, 1]) if placed and not is_grid(pts) else traced(pts)).simplify(0.1)
    add("barrier", l, f"{kind.capitalize()}, {side}", "The kind is judged from its width in the picture; the maker and rows are not known." if kind != "pit wall" else "",
        pic_ if more_ or is_grid(pts) else [*placed, PIC], "traced from a photograph", 1.5, **more_, kind=kind, side=side, corner=near(*ends), length_m=float(l.length), level=level)

mapped_on = next(r["data_date"] for r in csv.DictReader((cfg["dir"] / "sources.csv").open()) if r["source"] == "osm")[:7]      # year and month
osm_el = {f"{e['type']}/{e['id']}": e for e in common.osm(cfg)}
proj = common.to_crs(cfg)
way = lambda e: [(p["lon"], p["lat"]) for p in e["geometry"] if p]
pits = C["pit_lane_ways"]
for i in pits:
    l = proj(LineString(way(osm_el[f"way/{i}"])))
    add("pit_lane", l, "Pit lane", "", ["osm"], "mapped", None, pl("pit_lane"), osm=f"way/{i}", length_m=float(common.true_length(cfg, l)), as_of=mapped_on)
add("pit_lane_area", pit, "Pit lane and working area", words.get("pit_lane_area", ""), [BASE] if is_grid(trace["pit_lane_area"]) else [PIC], "traced from a photograph", 1.5,
    pl("pit_lane_area"), **(measured_on if is_grid(trace["pit_lane_area"]) else {}), area_m2=float(pit.area))
for kind, name, w, note, ev, src in notes["lines"]:
    s_ = start + N * 0 if w.get("at") == 0 else rowof(float(w["at"])) if "at" in w else apex[w["corner"]] + w["by"]
    if kind == "start":
        s_ = trace["start_s"]
    s_ = int(round(s_)) % N
    add("timing_line", LineString([left[s_], right[s_]]), name, note + ".", src, ev, 1.0 if "photograph" in ev else w.get("within") or 30, pl(kind), kind=kind, lap_m=lapm(s_),
        **({} if kind in ("finish", "start") else event))
for kind, name, pts, note in trace.get("features", []):
    add("structure", LineString(at([p[0] for p in pts], [p[1] for p in pts])), name, note.capitalize() + ".", pics, "traced from a photograph", 2.0, kind=kind, lap_m=lapm(pts[0][0]), level=1)
for name, s_, o_, note in trace.get("landmarks", []):
    add("landmark", Point(at(s_, o_)), name, note, pics, "traced from a photograph", 3.0, pl(name), lap_m=lapm(s_))
if over:
    a, b = over
    add("structure", clean(band(a, b, measured["left"][rng(a, b)] - 2, measured["right"][rng(a, b)] + 2)), "Crossover bridge",
        words.get("crossover", "One part of the lap passes over another."), pics + ["osm"], "traced from a photograph", 2.0, pl("crossover"), kind="bridge", level=1)
fr = json.loads((common.REPO / "app/generators/circuits" / cid / "frame.json").read_text()) if (cfg["dir"] / "raw/multiviewer").exists() else None
if fr:       # the older pack gives positions in its own square grid of metres; its frame file says where that sits
    lights = next(s["data_date"] for s in cfg["source"] if s["id"] == "multiviewer")
    mv = json.loads(next((cfg["dir"] / "raw/multiviewer").glob("*.json")).read_text())
    k = math.cos(math.radians(fr["lat0"])) * 111320 * fr["scale"]
    for m in mv["marshal_lights"]:
        x, y = m["xz"]
        p = proj(Point(fr["lon0"] + (x - fr["x0"]) / k, fr["lat0"] - (y - fr["z0"]) / (110940 * fr["scale"])))
        add("marshal_light", p, f"Light panel {m['number']}", ("Given as a point on the track, not where the panel stands. " + words.get("marshal_light", "")).strip(),
            ["multiviewer"], "taken from timing data", None, number=m["number"], as_of=lights, status="year-specific", season=int(lights[:4]))

# ---- the map's own objects: stands and landmarks here, the rest in surroundings ------------------

keep = track.buffer(600)
kinds = (("building", "building"), ("water", "natural=water"), ("wood", "landuse=forest"), ("wood", "natural=wood"), ("scrub", "natural=scrub"), ("grass", "landuse=grass"),
         ("parking", "amenity=parking"), ("field", "landuse=farmland"), ("road", "highway"), ("rail", "railway"), ("wall", "barrier=wall"), ("fence", "barrier=fence"))


def shape_of(e, area):
    if e["type"] == "way":
        pts = way(e)
        return Polygon(pts) if area and len(pts) > 3 and pts[0] == pts[-1] else LineString(pts) if len(pts) > 1 else None
    if e["type"] == "relation" and area:
        from shapely.ops import polygonize
        rings = lambda role: unary_union(list(polygonize([LineString(way(m)) for m in e["members"] if m["type"] == "way" and m["role"] == role and len(way(m)) > 1])))
        o = rings("outer")
        return None if o.is_empty else o.difference(rings("inner"))


def label(t):
    return t.get("name:en") or t.get("name") or t.get("ref") or ""


lapset = set(order) | set(pits)
for key, e in osm_el.items():
    t = e.get("tags") or {}
    if not t or e["type"] == "node" or e["id"] in lapset:
        continue
    stand = t.get("grandstand") == "yes" or t.get("leisure") == "bleachers" or t.get("building") == "grandstand" or key in notes.get("stands", [])
    mark = key in notes.get("landmarks", [])
    raceway = t.get("highway") == "raceway" and t.get("sport") == "motor"
    layer = "stand" if stand else "landmark" if mark else "other_track" if raceway else next(
        (l for l, k in kinds if (t.get(k.split("=")[0]) == k.split("=")[1] if "=" in k else k in t)), None)
    if not layer:
        continue
    if t.get("tunnel") == "yes" and "highway" in t and e["type"] == "way":
        l_ = proj(shape_of(e, t.get("area") == "yes"))
        if l_.intersects(track):
            x_ = l_.intersection(track.buffer(25 if l_.geom_type == "LineString" else 6))
            add("structure", clean(x_, 1) if l_.geom_type == "Polygon" else x_, "Way under the track: " + (label(t) or t["highway"]), "The part of it at the track: it passes below in a tunnel.", ["osm"], "mapped", None,
                pl(key), kind="tunnel", level=-1, osm=key, as_of=mapped_on)
    line = layer in ("road", "rail", "wall", "fence", "other_track")
    g = shape_of(e, not line)
    if g is None or g.is_empty:
        continue
    g = proj(g)
    if g.geom_type != "LineString":
        g = clean(g, 1)
    elif not line:
        continue
    if g is None or not g.intersects(keep):
        continue
    main = stand or mark or raceway or key in notes["place"]
    if layer in ("wood", "field", "road", "rail", "scrub", "grass", "parking"):
        g = g.intersection(keep)
        if g.geom_type not in ("Polygon", "MultiPolygon", "LineString", "MultiLineString") or g.is_empty:
            continue
    name = notes["names"].get(key) or (f"Stand {t['name']}" if stand and t.get("name") else label(t)) or layer.replace("_", " ").capitalize()
    extra = {"osm": key, "as_of": mapped_on, "tags": ", ".join(f"{k}={v}" for k, v in t.items() if k in (
        "building", "highway", "surface", "levels", "building:levels", "height", "layer", "tunnel", "bridge", "width", "water", "railway"))}
    if g.geom_type.endswith("Polygon"):
        extra["area_m2"] = float(g.area)
    if key in notes.get("temporary", []):
        extra["status"] = "race weekend"
    temp = "Temporary: put up for the Grand Prix. " if key in notes.get("temporary", []) else ""
    f = pl(key) or (pl(f"stand:{t.get('name')}") if stand else [])
    note = "Name on the map: " + t["name"] + "." if t.get("name") and t["name"] not in name and not stand else ""
    if stand and "name" in t and key not in ():
        note = ""
    add(layer, g, name, (temp + note).strip(), ["osm"], "mapped", None, f, to=out if main else around, **extra)

# ---- write and check ---------------------------------------------------------------------------

srcs = {}
for r in csv.DictReader((cfg["dir"] / "sources.csv").open()):
    srcs[r["source"]] = {k: r[k] for k in ("url", "fetched_utc", "data_date", "licence", "credit", "terms", "note")}
srcs["facts"] = {"url": f"plugins/circuits/data/{cid.replace('_', '-')}.json", "licence": "as each source under fact_sources",
                 "credit": "this project's collected facts", "note": "Not a source of its own: each feature's fact ids lead to `facts` here, and from there to `fact_sources`."}
unknown = {(f["id"], x) for f in out + around for x in f["properties"]["sources"].split(", ") if x not in srcs}
unknown |= {(f["id"], x) for f in out + around for x in f["properties"].get("facts", "").split(", ") if x and x not in facts}
unknown |= {(f, x) for f in used for x in facts[f]["sources"] if x not in ref["sources"]}
if unknown:
    sys.exit(f"nothing written: source ids with no entry in the catalogue: {sorted(unknown)[:10]}")
for name, feats in (("circuit", out), ("surroundings", around)):
    (folder / f"{name}.geojson").write_text(json.dumps({"type": "FeatureCollection", "name": f"{cid}_{name}", "features": feats}, ensure_ascii=False, separators=(",", ":")))
cited = {s for f in used for s in facts[f]["sources"]}
(folder / "sources.json").write_text(json.dumps({
    "use": "Proof of concept, not for distribution. Each licence below must be met or cleared before any release.",
    "map_and_picture_sources": srcs, "fact_sources": {k: v for k, v in ref["sources"].items() if k in cited},
    "facts": {f: {"fact": facts[f]["fact"], "sure": facts[f]["sure"], "sources": facts[f]["sources"]} for f in sorted(used)}}, ensure_ascii=False, indent=1))

lane = unary_union([proj(LineString(way(osm_el[f"way/{i}"]))) for i in pits]) if pits else LineString()
bare = lane.difference(unary_union([track, pit]).buffer(0.05)).length
runs = []                                            # stretches under 10 m, in lap order, joined across gaps under 15 m
for k in ((start + i) % N for i in range(N)):
    if wide[k] < 10:
        if runs and lapm(k) - lapm(runs[-1][-1]) < 15:
            runs[-1].append(k)
        else:
            runs.append([k])
count = {}
for f in out + around:
    count[f["properties"]["layer"]] = count.get(f["properties"]["layer"], 0) + 1
jump = np.abs(np.diff(np.r_[wide, wide[:1]]))
ref_off = np.abs((measured["left"] + measured["right"]) / 2)
bad = [f["id"] for f in out + around if not f["properties"]["sources"] or not f["properties"]["evidence"]]
from shapely.geometry import shape
invalid = [f["id"] for f in out + around if not shape(f["geometry"]).is_valid]
rep = [f"# {ref['name']}: what was made and how good it is", "", "Working report. Proof of concept, not for distribution; licences are in `sources.json`.", "",
       "## Checks", "",
       f"- Lap length: {true:.1f} m measured, {C['official_length_m']} m official ({(true / C['official_length_m'] - 1) * 100:+.2f}%).",
       f"- Corners: {len(apex)} of {C['official_corners']}, in running order: {ordered == sorted(ordered)}.",
       f"- Sector lengths add up to {sum(C['sector_lengths_m'])} m.",
       f"- Track width: 5% {np.percentile(wide, 5):.1f}, middle {np.median(wide):.1f}, 95% {np.percentile(wide, 95):.1f}, least {wide.min():.1f}, most {wide.max():.1f} m. Largest change in one metre {jump.max():.2f} m.",
       f"- Width in the two pictures, each measured separately, away from hand-fixed stretches: middle {np.median(agree):.2f} m apart, 90% within {np.percentile(agree, 90):.2f}, 95% within {np.percentile(agree, 95):.2f} m.",
       f"- Edges fixed by hand on {fixed.sum()} of {N} m.",
       f"- The map's lap line lies a middle {np.median(ref_off):.2f} m from the measured centre line, 95% within {np.percentile(ref_off, 95):.2f} m.",
       f"- Features without a source or evidence: {len(bad)}. Shapes that are not valid: {len(invalid)} {invalid[:5]}.",
       f"- Height: {z.min():.1f} to {z.max():.1f} m, range {np.ptp(z):.1f} m; steepest climb {grad.max():.1f}%, steepest fall {grad.min():.1f}%.",
       f"- Mapped pit lane with no surface under it: {bare:.1f} m.",
       f"- Source ids: every id on all {len(out + around)} features is in `sources.json`, and every fact leads to a listed source.",
       *[f"- Stations by road level: {sum(f['properties'].get('level') == 1 for f in out if f['properties']['layer'] == 'station')} on the crossover bridge (level 1), the rest at level 0."][:1 if over else 0],
       "", "## Corners", "", "| Corner | Lap distance (m) | Printed radius | Radius of the tightest 20 m (m) | Height (m) |", "|---|---:|---|---:|---:|"]
for c in ordered:
    k = apex[c] % N
    rep.append(f"| T{c} {notes['corners'][str(c)]['name']} | {lapm(k):.0f} | {notes['corners'][str(c)].get('radius', 'none')} | {1 / tight[c]:.0f} | {z[k]:.1f} |")
rep += ["", "## Where the track measures under 10 m", "", "Looked at by eye in both photographs. No width was changed.", "",
        "| Lap (m) | Least (m) | Middle (m) | Middle in the newer photograph alone (m) | Finding |", "|---|---:|---:|---:|---|"]
for r in runs:
    a, b = lapm(r[0]), lapm(r[-1])
    say = next((t for x, y, t in notes.get("width_review", []) if x <= a and b <= y), "NOT REVIEWED")
    rep.append(f"| {a:.0f} to {b:.0f} | {wide[r].min():.1f} | {np.median(wide[r]):.1f} | {np.median(other[r]):.1f} | {say} |")
rep += ["", "## Heights", "", f"- Zero: {C.get('vertical_datum', 'not recorded')}", f"- Accuracy: {C.get('height_accuracy', 'not recorded')}",
        *["- Inferred, not measured (the scan sees the road below or the bridge above, so the height is carried straight across): lap " + "; ".join(f"{a:.0f} to {b:.0f} m" for a, b in carried) + ". Stations there say so in `height_evidence`."][:1 if carried else 0],
        "", "## Permanent, race weekend, one season", "", "`status` keeps these apart; the last two carry `season`.", "", "| Status | Layer | Season | Count |", "|---|---|---|---:|"]
tally = {}
for f in out + around:
    p = f["properties"]
    if p["status"] != "permanent":
        tally[(p["status"], p["layer"], p.get("season", ""))] = tally.get((p["status"], p["layer"], p.get("season", "")), 0) + 1
rep += [f"| {a} | {b} | {c or 'not stated'} | {v} |" for (a, b, c), v in sorted(tally.items(), key=str)]
rep += ["", "## Not a construction reservation", "", "The `circuit` polygon is a loose outline for finding the place. Reserved land for a build is a separate piece of work and must be drawn on its own."]
rep += ["", "## Not established", ""] + [f"- {x}" for x in notes.get("not_established", [])]
rep += ["", "## Features", "", "| Layer | Count |", "|---|---:|"] + [f"| {k} | {v} |" for k, v in sorted(count.items())]
rep += ["", f"## Facts not placed on the map ({len(facts) - len(used)} of {len(facts)})", ""] + [f"- `{f}` {facts[f]['fact']}" for f in facts if f not in used]
(folder / "report.md").write_text("\n".join(rep) + "\n")
print("\n".join(rep[6:19]))
print({k: v for k, v in sorted(count.items())}, "\nfacts placed", len(used), "of", len(facts))
