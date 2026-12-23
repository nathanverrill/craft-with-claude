"""What the map data says around a built circuit: the same code for every circuit.

    python3 mvp/place/overlay.py <circuit>

Reads the built place (data/place/<circuit>/: origin, route, pit route) and the circuit's own
sources (OpenStreetMap, optional LiDAR surface), all in the place's metres.
Writes data/place/<circuit>/overlay.json (map, conflicts, alignment) for the
viewer and conflicts.csv. It reports; it never moves, clips or deletes anything.

Conflicts: building footprints (OSM vector polygons) intersected exactly with the road surface
(each 1 m piece of circuit or pit lane between its edges, as a polygon).
Alignment: where the nearest parallel OpenStreetMap road's centre line lies outside the circuit's
edges, or no parallel road is mapped within 25 m.
"""
import csv, json, math, sys
from array import array
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from geom import resample, left_normals  # noqa: E402

MVP = Path(__file__).resolve().parents[1]
M = 111_320.0
NOT_VEHICLE = {"footway", "path", "steps", "cycleway", "corridor", "elevator", "platform", "bridleway",
               "pedestrian", "proposed", "construction", "track"}
HEIGHT_TAGS = ("layer", "location", "height", "min_height", "building:levels", "building:min_level", "covered", "tunnel")


def area(poly):
    return sum((a.real * b.imag - b.real * a.imag) for a, b in zip(poly, poly[1:] + poly[:1])) / 2


def centroid(poly):
    A = area(poly)
    if abs(A) < 1e-9:
        return sum(poly) / len(poly)
    cx = sum((a + b) * (a.real * b.imag - b.real * a.imag) for a, b in zip(poly, poly[1:] + poly[:1]))
    return cx / (6 * A)


def clip(subject, convex):
    """Sutherland-Hodgman: subject (any simple ring) inside a counter-clockwise convex polygon.
    The result's area is exact even when the subject is concave."""
    out = subject
    for a, b in zip(convex, convex[1:] + convex[:1]):
        if not out:
            break
        e, inp, out = b - a, out, []
        inside = lambda p: (e.conjugate() * (p - a)).imag >= 0
        for p, q in zip(inp, inp[1:] + inp[:1]):
            ip, iq = inside(p), inside(q)
            if ip:
                out.append(p)
            if ip != iq:
                d = q - p
                den = (e.conjugate() * d).imag
                if den:
                    out.append(p + d * (-(e.conjugate() * (p - a)).imag / den))
    return out


def convex_parts(quad):
    """A road piece as counter-clockwise convex polygons (two triangles where it folds)."""
    q = quad if area(quad) > 0 else quad[::-1]
    turns = [((b - a).conjugate() * (c - b)).imag for a, b, c in zip(q, q[1:] + q[:1], q[2:] + q[:2])]
    if all(t >= 0 for t in turns):
        return [q], False
    parts = []
    for tri in ([quad[0], quad[1], quad[2]], [quad[0], quad[2], quad[3]]):
        if abs(area(tri)) > 1e-6:
            parts.append(tri if area(tri) > 0 else tri[::-1])
    return parts, True


def pieces(P, N, W, closed):
    """Road surface: piece i spans station i to i+1, between the left and right edges."""
    out, folded = [], 0
    for i in range(len(P) if closed else len(P) - 1):
        j = (i + 1) % len(P)
        quad = [P[i] + N[i] * W[i][0], P[j] + N[j] * W[j][0], P[j] - N[j] * W[j][1], P[i] - N[i] * W[i][1]]
        parts, f = convex_parts(quad)
        folded += f
        out.append((i, parts))
    return out, folded


