"""One accurate model of each circuit's track, made once and read by everything else.

The lap's shape comes from three kinds of source that are each good at one thing:

  where      OpenStreetMap: the roads' true footprint, georeferenced (the build itself came from it).
  which way  F1's own lap trace (MultiViewer's outline, else bacinger's GeoJSON): says which roads
             the lap takes (street circuits, layouts with variants, tunnels) but sits metres off.
  as built   the world: the asphalt the builders laid, between its barriers.

So: the guide trace is map-matched onto OpenStreetMap's roads (a Viterbi walk over the nearby ways,
so it follows real roads and never cuts across), giving the lap's skeleton; then the built track is
measured across at every metre of it, in the saved world, giving the as-built centre line, edges and
width; then a racing line is found inside those edges (minimum curvature). Independent sources
(TUMFTM widths and racing lines, bacinger, F1's positions) check the result; they never move it.

    PYTHONPATH=app python3 app/generators/track_model.py <slug> [...]      # make the models
    PYTHONPATH=app python3 app/generators/track_model.py --check <slug>    # compare with the sources

Writes app/generators/circuits/<slug>/track_model.json (committed: from OpenStreetMap, ODbL, and
from the world; nothing from the non-commercial sources) and app/out/track_model/<slug>.check.json.
Replays (f1_flythrough.py) place F1's timing along this model's racing line, so they stay on the
track by construction.
"""
from __future__ import annotations

import bisect
import cmath
import csv
import json
import math
import os
import re
import subprocess
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(APP), str(APP / "generators")]

from bridge.f1frame import F1Frame  # noqa: E402
from openf1_align import CIRCUITS, frame, resample, to_xz  # noqa: E402

GEO = APP / "out" / "geo"
SRC = APP / "out" / "sources"
OUT = APP / "out" / "track_model"

DRIVABLE = {"raceway", "motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential",
            "service", "living_street", "motorway_link", "trunk_link", "primary_link", "secondary_link",
            "tertiary_link", "road", "pedestrian", "busway"}
MATCH_RADIUS = 30.0   # metres: how far from the guide a road may be and still carry the lap
GUIDE_STEP = 4.0      # metres between guide points in the matching


# ---------------------------------------------------------------- the guide: F1's lap trace

def guide(slug: str) -> tuple[list[complex], str]:
    """F1's lap as world points, and where it came from."""
    f, fr = frame(slug)
    mv = SRC / "multiviewer" / f"{slug}.json"
    if mv.exists() and "f1_frame" in f:
        d = json.loads(mv.read_text())
        ff = F1Frame.from_dict(f["f1_frame"])
        pts = [complex(*ff.to_world(x, y)[::2]) for x, y in zip(d["x"], d["y"])]
        return pts, "MultiViewer outline (F1 positions), through the circuit's f1_frame"
    from track_sources import BAC
    if slug in BAC:
        p = next((SRC / "bacinger").glob(f"*/circuits/{BAC[slug]}.geojson"), None)
        if p:
            g = json.loads(p.read_text())
            geom = g["features"][0]["geometry"] if "features" in g else g["geometry"]
            return [to_xz(fr, lat, lon) for lon, lat in geom["coordinates"]], "bacinger/f1-circuits GeoJSON"
    raise SystemExit(f"{slug}: no guide trace (MultiViewer or bacinger)")


# ---------------------------------------------------------------- OpenStreetMap's roads

def segments(slug: str) -> list[tuple[int, complex, complex, dict]]:
    """Every drivable road segment in the circuit's map data: (way id, start, end, tags)."""
    _, fr = frame(slug)
    data = json.loads((GEO / f"{slug}.osm.json").read_text())
    out = []
    for f in data["features"]:
        t = f.get("tags", {})
        if f.get("kind") != "way" or t.get("highway") not in DRIVABLE or t.get("area") == "yes":
            continue
        pts = [to_xz(fr, lat, lon) for lat, lon in f["points"]]
        for a, b in zip(pts, pts[1:]):
            if abs(b - a) > 1e-6:
                out.append((f["id"], a, b, t))
    return out


