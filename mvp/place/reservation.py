"""The circuit reservation: every area where a car may drive or stand, as smooth filled polygons.

    python reservation.py <circuit>          (a Python with shapely and geopandas: mvp/geopackage/.venv)

Platform-independent. Reads the built place (data/place/<circuit>/: route.csv with its left and right
boundary every metre, pit_route.csv with the pit lane's centre line and width, features.json) and the
circuit's own file (circuits/<circuit>.json, "reservation"): garages and other vehicle areas, each a
band beside a route (from/to metres along it, from/to metres sideways, left +) or a layer of areas in
a GeoPackage. Nothing here knows a platform or a scale.

The circuit is reserved to the full width of the road it runs on: each boundary of the measured corridor
moves out by its clear distance to the edge of the road it stands on ("roads" in the circuit's file), and
that extra is smoothed along the lap exactly as the corridor's own widths were (mvp/geopackage/corridor.py:
a 21 m median, then a 5 m Gaussian, round the loop). It is never narrower than the measured corridor.
Ground the reservation encloses (between the pit lane and the circuit: garages, apron, pit wall) is part of it.

Classes, in order of who keeps ground two of them share: circuit, pit_lane, garages, other (run-off and
escape roads), infrastructure (race-weekend ground that is neither racing surface nor run-off).

Writes, beside the place files:
  reservation.geojson         the classes and the outline of the whole, WGS84: the source of truth
  reservation_conflicts.csv   mapped building footprints that reach into the reservation
  reservation.json            areas, continuity checks and the conflict totals, for the report
Nothing is moved, cut or removed to make things fit: what meets the reservation is listed.
"""
import csv, json, math, sys
from pathlib import Path
from shapely.geometry import LineString, Point, Polygon, mapping, shape
from shapely.ops import unary_union
from shapely.strtree import STRtree

MVP = Path(__file__).resolve().parents[1]
M = 111_320.0
CLASSES = ["circuit", "pit_lane", "garages", "other", "infrastructure"]      # earlier keeps shared ground


def frame(place):
    o = json.loads((place / "origin.json").read_text())
    k = math.cos(math.radians(o["lat"]))
    en = lambda lon, lat: ((lon - o["lon"]) * M * k, (lat - o["lat"]) * M)
    ll = lambda e, n: (round(o["lon"] + e / (M * k), 8), round(o["lat"] + n / M, 8))
    return en, ll


def normals(P, closed):
    n = len(P)
    out = []
    for i in range(n):
        a, b = (P[i - 2], P[(i + 2) % n]) if closed else (P[max(i - 2, 0)], P[min(i + 2, n - 1)])
        d = math.hypot(b[0] - a[0], b[1] - a[1])
        out.append((-(b[1] - a[1]) / d, (b[0] - a[0]) / d))          # to the left of travel
    return out


def metre_points(pts):
    """A route's points one metre apart along it."""
    line = LineString(pts)
    return [line.interpolate(d).coords[0] for d in range(int(line.length) + 1)]


def band(P, N, a, b, off_a, off_b, ease=False):
    """The ground between two sideways offsets (left +) of a route, from a to b metres along it. With `ease`
    its far edge runs in and out over the ends with the corridor's 5 m Gaussian, not a square step."""
    lo, hi = (max(a - 20, 0), min(b + 20, len(P) - 1)) if ease else (max(a, 0), min(b, len(P) - 1))
    idx = range(lo, hi + 1)
    far = [off_b] * len(idx)
    if ease:
        from scipy import ndimage as ndi
        far = (off_a + (off_b - off_a) * ndi.gaussian_filter1d([1.0 if a <= i <= b else 0.0 for i in idx], 5, mode="constant")).tolist()
    one = [(P[i][0] + N[i][0] * off_a, P[i][1] + N[i][1] * off_a) for i in idx]
    two = [(P[i][0] + N[i][0] * f, P[i][1] + N[i][1] * f) for i, f in zip(idx, far)]
    return Polygon(one + two[::-1]).buffer(0)


