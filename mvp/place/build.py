"""Build a circuit (a place) from its sources, the same code for every circuit.

    python3 mvp/place/build.py <circuit>

Reads mvp/circuits/<circuit>.json (which sources to use) and data/sources/<circuit>/, writes
data/place/<circuit>/: origin.json, route.csv, pit_route.csv, features.json, sources.json.
All in metres: east, north from the origin; up above sea. Missing information is written as
missing (empty or null), never guessed silently.
"""
import csv, json, math, sys
from array import array
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from geom import Near, register, resample, left_normals  # noqa: E402

MVP = Path(__file__).resolve().parents[1]
M = 111_320.0


def main():
    name = sys.argv[1]
    cfg = json.loads((MVP / "circuits" / f"{name}.json").read_text())
    src = MVP / "data" / "sources" / name
    out = MVP / "data" / "place" / name
    out.mkdir(parents=True, exist_ok=True)
    osm = json.loads((src / cfg["osm"]).read_text())
    sources, missing = {}, []

    # ---- frame ----
    if "origin" in cfg:
        lat0, lon0 = cfg["origin"]
    else:
        s_, w_, n_, e_ = osm["bbox"]
        lat0, lon0 = (s_ + n_) / 2, (w_ + e_) / 2
    k = math.cos(math.radians(lat0))
    en = lambda lat, lon: complex((lon - lon0) * M * k, (lat - lat0) * M)
    latlon = lambda p: (lat0 + p.imag / M, lon0 + p.real / (M * k))
    ways = {x["id"]: x for x in osm["features"] if x.get("kind") == "way"}

    # ---- centreline and boundaries ----
    r = cfg["route"]
    rows = [row for row in csv.reader(open(src / r["file"])) if row and not row[0].startswith("#")]
    if r["type"] == "metres":   # already in this origin's metres: s, east, north, up, left, right
        head = rows[0]
        rows = [dict(zip(head, x)) for x in rows[1:]]
        pts = [complex(float(x["east"]), float(x["north"])) for x in rows]
        widths = [[float(x["left"]), float(x["right"])] for x in rows]
        reg = None
    elif r["type"] == "tumftm":  # local x, y, right, left: registered onto the map's raceway
        pts0 = [complex(float(x[0]), float(x[1])) for x in rows]
        widths = [[float(x[3]), float(x[2])] for x in rows]
        target = [p for w in ways.values() if w["tags"].get("highway") == "raceway"
                  and ("width" in w["tags"] or r.get("all_raceways"))
                  for p in resample([en(*q) for q in w["points"]], 2.0, closed=False)[0]]  # each way on its own
        A, B, med, p95, share = register(pts0[::3], target, 1.0, rigid=True)  # TUMFTM is in metres
        pts = [A * q + B for q in pts0]
        reg = {"scale": round(abs(A), 5), "rotation_deg": round(math.degrees(math.atan2(A.imag, A.real)), 2),
               "median_m": round(med, 2), "p95_m": round(p95, 2), "matched_share": round(share, 3)}
    else:
        raise SystemExit(f"unknown route type {r['type']}")
    sources["centreline"] = r.get("source", r["type"])
    sources["boundaries"] = r.get("widths_source", r.get("source", r["type"]))
    P, W = resample(pts, 1.0, True, widths)
    L = len(P)

    # ---- start and direction: F1's lap trace ----
    mv = json.loads((src / cfg["trace"]).read_text())
    trace = [complex(x, y) for x, y in zip(mv["x"], mv["y"])]
    A, B, tmed, tp95, tshare = register(trace, P, 0.1)
    near = Near(P)
    s_first = near(A * trace[0] + B)[1]
    s_next = near(A * trace[len(trace) // 20] + B)[1]
    forward = 0 < (s_next - s_first) % L < L / 2
    if not forward:
        P, W = P[::-1], W[::-1]
        s_first = L - 1 - s_first
    P, W = P[s_first:] + P[:s_first], W[s_first:] + W[:s_first]
    near = Near(P)
    sources["start and direction"] = "F1 lap trace (api.multiviewer.app), registered to the centreline"
    N = left_normals(P)

    # ---- covered sections and levels, from the map's tags ----
    grid = {}
    for w in ways.values():   # every road, so the circuit's own road wins over a tagged neighbour
        tg = w["tags"]
        if not tg.get("highway"):
            continue
        q = [en(*p) for p in w["points"]]
        cov = tg.get("tunnel") in ("yes", "building_passage") or tg.get("covered") == "yes"
        lev = int(tg["layer"]) if str(tg.get("layer", "")).lstrip("-").isdigit() else (1 if tg.get("bridge") else -1 if cov else 0)
        for a_, b_ in zip(q, q[1:]):
            for cx in range(int(min(a_.real, b_.real) // 20) - 1, int(max(a_.real, b_.real) // 20) + 2):
                for cz in range(int(min(a_.imag, b_.imag) // 20) - 1, int(max(a_.imag, b_.imag) // 20) + 2):
                    grid.setdefault((cx, cz), []).append((a_, b_, cov, lev))
    covered, level = [False] * L, [0] * L
    for i, p in enumerate(P):
        d = P[(i + 2) % L] - P[i - 2]
        best = None
        for a_, b_, cov, lev in grid.get((int(p.real // 20), int(p.imag // 20)), ()):
            seg = b_ - a_
            if not abs(seg) or abs((seg / abs(seg) * (d / abs(d)).conjugate()).real) < 0.85:
                continue  # crossing roads don't count
            u = max(0.0, min(1.0, ((p - a_) * seg.conjugate()).real / abs(seg) ** 2))
            dist = abs(p - (a_ + seg * u))
            if dist < 10 and (best is None or dist < best[0]):
                best = (dist, cov, lev)
        if best:
            covered[i], level[i] = best[1], best[2]
    sources["covered sections, levels"] = "OpenStreetMap tunnel/bridge/layer/covered tags on roads along the route"

    # ---- elevation, gradient, camber ----
    e = cfg["elevation"]
    if e["type"] == "grid":
        g = json.loads((src / e["grid"]).read_text())
        z = array("f")
        z.frombytes((src / e["file"]).read_bytes())
        cell = g["cell_m"]

        def height(p):
            c, r_ = (p.real - g["west"]) / cell - 0.5, (g["north"] - p.imag) / cell - 0.5
            i, j = int(c), int(r_)
            if not (0 <= i < g["cols"] - 1 and 0 <= j < g["rows"] - 1):
                return None
            v = [z[(j + dj) * g["cols"] + i + di] for dj in (0, 1) for di in (0, 1)]
            if any(x != x for x in v):
                return None
            fx, fy = c - i, r_ - j
            return (v[0] * (1 - fx) + v[1] * fx) * (1 - fy) + (v[2] * (1 - fx) + v[3] * fx) * fy
    elif e["type"] == "terrarium":
        t = json.loads((src / e["file"]).read_text())
        s_, w_, n_, e_ = t["bbox"]
        cols, rws = t["size"]
        H = t["heights"]
        cell = t["scale"]

        def height(p):
            lat, lon = latlon(p)
            c, r_ = (lon - w_) / (e_ - w_) * cols - 0.5, (n_ - lat) / (n_ - s_) * rws - 0.5
            i, j = int(c), int(r_)
            if not (0 <= i < cols - 1 and 0 <= j < rws - 1):
                return None
            fx, fy = c - i, r_ - j
            return (H[j][i] * (1 - fx) + H[j][i + 1] * fx) * (1 - fy) + (H[j + 1][i] * (1 - fx) + H[j + 1][i + 1] * fx) * fy
    else:
        raise SystemExit(f"unknown elevation type {e['type']}")
    sources["elevation"] = e.get("source", e["type"]) + f" ({cell:g} m cells)"
    up = [height(p) for p in P]
    unseen = [covered[i] or level[i] > 0 or up[i] is None for i in range(L)]  # the model sees the ground, not a deck or a roof
    known = [i for i in range(L) if not unseen[i]]
    for i in range(L):
        if unseen[i] and known:
            a = max((x for x in known if x < i), default=known[-1] - L)
            b = min((x for x in known if x > i), default=known[0] + L)
            u = (i - a) / (b - a)
            up[i] = up[a % L] * (1 - u) + up[b % L] * u
    grad = [(up[(i + 10) % L] - up[i - 10]) / 20 for i in range(L)]
    camber = [None] * L
    if cell <= 2:  # coarser models cannot see across a road
        for i in range(L):
            if not unseen[i]:
                zl, zr = height(P[i] + N[i] * W[i][0] * 0.8), height(P[i] - N[i] * W[i][1] * 0.8)
                if zl is not None and zr is not None:
                    camber[i] = (zl - zr) / ((W[i][0] + W[i][1]) * 0.8)
    else:
        missing.append(f"camber: elevation cells are {cell:g} m, too coarse to see across the track")

    # ---- pit lane ----
    p_cfg = cfg.get("pit")
    pit_rows, pit_info = [], None
    if p_cfg:
        chain = []
        for n, wid in enumerate(p_cfg["osm_ways"]):
            q = [en(*p) for p in ways[wid]["points"]]
            if n and p_cfg.get("gap") in ("left edge", "right edge") and abs(q[0] - chain[-1][0]) > 3:
                prev_end = chain.pop()  # a mapped end lying in the track merges with it: drop it
                if near(prev_end[0])[0] > 3:
                    chain.append(prev_end)
                a, b = near(chain[-1][0])[1], near(q[0])[1]
                sign = 1 if p_cfg["gap"] == "left edge" else -1
                half = p_cfg.get("width_m", 8) / 2
                for i in range(a + 5, a + (b - a) % L - 4, 5):
                    j = i % L
                    off = (W[j][0] if sign > 0 else W[j][1]) + half
                    chain.append((P[j] + N[j] * sign * off, f"assumed: alongside the {p_cfg['gap']} (not mapped)"))
                if near(q[0])[0] <= 3:
                    q = q[1:]
            chain += [(p, f"OpenStreetMap way {wid}") for p in q]
        d, prev = 0.0, None
        width = p_cfg.get("width_m") or next((float(ways[w]["tags"]["width"]) for w in p_cfg["osm_ways"]
                                               if str(ways[w]["tags"].get("width", "")).replace(".", "").isdigit()), None)
        for p, why in chain:
            d += abs(p - prev) if prev is not None else 0
            prev = p
            h = height(p)
            pit_rows.append([round(d, 1), round(p.real, 2), round(p.imag, 2), "" if h is None else round(h, 2), width, why])
        ends = [near(chain[0][0]), near(chain[-1][0])]
        pit_info = {"entry_s": ends[0][1], "exit_s": ends[1][1], "entry_gap_m": round(ends[0][0], 1),
                    "exit_gap_m": round(ends[1][0], 1), "length_m": round(d), "width_m": width}
        sources["pit lane"] = "OpenStreetMap ways " + ", ".join(map(str, p_cfg["osm_ways"])) + \
            (f"; gaps {p_cfg['gap']}" if p_cfg.get("gap") else "")
        sources["pit width"] = p_cfg.get("width_source", "OpenStreetMap width tag" if width else "unknown")
    else:
        missing.append("pit lane")

    # ---- timing lines ----
    lines = [{"name": "control line", "s": 0, "source": "start of F1's lap trace"}]
    if cfg.get("sectors_km"):
        cum = 0.0
        for n, km in enumerate(cfg["sectors_km"][:-1], 1):
            cum += km
            lines.append({"name": f"sector {n} end", "s": round(cum / sum(cfg["sectors_km"]) * L),
                          "source": cfg.get("sectors_source", "sector lengths")})
    else:
        missing.append("sector lines")

    # ---- write ----
    with open(out / "route.csv", "w", newline="") as fh:
        wr = csv.writer(fh, lineterminator="\n")
        wr.writerow(["s", "east", "north", "up", "left", "right", "gradient", "camber", "level", "covered"])
        for i in range(L):
            wr.writerow([i, round(P[i].real, 2), round(P[i].imag, 2), round(up[i], 2), round(W[i][0], 2), round(W[i][1], 2),
                         round(grad[i], 4), "" if camber[i] is None else round(camber[i], 4), level[i], int(covered[i])])
    if pit_rows:
        with open(out / "pit_route.csv", "w", newline="") as fh:
            wr = csv.writer(fh, lineterminator="\n")
            wr.writerow(["d", "east", "north", "up", "width", "source"])
            wr.writerows(pit_rows)
    runs = lambda flags: [[i, j] for i, j in _runs(flags)]
    crossings = []
    for i in range(0, L, 5):
        for j in near.all(P[i], 1):
            if (j - i) % L > 50 and (i - j) % L > 50 and abs(P[i] - P[j]) < 6:
                crossings.append((i, j))
                break
    (out / "origin.json").write_text(json.dumps({"name": cfg["name"], "lat": lat0, "lon": lon0,
        "axes": "east, north in metres from the origin; up in metres above sea"}, indent=1))
    feats = {"length_m": L, "official_m": round(cfg["official_km"] * 1000) if cfg.get("official_km") else None,
             "timing_lines": lines, "covered": runs(covered),
             "levels": [[i, j, level[i]] for i, j in _runs([lv != 0 for lv in level])],
             "pit": pit_info, "missing": missing + [f for f in ("kerbs", "barriers", "run-off and gravel") if f not in cfg]}
    (out / "features.json").write_text(json.dumps(feats, indent=1))
    (out / "sources.json").write_text(json.dumps({"sources": sources, "centreline_registration": reg,
        "trace_registration": {"median_m": round(tmed, 2), "p95_m": round(tp95, 2), "matched_share": round(tshare, 3)},
        "licences": cfg.get("licences", [])}, indent=1))
    cross_ok = all(level[i] != level[j] for i, j in crossings)
    print(f"{name}: {L} m (official {feats['official_m']}), covered {len(feats['covered'])}, levels {len(feats['levels'])}, "
          f"crossing points {len(crossings)} ({'levels differ' if cross_ok else 'LEVELS DO NOT DIFFER'}), "
          f"pit {pit_info and str(pit_info['length_m']) + ' m, entry s ' + str(pit_info['entry_s']) + ' exit s ' + str(pit_info['exit_s'])}, "
          f"trace fit {tmed:.1f} m" + (f", centreline fit {reg['median_m']} m" if reg else "") + f"; missing: {feats['missing']}")


def _runs(flags):
    out, start = [], None
    for i, f in enumerate(flags + [False]):
        if f and start is None:
            start = i
        elif not f and start is not None:
            out.append((start, i - 1))
            start = None
    return out


main()
