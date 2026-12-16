"""The Rwanda (Bugesera) lap at real size: a closed centre line on the real ground.

The circuit is a proposal; its layout is not published. These control points are a
reading of the published description (rwanda-circuit skill, docs/designers/rwanda.md)
laid onto the real land beside Lake Kidogo. See README.md for what was guessed.

Run from app/:  python3 builds/rwanda/lap_gen.py
Writes  out/geo/rwanda.lap_points.json  ([lat, lon] every 10 m, for `geo pictures --path`)
        builds/rwanda/lap_plan.json      (every 2 m: distance, world x z, ground y, track y,
                                          gradient, section)
"""
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, ".")
from bridge.geo import Frame, ground_at, M_PER_DEG  # noqa: E402

HERE = Path("builds/rwanda")
F = json.loads((HERE / "frame.json").read_text())
FRAME = Frame(F["lat0"], F["lon0"], F["scale"], F["x0"], F["z0"], F["y0"], F["base"])
TERRAIN = json.loads(Path("out/geo/rwanda.terrain.json").read_text())

# Control points [lat, lon, section that starts here], anticlockwise from the grid.
CP = [
    [-2.185753, 30.221498, "main straight (grid, pits on the west side)"],
    [-2.182788, 30.221426, ""],
    [-2.180183, 30.221354, "end of main straight: heavy braking, then the drop into T2"],
    [-2.179177, 30.221003, "T1 left, falling about 10 percent"],
    [-2.178944, 30.220095, ""],
    [-2.179851, 30.219385, "T2 left, banked, at the bottom"],
    [-2.181207, 30.218882, ""],
    [-2.182276, 30.21845, "T2 compression at the head of the south arm"],
    [-2.183067, 30.217668, "T3 right, climbing out"],
    [-2.182833, 30.216526, ""],
    [-2.181639, 30.215789, "technical section on the middle ridge"],
    [-2.180138, 30.215663, ""],
    [-2.178854, 30.214666, "back straight: down"],
    [-2.177416, 30.212526, ""],
    [-2.176347, 30.211088, "back straight: dip"],
    [-2.175063, 30.20938, "back straight: steep climb"],
    [-2.174165, 30.208283, "braking for the hairpin"],
    [-2.173536, 30.207519, "hairpin on hill A"],
    [-2.174254, 30.207024, ""],
    [-2.175638, 30.207447, "forest loop (far end from the pits)"],
    [-2.177776, 30.207735, ""],
    [-2.179563, 30.208373, ""],
    [-2.181351, 30.208948, ""],
    [-2.182779, 30.209667, "corners over hill B"],
    [-2.183633, 30.210809, ""],
    [-2.183067, 30.211807, ""],
    [-2.183489, 30.212877, ""],
    [-2.184774, 30.213812, "crest into the lake area"],
    [-2.185483, 30.215205, "compression"],
    [-2.185034, 30.216284, "lake esses"],
    [-2.185708, 30.217273, ""],
    [-2.185214, 30.218261, ""],
    [-2.185843, 30.21907, ""],
    [-2.186921, 30.21925, "final curve (long left, about 180 degrees)"],
    [-2.187819, 30.219879, ""],
    [-2.187909, 30.220778, ""],
    [-2.18719, 30.221363, ""],
]
SMOOTH = 60      # metres either side: the track's height is the ground averaged over this
MAX_GRADE = 0.15  # never steeper than 15 percent (sourced as the steepest)
LAKE = 1324.0


def local(lat, lon):
    return ((lon - FRAME.lon0) * FRAME.east, (FRAME.lat0 - lat) * M_PER_DEG)  # x east, z south (metres)


def latlon(x, z):
    return FRAME.lat0 - z / M_PER_DEG, FRAME.lon0 + x / FRAME.east


def catmull(p0, p1, p2, p3, t):
    t2, t3 = t * t, t * t * t
    return tuple(0.5 * (2 * b + (-a + c) * t + (2 * a - 5 * b + 4 * c - d) * t2 + (-a + 3 * b - 3 * c + d) * t3)
                 for a, b, c, d in zip(p0, p1, p2, p3))