def gpkg_areas(path, layer, en, where=None):
    import geopandas as gpd
    d = gpd.read_file(MVP / path, layer=layer).to_crs(4326)
    for col, start in (where or {}).items():
        d = d[d[col].astype(str).str.startswith(start)]
    out = []
    for n, (_, row) in enumerate(d.iterrows()):
        g = row.geometry
        if g is None or g.is_empty:
            continue
        name = next((str(row[c]) for c in ("name", "nom", "NOM") if c in d.columns and isinstance(row[c], str)), "")
        ident = next((str(row[c]) for c in ("source_id", "id", "fid") if c in d.columns and row[c] is not None), str(n))
        for part in getattr(g, "geoms", [g]):
            if part.geom_type == "Polygon":
                out.append((ident, name, Polygon([en(*c[:2]) for c in part.exterior.coords],
                                                 [[en(*c[:2]) for c in r.coords] for r in part.interiors]).buffer(0)))
    return out


def layers_union(specs, en):
    """The ground of some GeoPackage layers as one shape, or None when none is here."""
    got = [g for sp in specs if (MVP / sp["gpkg"]).exists() for _, _, g in gpkg_areas(sp["gpkg"], sp["layer"], en, sp.get("where"))]
    return unary_union(got).buffer(0) if got else None


def lap_smooth(v):
    """The corridor's own smoothing (mvp/geopackage/corridor.py): a 21 m median, then a 5 m Gaussian, round the loop."""
    import numpy as np
    from scipy import ndimage as ndi
    v = np.asarray(v, float)
    return ndi.gaussian_filter1d(ndi.median_filter(np.concatenate([v[-60:], v, v[:60]]), 21), 5)[60:-60]


def land_in(place, box, sea_m=0.3):
    """The land (ground above the sea) inside a box of the place's frame, from its ground heights, as one shape."""
    import numpy as np
    from rasterio.features import shapes
    from rasterio.transform import Affine
    from shapely.geometry import shape
    g = json.loads((place / "grid.json").read_text())
    G = np.fromfile(place / "ground.f32", "<f4").reshape(g["rows"], g["cols"])
    c0, c1 = max(int((box[0] - g["west"]) / g["cell_m"]), 0), min(int((box[2] - g["west"]) / g["cell_m"]) + 1, g["cols"])
    r0, r1 = max(int((g["north"] - box[3]) / g["cell_m"]), 0), min(int((g["north"] - box[1]) / g["cell_m"]) + 1, g["rows"])
    land = (G[r0:r1, c0:c1] > sea_m).astype("uint8")
    tr = Affine(g["cell_m"], 0, g["west"] + c0 * g["cell_m"], 0, -g["cell_m"], g["north"] - r0 * g["cell_m"])
    return unary_union([shape(geom) for geom, v in shapes(land, mask=land == 1, transform=tr)]).buffer(0)


def osm_buildings(path, en):
    out = []
    for f in json.loads(path.read_text())["features"]:
        t = f.get("tags", {})
        if "building" not in t and "building:part" not in t:
            continue
        if f["kind"] == "way":
            rings, roles = [f["points"]], ["outer"]
        elif f["kind"] == "relation" and f.get("rings"):
            rings, roles = f["rings"], f.get("roles") or ["outer"] * len(f["rings"])
        else:
            continue
        polys = [Polygon([en(lon, lat) for lat, lon in r]).buffer(0) for r in rings if len(r) >= 4]
        outer = unary_union([p for p, role in zip(polys, roles) if role != "inner"])
        inner = unary_union([p for p, role in zip(polys, roles) if role == "inner"])
        g = outer.difference(inner) if not inner.is_empty else outer
        if not g.is_empty:
            tags = {x: t[x] for x in ("building", "building:part", "layer", "location", "min_height", "building:min_level", "tunnel", "covered") if x in t}
            out.append((f"{f['kind']}/{f['id']}", t.get("name", ""), g, tags))
    return out