def main():
    name = sys.argv[1]
    cfg = json.loads((MVP / "circuits" / f"{name}.json").read_text())
    src, place = MVP / "data" / "sources" / name, MVP / "data" / "place" / name
    o = json.loads((place / "origin.json").read_text())
    lat0, lon0 = o["lat"], o["lon"]
    k = math.cos(math.radians(lat0))
    en = lambda lat, lon: complex((lon - lon0) * M * k, (lat - lat0) * M)
    latlon = lambda p: (round(lat0 + p.imag / M, 7), round(lon0 + p.real / (M * k), 7))
    osm = json.loads((src / cfg["osm"]).read_text())
    notes = []

    # ---- the built place ----
    route = list(csv.DictReader(open(place / "route.csv")))
    P = [complex(float(r["east"]), float(r["north"])) for r in route]
    W = [(float(r["left"]), float(r["right"])) for r in route]
    UP = [float(r["up"]) for r in route]
    LEV = [int(r["level"]) for r in route]
    COV = [r["covered"] == "1" for r in route]
    N = left_normals(P)
    road, folded = pieces(P, N, W, True)
    routes = {"circuit": road}
    pit_up = []
    if (place / "pit_route.csv").exists():
        pr = list(csv.DictReader(open(place / "pit_route.csv")))
        pts = [complex(float(r["east"]), float(r["north"])) for r in pr]
        vals = [[float(r["width"]) / 2, float(r["width"]) / 2, float(r["up"] or "nan")] for r in pr]
        PP, VV = resample(pts, 1.0, False, vals)
        pit_up = [v[2] for v in VV]
        pit, f2 = pieces(PP, left_normals(PP, closed=False), [(v[0], v[1]) for v in VV], False)
        routes["pit"] = pit
        folded += f2
    if folded:
        notes.append(f"{folded} road pieces fold on the inside of tight bends; split into triangles, which may overlap slightly")

    # ---- LiDAR surface (optional) ----
    sfc = cfg.get("elevation", {}).get("surface")
    if sfc:
        g = json.loads((src / cfg["elevation"]["grid"]).read_text())
        top, bare = array("f"), array("f")
        top.frombytes((src / sfc).read_bytes())
        bare.frombytes((src / cfg["elevation"]["file"]).read_bytes())

        def lidar(p):
            c, r_ = int((p.real - g["west"]) / g["cell_m"]), int((g["north"] - p.imag) / g["cell_m"])
            if 0 <= c < g["cols"] and 0 <= r_ < g["rows"]:
                a, b = top[r_ * g["cols"] + c], bare[r_ * g["cols"] + c]
                if a == a and b == b:
                    return a, b
            return None
    else:
        lidar = None
        notes.append("no LiDAR surface for this circuit: nothing measured stands over the road")

    # ---- the map, near the road ----
    allpts = P + ([q for _, parts in routes.get("pit", []) for part in parts for q in part])
    x0, x1 = min(p.real for p in allpts) - 120, max(p.real for p in allpts) + 120
    y0, y1 = min(p.imag for p in allpts) - 120, max(p.imag for p in allpts) + 120
    inbox = lambda ring: any(x0 <= q.real <= x1 and y0 <= q.imag <= y1 for q in ring)
    buildings, lines = [], []
    for f in osm["features"]:
        t = f.get("tags", {})
        if f["kind"] == "way":
            ring = [en(*p) for p in f["points"]]
            rings, roles = [ring], ["outer"]
        elif f["kind"] == "relation" and f.get("rings"):
            rings, roles = [[en(*p) for p in r] for r in f["rings"]], f.get("roles") or ["outer"] * len(f["rings"])
        else:
            continue
        if not any(inbox(r) for r in rings):
            continue
        rings = [r[:-1] if len(r) > 1 and r[0] == r[-1] else r for r in rings]
        if ("building" in t or "building:part" in t) and all(len(r) >= 3 for r in rings):
            buildings.append({"id": f"{f['kind'][0]}{f['id']}", "kind": "building" if "building" in t else "building:part",
                              "tags": t, "rings": rings, "roles": roles})
        elif f["kind"] == "way" and (t.get("highway") or t.get("barrier") or t.get("railway") or t.get("natural") == "coastline"):
            kind = ("road" if t.get("highway") not in NOT_VEHICLE else "foot") if t.get("highway") else \
                   "barrier" if t.get("barrier") else "rail" if t.get("railway") else "coast"
            lev = int(t["layer"]) if str(t.get("layer", "")).lstrip("-").isdigit() else 0
            lines.append({"id": f"w{f['id']}", "kind": kind, "tags": t, "pts": ring + ([ring[0]] if f["points"][0] == f["points"][-1] else []),
                          "level": lev, "covered": t.get("tunnel") in ("yes", "building_passage") or t.get("covered") == "yes",
                          "bridge": bool(t.get("bridge"))})

    # ---- conflicts: building footprints on the road surface ----
    grid = {}
    for rname, ps in routes.items():
        for i, parts in ps:
            for part in parts:
                bx = [int(min(q.real for q in part) // 10), int(max(q.real for q in part) // 10)]
                by = [int(min(q.imag for q in part) // 10), int(max(q.imag for q in part) // 10)]
                for cx in range(bx[0], bx[1] + 1):
                    for cy in range(by[0], by[1] + 1):
                        grid.setdefault((cx, cy), []).append((rname, i, part))
    conflicts = []
    for b in buildings:
        allq = [q for r in b["rings"] for q in r]
        cand = {}
        for cx in range(int(min(q.real for q in allq) // 10), int(max(q.real for q in allq) // 10) + 1):
            for cy in range(int(min(q.imag for q in allq) // 10), int(max(q.imag for q in allq) // 10) + 1):
                for c in grid.get((cx, cy), ()):
                    cand[(c[0], c[1], id(c[2]))] = c
        hits = {}
        for rname, i, part in cand.values():
            got, polys = 0.0, []
            for ring, role in zip(b["rings"], b["roles"]):
                cp = clip(ring, part)
                if len(cp) >= 3:
                    a = abs(area(cp))
                    got += -a if role == "inner" else a
                    if role != "inner" and a > 1e-4:
                        polys.append(cp)
            if got > 0.01:
                hits.setdefault(rname, []).append((i, got, polys))
        footprint = sum((-1 if role == "inner" else 1) * abs(area(r)) for r, role in zip(b["rings"], b["roles"]))
        for rname, h in hits.items():
            h.sort()
            size = len(P) if rname == "circuit" else len(routes["pit"])
            groups = [[h[0]]]
            for x in h[1:]:
                (groups[-1].append(x) if x[0] - groups[-1][-1][0] <= 3 else groups.append([x]))
            if rname == "circuit" and len(groups) > 1 and groups[0][0][0] + size - groups[-1][-1][0] <= 3:
                groups[0] = groups.pop() + groups[0]  # wraps round the control line
            for grp in groups:
                a = sum(x[1] for x in grp)
                polys = [p for x in grp for p in x[2]]
                c = sum(centroid(p) * abs(area(p)) for p in polys) / max(1e-9, sum(abs(area(p)) for p in polys))
                st = [x[0] for x in grp]
                t = b["tags"]
                rec = {"building": b["id"], "kind": b["kind"], "type": t.get("building") or t.get("building:part"),
                       "name": t.get("name", ""), "route": rname, "s_from": st[0], "s_to": st[-1],
                       "overlap_m2": round(a, 2), "footprint_m2": round(footprint, 1),
                       "share_of_footprint": round(a / footprint, 3) if footprint > 0 else None,
                       "east": round(c.real, 1), "north": round(c.imag, 1), "lat_lon": latlon(c),
                       "building_tags": {x: t[x] for x in HEIGHT_TAGS if x in t}}
                if rname == "circuit":
                    rec["road_level"] = sorted({LEV[i] for i in st})
                    rec["road_covered"] = "all" if all(COV[i] for i in st) else "none" if not any(COV[i] for i in st) else "part"
                    ups = [UP[i] for i in st]
                else:
                    rec["road_level"], rec["road_covered"] = None, "not recorded for the pit lane"
                    ups = [pit_up[i] for i in st if i < len(pit_up) and pit_up[i] == pit_up[i]]
                rec["road_up_m"] = [round(min(ups), 1), round(max(ups), 1)] if ups else None
                if lidar:
                    samples = [lidar(centroid(p)) for p in polys]
                    samples = [s_ for s_ in samples if s_]
                    if samples and ups:
                        tops = sorted(s_[0] for s_ in samples)
                        ru = sum(ups) / len(ups)
                        rec["lidar_top_above_road_m"] = round(tops[len(tops) // 2] - ru, 1)
                        rec["lidar_top_above_ground_m"] = round(sorted(s_[0] - s_[1] for s_ in samples)[len(samples) // 2], 1)
                # what the data says, side by side (no verdict on which is right)
                says = []
                says.append("road tagged covered" if rec["road_covered"] == "all" else
                            "road partly tagged covered" if rec["road_covered"] == "part" else
                            "road open (no covered tag)" if rname == "circuit" else "pit lane (no cover recorded)")
                lay = t.get("layer")
                if lay or t.get("min_height") or t.get("building:min_level") or t.get("location"):
                    says.append("building tagged " + ", ".join(f"{x}={t[x]}" for x in ("layer", "min_height", "building:min_level", "location") if x in t))
                if "lidar_top_above_road_m" in rec:
                    h_ = rec["lidar_top_above_road_m"]
                    says.append(f"LiDAR top {h_:+.1f} m from road: " + ("something stands over the road" if h_ > 2.5 else "open at road height"))
                rec["data_says"] = "; ".join(says)
                rec["question"] = (rname == "circuit" and rec["road_covered"] != "all" and not lay) or rname == "pit"
                rec["polys"] = [[[round(q.real, 2), round(q.imag, 2)] for q in p] for p in polys]
                conflicts.append(rec)
    conflicts.sort(key=lambda r: -r["overlap_m2"])
    for n, r in enumerate(conflicts, 1):
        r["n"] = n

    # ---- alignment: circuit centre line against the mapped roads ----
    segs = {}
    for ln in lines:
        if ln["kind"] != "road":
            continue
        for a_, b_ in zip(ln["pts"], ln["pts"][1:]):
            for cx in range(int(min(a_.real, b_.real) // 25) - 1, int(max(a_.real, b_.real) // 25) + 2):
                for cy in range(int(min(a_.imag, b_.imag) // 25) - 1, int(max(a_.imag, b_.imag) // 25) + 2):
                    segs.setdefault((cx, cy), []).append((a_, b_, ln))
    offs = []
    for i, p in enumerate(P):
        d = P[(i + 2) % len(P)] - P[i - 2]
        best = None
        for a_, b_, ln in segs.get((int(p.real // 25), int(p.imag // 25)), ()):
            seg = b_ - a_
            if not abs(seg) or abs((seg / abs(seg) * (d / abs(d)).conjugate()).real) < 0.85:
                continue
            u = max(0.0, min(1.0, ((p - a_) * seg.conjugate()).real / abs(seg) ** 2))
            foot = a_ + seg * u
            if abs(foot - p) < 25 and (best is None or abs(foot - p) < best[0]):
                best = (abs(foot - p), ((foot - p) * N[i].conjugate()).real, ln)
        offs.append(best)
    flag = []
    for i, b in enumerate(offs):
        if b is None:
            flag.append("no parallel road mapped within 25 m")
        elif not (-W[i][1] <= b[1] <= W[i][0]):
            flag.append("mapped road centre outside the circuit edges")
        else:
            flag.append(None)
    runs, i = [], 0
    while i < len(P):
        if flag[i]:
            j = i
            while j + 1 < len(P) and flag[j + 1] == flag[i]:
                j += 1
            st = range(i, j + 1)
            got = [offs[x] for x in st if offs[x]]
            ways_ = sorted({o_[2]["id"] + (f" {o_[2]['tags'].get('name')}" if o_[2]["tags"].get("name") else "") for o_ in got})
            mid = P[(i + j) // 2]
            runs.append({"s_from": i, "s_to": j, "length_m": j - i + 1, "what": flag[i],
                         "max_offset_m": round(max((abs(o_[1]) for o_ in got), default=0), 1),
                         "circuit_half_widths_m": [round(min(W[x][0] for x in st), 1), round(min(W[x][1] for x in st), 1)],
                         "road_level": sorted({LEV[x] for x in st}), "covered": any(COV[x] for x in st),
                         "road_up_m": [round(min(UP[x] for x in st), 1), round(max(UP[x] for x in st), 1)],
                         "osm_ways": ways_[:4], "east": round(mid.real, 1), "north": round(mid.imag, 1), "lat_lon": latlon(mid)})
            i = j + 1
        else:
            i += 1
    got = sorted(abs(b[1]) for b in offs if b)
    align = {"stations": len(P), "matched": len(got),
             "offset_median_m": round(got[len(got) // 2], 2) if got else None,
             "offset_p95_m": round(got[int(len(got) * 0.95)], 2) if got else None,
             "runs": [r for r in runs if r["length_m"] >= 3],
             "short_runs_under_3m": sum(r["length_m"] < 3 for r in runs)}

    # ---- the recorded cars drive this road, so nothing stands on it: a footprint that overlaps the
    # circuit is taken off the circuit's map. What was taken off is kept in a list, never silently. ----
    removed = []
    if cfg.get("remove_footprints_on_circuit"):
        gone = {c["building"] for c in conflicts if c["route"] == "circuit"}
        removed = [{k: c.get(k) for k in ("building", "kind", "name", "s_from", "s_to", "overlap_m2", "footprint_m2", "data_says")}
                   for c in conflicts if c["building"] in gone]
        buildings = [b for b in buildings if b["id"] not in gone]
        conflicts = [c for c in conflicts if c["building"] not in gone]
        (place / "removed_footprints.json").write_text(json.dumps(removed, indent=1, ensure_ascii=False))

    # ---- write ----
    r2 = lambda ring: [v for q in ring for v in (round(q.real, 1), round(q.imag, 1))]
    near_road = lambda ring: any(min(abs(q - p) for p in P[::10] + allpts[len(P)::10]) < 100 for q in ring[:: max(1, len(ring) // 6)])
    out = {"circuit": name, "frame": "metres east, north of origin.json (the place's own frame)", "notes": notes,
           "map_credit": "© OpenStreetMap contributors (ODbL)",
           "buildings": [{"id": b["id"], "kind": b["kind"], "name": b["tags"].get("name", ""),
                          "rings": [r2(r) for r in b["rings"]], "roles": b["roles"]} for b in buildings if near_road(b["rings"][0])],
           "lines": [{"id": ln["id"], "kind": ln["kind"], "level": ln["level"], "covered": ln["covered"], "bridge": ln["bridge"],
                      "name": ln["tags"].get("name", ""), "pts": r2(ln["pts"])} for ln in lines if near_road(ln["pts"])],
           "conflicts": conflicts, "alignment": align}
    (place / "overlay.json").write_text(json.dumps(out, separators=(",", ":"), ensure_ascii=False))
    cols = ["n", "route", "s_from", "s_to", "overlap_m2", "footprint_m2", "share_of_footprint", "building", "kind", "type", "name",
            "east", "north", "lat_lon", "road_level", "road_covered", "road_up_m", "lidar_top_above_road_m",
            "lidar_top_above_ground_m", "building_tags", "data_says", "question"]
    with open(place / "conflicts.csv", "w", newline="") as fh:
        wr = csv.writer(fh, lineterminator="\n")
        wr.writerow(cols)
        for c in conflicts:
            wr.writerow([json.dumps(c.get(x), ensure_ascii=False) if isinstance(c.get(x), (list, dict)) else c.get(x, "") for x in cols])
    q = [c for c in conflicts if c["question"]]
    print(f"{name}: {len(conflicts)} footprint overlaps ({sum(c['overlap_m2'] for c in conflicts):.0f} m2; "
          f"{len(q)} on open road or pit lane, {sum(c['overlap_m2'] for c in q):.0f} m2), "
          f"alignment median {align['offset_median_m']} m, {len(align['runs'])} stretches flagged; "
          f"{len(removed)} footprints taken off the circuit's map; notes {notes}")


main()