def centre_line(step=1.0):
    P = [local(la, lo) for la, lo, _ in CP]
    n = len(P)
    raw, owner = [], []
    for k in range(n):
        for j in range(200):
            raw.append(catmull(P[k - 1], P[k], P[(k + 1) % n], P[(k + 2) % n], j / 200))
            owner.append(k)
    S, own, acc, last = [raw[0]], [0], 0.0, raw[0]
    for p, o in zip(raw[1:] + [raw[0]], owner[1:] + [0]):
        d = math.dist(p, last)
        while acc + d >= step:
            t = (step - acc) / d
            q = (last[0] + (p[0] - last[0]) * t, last[1] + (p[1] - last[1]) * t)
            S.append(q)
            own.append(o)
            d -= step - acc
            acc, last = 0.0, q
        acc += d
        last = p
    return S[:-1], own[:-1]


def main():
    S, own = centre_line(1.0)
    L = len(S)
    ground = [ground_at(TERRAIN, *latlon(x, z)) for x, z in S]
    # track height: ground averaged along the lap, then held to the gradient limit
    pre = [0.0]
    for g in ground + ground + ground:
        pre.append(pre[-1] + g)
    track = [(pre[L + i + SMOOTH + 1] - pre[L + i - SMOOTH]) / (2 * SMOOTH + 1) for i in range(L)]
    # the main straight (start straight) is held to at most 2 percent (FIA, rwanda-circuit skill)
    ms = [i for i in range(L) if CP[own[i]][2].startswith("main straight") or (own[i] == 1)]
    if ms:
        # anchored at the grid end, where the final curve arrives; falls at most 2 percent to turn 1
        start = (track[ms[0]] + track[-1]) / 2
        slope = (track[ms[-1]] - track[ms[0]]) / max(1, ms[-1] - ms[0])
        slope = max(-0.02, min(0.02, slope))
        for i in ms:
            track[i] = start + slope * (i - ms[0])
    for _ in range(50):
        for i in range(L):
            a = track[i - 1]
            track[i] = min(max(track[i], a - MAX_GRADE), a + MAX_GRADE)
    track = [max(t, LAKE + 6) for t in track]
    sections, current = [], ""
    for i in range(L):
        lab = CP[own[i]][2]
        if lab and lab != current and (i == 0 or own[i] != own[i - 1]):
            current = lab
        sections.append(current)
    plan = []
    for i in range(0, L, 2):
        x, z = S[i]
        wx, wz = round(FRAME.x0 + x), round(FRAME.z0 + z)
        g = (track[(i + 10) % L] - track[i - 10]) / 20
        plan.append({"s": i, "x": wx, "z": wz, "ground_y": FRAME.y(ground[i]), "track_y": FRAME.y(track[i]),
                     "ground_m": round(ground[i], 1), "track_m": round(track[i], 1),
                     "grade_pct": round(100 * g, 1), "section": sections[i]})
    (HERE / "lap_plan.json").write_text(json.dumps({
        "about": "Rwanda lap centre line, anticlockwise from the grid; s in metres; world x z; y by the frame's "
                 "height rule. track_y is the planned racing surface (ground smoothed over 120 m, at most 15 "
                 "percent); cut or fill the ground to it.",
        "length_m": L, "points": plan}, indent=0))
    pts = [[round(v, 7) for v in latlon(*S[i])] for i in range(0, L, 10)]
    pts.append(pts[0])
    Path("out/geo/rwanda.lap_points.json").write_text(json.dumps(pts))
    area = sum(S[i][0] * S[(i + 1) % L][1] - S[(i + 1) % L][0] * S[i][1] for i in range(L)) / 2
    print(f"lap {L} m, {'anticlockwise' if area < 0 else 'CLOCKWISE'}; ground {min(ground):.0f}-{max(ground):.0f} m;"
          f" track {min(track):.0f}-{max(track):.0f} m (y {FRAME.y(min(track))}-{FRAME.y(max(track))});"
          f" climbing {sum(max(0, track[i] - track[i - 1]) for i in range(L)):.0f} m a lap")
    grades = [(track[(i + 25) % L] - track[i - 25]) / 50 for i in range(L)]
    k = max(range(L), key=lambda i: abs(grades[i]))
    print(f"steepest {100 * grades[k]:.1f}% at s {k} ({sections[k]})")
    for lab in ("T2 left, banked, at the bottom", "T2 compression at the head of the south arm", "T3 right, climbing out",
                "back straight: down", "back straight: dip", "back straight: steep climb"):
        idx = [i for i in range(L) if sections[i] == lab]
        if idx:
            print(f"  {lab}: track {track[idx[0]]:.0f} -> {track[idx[-1]]:.0f} m over {len(idx)} m,"
                  f" steepest {100 * max((abs(grades[i]) for i in idx)):.1f}%")
    s0 = plan[0]
    print("grid start", s0["x"], s0["track_y"], s0["z"])


if __name__ == "__main__":
    main()