def main():
    name = sys.argv[1]
    cfg = json.loads((MVP / "circuits" / f"{name}.json").read_text())
    R = cfg.get("reservation", {})
    place = MVP / "data" / "place" / name
    en, ll = frame(place)
    srcs = json.loads((place / "sources.json").read_text()).get("sources", {})
    feats = json.loads((place / "features.json").read_text())

    # ---- where the recorded cars were (measured positions of every event at this place): evidence only ----
    import glob
    seen = []                                                # (route, east, north, metres along, metres sideways left +)
    for f in glob.glob(str(MVP / "data" / "event" / "*" / "event.json")):
        if json.loads(Path(f).read_text()).get("place") == name:
            for t in glob.glob(str(Path(f).parent / "tracks" / "*.csv")):
                seen += [(r["route"], float(r["east"]), float(r["north"]), float(r["along"] or 0), float(r["offset"] or 0))
                         for r in csv.DictReader(open(t)) if r["quality"] == "measured"]

    # ---- the circuit: everything between its left and right boundary ----
    rows = list(csv.DictReader(open(place / "route.csv")))
    P = [(float(r["east"]), float(r["north"])) for r in rows]
    N = normals(P, closed=True)
    # One flowing ribbon. Each side starts from the measured corridor, moved out by its clear distance to the kerb of
    # the road it stands on, and is then drawn smooth along the lap: a 61 m median (a side street's mouth, a lay-by
    # or a short bulge does not move the line) and a 10 m Gaussian. Where that line would leave out measured track
    # or recorded cars (99 in 100 of them at each metre, plus half a car), it swells out to hold them, as gently.
    import numpy as np, shapely
    from scipy import ndimage as ndi
    L0, R0 = np.array([float(r["left"]) for r in rows]), np.array([float(r["right"]) for r in rows])
    edge = lambda W, sign: [(P[i][0] + sign * N[i][0] * W[i], P[i][1] + sign * N[i][1] * W[i]) for i in range(len(P))]
    lap = lambda v, f: f(np.concatenate([v[-150:], v, v[:150]]))[150:-150]          # the lap is a loop
    flow = lambda v: lap(v, lambda u: ndi.gaussian_filter1d(ndi.median_filter(u, 61), 10))
    swell = lambda v: lap(v, lambda u: ndi.gaussian_filter1d(ndi.maximum_filter1d(u, 61), 10))
    roads = layers_union(R.get("roads", []), en)
    kL = kR = np.zeros(len(P))
    if roads is not None:
        kerb = roads.boundary
        def clear(pts):
            a_ = np.array(pts)
            return np.where(shapely.contains_xy(roads, a_[:, 0], a_[:, 1]), shapely.distance(shapely.points(a_), kerb), 0.0)
        kL, kR = clear(edge(L0, 1)), clear(edge(R0, -1))
    carL = carR = np.full(len(P), -1e9)
    by = [[] for _ in P]
    for q in seen:
        if q[0] == "circuit":
            by[int(q[3]) % len(P)].append(q[4])
    if any(by):
        half_car = R.get("car_half_width_m", 1.0)
        carL = np.array([np.percentile(v, 99) + half_car if len(v) > 20 else -1e9 for v in by])
        carR = np.array([-np.percentile(v, 1) + half_car if len(v) > 20 else -1e9 for v in by])
    def side(measured, kerb_gap, car):
        line = flow(measured + kerb_gap)
        return line + swell(np.maximum(np.maximum(measured, car) - line, 0))
    Lw, Rw = side(L0, kL, carL), side(R0, kR, carR)
    widened = {"beyond_measured_corridor_m": {"left_middle": round(float(np.median(Lw - L0)), 2), "right_middle": round(float(np.median(Rw - R0)), 2)},
               "on_a_road_share": round(float(((kL > 0.05) | (kR > 0.05)).mean()), 2),
               "measured_track_left_outside_m": round(float(max((L0 - Lw).max(), (R0 - Rw).max(), 0)), 2)}
    car_evidence = {"cars_left_outside_m": round(float(max((carL - Lw).max(), (carR - Rw).max(), 0)), 2)}
    a, b = Polygon(edge(Lw, 1)).buffer(0), Polygon(edge(Rw, -1)).buffer(0)
    circuit = (a.difference(b) if a.area > b.area else b.difference(a)).buffer(0)
    widths = [l_ + r_ for l_, r_ in zip(Lw, Rw)]

    # ---- the pit lane: its centre line, as wide as the place says, from where it leaves to where it rejoins ----
    pit_rows = list(csv.DictReader(open(place / "pit_route.csv"))) if (place / "pit_route.csv").exists() else []
    routes = {"circuit": (P, N)}
    areas = {c: [] for c in CLASSES}    # class -> [(name, polygon, source, evidence, spine: the line the area hangs on)]
    areas["circuit"].append(("Circuit, the full width of its road", circuit, srcs.get("boundaries", "") + ("; out to the road's edge: " + ", ".join(sp["layer"] for sp in R["roads"]) if roads is not None else ""),
                             "left and right boundary every metre; smoothed as the corridor was", None))
    if pit_rows:
        Q = metre_points([(float(r["east"]), float(r["north"])) for r in pit_rows])
        from scipy import ndimage as ndi            # its line smoothed as the circuit's centre line was (a 4.5 m Gaussian), ends held
        Q = list(zip(*(ndi.gaussian_filter1d([q[k] for q in Q], 4.5, mode="nearest").tolist() for k in (0, 1))))
        routes["pit"] = (Q, normals(Q, closed=False))
        w = float(pit_rows[0]["width"])
        areas["pit_lane"].append(("Pit lane, entry to exit", LineString(Q).buffer(w / 2, cap_style="flat"),
                                  f"{srcs.get('pit lane', '')}; width {w} m: {srcs.get('pit width', '')}",
                                  "centre line mapped; width assumed, not measured", LineString(Q)))

    # ---- garages and other vehicle areas, from the circuit's own file ----
    for cls in ("garages", "other"):
        for item in R.get(cls, []):
            if "gpkg" in item:
                if not (MVP / item["gpkg"]).exists():
                    print(f"  {item['name']}: {item['gpkg']} is not here, left out")
                    continue
                s = item.get("smooth_m", 1.0)
                for ident, _, g in gpkg_areas(item["gpkg"], item["layer"], en):
                    g = g.buffer(s, join_style="round").buffer(-s, join_style="round").buffer(0)   # rounded, small notches closed
                    if not g.is_empty:
                        areas[cls].append((f"{item['name']} {ident}", g, item.get("source", ""), item.get("evidence", ""), None))
            else:
                Pr, Nr = routes[item["route"]]
                sign = 1 if item.get("side", "left") == "left" else -1
                a_, b_, o1, o2 = int(item["from_m"]), int(item["to_m"]), sign * item["from_offset_m"], sign * item["to_offset_m"]
                g = band(Pr, Nr, a_, b_, o1, o2, ease="within" in item)
                spine = None
                if "within" in item:                     # the band only says where: the ground is what those layers hold there
                    inside = layers_union(item["within"], en)
                    g = g.intersection(inside).buffer(0) if inside is not None else Polygon()
                else:
                    near = o1 + math.copysign(min(1.0, abs(o2 - o1) / 2), o2 - o1)   # just inside the band's own-route edge
                    spine = LineString([(Pr[i][0] + Nr[i][0] * near, Pr[i][1] + Nr[i][1] * near) for i in range(max(a_, 0), min(b_, len(Pr) - 1) + 1)])
                areas[cls].append((item["name"], g, item.get("source", ""), item.get("evidence", ""), spine))

    # ---- one polygon set per class, none overlapping ----
    # An area that hangs on a route (the pit lane, a band beside it) keeps only the ground on its own side of
    # whatever is already taken: the bit a wide band throws across the track to its far side is not that area.
    taken, per_class, cut_off = None, {}, []
    for cls in CLASSES:
        kept = []
        for nm, g, _, _, spine in areas[cls]:
            if taken is not None:
                g = g.difference(taken)
                if spine is not None and not g.is_empty:
                    sp = spine.difference(taken.buffer(0.05))
                    sp = max(getattr(sp, "geoms", [sp]), key=lambda q: q.length, default=sp)   # its main run, not a stray end across the track
                    own = [q for q in getattr(g, "geoms", [g]) if q.intersects(sp)]
                    lost = g.area - sum(q.area for q in own)
                    if lost > 0.05:
                        cut_off.append({"class": cls, "name": nm, "beyond_the_circuit_m2": round(lost, 1)})
                    g = unary_union(own) if own else Polygon()
            kept.append(g)
        per_class[cls] = unary_union(kept).buffer(0) if kept else Polygon()
        taken = per_class[cls] if taken is None else unary_union([taken, per_class[cls]])
    # the reservation is one continuous piece: an area that does not touch the circuit's piece is left out, and named
    pieces = sorted(getattr(taken, "geoms", [taken]), key=lambda p: -p.area)
    main_part = pieces[0]
    left_out = [{"class": next(c for c in CLASSES if per_class[c].intersects(p.representative_point().buffer(0.1))),
                 "area_m2": round(p.area, 1), "lon_lat": ll(*p.representative_point().coords[0])} for p in pieces[1:]]
    per_class = {c: g.intersection(main_part).buffer(0) for c, g in per_class.items()}
    # ---- the design: areas drawn by eye over the aerial photograph (mvp/place/reservation_design.py) ----
    # Where land is reserved is a judgement made by looking; what was drawn is kept as geographic data beside the
    # circuit's file. Added areas join their class, removed areas leave every class; the circuit still keeps shared ground.
    import shapely
    from shapely.geometry import shape as _shape
    design_file = MVP / "circuits" / name / "reservation_design.geojson"
    drawn = []
    if design_file.exists():
        k_ = math.cos(math.radians(json.loads((place / "origin.json").read_text())["lat"]))
        o_ = json.loads((place / "origin.json").read_text())
        to_m = lambda c: __import__("numpy").column_stack([(c[:, 0] - o_["lon"]) * M * k_, (c[:, 1] - o_["lat"]) * M])
        for f in json.loads(design_file.read_text())["features"]:
            g, q = shapely.transform(_shape(f["geometry"]), to_m).buffer(0), f["properties"]
            if q["action"] == "add" and q.get("limit") == "land":
                # drawn generously out over the water: kept is the land in it, up to the quay's edge, and of that only
                # what belongs to the body of the reservation (a pier or a boat sticking out is not: `prune_m` wide or less)
                have = unary_union(list(per_class.values())).buffer(0)
                scan_land = land_in(place, g.bounds)
                if "coast" in R and (MVP / R["coast"]["gpkg"]).exists():
                    # the quay's edge is the map's coastline; which side of it is land, the ground heights say
                    import geopandas as gpd
                    from shapely.ops import split
                    cl = gpd.read_file(MVP / R["coast"]["gpkg"], layer=R["coast"]["layer"]).to_crs(4326)
                    lines = unary_union([shapely.transform(x, to_m) for x in cl.geometry]).intersection(g.buffer(5))
                    parts_ = list(split(g, lines).geoms) if not lines.is_empty else [g]
                    shore = unary_union([x for x in parts_ if x.intersection(scan_land).area > 0.5 * x.area]).buffer(0)
                else:
                    shore = g.intersection(scan_land).buffer(0)
                r_ = q.get("prune_m", 10.0)
                body = unary_union([have, shore]).buffer(-r_).buffer(r_)
                g = shore.intersection(unary_union([body, have.buffer(0.5)])).buffer(0)
                g = unary_union([x for x in getattr(g, "geoms", [g]) if x.buffer(1.0).intersects(have)] or [Polygon()])
                per_class[q["class"]] = unary_union([per_class[q["class"]], g])
            elif q["action"] == "add":
                per_class[q["class"]] = unary_union([per_class[q["class"]], g])
            else:
                per_class = {c: v.difference(g) for c, v in per_class.items()}
            drawn.append({"action": q["action"], "class": q.get("class", ""), "name": q["name"], "by": q.get("by", ""), "area_m2": round(g.area)})
        taken = None
        for cls in CLASSES:
            per_class[cls] = (per_class[cls] if taken is None else per_class[cls].difference(taken)).buffer(0)
            taken = per_class[cls] if taken is None else unary_union([taken, per_class[cls]])
    # ---- the outline rounded: narrow gaps and notches closed, spikes taken off, corners eased (geometry only) ----
    r_m = R.get("round_m", 3.0)
    before = unary_union(list(per_class.values())).buffer(0)
    eased = before.buffer(r_m).buffer(-2 * r_m).buffer(r_m)
    eased = max(getattr(eased, "geoms", [eased]), key=lambda q: q.area)
    per_class = {c: v.intersection(eased).buffer(0) for c, v in per_class.items()}
    for q in getattr(eased.difference(before), "geoms", [eased.difference(before)]):
        touch = [c for c in CLASSES if q.area > 1e-6 and per_class[c].intersects(q.buffer(0.05))]
        if touch:
            per_class[touch[-1]] = unary_union([per_class[touch[-1]], q]).buffer(0)
    # no pockets: ground the reservation encloses is part of it, all but the infield (the largest ring it closes).
    # Between the pit lane and the circuit that is the pit complex (garages, apron, pit wall); elsewhere, other.
    whole = unary_union(list(per_class.values())).buffer(0)
    rings = sorted((Polygon(r) for q in getattr(whole, "geoms", [whole]) for r in q.interiors), key=lambda q: -q.area)
    filled = []
    for q in rings[1:]:
        cls = "garages" if per_class["pit_lane"].intersects(q.buffer(0.05)) else "other"
        per_class[cls] = unary_union([per_class[cls], q]).buffer(0)
        if q.area >= 1:
            filled.append({"class": cls, "area_m2": round(q.area, 1), "lon_lat": ll(*q.representative_point().coords[0])})
    whole = unary_union(list(per_class.values())).buffer(0)
    per_class = {c: unary_union([q for q in getattr(g, "geoms", [g]) if q.area >= 0.01]) for c, g in per_class.items()}   # no dust
    whole = unary_union(list(per_class.values())).buffer(0)
    parts = sorted(getattr(whole, "geoms", [whole]), key=lambda p: -p.area)
    main_part = parts[0]

    # ---- how the recorded cars sit in it ----
    cars = {}
    if seen:
        import numpy as np, shapely
        for route in sorted({q[0] for q in seen}):
            a_ = np.array([q[1:3] for q in seen if q[0] == route])
            ins = shapely.contains_xy(whole, a_[:, 0], a_[:, 1])
            out_d = shapely.distance(shapely.points(a_[~ins]), whole) if (~ins).any() else np.array([0.0])
            cars[route] = {"positions": len(a_), "inside_share": round(float(ins.mean()), 4), "outside": int((~ins).sum()),
                           "outside_by_m_middle": round(float(np.median(out_d)), 2), "outside_by_m_most": round(float(out_d.max()), 1)}

    # ---- continuity ----
    circ_parts = list(getattr(circuit, "geoms", [circuit]))
    checks = {
        "circuit_pieces": len(circ_parts),
        "circuit_is_a_closed_loop": len(circ_parts) == 1 and len(circ_parts[0].interiors) == 1,
        "circuit_width_m": {"min": round(min(widths), 1), "median": round(sorted(widths)[len(widths) // 2], 1), "max": round(max(widths), 1)},
        "reservation_pieces": len(parts),
        "widened_to_the_road": widened,
        "drawn_by_eye": drawn,
        "moved_out_for_recorded_cars": car_evidence,
        "left_out_not_joined": left_out,
        "left_out_beyond_the_circuit": cut_off,
        "enclosed_ground_filled": filled,
        "rings_left_open": sum(len(q.interiors) for q in parts),
        "recorded_car_positions": cars,
    }
    if pit_rows:
        pit = per_class["pit_lane"]
        ends = [Point(Q[0]), Point(Q[-1])]
        checks["pit_lane_joins_circuit_m"] = {"entry": round(circuit.distance(ends[0]), 2), "exit": round(circuit.distance(ends[1]), 2),
                                              "shared_edge_m": round(pit.intersection(circuit.buffer(0.05)).length / 2, 1) if not pit.is_empty else 0}
    for cls in ("garages", "other"):
        for nm, g, _, _, _ in areas[cls]:
            kept = g.intersection(per_class[cls])
            checks.setdefault("areas", []).append({"class": cls, "name": nm, "area_m2": round(g.area, 1), "kept_m2": round(kept.area, 1),
                                                   "given_to_circuit_or_pit_m2": round(g.area - kept.area, 1),
                                                   "joined_to_reservation": bool(kept.buffer(0.3).intersects(main_part)) if not kept.is_empty else False})

    # ---- mapped structures that reach into it (reported, nothing changed) ----
    Pline = LineString(P + P[:1])
    near_s = lambda g: int(round(Pline.project(g.representative_point()))) % len(P)
    covered = feats.get("covered", [])
    foot = [("OpenStreetMap", i, nm, g, t) for i, nm, g, t in osm_buildings(MVP / "data" / "sources" / name / cfg["osm"], en)]
    for item in R.get("footprints", []):
        if (MVP / item["gpkg"]).exists():
            foot += [(item["name"], i, nm, g, {}) for i, nm, g in gpkg_areas(item["gpkg"], item["layer"], en)]
    tree = STRtree([f[3] for f in foot])
    conflicts = []
    for j in tree.query(whole, predicate="intersects"):
        src, ident, nm, g, tags = foot[int(j)]
        hit = g.intersection(whole)
        if hit.area < 0.05:
            continue
        by = {c: round(g.intersection(per_class[c]).area, 1) for c in CLASSES}
        by = {c: v for c, v in by.items() if v > 0}
        s = near_s(hit)
        over = any(lo - 5 <= s <= hi + 5 for lo, hi in covered)
        depth = 2 * hit.area / max(hit.length, 1e-6)                    # about how far it reaches in
        kind = ("vertical: over a stretch the circuit data marks covered (tunnel or passage): deferred to the clearance pass" if over and "circuit" in by
                else "edge sliver: under 1 m deep" if depth < 1 and hit.area < 20
                else "ground level: a mapped footprint on reserved ground, to review")
        conflicts.append({"source": src, "id": ident, "name": nm, "near_s": s, "overlap_m2": round(hit.area, 1),
                          "footprint_m2": round(g.area, 1), "share_of_footprint": round(hit.area / g.area, 3),
                          "reach_m": round(depth, 1), "classes": json.dumps(by), "kind": kind,
                          "lon_lat": ll(*hit.representative_point().coords[0]), "tags": json.dumps(tags, ensure_ascii=False)})
    conflicts.sort(key=lambda c: -c["overlap_m2"])
    with open(place / "reservation_conflicts.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(conflicts[0]) if conflicts else ["source"], lineterminator="\n")
        w.writeheader(); w.writerows(conflicts)

    # ---- write ----
    def geo(g):
        m = mapping(g)
        conv = lambda c: [conv(x) for x in c] if isinstance(c[0], (list, tuple)) else list(ll(c[0], c[1]))
        return {"type": m["type"], "coordinates": conv(m["coordinates"])}
    base = {"circuit": cfg.get("name", name), "rule": "no surrounding build may stand here; overlapping structures are reported, never cut"}
    fc = [{"type": "Feature", "properties": base | {"class": c, "area_m2": round(per_class[c].area, 1),
                                                    "made_of": [{"name": n_, "source": s_, "evidence": e_} for n_, _, s_, e_, _ in areas[c]][:40]},
           "geometry": geo(per_class[c])} for c in CLASSES if not per_class[c].is_empty]
    fc.append({"type": "Feature", "properties": base | {"class": "whole", "area_m2": round(whole.area, 1),
                                                        "note": "the union of the classes: its edge is the protected perimeter"},
               "geometry": geo(whole)})
    (place / "reservation.geojson").write_text(json.dumps({"type": "FeatureCollection", "name": f"{name}_reservation", "features": fc},
                                                          separators=(",", ":"), ensure_ascii=False))
    tot = {}
    for c in conflicts:
        k = c["kind"].split(":")[0]
        tot.setdefault(k, [0, 0.0]); tot[k][0] += 1; tot[k][1] = round(tot[k][1] + c["overlap_m2"], 1)
    summary = {"circuit": name, "area_m2": {c: round(per_class[c].area, 1) for c in CLASSES} | {"whole": round(whole.area, 1)},
               "checks": checks, "conflicts": {"footprints": len(conflicts), "by_kind": tot},
               "not_in_the_circuit_data": [m for m in feats.get("missing", [])] + (["starting grid slots (the grid stands on the circuit, inside its reservation)"]),
               "sources": {c: [{"name": n_, "source": s_, "evidence": e_} for n_, _, s_, e_, _ in areas[c]][:6] for c in CLASSES}}
    (place / "reservation.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False))
    print(f"{name}: reserved {whole.area:,.0f} m2 in {len(parts)} piece(s): " + ", ".join(f"{c} {per_class[c].area:,.0f}" for c in CLASSES)
          + f"; {len(conflicts)} mapped footprints reach in (" + ", ".join(f"{k} {v[0]}" for k, v in tot.items()) + ")"
          + f"; detail in {(place / 'reservation.json').relative_to(MVP.parent)}")


main()