def project(p: complex, a: complex, b: complex) -> tuple[complex, float]:
    d = b - a
    u = max(0.0, min(1.0, ((p - a) * d.conjugate()).real / abs(d) ** 2))
    q = a + d * u
    return q, abs(p - q)


class SegIndex:
    def __init__(self, segs, cell=32.0):
        self.segs, self.cell, self.g = segs, cell, {}
        for k, (_, a, b, _) in enumerate(segs):
            lo = complex(min(a.real, b.real), min(a.imag, b.imag))
            hi = complex(max(a.real, b.real), max(a.imag, b.imag))
            for gx in range(int(lo.real // cell), int(hi.real // cell) + 1):
                for gz in range(int(lo.imag // cell), int(hi.imag // cell) + 1):
                    self.g.setdefault((gx, gz), []).append(k)

    def near(self, p: complex, r: float) -> list[int]:
        c = self.cell
        ks = set()
        for gx in range(int((p.real - r) // c), int((p.real + r) // c) + 1):
            for gz in range(int((p.imag - r) // c), int((p.imag + r) // c) + 1):
                ks.update(self.g.get((gx, gz), ()))
        return list(ks)


def match(gd: list[complex], segs) -> list[complex | None]:
    """The guide map-matched onto the roads: for each guide point, its place on the road the lap
    most likely takes there (None where no road is near). Viterbi over the nearby segments:
    near the guide, heading the guide's way, and moving on by about the guide's step."""
    idx = SegIndex(segs)
    n = len(gd)
    cands: list[list[tuple[int, complex, float]]] = []
    for i, p in enumerate(gd):
        d = gd[(i + 1) % n] - gd[i - 1]
        row = []
        for k in idx.near(p, MATCH_RADIUS):
            _, a, b, t = segs[k]
            q, dist = project(p, a, b)
            if dist > MATCH_RADIUS:
                continue
            turn = abs(math.degrees(cmath.phase((b - a) / d))) if d else 0
            turn = min(turn, 180 - turn)  # a two-way road may be drawn either way
            if turn > 50:
                continue
            cost = (dist / 6.0) ** 2 + (turn / 25.0) ** 2 - (1.5 if t.get("highway") == "raceway" else 0)
            row.append((k, q, cost))
        row.sort(key=lambda r: r[2])
        cands.append(row[:8])
    # Viterbi over points that have candidates; a jump between unrelated roads costs
    best: list[dict[int, tuple[float, int | None]]] = []
    prev_i = None
    for i, row in enumerate(cands):
        cur = {}
        for j, (k, q, c) in enumerate(row):
            if prev_i is None:
                cur[j] = (c, None)
                continue
            step = abs(gd[i] - gd[prev_i])
            options = []
            for pj, (pc, _) in best[-1][1].items():
                pk, pq, _ = cands[prev_i][pj]
                moved = abs(q - pq)
                jump = (moved - step) ** 2 / 16.0
                if segs[pk][0] != segs[k][0] and moved > step * 2 + 10:
                    jump += 25
                options.append((pc + c + jump, pj))
            cur[j] = min(options) if options else (c, None)
        if cur:
            best.append((i, cur))
            prev_i = i
    out: list[complex | None] = [None] * n
    if not best:
        return out
    j = min(best[-1][1], key=lambda j: best[-1][1][j][0])
    for i, cur in reversed(best):
        out[i] = cands[i][j][1]
        j = cur[j][1]
        if j is None:
            break
    return out


def skeleton(slug: str) -> dict:
    """The lap's skeleton: the guide matched onto OpenStreetMap's roads, 1 m apart, in race order."""
    raw, source = guide(slug)
    length = sum(abs(raw[i] - raw[i - 1]) for i in range(len(raw)))
    gd = resample(raw, max(50, int(length / GUIDE_STEP)))
    m = match(gd, segments(slug))
    pts = [q if q is not None else p for q, p in zip(m, gd)]
    matched = sum(q is not None for q in m)
    # smooth the joins between segments a little, then 1 m apart
    sm = [(pts[i - 1] + 2 * pts[i] + pts[(i + 1) % len(pts)]) / 4 for i in range(len(pts))]
    length = sum(abs(sm[i] - sm[i - 1]) for i in range(len(sm)))
    line = resample(sm, int(round(length)))
    return {"line": line, "guide": source, "matched": matched / len(m), "length_m": length}


# ---------------------------------------------------------------- the track as built

from f1_flythrough import block_at, clear_air, columns  # noqa: E402

VERGE = ("grass_block", "dirt", "coarse_dirt", "podzol", "sand", "red_sand", "gravel", "water", "moss_block",
         "mud", "farmland", "dirt_path", "snow", "suspicious_sand", "suspicious_gravel", "rooted_dirt", "clay")
VERGE_END = ("_leaves", "_concrete_powder")
PAINT = {"white_concrete", "white_wool", "white_terracotta", "sea_lantern", "snow_block", "calcite", "quartz_block",
         "smooth_quartz", "bone_block", "white_glazed_terracotta"}
KERB = {"red_concrete", "red_wool", "red_terracotta", "nether_wart_block"}
REACH_SIDE = 30     # metres either side of the skeleton to measure
MIN_HALF = 4        # a painted line nearer the centre than this is a marking, not an edge
MAX_HALF = 10       # without a painted edge, the track ends here at most (run-off beyond)
STATION = 2         # metres between measured cross-sections
MAIN_SHARE = 0.10   # a surface under this share of the skeleton is the track's own
SUB = 2             # samples a metre across the road
OVERLAP = 2.5       # metres: a band must overlap the last by this much to follow on from it


def verge(b: str) -> bool:
    name = b.split("[")[0]
    return name in VERGE or name.endswith(VERGE_END) or "grass" in name and name != "grass_block" or name.startswith("green_")


def surfaces(runs) -> list[tuple[int, str]]:
    """Solid tops with at least three blocks of clear air over them: (y, block), top down."""
    out, air = [], 10 ** 6
    for hi, lo, b in runs:
        if clear_air(b):
            air += hi - lo + 1
            continue
        if air >= 3:
            out.append((hi, b.split("[")[0]))
        air = 0
    return out


def measure(line: list[complex]) -> dict:
    """The built track across the skeleton every STATION metres: its surface height, the band of
    track surface between barriers, verges and pavement, and the painted edges inside it.

    The track's materials are learnt first: what much of the skeleton stands on (MAIN_SHARE, and at
    least a third as much as the commonest), with painted lines and kerbs; pavement is not track. Then
    at each station every run of those materials across the road is a candidate band, and one band per
    station is chosen for the whole lap at once (Viterbi): wide and near the skeleton is good, and each
    must overlap the last by OVERLAP metres, so the choice cannot hop across a wall. Where the skeleton
    follows a service road, crosses an island (Monaco's Casino Square) or runs into a pit-lane divider
    (Rascasse), the track beside it is taken; through a tunnel the road under the rock is found."""
    n = len(line)
    idx = list(range(0, n, STATION))
    nrm = {}
    for i in idx:
        t = line[(i + 2) % n] - line[i - 2]
        nrm[i] = t / abs(t) * 1j  # left of travel (x east, z south: +90 degrees is to the left)
    cell = lambda p: (math.floor(p.real), math.floor(p.imag))  # noqa: E731
    # across the road every half metre (SUB samples a metre), so a one-block line on a diagonal is not stepped over
    offs = [o / SUB for o in range(-REACH_SIDE * SUB, REACH_SIDE * SUB + 1)]
    col = columns([cell(line[i] + nrm[i] * o) for i in idx for o in offs])
    c = REACH_SIDE * SUB  # index of offset 0
    cross = {i: [surfaces(col.get(cell(line[i] + nrm[i] * o), [])) for o in offs]
             for i in idx}
    # heights: the surface at the centre (or nearest it) that follows on from the last
    ys: dict[int, int] = {}
    prev_y = None
    for i in idx:
        cand = [(abs(o - c), y, b) for o in range(c - 12 * SUB, c + 12 * SUB + 1) for y, b in cross[i][o] if not verge(b)]
        if prev_y is not None:
            cand = [k for k in cand if abs(k[1] - prev_y) <= 2]
        if cand:
            cand.sort(key=lambda k: (k[0], -k[1] if prev_y is None else abs(k[1] - prev_y)))
            ys[i] = prev_y = cand[0][1]
    # the track's own materials
    counts: dict[str, int] = {}
    for i, y in ys.items():
        hit = [b for yy, b in cross[i][c] if yy == y]
        if hit:
            counts[hit[0]] = counts.get(hit[0], 0) + 1
    top = max(counts.values(), default=0)
    track = {b for b, k in counts.items() if k >= max(MAIN_SHARE * len(ys), top / 3) and not verge(b)} | PAINT | KERB
    # every run of track material across the road at each station is a candidate band
    def at(i, o):
        hit = [(yy, b) for yy, b in cross[i][o] if abs(yy - ys[i]) <= 1]
        return hit[0] if hit else None

    cands: dict[int, list[tuple[int, int]]] = {}
    for i in idx:
        if i not in ys:
            continue
        ok = [bool(at(i, o)) and at(i, o)[1] in track for o in range(len(cross[i]))]
        bands, o = [], 0
        while o < len(ok):
            if ok[o]:
                e = o
                while e + 1 < len(ok) and ok[e + 1] and abs(at(i, e + 1)[0] - at(i, e)[0]) <= 1:
                    e += 1
                if e - o + 1 >= 3 * SUB:
                    bands.append((o, e))
                o = e + 1
            else:
                o += 1
        if bands:
            cands[i] = bands
    # one band per station for the whole lap (Viterbi): wide and near the skeleton is good; the
    # next band must overlap this one by OVERLAP metres, so the path cannot hop across a wall
    def score(bd):
        return (min(bd[1] - bd[0] + 1, 2 * MAX_HALF * SUB) - 0.15 * abs((bd[0] + bd[1]) / 2 - c)) / SUB

    order = [i for i in idx if i in cands]
    best: list[list[tuple[float, int]]] = []
    for n_i, i in enumerate(order):
        row = []
        for bd in cands[i]:
            if not best:
                row.append((score(bd), -1))
                continue
            prev = order[n_i - 1]
            opts = []
            for pj, pbd in enumerate(cands[prev]):
                over = min(bd[1], pbd[1]) - max(bd[0], pbd[0]) + 1
                cost = 0.0 if over >= min(OVERLAP * SUB, bd[1] - bd[0], pbd[1] - pbd[0]) else 60.0
                cost += 0.2 * abs((bd[0] + bd[1]) / 2 - (pbd[0] + pbd[1]) / 2) / SUB
                opts.append((best[-1][pj][0] + score(bd) - cost, pj))
            row.append(max(opts))
        best.append(row)
    chosen: dict[int, tuple[int, int]] = {}
    if order:
        j = max(range(len(best[-1])), key=lambda j: best[-1][j][0])
        for n_i in range(len(order) - 1, -1, -1):
            chosen[order[n_i]] = cands[order[n_i]][j]
            j = best[n_i][j][1]
    rows = []
    prev_mid = 0.0
    for i in idx:
        if i not in chosen:
            rows.append(None)
            continue
        lo, hi = chosen[i]
        # the search for painted edges starts from the skeleton's place on the road (it may be wide
        # with run-off), or from the middle of a road it moved to
        mid = min(hi, max(lo, c + round(prev_mid * SUB))) if lo <= c <= hi else (lo + hi) // 2
        right = next((o for o in range(mid + MIN_HALF * SUB, hi + 1) if at(i, o)[1] in PAINT), None)
        left = next((o for o in range(mid - MIN_HALF * SUB, lo - 1, -1) if at(i, o)[1] in PAINT), None)
        e_lo = left if left is not None else max(lo, mid - MAX_HALF * SUB)
        e_hi = right if right is not None else min(hi, mid + MAX_HALF * SUB)
        prev_mid = ((e_lo + e_hi) / 2 - c) / SUB
        rows.append({"i": i, "y": at(i, mid)[0], "band": ((lo - c) / SUB, (hi - c) / SUB), "edge": ((e_lo - c) / SUB, (e_hi - c) / SUB),
                     "painted": (left is not None, right is not None),
                     "blocks": {at(i, o)[1] for o in range(e_lo, e_hi + 1)}})
    return {"rows": rows, "normals": nrm, "track": sorted(track - PAINT - KERB)}


# ---------------------------------------------------------------- the model: centre, edges, racing line

CAR_HALF = 1.5      # metres: the car's centre stays this far inside each edge


def median_filter(v: list[float], k: int) -> list[float]:
    n = len(v)
    return [sorted(v[(i + d) % n] for d in range(-k, k + 1))[k] for i in range(n)]


def mean_filter(v: list[float], k: int) -> list[float]:
    n = len(v)
    return [sum(v[(i + d) % n] for d in range(-k, k + 1)) / (2 * k + 1) for i in range(n)]


def fill(v: list[float | None]) -> list[float]:
    """Gaps filled from their neighbours round the lap (linear)."""
    n = len(v)
    known = [i for i in range(n) if v[i] is not None]
    if not known:
        raise SystemExit("nothing measured")
    out = []
    for i in range(n):
        if v[i] is not None:
            out.append(v[i])
            continue
        j = bisect.bisect_left(known, i)
        a, b = known[j - 1] if j else known[-1] - n, known[j] if j < len(known) else known[0] + n
        va, vb = v[a % n], v[b % n]
        out.append(va + (vb - va) * (i - a) / (b - a))
    return out


def racing_line(centre: list[complex], normal: list[complex], left: list[float], right: list[float],
                iters: int = 400) -> list[float]:
    """The minimum-curvature line inside the edges, as an offset from the centre (+ left).

    Each point in turn moves to where the second differences around it are smallest (the
    biharmonic step), then back inside its bounds: projected coordinate descent on the sum of
    squared second differences. Long bends settle slowly that way, so it is solved on a cascade
    of spacings (every 20 stations, then 10, 5, 2, 1), each starting from the one before."""
    n = len(centre)
    lo_all = [-right[i] + CAR_HALF for i in range(n)]
    hi_all = [left[i] - CAR_HALF for i in range(n)]
    lo_all, hi_all = [min(a, b) for a, b in zip(lo_all, hi_all)], [max(a, b) for a, b in zip(lo_all, hi_all)]
    a_full = [0.0] * n
    for step in (20, 10, 5, 2, 1):
        idx = list(range(0, n, step))
        m = len(idx)
        C = [centre[i] for i in idx]
        N = [normal[i] for i in idx]
        lo = [lo_all[i] for i in idx]
        hi = [hi_all[i] for i in idx]
        a = [a_full[i] for i in idx]
        P = [C[k] + N[k] * a[k] for k in range(m)]
        for _ in range(iters):
            for k in range(m):
                want = (4 * (P[k - 1] + P[(k + 1) % m]) - (P[k - 2] + P[(k + 2) % m])) / 6
                a[k] = min(hi[k], max(lo[k], ((want - C[k]) * N[k].conjugate()).real))
                P[k] = C[k] + N[k] * a[k]
        for k, i in enumerate(idx):  # spread to every station, linear between this level's points
            j = idx[(k + 1) % m] if k + 1 < m else idx[0] + n
            for d in range(j - i):
                u = d / (j - i)
                a_full[(i + d) % n] = a[k] * (1 - u) + a[(k + 1) % m] * u
    return [min(hi_all[i], max(lo_all[i], a_full[i])) for i in range(n)]


def curvature(P: list[complex]) -> list[float]:
    n = len(P)
    out = []
    for i in range(n):
        a, b, c = P[i - 1], P[i], P[(i + 1) % n]
        ab, bc, ca = abs(b - a), abs(c - b), abs(a - c)
        cross = ((b - a).conjugate() * (c - b)).imag
        out.append(0.0 if not ab * bc * ca else 2 * cross / (ab * bc * ca))
    return out


def build(slug: str) -> dict:
    sk = skeleton(slug)
    model = model_from(sk["line"])
    model["slug"] = slug
    model["sources"]["skeleton"] = "OpenStreetMap roads (ODbL, © OpenStreetMap contributors), map-matched with " + sk["guide"]
    return model


def model_from(line: list[complex]) -> dict:
    """The model measured along a skeleton (a closed lap line, 1 m apart, in race order)."""
    m = measure(line)
    rows = m["rows"]
    idx = [r["i"] if r else None for r in rows]
    station_i = list(range(0, len(line), STATION))
    nrm = [m["normals"][i] for i in station_i]
    lo = fill([r["edge"][0] if r else None for r in rows])
    hi = fill([r["edge"][1] if r else None for r in rows])
    ys = fill([r["y"] if r else None for r in rows])
    # edges: a median removes single stray markings (a grid box, a logo), a mean the steps
    lo = mean_filter(median_filter(lo, 3), 2)
    hi = mean_filter(median_filter(hi, 3), 2)
    ys = mean_filter(median_filter(ys, 2), 2)
    centre = [line[i] + nrm[k] * (lo[k] + hi[k]) / 2 for k, i in enumerate(station_i)]
    half = [(hi[k] - lo[k] + 1) / 2 for k in range(len(centre))]  # edges are block middles: a block is 1 m wide
    # the centre line itself is smoothed (the measured midpoint steps by whole blocks)
    cx = mean_filter([c.real for c in centre], 3)
    cz = mean_filter([c.imag for c in centre], 3)
    centre = [complex(x, z) for x, z in zip(cx, cz)]
    nn = len(centre)
    normal = []
    for k in range(nn):
        t = centre[(k + 1) % nn] - centre[k - 1]
        normal.append(t / abs(t) * 1j)
    # the racing line, then checked as a camera would ride it (eye 2 m over the road, clear of every
    # block by MARGIN, between stations too); where it comes close, its bounds narrow and it is solved again
    from f1_flythrough import verify
    left_b, right_b = list(half), list(half)
    for _ in range(4):
        rl = racing_line(centre, normal, left_b, right_b)
        racing = [centre[k] + normal[k] * rl[k] for k in range(nn)]
        inside, near = verify([(p.real, ys[k] + 1.4, p.imag) for k, p in enumerate(racing)])
        if not inside and not near:
            break
        flagged = sorted(set(inside) | set(near))
        probe = {}
        for k in flagged:  # which side is the block on? look 1 m either way at eye height
            for side in (1, -1):
                q = racing[k] + normal[k] * side * 1.0
                probe[(k, side)] = (math.floor(q.real), math.floor(q.imag))
        col = columns(list(probe.values()))
        eye = {k: math.floor(ys[k] + 1.4 + 1.62) for k in flagged}
        for k in flagged:
            blocked = {side: not all(clear_air(block_at(col[probe[(k, side)]], eye[k] - d)) for d in (0, 1))
                       for side in (1, -1)}
            for d in range(-3, 4):
                j = (k + d) % nn
                if blocked[1] or not blocked[-1] and rl[j] > 0:   # the block is to the left: keep right of it
                    left_b[j] = max(-right_b[j] + 2 * CAR_HALF, min(left_b[j], rl[j] + CAR_HALF) - 0.75)
                if blocked[-1] or not blocked[1] and rl[j] <= 0:  # to the right: keep left of it
                    right_b[j] = max(-left_b[j] + 2 * CAR_HALF, min(right_b[j], -rl[j] + CAR_HALF) - 0.75)
    clear = {"inside": len(inside), "near": len(near)}
    kappa = curvature(racing)
    painted = sum(1 for r in rows if r and all(r["painted"])) / len(rows)
    blocks: dict[str, int] = {}
    for r in rows:
        for b in (r["blocks"] if r else ()):
            blocks[b] = blocks.get(b, 0) + 1
    length = sum(abs(centre[k] - centre[k - 1]) for k in range(nn))
    return {
        "slug": None,
        "about": "The track as built, measured in the world along OpenStreetMap's roads; see generators/track_model.py.",
        "sources": {"measured": "the saved world: the built asphalt between barriers, verges and painted edges"},
        "length_m": round(length, 1),
        "station_m": STATION,
        "painted_edges": round(painted, 3),
        "racing_line_clear": clear,
        "track_materials": m["track"],
        "surface_blocks": dict(sorted(blocks.items(), key=lambda kv: -kv[1])[:12]),
        "columns": ["x", "y", "z", "half_width", "racing_offset", "racing_curvature"],
        "stations": [[round(c.real, 2), round(ys[k], 2), round(c.imag, 2), round(half[k], 2), round(rl[k], 2),
                      round(kappa[k], 5)] for k, c in enumerate(centre)],
    }


def save(model: dict) -> Path:
    p = CIRCUITS / model["slug"] / "track_model.json"
    p.write_text(json.dumps(model, separators=(",", ":")))
    return p


# ---------------------------------------------------------------- checks against independent sources

def _stats(v: list[float]) -> dict:
    a = sorted(abs(x) for x in v if x is not None)
    if not a:
        return {}
    return {"median_m": round(a[len(a) // 2], 2), "p90_m": round(a[9 * len(a) // 10], 2), "max_m": round(a[-1], 2)}


def check(slug: str, model: dict | None = None) -> dict:
    """How far the model sits from each independent source: its centre line from TUMFTM's,
    bacinger's and F1's; its width from TUMFTM's; its racing line from TUMFTM's racing line."""
    import track_sources as TS
    from openf1_align import Grid, coarse, fit
    model = model or json.loads((CIRCUITS / slug / "track_model.json").read_text())
    st = model["stations"]
    centre = [complex(r[0], r[2]) for r in st]
    racing = []
    for k, r in enumerate(st):
        t = centre[(k + 1) % len(centre)] - centre[k - 1]
        racing.append(centre[k] + t / abs(t) * 1j * r[4])
    out: dict = {"slug": slug, "length_m": model["length_m"]}
    for name, pts in (("bacinger", TS.src_bac(slug)), ("f1_positions", TS.src_f1(slug)), ("multiviewer", TS.src_mv(slug))):
        if pts:
            out[name + "_centre"] = _stats(TS.offsets(centre, pts))
    if slug in TS.TUM:
        base = next((SRC / "tumftm").glob("*/"), None)
        tp, rp = base / "tracks" / f"{TS.TUM[slug]}.csv", base / "racelines" / f"{TS.TUM[slug]}.csv"
        if tp.exists():
            rows = [r for r in csv.reader(open(tp)) if r and not r[0].startswith("#")]
            loc = [complex(float(r[0]), float(r[1])) for r in rows]
            ref = resample(centre, 600)
            flip, a, b = coarse([{"x": q.real, "y": q.imag} for q in loc], ref)
            src = [q.conjugate() if flip else q for q in loc]
            g = Grid(centre)
            for _ in range(6):
                pairs = [(q, centre[g.nearest(a * q + b)[1]]) for q in src]
                near = [(q, t) for q, t in pairs if abs(a * q + b - t) < 30]
                if len(near) < 20:
                    break
                a, b = fit([q for q, _ in near], [t for _, t in near])
            tum = [a * q + b for q in src]
            out["tumftm_centre"] = _stats(TS.offsets(centre, tum))
            gt = Grid(tum)
            dw = []
            for k, c in enumerate(centre):
                d, j = gt.nearest(c)
                if d < 6:
                    dw.append(2 * st[k][3] - (float(rows[j][2]) + float(rows[j][3])) * abs(a))
            out["tumftm_width"] = {"ours_minus_theirs_median_m": round(sorted(dw)[len(dw) // 2], 2)} if dw else {}
            if rp.exists():
                rl = [complex(float(r[0]), float(r[1])) for r in csv.reader(open(rp)) if r and not r[0].startswith("#")]
                rl = [a * (q.conjugate() if flip else q) + b for q in rl]
                out["tumftm_racing_line"] = _stats(TS.offsets(racing, rl))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{slug}.check.json").write_text(json.dumps(out, indent=1))
    return out


if __name__ == "__main__":
    if sys.argv[1:2] == ["--check"]:
        for slug in sys.argv[2:]:
            print(json.dumps(check(slug)))
        sys.exit()
    for slug in sys.argv[1:]:
        model = build(slug)
        p = save(model)
        w = sorted(2 * st[3] for st in model["stations"])
        print(f"{slug}: {model['length_m']:.0f} m, width {w[len(w) // 2]:.1f} m (10-90%: {w[len(w) // 10]:.1f}-"
              f"{w[9 * len(w) // 10]:.1f}), painted edges {model['painted_edges']:.0%}; wrote {p.relative_to(APP.parent)}")
